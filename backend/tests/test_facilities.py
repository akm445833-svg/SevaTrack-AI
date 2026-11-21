"""Facility CRUD, filtering and record-intake tests."""
from __future__ import annotations

from datetime import date, timedelta

from tests.conftest import auth_header


def _facility_payload(name: str = "Test New Hospital"):
    return {
        "facility_name": name,
        "facility_type": "Government Clinic",
        "state": "Kerala",
        "district": "Ernakulam",
        "city": "Kochi",
        "address": "MG Road, Kochi",
        "latitude": 9.9312,
        "longitude": 76.2673,
        "operating_hours": "08:00-20:00",
        "total_capacity": 60,
    }


def test_list_and_filter_facilities(client, seeded):
    response = client.get("/api/v1/facilities?page=1&page_size=10")
    assert response.status_code == 200
    payload = response.json()
    assert payload["total"] == 2
    assert payload["page"] == 1
    assert len(payload["items"]) == 2

    filtered = client.get("/api/v1/facilities?state=Maharashtra&district=Pune").json()
    assert filtered["total"] == 2

    search = client.get("/api/v1/facilities?search=Empty").json()
    assert search["total"] == 1
    assert search["items"][0]["facility_name"] == "Pune Empty Facility"

    sorted_by_risk = client.get("/api/v1/facilities?sort=risk").json()
    assert sorted_by_risk["items"][0]["id"] == seeded["facility"].id


def test_facility_meta_filters(client, seeded):
    response = client.get("/api/v1/facilities/meta/filters")
    assert response.status_code == 200
    payload = response.json()
    assert "Maharashtra" in payload["states"]
    assert any(item["district"] == "Pune" for item in payload["districts"])


def test_facility_detail_and_history(client, seeded):
    facility_id = seeded["facility"].id
    detail = client.get(f"/api/v1/facilities/{facility_id}")
    assert detail.status_code == 200
    payload = detail.json()
    assert payload["facility_name"] == "Pune Test General Hospital"
    assert payload["operational_records"] > 30
    assert payload["latest_prediction"] is not None
    assert client.get("/api/v1/facilities/999999").status_code == 404

    history = client.get(f"/api/v1/facilities/{facility_id}/history")
    assert history.status_code == 200
    body = history.json()
    assert len(body["operational_records"]) > 30
    assert len(body["maintenance_records"]) == 3


def test_create_update_delete_permissions(client, seeded, admin_headers, citizen_headers):
    payload = _facility_payload()

    assert client.post("/api/v1/facilities", json=payload).status_code == 401
    assert client.post("/api/v1/facilities", json=payload, headers=citizen_headers).status_code == 403

    created = client.post("/api/v1/facilities", json=payload, headers=admin_headers)
    assert created.status_code == 201
    facility_id = created.json()["id"]

    updated = client.put(
        f"/api/v1/facilities/{facility_id}",
        json={"total_capacity": 90},
        headers=admin_headers,
    )
    assert updated.status_code == 200
    assert updated.json()["total_capacity"] == 90

    deleted = client.delete(f"/api/v1/facilities/{facility_id}", headers=admin_headers)
    assert deleted.status_code == 200
    assert client.get(f"/api/v1/facilities/{facility_id}").status_code == 404


def test_facility_validation_errors(client, admin_headers):
    bad_type = _facility_payload()
    bad_type["facility_type"] = "Space Station"
    assert client.post("/api/v1/facilities", json=bad_type, headers=admin_headers).status_code == 422

    bad_lat = _facility_payload()
    bad_lat["latitude"] = 200
    assert client.post("/api/v1/facilities", json=bad_lat, headers=admin_headers).status_code == 422


def test_add_operational_record_and_duplicate_protection(client, seeded, admin_headers):
    facility_id = seeded["facility"].id
    record_date = date.today() - timedelta(days=45)
    payload = {
        "recorded_at": record_date.isoformat(),
        "operational_status": "operational",
        "uptime_hours": 23,
        "downtime_hours": 1,
        "utilization_rate": 0.6,
    }
    response = client.post(
        f"/api/v1/facilities/{facility_id}/records", json=payload, headers=admin_headers
    )
    assert response.status_code == 201
    assert response.json()["record"]["is_synthetic"] is False
    duplicate = client.post(
        f"/api/v1/facilities/{facility_id}/records", json=payload, headers=admin_headers
    )
    assert duplicate.status_code == 409

    invalid = dict(payload, uptime_hours=30)
    assert (
        client.post(f"/api/v1/facilities/{facility_id}/records", json=invalid, headers=admin_headers).status_code
        == 422
    )
