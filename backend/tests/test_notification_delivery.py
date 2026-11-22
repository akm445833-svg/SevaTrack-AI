"""Preferences, email outbox, watch alerts and admin operations summary tests."""
from __future__ import annotations

from datetime import date

from app.core.config import settings
from app.services import email_service, notification_service
from app.utils.dates import utcnow


def _enable_smtp(monkeypatch) -> None:
    monkeypatch.setattr(settings, "email_provider", "smtp")
    monkeypatch.setattr(settings, "smtp_host", "smtp.test.example.com")
    monkeypatch.setattr(settings, "smtp_port", 587)
    monkeypatch.setattr(settings, "smtp_from_email", "alerts@sevatrack.test")
    monkeypatch.setattr(settings, "smtp_use_tls", True)
    monkeypatch.setattr(settings, "smtp_use_ssl", False)


def _verify_email(db, user) -> None:
    user.email_verified_at = utcnow()
    db.commit()


def test_preferences_defaults_validation_and_persistence(client, citizen_headers):
    response = client.get("/api/v1/notifications/preferences", headers=citizen_headers)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["in_app_enabled"] is True
    assert body["email_enabled"] is False
    assert body["muted_categories"] == []
    assert body["email_available"] is False
    assert "not configured" in body["message"]
    assert set(body["categories"]) == set(notification_service.NOTIFICATION_CATEGORIES)

    bad = client.patch(
        "/api/v1/notifications/preferences",
        json={"muted_categories": ["not-a-category"]},
        headers=citizen_headers,
    )
    assert bad.status_code == 422

    updated = client.patch(
        "/api/v1/notifications/preferences",
        json={
            "in_app_enabled": False,
            "email_enabled": True,
            "muted_categories": ["model", "complaint"],
        },
        headers=citizen_headers,
    )
    assert updated.status_code == 200, updated.text
    body = updated.json()
    assert body["in_app_enabled"] is False
    assert body["email_enabled"] is True
    assert body["muted_categories"] == ["complaint", "model"]
    # Email still reports unavailable without a provider, so no delivery is claimed.
    assert body["email_available"] is False

    stored = client.get("/api/v1/notifications/preferences", headers=citizen_headers)
    assert stored.json()["in_app_enabled"] is False
    assert client.get("/api/v1/notifications/preferences").status_code == 401


def test_muted_category_suppresses_in_app_notification(client, seeded, db, citizen_headers):
    notification_service.update_preferences(db, seeded["citizen"].id, muted_categories=["model"])
    suppressed = notification_service.send(
        db,
        seeded["citizen"].id,
        category="model",
        event="model_activated",
        title="Model activated",
        message="A new model version is active.",
    )
    assert suppressed is None
    delivered = notification_service.send(
        db,
        seeded["citizen"].id,
        category="complaint",
        event="complaint_status_changed",
        title="Complaint updated",
        message="Your complaint moved forward.",
    )
    assert delivered is not None
    feed = client.get("/api/v1/notifications", headers=citizen_headers).json()
    assert feed["total"] == 1
    assert feed["items"][0]["category"] == "complaint"


def test_in_app_rate_limit_prevents_abuse(seeded, db, monkeypatch):
    monkeypatch.setattr(settings, "notification_rate_limit_per_hour", 2)
    monkeypatch.setattr(settings, "notification_category_rate_limit_per_hour", 25)
    for index in range(2):
        assert (
            notification_service.send(
                db,
                seeded["citizen"].id,
                category="system",
                event="ping",
                title=f"Ping {index}",
                message="Rate limit test",
            )
            is not None
        )
    assert (
        notification_service.send(
            db,
            seeded["citizen"].id,
            category="system",
            event="ping",
            title="Ping 3",
            message="Rate limit test",
        )
        is None
    )


