"""Citizen complaint submission, ownership, attachment and admin workflow tests."""
from __future__ import annotations

import base64
import uuid

import pytest
from sqlalchemy.exc import IntegrityError

from app.core.config import settings
from app.models import CitizenComplaint
from tests.conftest import auth_header

PNG_BYTES = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)
JPEG_BYTES = b"\xff\xd8\xff\xe0" + b"\x00" * 64
WEBP_BYTES = b"RIFF" + (100).to_bytes(4, "little") + b"WEBPVP8 " + b"\x00" * 64


@pytest.fixture(autouse=True)
def complaint_uploads(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "complaints_upload_dir", str(tmp_path / "complaint-uploads"))


def _submit(
    client,
    headers,
    facility_id: int,
    *,
    category: str = "damaged",
    description: str = "The main entrance ramp is broken and unsafe for wheelchair users.",
    location_details: str | None = "Gate 2, near the pharmacy counter",
    files: list[tuple[str, bytes, str]] | None = None,
):
    data = {
        "facility_id": str(facility_id),
        "category": category,
        "description": description,
    }
    if location_details is not None:
        data["location_details"] = location_details
    kwargs = {"data": data, "headers": headers}
    if files is not None:
        kwargs["files"] = [("files", item) for item in files]
    return client.post("/api/v1/complaints", **kwargs)


def _patch(client, headers, complaint_id: int, payload: dict):
    return client.patch(
        f"/api/v1/admin/complaints/{complaint_id}", json=payload, headers=headers
    )


def _register_citizen(client, name: str = "Second Citizen") -> dict[str, str]:
    email = f"citizen-{uuid.uuid4().hex[:8]}@test.example.com"
    response = client.post(
        "/api/v1/auth/register",
        json={"name": name, "email": email, "password": "CitizenPass123"},
    )
    assert response.status_code == 201, response.text
    return auth_header(response.json()["access_token"])


def test_citizen_can_submit_complaint_with_attachment(client, seeded, citizen_headers):
    response = _submit(
        client,
        citizen_headers,
        seeded["facility"].id,
        files=[("entrance.png", PNG_BYTES, "image/png")],
    )
    assert response.status_code == 201, response.text
    body = response.json()

    assert body["reference_id"].startswith("ST-")
    assert body["status"] == "submitted"
    assert body["citizen_id"] == seeded["citizen"].id
    assert body["facility"]["id"] == seeded["facility"].id
    assert body["attachment_count"] == 1
    assert body["attachments"][0]["original_filename"] == "entrance.png"
    assert body["attachments"][0]["content_type"] == "image/png"
    assert body["status_history"][0]["action"] == "submitted"
    assert body["status_history"][0]["actor_role"] == "citizen"
    assert body["last_status_at"]
    assert body["created_at"]
    assert body["available_transitions"] == ["under_review", "rejected"]

    stored = (
        client.get(
            f"/api/v1/complaints/mine/{body['id']}/attachments/{body['attachments'][0]['id']}",
            headers=citizen_headers,
        ).content
    )
    assert stored == PNG_BYTES


def test_submission_requires_authentication(client, seeded):
    response = _submit(client, {}, seeded["facility"].id)
    assert response.status_code == 401


@pytest.mark.parametrize(
    ("category", "description", "expected"),
    [
        ("not_a_category", "A sufficiently long description of the problem.", 422),
        ("damaged", "short", 422),
        ("other", "x" * 2001, 422),
    ],
)
def test_invalid_submission_payloads_are_rejected(
    client, seeded, citizen_headers, category, description, expected
):
    response = _submit(
        client,
        citizen_headers,
        seeded["facility"].id,
        category=category,
        description=description,
    )
    assert response.status_code == expected


def test_unknown_facility_is_rejected(client, seeded, citizen_headers):
    response = _submit(client, citizen_headers, 999999)
    assert response.status_code == 404


