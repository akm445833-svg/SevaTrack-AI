"""In-app notification delivery, per-user scoping and read-state tests."""
from __future__ import annotations

from app.services import notification_service


def _submit(client, headers, facility_id: int):
    return client.post(
        "/api/v1/complaints",
        data={
            "facility_id": str(facility_id),
            "category": "damaged",
            "description": "The main entrance ramp is broken and unsafe for wheelchair users.",
        },
        headers=headers,
    )


def test_notifications_require_authentication(client):
    assert client.get("/api/v1/notifications").status_code == 401
    assert client.get("/api/v1/notifications/unread-count").status_code == 401


def test_complaint_submission_notifies_admins_only(client, seeded, citizen_headers, admin_headers):
    response = _submit(client, citizen_headers, seeded["facility"].id)
    assert response.status_code == 201, response.text
    complaint_id = response.json()["id"]

    feed = client.get("/api/v1/notifications", headers=admin_headers)
    assert feed.status_code == 200
    body = feed.json()
    assert body["total"] == 1
    assert body["unread"] == 1
    item = body["items"][0]
    assert item["category"] == "complaint"
    assert item["event"] == "complaint_submitted"
    assert item["link"] == "/admin/complaints"
    assert item["payload"]["complaint_id"] == complaint_id
    assert item["is_read"] is False

    citizen_feed = client.get("/api/v1/notifications", headers=citizen_headers)
    assert citizen_feed.status_code == 200
    assert citizen_feed.json()["total"] == 0


def test_admin_status_change_notifies_citizen(client, seeded, citizen_headers, admin_headers):
    complaint_id = _submit(client, citizen_headers, seeded["facility"].id).json()["id"]

    patch = client.patch(
        f"/api/v1/admin/complaints/{complaint_id}",
        json={"status": "under_review", "note": "Review started by the facility office."},
        headers=admin_headers,
    )
    assert patch.status_code == 200, patch.text

    feed = client.get("/api/v1/notifications", headers=citizen_headers).json()
    assert feed["total"] == 1
    item = feed["items"][0]
    assert item["event"] == "complaint_status_changed"
    assert item["link"] == f"/complaints/{complaint_id}"
    assert item["payload"]["previous_status"] == "submitted"
    assert item["payload"]["status"] == "under_review"
    assert "under review" in item["message"].lower()


def test_note_only_update_notifies_citizen(client, seeded, citizen_headers, admin_headers):
    complaint_id = _submit(client, citizen_headers, seeded["facility"].id).json()["id"]

    patch = client.patch(
        f"/api/v1/admin/complaints/{complaint_id}",
        json={"note": "We have scheduled an inspection for tomorrow."},
        headers=admin_headers,
    )
    assert patch.status_code == 200, patch.text

    feed = client.get("/api/v1/notifications", headers=citizen_headers).json()
    assert feed["total"] == 1
    item = feed["items"][0]
    assert item["event"] == "complaint_note_added"
    assert "inspection" in item["message"]


def test_read_state_and_ownership(client, seeded, db, admin_headers, citizen_headers):
    first = notification_service.send(
        db,
        seeded["citizen"].id,
        category="test",
        event="hello",
        title="Hello",
        message="First notification",
    )
    second = notification_service.send(
        db,
        seeded["citizen"].id,
        category="test",
        event="hello",
        title="Hello again",
        message="Second notification",
    )
    assert first is not None and second is not None

    count = client.get("/api/v1/notifications/unread-count", headers=citizen_headers)
    assert count.json() == {"unread": 2}

    # Another user cannot read or mutate someone else's notification.
    assert (
        client.post(
            f"/api/v1/notifications/{first.id}/read", headers=admin_headers
        ).status_code
        == 404
    )

    marked = client.post(f"/api/v1/notifications/{first.id}/read", headers=citizen_headers)
    assert marked.status_code == 200
    assert marked.json()["is_read"] is True
    assert marked.json()["read_at"] is not None
    assert client.get("/api/v1/notifications/unread-count", headers=citizen_headers).json() == {
        "unread": 1
    }

    # Idempotent re-read keeps the original read timestamp.
    again = client.post(f"/api/v1/notifications/{first.id}/read", headers=citizen_headers)
    assert again.status_code == 200
    assert again.json()["read_at"] == marked.json()["read_at"]

    bulk = client.post("/api/v1/notifications/read-all", headers=citizen_headers)
    assert bulk.status_code == 200
    assert bulk.json() == {"updated": 1, "unread": 0}

    unread_only = client.get(
        "/api/v1/notifications", params={"unread_only": True}, headers=citizen_headers
    ).json()
    assert unread_only["total"] == 0
    assert unread_only["unread"] == 0