def test_facility_watch_endpoints_and_listing(client, seeded, citizen_headers):
    facility_id = seeded["empty_facility"].id
    assert client.get(f"/api/v1/facilities/{facility_id}/watch").status_code == 401

    watch = client.post(
        f"/api/v1/facilities/{facility_id}/watch", headers=citizen_headers
    )
    assert watch.status_code == 200, watch.text
    assert watch.json()["watching"] is True
    assert client.get(
        f"/api/v1/facilities/{facility_id}/watch", headers=citizen_headers
    ).json()["watching"] is True

    watches = client.get("/api/v1/notifications/watches", headers=citizen_headers)
    assert watches.status_code == 200
    assert [item["facility_id"] for item in watches.json()] == [facility_id]

    # Re-watching is idempotent.
    again = client.post(
        f"/api/v1/facilities/{facility_id}/watch", headers=citizen_headers
    )
    assert again.status_code == 200
    assert len(client.get("/api/v1/notifications/watches", headers=citizen_headers).json()) == 1

    removed = client.delete(
        f"/api/v1/facilities/{facility_id}/watch", headers=citizen_headers
    )
    assert removed.status_code == 200
    assert removed.json()["watching"] is False
    assert client.get("/api/v1/notifications/watches", headers=citizen_headers).json() == []
    assert (
        client.post("/api/v1/facilities/999999/watch", headers=citizen_headers).status_code
        == 404
    )


def test_facility_update_notifies_watchers(client, seeded, citizen_headers, admin_headers):
    facility_id = seeded["empty_facility"].id
    client.post(f"/api/v1/facilities/{facility_id}/watch", headers=citizen_headers)

    update = client.put(
        f"/api/v1/facilities/{facility_id}",
        json={"operating_hours": "08:00-20:00"},
        headers=admin_headers,
    )
    assert update.status_code == 200, update.text

    feed = client.get("/api/v1/notifications", headers=citizen_headers).json()
    assert feed["total"] == 1
    item = feed["items"][0]
    assert item["category"] == "facility"
    assert item["event"] == "facility_updated"
    assert item["link"] == f"/facilities/{facility_id}"
    assert "operating hours" in item["message"]
    assert item["payload"]["changed_fields"] == ["operating_hours"]

    # The acting administrator does not notify themselves even when watching.
    client.post(f"/api/v1/facilities/{facility_id}/watch", headers=admin_headers)
    client.put(
        f"/api/v1/facilities/{facility_id}",
        json={"total_capacity": 321},
        headers=admin_headers,
    )
    assert client.get("/api/v1/notifications", headers=admin_headers).json()["total"] == 0


def test_verification_and_disruption_alerts(client, seeded, citizen_headers, admin_headers):
    facility_id = seeded["empty_facility"].id
    client.post(f"/api/v1/facilities/{facility_id}/watch", headers=citizen_headers)

    verified = client.post(
        f"/api/v1/admin/facilities/{facility_id}/verification",
        json={"action": "verify", "note": "Inspected on site."},
        headers=admin_headers,
    )
    assert verified.status_code == 201, verified.text

    record = client.post(
        f"/api/v1/facilities/{facility_id}/records",
        json={
            "recorded_at": date.today().isoformat(),
            "operational_status": "down",
            "uptime_hours": 16,
            "downtime_hours": 8,
            "utilization_rate": 0.2,
            "data_source": "manual-admin-entry",
        },
        headers=admin_headers,
    )
    assert record.status_code == 201, record.text

    items = client.get("/api/v1/notifications", headers=citizen_headers).json()["items"]
    events = {item["event"]: item for item in items}
    assert "facility_verification_changed" in events
    assert events["facility_verification_changed"]["payload"]["verification_status"] == "verified"
    assert "service_disruption" in events
    assert "not a live status check" in events["service_disruption"]["message"]


def test_email_is_not_queued_without_provider(client, seeded, db, citizen_headers, admin_headers):
    notification_service.update_preferences(
        db, seeded["citizen"].id, email_enabled=True
    )
    _verify_email(db, seeded["citizen"])
    notification_service.send(
        db,
        seeded["citizen"].id,
        category="system",
        event="test",
        title="Hello",
        message="Email should stay unavailable.",
    )
    assert (
        db.query(notification_service.EmailOutbox).count() == 0
    ), "no outbox row may be created without a configured provider"

    status = client.get("/api/v1/admin/notifications/email/status", headers=admin_headers)
    assert status.status_code == 200, status.text
    body = status.json()
    assert body["email"]["configured"] is False
    assert body["counts"]["total"] == 0

    process = client.post("/api/v1/admin/notifications/email/process", headers=admin_headers)
    assert process.status_code == 200
    assert process.json()["configured"] is False
    assert process.json()["processed"] == 0

    assert (
        client.get("/api/v1/admin/notifications/email/status", headers=citizen_headers).status_code
        == 403
    )