@pytest.mark.parametrize(
    ("filename", "content_type", "data"),
    [
        ("notes.txt", "text/plain", b"not an image"),
        ("photo.png", "image/png", b"plain text pretending to be a png"),
        ("photo.gif", "image/gif", b"GIF89a"),
    ],
)
def test_non_image_or_spoofed_attachments_are_rejected(
    client, seeded, citizen_headers, filename, content_type, data
):
    response = _submit(
        client,
        citizen_headers,
        seeded["facility"].id,
        files=[(filename, data, content_type)],
    )
    assert response.status_code == 422
    assert "Attachment 1" in response.json()["detail"]


def test_extension_must_match_declared_image_type(client, seeded, citizen_headers):
    response = _submit(
        client,
        citizen_headers,
        seeded["facility"].id,
        files=[("photo.txt", PNG_BYTES, "image/png")],
    )
    assert response.status_code == 422
    assert "extension" in response.json()["detail"]


def test_attachment_size_and_count_limits(
    client, seeded, citizen_headers, monkeypatch
):
    monkeypatch.setattr(settings, "complaint_attachment_max_bytes", 64)
    oversized = _submit(
        client,
        citizen_headers,
        seeded["facility"].id,
        files=[("large.png", PNG_BYTES, "image/png")],
    )
    assert oversized.status_code == 422
    assert "limit" in oversized.json()["detail"]

    monkeypatch.setattr(settings, "complaint_attachment_max_bytes", 5 * 1024 * 1024)
    too_many = _submit(
        client,
        citizen_headers,
        seeded["facility"].id,
        files=[
            ("one.png", PNG_BYTES, "image/png"),
            ("two.png", PNG_BYTES, "image/png"),
            ("three.jpg", JPEG_BYTES, "image/jpeg"),
            ("four.webp", WEBP_BYTES, "image/webp"),
        ],
    )
    assert too_many.status_code == 422
    assert "At most 3" in too_many.json()["detail"]


def test_jpeg_and_webp_attachments_are_accepted(client, seeded, citizen_headers):
    response = _submit(
        client,
        citizen_headers,
        seeded["facility"].id,
        files=[
            ("photo.jpeg", JPEG_BYTES, "image/jpeg"),
            ("photo.webp", WEBP_BYTES, "image/webp"),
        ],
    )
    assert response.status_code == 201, response.text
    types = {item["content_type"] for item in response.json()["attachments"]}
    assert types == {"image/jpeg", "image/webp"}


def test_submission_rate_limit_is_enforced(client, seeded, citizen_headers, monkeypatch):
    monkeypatch.setattr(settings, "complaint_rate_limit_per_hour", 1)
    monkeypatch.setattr(settings, "complaint_rate_limit_per_day", 10)

    first = _submit(client, citizen_headers, seeded["facility"].id)
    assert first.status_code == 201
    second = _submit(client, citizen_headers, seeded["facility"].id)
    assert second.status_code == 429
    assert "per hour" in second.json()["detail"]


def test_citizens_only_see_their_own_complaints(client, seeded, citizen_headers):
    created = _submit(
        client,
        citizen_headers,
        seeded["facility"].id,
        files=[("photo.png", PNG_BYTES, "image/png")],
    ).json()
    other_headers = _register_citizen(client)

    own_list = client.get("/api/v1/complaints/mine", headers=citizen_headers)
    assert own_list.status_code == 200
    assert own_list.json()["total"] == 1

    other_list = client.get("/api/v1/complaints/mine", headers=other_headers)
    assert other_list.status_code == 200
    assert other_list.json()["total"] == 0

    other_detail = client.get(
        f"/api/v1/complaints/mine/{created['id']}", headers=other_headers
    )
    assert other_detail.status_code == 404

    other_attachment = client.get(
        f"/api/v1/complaints/mine/{created['id']}/attachments/{created['attachments'][0]['id']}",
        headers=other_headers,
    )
    assert other_attachment.status_code == 404


