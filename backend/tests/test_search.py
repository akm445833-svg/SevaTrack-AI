"""Unified facility search keeps origins and verification labels intact."""
from __future__ import annotations

from app.models import DataSource, Facility


def _add_open_data_facility(db, name: str) -> Facility:
    source = DataSource(name="Search Test Source", kind="open_data", provider="Test")
    db.add(source)
    db.flush()
    facility = Facility(
        facility_name=name,
        facility_type="Clinic",
        state="Maharashtra",
        district="Pune",
        city="Pune",
        address="",
        latitude=18.52,
        longitude=73.85,
        operating_hours="Not specified",
        total_capacity=0,
        source_name=source.name,
        source_url="https://www.openstreetmap.org/node/999",
        verification_status="unverified",
        data_origin="open_data",
        data_source_id=source.id,
        external_id="node/999",
        service_domain="healthcare",
    )
    db.add(facility)
    db.commit()
    return facility


def test_search_returns_all_origins_with_labels(client, db, seeded):
    _add_open_data_facility(db, "Sunrise Community Clinic")
    response = client.get("/api/v1/facilities/search", params={"q": "Pune"})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["query"] == "Pune"
    origins = {item["data_origin"] for item in body["items"]}
    assert {"synthetic_demo", "official", "open_data"} <= origins
    synthetic = next(
        item for item in body["items"] if item["data_origin"] == "synthetic_demo"
    )
    assert synthetic["verification_status"] == "unverified"


def test_search_matches_name_and_reports_reason(client, db):
    _add_open_data_facility(db, "Sunrise Community Clinic")
    response = client.get("/api/v1/facilities/search", params={"q": "Sunrise"})
    assert response.status_code == 200
    items = response.json()["items"]
    assert items
    assert items[0]["facility_name"] == "Sunrise Community Clinic"
    assert items[0]["match_reason"] == "Name"


def test_search_requires_two_characters(client):
    response = client.get("/api/v1/facilities/search", params={"q": "P"})
    assert response.status_code == 422


def test_search_without_matches_returns_empty(client):
    response = client.get("/api/v1/facilities/search", params={"q": "zzzzzz"})
    assert response.status_code == 200
    assert response.json()["items"] == []