def test_email_queue_delivery_and_retry(
    client, seeded, db, citizen_headers, admin_headers, monkeypatch
):
    _enable_smtp(monkeypatch)
    notification_service.update_preferences(db, seeded["citizen"].id, email_enabled=True)
    _verify_email(db, seeded["citizen"])

    notification_service.send(
        db,
        seeded["citizen"].id,
        category="complaint",
        event="complaint_status_changed",
        title="Complaint updated",
        message="Your complaint moved to under review.",
        link="/complaints/1",
    )
    assert db.query(notification_service.EmailOutbox).count() == 1

    status = client.get("/api/v1/admin/notifications/email/status", headers=admin_headers)
    assert status.json()["email"]["configured"] is True
    assert status.json()["counts"]["pending"] == 1

    sent_batches: list[tuple[str, str]] = []

    def fake_send(*, to: str, subject: str, body: str) -> None:
        sent_batches.append((to, subject))
        if "Complaint updated" in subject:
            assert "http://localhost:5173/complaints/1" in body

    monkeypatch.setattr(email_service, "send_email", fake_send)
    processed = client.post(
        "/api/v1/admin/notifications/email/process", headers=admin_headers
    )
    assert processed.status_code == 200, processed.text
    assert processed.json()["sent"] == 1
    assert sent_batches and sent_batches[0][0] == seeded["citizen"].email

    status = client.get("/api/v1/admin/notifications/email/status", headers=admin_headers)
    assert status.json()["counts"]["sent"] == 1

    # A failing provider leaves the row pending for retry, then marks it failed.
    monkeypatch.setattr(settings, "email_outbox_max_attempts", 1)
    notification_service.send(
        db,
        seeded["citizen"].id,
        category="complaint",
        event="complaint_note_added",
        title="Complaint note",
        message="An administrator added a note.",
    )

    def failing_send(**_: object) -> None:
        raise email_service.EmailDeliveryError("SMTP unavailable")

    monkeypatch.setattr(email_service, "send_email", failing_send)
    failed = client.post(
        "/api/v1/admin/notifications/email/process", headers=admin_headers
    )
    assert failed.json()["failed"] == 1

    status = client.get("/api/v1/admin/notifications/email/status", headers=admin_headers)
    assert status.json()["counts"]["failed"] == 1

    requeued = client.post(
        "/api/v1/admin/notifications/email/retry",
        json={},
        params={"process": False},
        headers=admin_headers,
    )
    assert requeued.status_code == 200, requeued.text
    assert requeued.json()["requeued"] == 1

    monkeypatch.setattr(settings, "email_outbox_max_attempts", 3)
    monkeypatch.setattr(email_service, "send_email", fake_send)
    retried = client.post(
        "/api/v1/admin/notifications/email/retry", headers=admin_headers
    )
    assert retried.json()["sent"] == 1


def test_admin_operations_summary(client, seeded, citizen_headers, admin_headers):
    assert client.get("/api/v1/admin/operations-summary", headers=citizen_headers).status_code == 403

    submitted = client.post(
        "/api/v1/complaints",
        data={
            "facility_id": str(seeded["facility"].id),
            "category": "damaged",
            "description": "A bench near the entrance is broken.",
        },
        headers=citizen_headers,
    )
    assert submitted.status_code == 201, submitted.text

    response = client.get("/api/v1/admin/operations-summary", headers=admin_headers)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["pending_complaints"]["active"] == 1
    assert body["pending_complaints"]["unassigned"] == 1
    assert body["maintenance"]["last_30_days"] >= 1
    assert body["verification"]["by_status"]["unverified"] >= 1
    assert body["verification"]["synthetic_labelled"] == 1
    assert body["freshness"]["within_7_days"] >= 1
    assert body["predictions"]["facilities_with_predictions"] >= 1
    assert sum(item["count"] for item in body["predictions"]["risk_distribution"]) >= 1
    assert body["disclaimer"]

    email_status_url = "/api/v1/admin/notifications/email/status"
    assert client.get(email_status_url).status_code == 401
    assert client.get(email_status_url, headers=citizen_headers).status_code == 403
    email_status = client.get(email_status_url, headers=admin_headers)
    assert email_status.status_code == 200, email_status.text
    email_body = email_status.json()
    assert email_body["email"]["configured"] is False
    assert email_body["counts"]["total"] == 0

    assert (
        client.post(
            "/api/v1/admin/notifications/email/process", headers=citizen_headers
        ).status_code
        == 403
    )
    processed = client.post(
        "/api/v1/admin/notifications/email/process", headers=admin_headers
    )
    assert processed.status_code == 200, processed.text
    assert processed.json()["configured"] is False
    assert processed.json()["processed"] == 0
