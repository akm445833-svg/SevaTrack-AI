"""OpenStreetMap Overpass import: preview, commit, deduplication and preservation."""
from __future__ import annotations

import pytest

from app.models import DataSource, Facility
from app.schemas.osm import OsmBbox, OsmImportRequest
from app.services import osm_import_service

OVERPASS_PAYLOAD = {
    "version": 0.6,
    "elements": [
        {
            "type": "node",
            "id": 101,
            "lat": 18.5204,
            "lon": 73.8567,
            "tags": {
                "amenity": "hospital",
                "name": "Sunrise Community Hospital",
                "addr:city": "Pune",
                "addr:district": "Pune",
                "addr:state": "Maharashtra",
                "addr:street": "Station Road",
                "phone": "+91 20 1234 5678",
                "website": "https://sunrise.example.org",
            },
        },
        {
            "type": "node",
            "id": 102,
            "lat": 18.53,
            "lon": 73.86,
            "tags": {"amenity": "hospital"},
        },
        {
            "type": "way",
            "id": 201,
            "center": {"lat": 18.531, "lon": 73.844},
            "tags": {
                "amenity": "bus_station",
                "name": "Shivajinagar Bus Station",
                "addr:city": "Pune",
                "addr:district": "Pune",
                "addr:state": "Maharashtra",
            },
        },
        {
            "type": "node",
            "id": 301,
            "lat": 18.51,
            "lon": 73.85,
            "tags": {"amenity": "school", "name": "Ignored School"},
        },
    ],
}

BBOX = {"south": 18.4, "west": 73.7, "north": 18.7, "east": 74.0}


