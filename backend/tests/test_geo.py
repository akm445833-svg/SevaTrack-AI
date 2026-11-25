"""Geolocation: nearby search, distance maths and the geocoding proxy."""
from __future__ import annotations

import pytest

from app.core.config import settings
from app.core.validation import validate_environment
from app.services import geo_service

PUNE = (18.5204, 73.8567)


@pytest.fixture(autouse=True)
def _clean_geocoder():
    geo_service.reset_geocoding_state()
    yield
    geo_service.reset_geocoding_state()


def _fake_results(query: str, limit: int) -> list[dict]:
    return [
        {
            "display_name": "Pune, Maharashtra, India",
            "name": "Pune",
            "latitude": 18.5204,
            "longitude": 73.8567,
            "category": "boundary",
            "place_type": "administrative",
            "city": "Pune",
            "district": "Pune",
            "state": "Maharashtra",
            "importance": 0.82,
        }
    ][:limit]


def test_haversine_distance_is_sane():
    assert geo_service.haversine_km(*PUNE, *PUNE) == pytest.approx(0, abs=1e-6)
    pune_to_mumbai = geo_service.haversine_km(18.5204, 73.8567, 19.0760, 72.8777)
    assert 100 < pune_to_mumbai < 140
    pune_to_delhi = geo_service.haversine_km(18.5204, 73.8567, 28.6139, 77.2090)
    assert 1100 < pune_to_delhi < 1250


def test_nearby_returns_distance_sorted_results(client, seeded):
    response = client.get(
        "/api/v1/facilities/nearby",
        params={"latitude": PUNE[0], "longitude": PUNE[1], "radius_km": 25},
    )
    assert response.status_code == 200
    items = response.json()
    assert {item["id"] for item in items} == {seeded["facility"].id, seeded["empty_facility"].id}
    distances = [item["distance_km"] for item in items]
    assert distances == sorted(distances)
    assert all(distance < 1 for distance in distances)


def test_nearby_respects_radius_and_filters(client, seeded):
    far = client.get(
        "/api/v1/facilities/nearby",
        params={"latitude": 28.6139, "longitude": 77.2090, "radius_km": 100},
    )
    assert far.status_code == 200
    assert far.json() == []

    base_params = {"latitude": PUNE[0], "longitude": PUNE[1], "radius_km": 50}
    baseline = client.get("/api/v1/facilities/nearby", params=base_params).json()
    available = client.get(
        "/api/v1/facilities/nearby", params={**base_params, "availability": "available"}
    ).json()
    unavailable = client.get(
        "/api/v1/facilities/nearby", params={**base_params, "availability": "unavailable"}
    ).json()
    unknown = client.get(
        "/api/v1/facilities/nearby", params={**base_params, "availability": "unknown"}
    ).json()

    assert all(
        item["latest_prediction"]["availability_probability"] >= 50 for item in available
    )
    assert all(
        item["latest_prediction"]["availability_probability"] < 50 for item in unavailable
    )
    assert all(item["latest_prediction"] is None for item in unknown)
    assert {item["id"] for item in baseline} == {
        item["id"] for item in available + unavailable + unknown
    }

    no_match = client.get(
        "/api/v1/facilities/nearby",
        params={**base_params, "facility_type": "Government Clinic"},
    )
    assert no_match.json() == []

    searched = client.get(
        "/api/v1/facilities/nearby", params={**base_params, "search": "Empty"}
    ).json()
    assert [item["id"] for item in searched] == [seeded["empty_facility"].id]


def test_nearby_availability_filter_uses_percentage_scale(client, seeded, db):
    from app.models import Prediction

    latest = (
        db.query(Prediction)
        .filter(Prediction.facility_id == seeded["facility"].id)
        .order_by(Prediction.prediction_timestamp.desc())
        .first()
    )
    assert latest is not None
    latest.availability_probability = 22.5
    latest.availability_class = "unavailable"
    db.commit()

    params = {"latitude": PUNE[0], "longitude": PUNE[1], "radius_km": 50}
    available = client.get(
        "/api/v1/facilities/nearby", params={**params, "availability": "available"}
    ).json()
    unavailable = client.get(
        "/api/v1/facilities/nearby", params={**params, "availability": "unavailable"}
    ).json()

    facility_id = seeded["facility"].id
    assert facility_id not in {item["id"] for item in available}
    assert facility_id in {item["id"] for item in unavailable}


