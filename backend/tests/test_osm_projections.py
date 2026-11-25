"""OSM healthcare/transport projections, provenance metrics and retry behavior."""
from __future__ import annotations

import httpx
import pytest

from app.models import BusRoute, BusStop, Facility, Hospital, RailwayStation, RouteStop
from app.services import osm_import_service

SOURCE_PAYLOAD = {
    "name": "OpenStreetMap (Overpass API)",
    "kind": "open_data",
    "provider": "OpenStreetMap Foundation",
    "homepage_url": "https://www.openstreetmap.org",
    "license_name": "Open Database License (ODbL) 1.0",
    "license_url": "https://opendatacommons.org/licenses/odbl/1-0/",
    "attribution": "© OpenStreetMap contributors",
    "api_endpoint": "https://overpass-api.de/api/interpreter",
}
BBOX = {"south": 26.7, "west": 80.7, "north": 27.1, "east": 81.1}
PROJECTIONS = {
    "elements": [
        {
            "type": "node",
            "id": 1,
            "lat": 26.85,
            "lon": 80.9,
            "tags": {"amenity": "hospital", "name": "Test Hospital", "emergency": "yes"},
        },
        {
            "type": "node",
            "id": 2,
            "lat": 26.86,
            "lon": 80.91,
            "tags": {"amenity": "bus_station", "name": "Test Bus Station"},
        },
        {
            "type": "node",
            "id": 3,
            "lat": 26.87,
            "lon": 80.92,
            "tags": {"highway": "bus_stop", "name": "Test Bus Stop"},
        },
        {
            "type": "node",
            "id": 4,
            "lat": 26.88,
            "lon": 80.93,
            "tags": {"railway": "station", "station": "subway", "name": "Test Metro"},
        },
        {
            "type": "node",
            "id": 5,
            "lat": 26.89,
            "lon": 80.94,
            "tags": {"railway": "station", "name": "Test Railway Station"},
        },
        {
            "type": "node",
            "id": 6,
            "lat": 26.90,
            "lon": 80.95,
            "tags": {"amenity": "police", "name": "Test Police Station"},
        },
        {
            "type": "node",
            "id": 7,
            "lat": 26.91,
            "lon": 80.96,
            "tags": {"amenity": "fire_station", "name": "Test Fire Station"},
        },
        {
            "type": "relation",
            "id": 8,
            "center": {"lat": 26.92, "lon": 80.97},
            "tags": {"type": "route", "route": "bus", "ref": "7", "name": "Test Bus Route"},
            "members": [
                {"type": "node", "ref": 2, "role": "stop"},
                {"type": "node", "ref": 3, "role": "stop"},
            ],
        },
        {
            "type": "relation",
            "id": 9,
            "center": {"lat": 26.93, "lon": 80.98},
            "tags": {"type": "route", "route": "metro", "ref": "M1", "name": "Test Metro Route"},
            "members": [{"type": "node", "ref": 4, "role": "stop"}],
        },
    ]
}
INCLUDE = [
    "hospital",
    "bus_stop",
    "bus_stop_highway",
    "metro_station",
    "railway_station",
    "police",
    "fire_station",
    "bus_route",
    "metro_route",
]


