"""Phase 3 upload/storage tests: facility images, deletion and orphan cleanup."""
from __future__ import annotations

import base64
import uuid

import pytest

from app.core.config import settings
from app.models import FacilityImage
from app.services.storage import LocalStorage, StorageError, safe_key
from tests.conftest import auth_header

PNG_BYTES = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)
JPEG_BYTES = b"\xff\xd8\xff\xe0" + b"\x00" * 64


@pytest.fixture(autouse=True)
def isolated_storage(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "storage_local_dir", str(tmp_path / "storage"))
    monkeypatch.setattr(settings, "complaints_upload_dir", str(tmp_path / "complaint-uploads"))


def _upload(client, headers, facility_id: int, *, filename="photo.png", data=PNG_BYTES,
            content_type="image/png", caption: str | None = None):
    payload = {"rights_confirmed": "true"}
    if caption is not None:
        payload["caption"] = caption
    return client.post(
        f"/api/v1/facilities/{facility_id}/images",
        files={"file": (filename, data, content_type)},
        data=payload,
        headers=headers,
    )


def _register_citizen(client) -> dict[str, str]:
    email = f"citizen-{uuid.uuid4().hex[:8]}@test.example.com"
    response = client.post(
        "/api/v1/auth/register",
        json={"name": "Another Citizen", "email": email, "password": "CitizenPass123"},
    )
    assert response.status_code == 201, response.text
    return auth_header(response.json()["access_token"])