def test_nearby_validates_coordinates_and_limits(client):
    assert (
        client.get(
            "/api/v1/facilities/nearby", params={"latitude": 91, "longitude": 73}
        ).status_code
        == 422
    )
    assert (
        client.get(
            "/api/v1/facilities/nearby",
            params={"latitude": 18.5, "longitude": 73.8, "radius_km": 0},
        ).status_code
        == 422
    )
    assert (
        client.get(
            "/api/v1/facilities/nearby",
            params={"latitude": 18.5, "longitude": 73.8, "limit": 101},
        ).status_code
        == 422
    )
    assert (
        client.get(
            "/api/v1/facilities/nearby",
            params={"latitude": 18.5, "longitude": 73.8, "availability": "maybe"},
        ).status_code
        == 422
    )


def test_parse_results_handles_provider_payload():
    payload = [
        {
            "lat": "18.5204",
            "lon": "73.8567",
            "display_name": "Pune, Maharashtra, India",
            "name": "Pune",
            "category": "place",
            "type": "city",
            "importance": "0.7",
            "address": {"city": "Pune", "state_district": "Pune District", "state": "Maharashtra"},
        },
        {"lat": "not-a-number", "lon": "73.8"},
        "unexpected",
    ]
    results = geo_service._parse_results(payload, 5)
    assert len(results) == 1
    result = results[0]
    assert result["name"] == "Pune"
    assert result["latitude"] == pytest.approx(18.5204)
    assert result["district"] == "Pune District"
    assert result["importance"] == pytest.approx(0.7)


def test_geocoding_search_caches_results(client, monkeypatch):
    calls: list[tuple[str, int]] = []

    def fake_provider(query: str, limit: int) -> list[dict]:
        calls.append((query, limit))
        return _fake_results(query, limit)

    monkeypatch.setattr(geo_service, "_request_provider", fake_provider)
    monkeypatch.setattr(settings, "geocoding_min_interval_seconds", 0.0)

    first = client.get("/api/v1/geo/search", params={"q": "  Pune  "})
    assert first.status_code == 200
    body = first.json()
    assert body["cached"] is False
    assert body["results"][0]["latitude"] == pytest.approx(18.5204)

    second = client.get("/api/v1/geo/search", params={"q": "pune"})
    assert second.status_code == 200
    assert second.json()["cached"] is True
    assert len(calls) == 1


def test_geocoding_provider_failure_is_reported(client, monkeypatch):
    def failing_provider(query: str, limit: int) -> list[dict]:
        raise geo_service.GeocodingError("Location search provider is currently unavailable")

    monkeypatch.setattr(geo_service, "_request_provider", failing_provider)
    monkeypatch.setattr(settings, "geocoding_min_interval_seconds", 0.0)

    response = client.get("/api/v1/geo/search", params={"q": "Pune"})
    assert response.status_code == 502
    assert "unavailable" in response.json()["detail"].lower()


def test_geocoding_disabled_returns_503(client, monkeypatch):
    monkeypatch.setattr(settings, "geocoding_enabled", False)
    response = client.get("/api/v1/geo/search", params={"q": "Pune"})
    assert response.status_code == 503


def test_geocoding_rate_limit_is_enforced(client, monkeypatch):
    monkeypatch.setattr(geo_service, "_request_provider", _fake_results)
    monkeypatch.setattr(settings, "geocoding_min_interval_seconds", 0.0)
    monkeypatch.setattr(settings, "geocoding_rate_limit_per_minute", 2)

    assert client.get("/api/v1/geo/search", params={"q": "Pune"}).status_code == 200
    assert client.get("/api/v1/geo/search", params={"q": "Mumbai"}).status_code == 200
    throttled = client.get("/api/v1/geo/search", params={"q": "Delhi"})
    assert throttled.status_code == 429
    assert "Retry-After" in throttled.headers


def test_geocoding_validates_query(client):
    assert client.get("/api/v1/geo/search", params={"q": "P"}).status_code == 422
    assert client.get("/api/v1/geo/search", params={"q": "Pune", "limit": 11}).status_code == 422