def _register_osm_source(client, admin_headers, **overrides):
    payload = {
        "name": "OpenStreetMap (Overpass API)",
        "kind": "open_data",
        "provider": "OpenStreetMap Foundation",
        "homepage_url": "https://www.openstreetmap.org",
        "license_name": "Open Database License (ODbL) 1.0",
        "license_url": "https://opendatacommons.org/licenses/odbl/1-0/",
        "attribution": "© OpenStreetMap contributors",
    }
    payload.update(overrides)
    response = client.post(
        "/api/v1/admin/data-sources", json=payload, headers=admin_headers
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


@pytest.fixture()
def osm_payload(monkeypatch):
    calls = {"count": 0}

    def fake_fetch(query: str) -> dict:
        calls["count"] += 1
        return OVERPASS_PAYLOAD

    monkeypatch.setattr(osm_import_service, "fetch_overpass", fake_fetch)
    return calls


def test_preview_validates_and_never_writes(client, admin_headers, db, osm_payload):
    source_id = _register_osm_source(client, admin_headers)
    before = db.query(Facility).count()

    response = client.post(
        f"/api/v1/admin/data-sources/{source_id}/osm/preview",
        json={"bbox": BBOX},
        headers=admin_headers,
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["summary"] == {"total": 3, "accepted": 2, "rejected": 1, "duplicates": 0}
    assert db.query(Facility).count() == before

    by_id = {row["external_id"]: row for row in body["rows"]}
    assert by_id["node/101"]["status"] == "valid"
    assert by_id["node/101"]["values"]["facility_type"] == "Hospital"
    assert by_id["node/102"]["status"] == "error"
    assert by_id["way/201"]["values"]["facility_type"] == "Bus Stop"


def test_commit_creates_open_data_records_and_is_idempotent(
    client, admin_headers, db, osm_payload, seeded
):
    source_id = _register_osm_source(client, admin_headers)

    first = client.post(
        f"/api/v1/admin/data-sources/{source_id}/osm/import",
        json={"bbox": BBOX},
        headers=admin_headers,
    )
    assert first.status_code == 201, first.text
    body = first.json()
    assert body["data_origin"] == "open_data"
    assert len(body["created_ids"]) == 2

    facilities = (
        db.query(Facility).filter(Facility.data_source_id == source_id).all()
    )
    assert len(facilities) == 2
    hospital = next(f for f in facilities if f.external_id == "node/101")
    assert hospital.data_origin == "open_data"
    assert hospital.verification_status == "unverified"
    assert hospital.source_url == "https://www.openstreetmap.org/node/101"
    assert hospital.contact_phone is not None
    assert hospital.contact_website == "https://sunrise.example.org"
    assert hospital.service_domain == "healthcare"
    source = db.get(DataSource, source_id)
    assert source.last_sync_status == "partial"
    assert source.last_sync_count == 2

    second = client.post(
        f"/api/v1/admin/data-sources/{source_id}/osm/import",
        json={"bbox": BBOX},
        headers=admin_headers,
    )
    assert second.status_code == 201, second.text
    assert second.json()["created_ids"] == []
    assert second.json()["summary"]["duplicates"] == 2
    assert db.query(Facility).filter(Facility.data_source_id == source_id).count() == 2


def test_authorized_feed_records_use_authorized_origin(
    client, admin_headers, db, osm_payload
):
    source_id = _register_osm_source(
        client,
        admin_headers,
        name="Authorized Municipal Feed",
        kind="authorized_feed",
        is_authorized=True,
        authorization_notes="Written permission on file from the municipal corporation",
    )
    response = client.post(
        f"/api/v1/admin/data-sources/{source_id}/osm/import",
        json={"bbox": BBOX, "include": ["hospital"]},
        headers=admin_headers,
    )
    assert response.status_code == 201, response.text
    assert response.json()["data_origin"] == "authorized_feed"
    facility = db.get(Facility, response.json()["created_ids"][0])
    assert facility.data_origin == "authorized_feed"


def test_import_preserves_existing_synthetic_records(
    client, admin_headers, db, osm_payload, seeded
):
    facility = db.get(Facility, seeded["facility"].id)
    snapshot = (
        facility.data_origin,
        facility.verification_status,
        facility.facility_name,
        facility.source_name,
        facility.data_source_id,
    )
    source_id = _register_osm_source(client, admin_headers)
    response = client.post(
        f"/api/v1/admin/data-sources/{source_id}/osm/import",
        json={"bbox": BBOX},
        headers=admin_headers,
    )
    assert response.status_code == 201

    db.expire_all()
    facility = db.get(Facility, seeded["facility"].id)
    assert (
        facility.data_origin,
        facility.verification_status,
        facility.facility_name,
        facility.source_name,
        facility.data_source_id,
    ) == snapshot
    synthetic = (
        db.query(Facility).filter(Facility.data_origin == "synthetic_demo").count()
    )
    assert synthetic == 1


def test_import_requires_admin(client, citizen_headers):
    response = client.post(
        "/api/v1/admin/data-sources/1/osm/preview",
        json={"bbox": BBOX},
        headers=citizen_headers,
    )
    assert response.status_code == 403


def test_invalid_bounding_box_is_rejected(client, admin_headers, osm_payload):
    source_id = _register_osm_source(client, admin_headers)
    response = client.post(
        f"/api/v1/admin/data-sources/{source_id}/osm/preview",
        json={"bbox": {"south": 19, "west": 73, "north": 18, "east": 74}},
        headers=admin_headers,
    )
    assert response.status_code == 422


def test_overpass_failure_is_reported(client, admin_headers, monkeypatch):
    def failing_fetch(query: str) -> dict:
        raise osm_import_service.OsmImportError(502, "Overpass request failed")

    monkeypatch.setattr(osm_import_service, "fetch_overpass", failing_fetch)
    source_id = _register_osm_source(client, admin_headers)
    response = client.post(
        f"/api/v1/admin/data-sources/{source_id}/osm/preview",
        json={"bbox": BBOX},
        headers=admin_headers,
    )
    assert response.status_code == 502


def test_official_map_api_filters_and_centers_relevant_objects(monkeypatch):
    captured = {}

    class Response:
        status_code = 200

        def raise_for_status(self):
            pass

        def json(self):
            return {
                "elements": [
                    {"type": "node", "id": 1, "lat": 18.51, "lon": 73.85},
                    {
                        "type": "node",
                        "id": 2,
                        "lat": 18.52,
                        "lon": 73.86,
                        "tags": {"amenity": "hospital", "name": "Map API Hospital"},
                    },
                    {
                        "type": "way",
                        "id": 3,
                        "nodes": [1, 2],
                        "tags": {"amenity": "school", "name": "Map API School"},
                    },
                    {
                        "type": "node",
                        "id": 4,
                        "lat": 18.53,
                        "lon": 73.87,
                        "tags": {"amenity": "restaurant", "name": "Not requested"},
                    },
                ]
            }

    def fake_get(url, *, params, timeout, headers):
        captured.update(url=url, params=params, timeout=timeout)
        return Response()

    monkeypatch.setattr(osm_import_service.httpx, "get", fake_get)
    request = OsmImportRequest(bbox=OsmBbox(**BBOX), include=["hospital", "school"])
    payload = osm_import_service.fetch_osm_map(request)

    assert captured["url"] == "https://api.openstreetmap.org/api/0.6/map.json"
    assert captured["params"]["bbox"] == "73.700000,18.400000,74.000000,18.700000"
    assert [element["id"] for element in payload["elements"]] == [2, 3]
    assert payload["elements"][1]["center"]["lat"] == pytest.approx(18.515)
    assert payload["elements"][1]["center"]["lon"] == pytest.approx(73.855)


def test_official_map_api_rejects_oversized_box():
    request = OsmImportRequest(
        bbox=OsmBbox(south=0, west=0, north=1, east=1),
        include=["hospital"],
    )
    with pytest.raises(osm_import_service.OsmImportError) as error:
        osm_import_service.fetch_osm_map(request)
    assert error.value.status_code == 422


def test_official_map_api_subdivides_node_limited_extract(monkeypatch):
    import httpx

    calls = []

    class Response:
        def __init__(self, status_code, payload):
            self.status_code = status_code
            self.text = "You requested too many nodes (limit is 50000)" if status_code == 400 else ""
            self.payload = payload

        def raise_for_status(self):
            if self.status_code >= 400:
                raise httpx.HTTPStatusError("node limit", request=httpx.Request("GET", "https://example.org"), response=self)

        def json(self):
            return self.payload

    def fake_get(url, *, params, timeout, headers):
        calls.append(params["bbox"])
        if len(calls) == 1:
            return Response(400, {})
        return Response(200, {"elements": []})

    monkeypatch.setattr(osm_import_service.httpx, "get", fake_get)
    request = OsmImportRequest(
        bbox=OsmBbox(south=18.5, west=73.8, north=18.6, east=73.9),
        include=["hospital"],
    )
    assert osm_import_service.fetch_osm_map(request) == {"elements": []}
    assert len(calls) == 5


def test_request_city_normalizes_osm_address_variants():
    request = OsmImportRequest(bbox=OsmBbox(**BBOX), city="Pune", include=["hospital"])
    row = osm_import_service._parse_element(OVERPASS_PAYLOAD["elements"][0], request)
    assert row is not None
    assert row.values["city"] == "Pune"


def test_city_importer_resolves_relative_windows_sqlite_path(tmp_path, monkeypatch):
    import importlib.util
    import os
    from pathlib import Path

    if os.name != "nt":
        pytest.skip("Windows path regression")
    monkeypatch.chdir(tmp_path)
    script = Path(__file__).resolve().parents[1] / "scripts" / "import_osm_cities.py"
    spec = importlib.util.spec_from_file_location("import_osm_cities", script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.sqlite_path("sqlite:///backend/disposable.sqlite") == tmp_path / "backend" / "disposable.sqlite"