def test_admin_uploads_and_public_retrieves_facility_image(
    client, seeded, admin_headers
):
    response = _upload(
        client, admin_headers, seeded["facility"].id, caption="Main entrance"
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["facility_id"] == seeded["facility"].id
    assert body["original_filename"] == "photo.png"
    assert body["content_type"] == "image/png"
    assert body["size_bytes"] == len(PNG_BYTES)
    assert body["caption"] == "Main entrance"
    assert body["uploaded_by_name"] == seeded["admin"].name

    listing = client.get(f"/api/v1/facilities/{seeded['facility'].id}/images")
    assert listing.status_code == 200
    assert [item["id"] for item in listing.json()] == [body["id"]]

    content = client.get(
        f"/api/v1/facilities/{seeded['facility'].id}/images/{body['id']}/content"
    )
    assert content.status_code == 200
    assert content.content == PNG_BYTES
    assert content.headers["content-type"] == "image/png"
    assert content.headers["x-content-type-options"] == "nosniff"
    assert "no-store" in content.headers["cache-control"]
    assert "inline" in content.headers["content-disposition"]


def test_upload_requires_admin(client, seeded, citizen_headers):
    anonymous = _upload(client, {}, seeded["facility"].id)
    assert anonymous.status_code == 401

    citizen = _upload(client, citizen_headers, seeded["facility"].id)
    assert citizen.status_code == 403

    other = _register_citizen(client)
    assert _upload(client, other, seeded["facility"].id).status_code == 403


@pytest.mark.parametrize(
    ("filename", "content_type", "data"),
    [
        ("notes.txt", "text/plain", b"plain text"),
        ("photo.png", "image/png", b"not really a png"),
        ("photo.gif", "image/gif", b"GIF89a"),
        ("photo.txt", "image/png", PNG_BYTES),
    ],
)
def test_invalid_image_uploads_are_rejected(
    client, seeded, admin_headers, filename, content_type, data
):
    response = _upload(
        client, admin_headers, seeded["facility"].id,
        filename=filename, data=data, content_type=content_type,
    )
    assert response.status_code == 422, response.text
    assert "Image 1" in response.json()["detail"]


def test_upload_size_and_count_limits(client, seeded, admin_headers, monkeypatch):
    monkeypatch.setattr(settings, "facility_image_max_bytes", 32)
    oversized = _upload(client, admin_headers, seeded["facility"].id)
    assert oversized.status_code == 422
    assert "limit" in oversized.json()["detail"]

    monkeypatch.setattr(settings, "facility_image_max_bytes", 5 * 1024 * 1024)
    monkeypatch.setattr(settings, "facility_image_max_count", 1)
    first = _upload(client, admin_headers, seeded["facility"].id)
    assert first.status_code == 201
    second = _upload(client, admin_headers, seeded["facility"].id)
    assert second.status_code == 422
    assert "At most 1" in second.json()["detail"]


def test_jpeg_images_are_accepted_and_caption_length_validated(
    client, seeded, admin_headers
):
    ok = _upload(
        client, admin_headers, seeded["facility"].id,
        filename="photo.jpg", data=JPEG_BYTES, content_type="image/jpeg",
    )
    assert ok.status_code == 201, ok.text
    assert ok.json()["content_type"] == "image/jpeg"

    too_long = _upload(
        client, admin_headers, seeded["facility"].id, caption="x" * 301
    )
    assert too_long.status_code == 422
    assert "300" in too_long.json()["detail"]


def test_unknown_facility_and_cross_facility_image_lookup(
    client, seeded, admin_headers
):
    assert _upload(client, admin_headers, 999999).status_code == 404
    assert client.get("/api/v1/facilities/999999/images").status_code == 404

    image = _upload(client, admin_headers, seeded["facility"].id).json()
    cross = client.get(
        f"/api/v1/facilities/{seeded['empty_facility'].id}/images/{image['id']}/content"
    )
    assert cross.status_code == 404


def test_admin_deletes_image_and_file_is_removed(
    client, seeded, admin_headers, citizen_headers
):
    image = _upload(client, admin_headers, seeded["facility"].id).json()
    key = image["id"]
    stored_file = (
        client.get(f"/api/v1/facilities/{seeded['facility'].id}/images/{key}/content")
    )
    assert stored_file.status_code == 200

    assert client.delete(
        f"/api/v1/facilities/{seeded['facility'].id}/images/{key}",
        headers=citizen_headers,
    ).status_code == 403

    deleted = client.delete(
        f"/api/v1/facilities/{seeded['facility'].id}/images/{key}",
        headers=admin_headers,
    )
    assert deleted.status_code == 204
    assert client.get(
        f"/api/v1/facilities/{seeded['facility'].id}/images/{key}/content"
    ).status_code == 404
    assert client.get(f"/api/v1/facilities/{seeded['facility'].id}/images").json() == []


def test_citizen_can_delete_own_attachment_until_terminal(
    client, seeded, citizen_headers, admin_headers
):
    created = client.post(
        "/api/v1/complaints",
        data={
            "facility_id": str(seeded["facility"].id),
            "category": "damaged",
            "description": "The wheelchair ramp at the main entrance is broken.",
        },
        files=[("files", ("photo.png", PNG_BYTES, "image/png"))],
        headers=citizen_headers,
    ).json()
    complaint_id = created["id"]
    attachment_id = created["attachments"][0]["id"]

    other = _register_citizen(client)
    assert client.delete(
        f"/api/v1/complaints/mine/{complaint_id}/attachments/{attachment_id}",
        headers=other,
    ).status_code == 404

    removed = client.delete(
        f"/api/v1/complaints/mine/{complaint_id}/attachments/{attachment_id}",
        headers=citizen_headers,
    )
    assert removed.status_code == 204
    detail = client.get(f"/api/v1/complaints/mine/{complaint_id}", headers=citizen_headers)
    assert detail.json()["attachment_count"] == 0
    assert any(
        event["action"] == "attachment_removed"
        for event in detail.json()["status_history"]
    )
    assert client.get(
        f"/api/v1/complaints/mine/{complaint_id}/attachments/{attachment_id}",
        headers=citizen_headers,
    ).status_code == 404


def test_attachment_deletion_blocked_after_approval(
    client, seeded, citizen_headers, admin_headers
):
    created = client.post(
        "/api/v1/complaints",
        data={
            "facility_id": str(seeded["facility"].id),
            "category": "damaged",
            "description": "The wheelchair ramp at the main entrance is broken.",
        },
        files=[("files", ("photo.png", PNG_BYTES, "image/png"))],
        headers=citizen_headers,
    ).json()
    client.patch(
        f"/api/v1/admin/complaints/{created['id']}",
        json={"status": "under_review"},
        headers=admin_headers,
    )
    client.patch(
        f"/api/v1/admin/complaints/{created['id']}",
        json={"status": "approved"},
        headers=admin_headers,
    )
    response = client.delete(
        f"/api/v1/complaints/mine/{created['id']}/attachments/"
        f"{created['attachments'][0]['id']}",
        headers=citizen_headers,
    )
    assert response.status_code == 409
    assert "before an administrator" in response.json()["detail"]


def test_admin_can_delete_complaint_attachment(
    client, seeded, citizen_headers, admin_headers
):
    created = client.post(
        "/api/v1/complaints",
        data={
            "facility_id": str(seeded["facility"].id),
            "category": "other",
            "description": "A sufficiently detailed description of the issue.",
        },
        files=[("files", ("photo.png", PNG_BYTES, "image/png"))],
        headers=citizen_headers,
    ).json()
    attachment_id = created["attachments"][0]["id"]

    assert client.delete(
        f"/api/v1/admin/complaints/{created['id']}/attachments/{attachment_id}",
        headers=citizen_headers,
    ).status_code == 403

    removed = client.delete(
        f"/api/v1/admin/complaints/{created['id']}/attachments/{attachment_id}",
        headers=admin_headers,
    )
    assert removed.status_code == 204
    assert client.get(
        f"/api/v1/admin/complaints/{created['id']}",
        headers=admin_headers,
    ).json()["attachment_count"] == 0


def test_orphan_scan_reports_and_cleanup_respects_dry_run(
    client, seeded, admin_headers, db
):
    image = _upload(client, admin_headers, seeded["facility"].id).json()
    image_row = db.get(FacilityImage, image["id"])
    live_key = image_row.storage_key

    facility_storage = LocalStorage(settings.facility_image_dir)
    facility_storage.save("orphan.png", PNG_BYTES, "image/png")
    complaint_storage = LocalStorage(settings.complaints_upload_dir)
    complaint_storage.save("orphan.png", PNG_BYTES, "image/png")

    report = client.get(
        "/api/v1/admin/storage/orphans", params={"grace_hours": 0}, headers=admin_headers
    )
    assert report.status_code == 200, report.text
    keys = {(item["scope"], item["key"]) for item in report.json()["orphans"]}
    assert ("facilities", "orphan.png") in keys
    assert ("complaints", "orphan.png") in keys
    assert ("facilities", live_key) not in keys

    dry = client.post(
        "/api/v1/admin/storage/cleanup",
        params={"grace_hours": 0},
        headers=admin_headers,
    )
    assert dry.status_code == 200
    assert dry.json()["dry_run"] is True
    assert dry.json()["deleted_count"] == 0
    assert facility_storage.exists("orphan.png")
    assert complaint_storage.exists("orphan.png")

    cleaned = client.post(
        "/api/v1/admin/storage/cleanup",
        params={"grace_hours": 0, "dry_run": False},
        headers=admin_headers,
    )
    assert cleaned.status_code == 200, cleaned.text
    assert cleaned.json()["deleted_count"] == 2
    assert not facility_storage.exists("orphan.png")
    assert not complaint_storage.exists("orphan.png")
    assert facility_storage.exists(live_key)


def test_missing_database_file_is_reported(client, seeded, admin_headers, db):
    image = _upload(client, admin_headers, seeded["facility"].id).json()
    row = db.get(FacilityImage, image["id"])
    LocalStorage(settings.facility_image_dir).delete(row.storage_key)

    report = client.get("/api/v1/admin/storage/orphans", headers=admin_headers)
    assert report.status_code == 200
    missing = report.json()["missing_files"]
    assert any(
        item["scope"] == "facilities" and item["id"] == row.id for item in missing
    )


def test_cleanup_is_admin_only(client, seeded, citizen_headers):
    assert client.get("/api/v1/admin/storage/orphans", headers=citizen_headers).status_code == 403
    assert client.post("/api/v1/admin/storage/cleanup", headers=citizen_headers).status_code == 403


@pytest.mark.parametrize(
    "key",
    ["../escape.png", "/etc/passwd", "a/../../b.png", "", ".", "one/two/../three"],
)
def test_safe_key_blocks_traversal(key):
    with pytest.raises(StorageError):
        safe_key(key)


def test_local_storage_rejects_traversal_and_cleans_up(tmp_path):
    storage = LocalStorage(tmp_path / "root")
    with pytest.raises(StorageError):
        storage.save("../evil.png", b"data", "image/png")
    assert not (tmp_path / "evil.png").exists()
    assert not (tmp_path / "root").joinpath("evil.png").exists()

    storage.save("nested/photo.png", b"data", "image/png")
    assert storage.read("nested/photo.png") == b"data"
    assert storage.exists("nested/photo.png")
    assert [obj.key for obj in storage.list_objects()] == ["nested/photo.png"]
    assert storage.delete("nested/photo.png") is True
    assert storage.exists("nested/photo.png") is False
    with pytest.raises(StorageError):
        storage.read("nested/photo.png")