def test_coverage_reports_stored_facilities(client, seeded):
    response = client.get("/api/v1/geo/coverage")
    assert response.status_code == 200
    body = response.json()
    assert body["total_facilities"] == 2
    assert body["total_states"] == 1
    assert body["total_districts"] == 1
    assert body["total_cities"] == 1
    assert body["with_locality"] == 0
    assert body["with_postal_code"] == 0
    assert body["cached"] is False
    assert body["cities"] == [
        {
            "state": "Maharashtra",
            "district": "Pune",
            "city": "Pune",
            "facility_count": 2,
            "locality_count": 0,
            "postal_code_count": 0,
            "verified_count": 0,
            "unverified_count": 2,
        }
    ]

    again = client.get("/api/v1/geo/coverage")
    assert again.status_code == 200
    assert again.json()["cached"] is True


def test_coverage_distinguishes_source_locality_and_pin(client, seeded, db):
    facility = seeded["facility"]
    facility.locality = "Shivajinagar"
    facility.postal_code = "411005"
    facility.verification_status = "verified"
    db.commit()

    body = client.get("/api/v1/geo/coverage").json()
    assert body["with_locality"] == 1
    assert body["with_postal_code"] == 1
    city = body["cities"][0]
    assert city["locality_count"] == 1
    assert city["postal_code_count"] == 1
    assert city["verified_count"] == 1
    assert city["unverified_count"] == 1


def test_hierarchy_states_and_children(client, seeded):
    states = client.get("/api/v1/geo/hierarchy/states")
    assert states.status_code == 200
    assert states.json()["level"] == "state"
    assert states.json()["nodes"] == [
        {"name": "Maharashtra", "level": "state", "facility_count": 2}
    ]

    districts = client.get(
        "/api/v1/geo/hierarchy/children",
        params={"parent": "Maharashtra", "level": "district"},
    )
    assert districts.status_code == 200
    assert districts.json()["parent"] == "Maharashtra"
    assert districts.json()["nodes"] == [
        {"name": "Pune", "level": "district", "facility_count": 2}
    ]

    cities = client.get(
        "/api/v1/geo/hierarchy/children",
        params={"parent": "Pune", "level": "city"},
    )
    assert cities.status_code == 200
    assert cities.json()["nodes"] == [
        {"name": "Pune", "level": "city", "facility_count": 2}
    ]

    missing = client.get(
        "/api/v1/geo/hierarchy/children",
        params={"parent": "Nowhere", "level": "district"},
    )
    assert missing.status_code == 200
    assert missing.json()["nodes"] == []


def test_hierarchy_validates_parameters(client):
    assert client.get("/api/v1/geo/hierarchy/children").status_code == 422
    assert (
        client.get(
            "/api/v1/geo/hierarchy/children",
            params={"parent": "Maharashtra", "level": "state"},
        ).status_code
        == 422
    )


def test_coverage_and_hierarchy_endpoints_never_write(client, seeded, db):
    """Regression: public geo GETs must not sync, import or persist anything."""
    from sqlalchemy import event

    engine = db.get_bind()
    statements: list[str] = []

    def capture(conn, cursor, statement, parameters, context, executemany):
        statements.append(statement.strip().split(None, 1)[0].upper())

    event.listen(engine, "before_cursor_execute", capture)
    try:
        urls = [
            "/api/v1/geo/coverage",
            "/api/v1/geo/hierarchy/states",
            "/api/v1/geo/hierarchy/children?parent=Maharashtra&level=district",
            "/api/v1/geo/hierarchy/children?parent=Pune&level=city",
        ]
        for url in urls:
            assert client.get(url).status_code == 200
    finally:
        event.remove(engine, "before_cursor_execute", capture)

    assert statements
    assert all(
        verb in {"SELECT", "PRAGMA", "BEGIN", "SAVEPOINT", "RELEASE"}
        for verb in statements
    ), statements



def test_environment_validation_checks_geocoding_settings():
    unsafe = settings.model_copy(
        update={
            "environment": "production",
            "geocoding_user_agent": "",
            "geocoding_min_interval_seconds": 0.2,
        }
    )
    report = validate_environment(unsafe)
    joined = " ".join(report.errors)
    assert "GEOCODING_USER_AGENT" in joined
    assert "Nominatim" in joined

    development = settings.model_copy(
        update={
            "environment": "development",
            "geocoding_user_agent": "",
            "geocoding_min_interval_seconds": 0.2,
        }
    )
    dev_report = validate_environment(development)
    assert dev_report.ok
    assert any("GEOCODING_USER_AGENT" in warning for warning in dev_report.warnings)
