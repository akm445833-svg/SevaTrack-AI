"""Data-source registry: CRUD, audit trail, RBAC and provenance protection."""
from __future__ import annotations

from app.models import AuditLog, Facility

SOURCE_PAYLOAD = {
    "name": "Test Open Data Portal",
    "kind": "open_data",
    "provider": "Example State Government",
    "homepage_url": "https://data.example.gov.in",
    "license_name": "Government Open Data Licence",
    "license_url": "https://data.example.gov.in/licence",
    "attribution": "Example State Government",
    "is_authorized": False,
}


def _create(client, headers, **overrides):
    return client.post(
        "/api/v1/admin/data-sources", json={**SOURCE_PAYLOAD, **overrides}, headers=headers
    )


def test_admin_can_create_list_and_update_source(client, admin_headers, db):
    created = _create(client, admin_headers)
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["name"] == SOURCE_PAYLOAD["name"]
    assert body["kind"] == "open_data"
    assert body["license_name"] == SOURCE_PAYLOAD["license_name"]
    assert body["created_by_name"] == "Test Admin"
    assert body["facility_count"] == 0

    listing = client.get("/api/v1/admin/data-sources", headers=admin_headers)
    assert listing.status_code == 200
    assert [item["id"] for item in listing.json()] == [body["id"]]

    updated = client.put(
        f"/api/v1/admin/data-sources/{body['id']}",
        json={"license_name": "Updated Licence", "attribution": "Updated attribution"},
        headers=admin_headers,
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["license_name"] == "Updated Licence"

    actions = [
        row.action
        for row in db.query(AuditLog)
        .filter(AuditLog.target_type == "data_source")
        .order_by(AuditLog.id)
        .all()
    ]
    assert actions == ["data_source_created", "data_source_updated"]


def test_source_names_must_be_unique(client, admin_headers):
    assert _create(client, admin_headers).status_code == 201
    duplicate = _create(client, admin_headers)
    assert duplicate.status_code == 409


def test_authorized_feed_requires_documented_authorization(client, admin_headers):
    missing = _create(
        client,
        admin_headers,
        name="Private Feed",
        kind="authorized_feed",
        is_authorized=False,
        authorization_notes=None,
    )
    assert missing.status_code == 422


def test_registry_requires_admin(client, citizen_headers):
    assert client.get("/api/v1/admin/data-sources").status_code == 401
    assert (
        client.get("/api/v1/admin/data-sources", headers=citizen_headers).status_code == 403
    )
    assert _create(client, citizen_headers).status_code == 403


def test_delete_blocked_while_facilities_reference_source(
    client, admin_headers, seeded, db
):
    source_id = _create(client, admin_headers).json()["id"]
    facility = db.get(Facility, seeded["facility"].id)
    facility.data_source_id = source_id
    db.commit()

    blocked = client.delete(
        f"/api/v1/admin/data-sources/{source_id}", headers=admin_headers
    )
    assert blocked.status_code == 409
    assert "provenance" in blocked.json()["detail"]

    detached = client.delete(
        f"/api/v1/admin/data-sources/{source_id}?detach_facilities=true",
        headers=admin_headers,
    )
    assert detached.status_code == 200, detached.text
    assert detached.json()["detached_facilities"] == 1
    db.expire_all()
    assert db.get(Facility, seeded["facility"].id).data_source_id is None