def _register(client, admin_headers) -> int:
    response = client.post("/api/v1/admin/data-sources", json=SOURCE_PAYLOAD, headers=admin_headers)
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_osm_projects_healthcare_transport_and_source_coverage(client, admin_headers, db, monkeypatch):
    source_id = _register(client, admin_headers)
    monkeypatch.setattr(osm_import_service, "fetch_overpass", lambda query: PROJECTIONS)
    response = client.post(
        f"/api/v1/admin/data-sources/{source_id}/osm/import",
        json={"bbox": BBOX, "include": INCLUDE, "city": "Lucknow", "state": "Uttar Pradesh"},
        headers=admin_headers,
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["summary"] == {"total": 9, "accepted": 9, "duplicates": 0, "rejected": 0}
    assert body["created_transport_records"] == 6
    assert body["created_hospital_profiles"] == 1

    hospital = db.query(Hospital).filter(Hospital.data_source_id == source_id).one()
    assert hospital.emergency_services is True
    stops = db.query(BusStop).filter(BusStop.data_source_id == source_id).all()
    assert {stop.mode for stop in stops} == {"bus", "metro"}
    assert {stop.city for stop in stops} == {"Lucknow"}
    stations = db.query(RailwayStation).filter(RailwayStation.data_source_id == source_id).all()
    assert len(stations) == 1
    assert stations[0].external_id == "node/5"
    routes = db.query(BusRoute).filter(BusRoute.data_source_id == source_id).all()
    assert {route.route_type for route in routes} == {"bus", "metro"}
    bus_route = next(route for route in routes if route.route_type == "bus")
    links = (
        db.query(RouteStop)
        .filter(RouteStop.route_id == bus_route.id)
        .order_by(RouteStop.stop_sequence)
        .all()
    )
    assert [link.stop_sequence for link in links] == [1, 2]

    source = client.get("/api/v1/admin/data-sources", headers=admin_headers).json()[0]
    assert source["facility_count"] == 9
    assert source["transport_count"] == 6
    assert source["record_count"] == 15
    assert source["city_coverage"] == ["Lucknow"]
    assert source["verified_count"] == 0
    assert source["unverified_count"] == 15
    assert source["category_counts"]["Hospital"] == 1
    assert source["category_counts"]["Metro Station"] == 1
    assert source["category_counts"]["Bus Route"] == 1
    assert source["category_counts"]["Metro Route"] == 1
    assert source["category_counts"]["Railway Station"] == 1

    imported_facilities = db.query(Facility).filter(Facility.data_source_id == source_id).all()
    for facility in imported_facilities:
        detail = client.get(f"/api/v1/facilities/{facility.id}")
        assert detail.status_code == 200, detail.text
        assert detail.json()["facility_type"] == facility.facility_type

    bus_stops = client.get("/api/v1/transport/stops", params={"mode": "bus"}).json()
    metro_stops = client.get("/api/v1/transport/stops", params={"mode": "metro"}).json()
    assert len(bus_stops) == 2
    assert len(metro_stops) == 1
    meta = client.get("/api/v1/transport/meta").json()
    assert meta["bus_stops"] == 2
    assert meta["metro_stations"] == 1


def test_existing_route_links_stops_imported_later_without_duplicates(
    client, admin_headers, db, monkeypatch
):
    source_id = _register(client, admin_headers)
    route_payload = {"elements": [PROJECTIONS["elements"][7]]}
    stops_payload = {"elements": PROJECTIONS["elements"][1:3]}
    monkeypatch.setattr(osm_import_service, "fetch_overpass", lambda query: route_payload)
    base = {"bbox": BBOX, "city": "Lucknow"}

    first = client.post(
        f"/api/v1/admin/data-sources/{source_id}/osm/import",
        json={**base, "include": ["bus_route"]},
        headers=admin_headers,
    )
    assert first.status_code == 201, first.text
    route = db.query(BusRoute).filter(BusRoute.data_source_id == source_id).one()
    assert db.query(RouteStop).filter(RouteStop.route_id == route.id).count() == 0

    monkeypatch.setattr(osm_import_service, "fetch_overpass", lambda query: stops_payload)
    stops = client.post(
        f"/api/v1/admin/data-sources/{source_id}/osm/import",
        json={**base, "include": ["bus_stop", "bus_stop_highway"]},
        headers=admin_headers,
    )
    assert stops.status_code == 201, stops.text

    monkeypatch.setattr(osm_import_service, "fetch_overpass", lambda query: route_payload)
    for _ in range(2):
        relinked = client.post(
            f"/api/v1/admin/data-sources/{source_id}/osm/import",
            json={**base, "include": ["bus_route"]},
            headers=admin_headers,
        )
        assert relinked.status_code == 201, relinked.text
        assert relinked.json()["summary"]["duplicates"] == 1
        assert db.query(RouteStop).filter(RouteStop.route_id == route.id).count() == 2


def test_malformed_coordinates_are_rejected_without_failing_preview(
    client, admin_headers, monkeypatch
):
    source_id = _register(client, admin_headers)
    payload = {
        "elements": [
            {"type": "node", "id": 90, "lat": "invalid", "lon": 80.9,
             "tags": {"amenity": "hospital", "name": "Malformed Hospital"}},
            {"type": "way", "id": 91, "geometry": [{"lat": "bad", "lon": 80.9}],
             "tags": {"amenity": "clinic", "name": "Malformed Clinic"}},
        ]
    }
    monkeypatch.setattr(osm_import_service, "fetch_overpass", lambda query: payload)
    response = client.post(
        f"/api/v1/admin/data-sources/{source_id}/osm/preview",
        json={"bbox": BBOX, "include": ["hospital", "clinic"]},
        headers=admin_headers,
    )
    assert response.status_code == 200, response.text
    assert response.json()["summary"]["rejected"] == 2


def test_overpass_retries_rate_limit_and_server_errors(monkeypatch):
    responses = [
        httpx.Response(503, request=httpx.Request("POST", "https://overpass.example")),
        httpx.Response(429, headers={"Retry-After": "3"}, request=httpx.Request("POST", "https://overpass.example")),
        httpx.Response(200, json={"elements": []}, request=httpx.Request("POST", "https://overpass.example")),
    ]
    sleeps: list[float] = []
    monkeypatch.setattr(osm_import_service.httpx, "post", lambda *args, **kwargs: responses.pop(0))
    monkeypatch.setattr(osm_import_service.time, "sleep", sleeps.append)

    payload = osm_import_service.fetch_overpass("[out:json];node(1);out;")

    assert payload == {"elements": []}
    assert sleeps == [1, 3]