def test_citizen_cannot_use_admin_workflow(client, seeded, citizen_headers):
    created = _submit(client, citizen_headers, seeded["facility"].id).json()

    queue = client.get("/api/v1/admin/complaints", headers=citizen_headers)
    assert queue.status_code == 403
    update = _patch(
        client, citizen_headers, created["id"], {"status": "under_review"}
    )
    assert update.status_code == 403

    detail = client.get(f"/api/v1/admin/complaints/{created['id']}", headers=citizen_headers)
    assert detail.status_code == 403


def test_reject_requires_reason_and_records_it(client, seeded, citizen_headers, admin_headers):
    created = _submit(client, citizen_headers, seeded["facility"].id).json()

    missing_reason = _patch(
        client, admin_headers, created["id"], {"status": "rejected"}
    )
    assert missing_reason.status_code == 422
    assert "reason" in missing_reason.json()["detail"]

    rejected = _patch(
        client,
        admin_headers,
        created["id"],
        {"status": "rejected", "decision_reason": "Duplicate of an existing report"},
    )
    assert rejected.status_code == 200, rejected.text
    body = rejected.json()
    assert body["status"] == "rejected"
    assert body["decision_reason"] == "Duplicate of an existing report"
    assert [event["action"] for event in body["status_history"]] == [
        "submitted",
        "rejected",
    ]

    terminal = _patch(client, admin_headers, created["id"], {"status": "under_review"})
    assert terminal.status_code == 409


def test_admin_full_workflow_with_history(
    client, seeded, citizen_headers, admin_headers
):
    created = _submit(
        client,
        citizen_headers,
        seeded["facility"].id,
        files=[("photo.png", PNG_BYTES, "image/png")],
    ).json()

    steps = [
        ({"status": "under_review", "note": "Triaged by the facilities desk"}, "under_review"),
        ({"status": "approved", "note": "Photos confirm the damage"}, "approved"),
        (
            {
                "status": "assigned",
                "assigned_admin_id": seeded["admin"].id,
                "priority": "high",
                "note": "Dispatched to the repairs team",
            },
            "assigned",
        ),
        ({"status": "in_progress", "note": "Contractor on site"}, "in_progress"),
        (
            {
                "status": "resolved",
                "resolution_details": "Ramp replaced and inspected on 22 Nov",
            },
            "resolved",
        ),
        ({"status": "closed", "note": "Citizen confirmed the repair"}, "closed"),
    ]
    last = None
    for payload, expected_status in steps:
        response = _patch(client, admin_headers, created["id"], payload)
        assert response.status_code == 200, response.text
        last = response.json()
        assert last["status"] == expected_status

    assert last is not None
    assert last["priority"] == "high"
    assert last["assigned_admin_id"] == seeded["admin"].id
    assert last["assigned_admin_name"] == seeded["admin"].name
    assert last["resolution_details"] == "Ramp replaced and inspected on 22 Nov"
    actions = [event["action"] for event in last["status_history"]]
    assert actions == [
        "submitted",
        "under_review",
        "approved",
        "assigned",
        "priority_changed",
        "assignment_changed",
        "in_progress",
        "resolved",
        "closed",
    ]
    admin_events = [event for event in last["status_history"] if event["actor_role"] == "admin"]
    assert all(event["actor_id"] == seeded["admin"].id for event in admin_events)

    persisted = client.get(
        f"/api/v1/complaints/mine/{created['id']}", headers=citizen_headers
    ).json()
    assert persisted["status"] == "closed"
    assert persisted["admin_response"] == "Ramp replaced and inspected on 22 Nov"


