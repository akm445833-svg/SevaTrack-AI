"""Facility photo provenance: licence enforcement, hashing and RBAC."""
from __future__ import annotations

import base64
import hashlib

import pytest

from app.core.config import settings

PNG_BYTES = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)

LICENSED_FIELDS = {
    "provenance_type": "licensed_source",
    "source_url": "https://commons.example.org/hospital.jpg",
    "provider": "Example Photo Archive",
    "license_name": "CC BY-SA 4.0",
    "license_url": "https://creativecommons.org/licenses/by-sa/4.0/",
    "attribution": "Photo by Example Archive",
}


@pytest.fixture(autouse=True)
def isolated_storage(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "storage_local_dir", str(tmp_path / "storage"))


def _upload(client, headers, facility_id: int, *, data: dict | None = None):
    return client.post(
        f"/api/v1/facilities/{facility_id}/images",
        files={"file": ("photo.png", PNG_BYTES, "image/png")},
        data=data or {},
        headers=headers,
    )


def test_admin_upload_records_provenance_and_hash(client, seeded, admin_headers):
    response = _upload(client, admin_headers, seeded["facility"].id, data={"caption": "Entrance", "rights_confirmed": "true"})
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["provenance_type"] == "admin_upload"
    assert body["sha256"] == hashlib.sha256(PNG_BYTES).hexdigest()
    assert body["rights_confirmed_by"] == seeded["admin"].id
    assert body["rights_confirmed_at"] is not None


def test_licensed_source_requires_attestation_and_metadata(
    client, seeded, admin_headers
):
    missing_confirmation = _upload(
        client,
        admin_headers,
        seeded["facility"].id,
        data={**LICENSED_FIELDS, "rights_confirmed": "false"},
    )
    assert missing_confirmation.status_code == 422
    assert "right to publish" in missing_confirmation.json()["detail"]

    missing_metadata = _upload(
        client,
        admin_headers,
        seeded["facility"].id,
        data={"provenance_type": "licensed_source", "rights_confirmed": "true"},
    )
    assert missing_metadata.status_code == 422
    assert "source_url" in missing_metadata.json()["detail"]


def test_licensed_source_upload_stores_license_details(client, seeded, admin_headers):
    response = _upload(
        client,
        admin_headers,
        seeded["facility"].id,
        data={**LICENSED_FIELDS, "rights_confirmed": "true"},
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["provenance_type"] == "licensed_source"
    assert body["license_name"] == "CC BY-SA 4.0"
    assert body["license_url"].startswith("https://creativecommons.org/")
    assert body["attribution"] == "Photo by Example Archive"
    assert body["provider"] == "Example Photo Archive"

    listing = client.get(f"/api/v1/facilities/{seeded['facility'].id}/images")
    assert listing.json() == []
    queue = client.get("/api/v1/admin/images/review", headers=admin_headers).json()
    pending = next(item for item in queue if item["id"] == body["id"])
    assert pending["approval_status"] == "pending"
    reviewed = client.post(
        f"/api/v1/admin/images/{body['id']}/review",
        json={"decision": "approved", "verified_facility_match": True},
        headers=admin_headers,
    )
    assert reviewed.status_code == 200, reviewed.text
    listing = client.get(f"/api/v1/facilities/{seeded['facility'].id}/images")
    item = listing.json()[0]
    assert item["id"] == body["id"]
    assert item["license_name"] == "CC BY-SA 4.0"
    assert item["rights_confirmed_by_name"] == seeded["admin"].name


def test_unknown_provenance_type_is_rejected(client, seeded, admin_headers):
    response = _upload(
        client, admin_headers, seeded["facility"].id, data={"provenance_type": "scraped", "rights_confirmed": "true"}
    )
    assert response.status_code == 422


def test_citizen_cannot_upload_licensed_photo(client, seeded, citizen_headers):
    response = _upload(
        client,
        citizen_headers,
        seeded["facility"].id,
        data={**LICENSED_FIELDS, "rights_confirmed": "true"},
    )
    assert response.status_code == 403