def test_invalid_transitions_and_missing_details(
    client, seeded, citizen_headers, admin_headers
):
    created = _submit(client, citizen_headers, seeded["facility"].id).json()

    skipped = _patch(client, admin_headers, created["id"], {"status": "resolved"})
    assert skipped.status_code == 409
    assert "Allowed next statuses" in skipped.json()["detail"]

    approved = _patch(client, admin_headers, created["id"], {"status": "under_review"})
    assert approved.status_code == 200
    approved = _patch(client, admin_headers, created["id"], {"status": "approved"})
    assert approved.status_code == 200

    missing_assignee = _patch(
        client, admin_headers, created["id"], {"status": "assigned", "priority": "high"}
    )
    assert missing_assignee.status_code == 422
    assert "Assign" in missing_assignee.json()["detail"]

    invalid_admin = _patch(
        client,
        admin_headers,
        created["id"],
        {"status": "assigned", "assigned_admin_id": 999999},
    )
    assert invalid_admin.status_code == 422
    assert "administrator" in invalid_admin.json()["detail"]

    assigned = _patch(
        client,
        admin_headers,
        created["id"],
        {"status": "assigned", "assigned_admin_id": seeded["admin"].id},
    )
    assert assigned.status_code == 200
    in_progress = _patch(client, admin_headers, created["id"], {"status": "in_progress"})
    assert in_progress.status_code == 200

    missing_resolution = _patch(
        client, admin_headers, created["id"], {"status": "resolved"}
    )
    assert missing_resolution.status_code == 422
    assert "Resolution details" in missing_resolution.json()["detail"]


def test_admin_can_filter_and_search_queue(client, seeded, citizen_headers, admin_headers):
    created = _submit(
        client, citizen_headers, seeded["facility"].id, category="safety_concern"
    ).json()
    _submit(client, citizen_headers, seeded["empty_facility"].id, category="other")

    filtered = client.get(
        "/api/v1/admin/complaints",
        params={"status": "submitted", "category": "safety_concern"},
        headers=admin_headers,
    )
    assert filtered.status_code == 200
    body = filtered.json()
    assert body["total"] == 1
    assert body["items"][0]["id"] == created["id"]
    assert body["items"][0]["citizen_email"] == seeded["citizen"].email

    searched = client.get(
        "/api/v1/admin/complaints",
        params={"search": created["reference_id"]},
        headers=admin_headers,
    )
    assert searched.status_code == 200
    assert searched.json()["total"] == 1

    meta = client.get("/api/v1/admin/complaints/meta", headers=admin_headers)
    assert meta.status_code == 200
    assert meta.json()["counts"]["submitted"] == 2
    assert any(item["id"] == seeded["admin"].id for item in meta.json()["administrators"])


def test_admin_can_read_any_attachment_but_citizen_owner_only(
    client, seeded, citizen_headers, admin_headers
):
    created = _submit(
        client,
        citizen_headers,
        seeded["facility"].id,
        files=[("photo.png", PNG_BYTES, "image/png")],
    ).json()
    attachment_id = created["attachments"][0]["id"]

    admin_read = client.get(
        f"/api/v1/admin/complaints/{created['id']}/attachments/{attachment_id}",
        headers=admin_headers,
    )
    assert admin_read.status_code == 200
    assert admin_read.content == PNG_BYTES
    assert admin_read.headers["x-content-type-options"] == "nosniff"

    other_headers = _register_citizen(client)
    other_read = client.get(
        f"/api/v1/admin/complaints/{created['id']}/attachments/{attachment_id}",
        headers=other_headers,
    )
    assert other_read.status_code == 403

    anonymous = client.get(
        f"/api/v1/complaints/mine/{created['id']}/attachments/{attachment_id}"
    )
    assert anonymous.status_code == 401


def test_complaint_reference_is_unique_in_database(client, seeded, citizen_headers, db):
    created = _submit(client, citizen_headers, seeded["facility"].id).json()

    duplicate = CitizenComplaint(
        reference_id=created["reference_id"],
        facility_id=seeded["facility"].id,
        citizen_id=seeded["citizen"].id,
        category="other",
        description="Duplicate reference should be rejected by the unique index.",
        status="submitted",
    )
    db.add(duplicate)
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()
