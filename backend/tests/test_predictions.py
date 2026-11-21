"""Prediction endpoint tests."""
from __future__ import annotations

from datetime import date, timedelta


def test_availability_prediction(client, seeded):
    facility_id = seeded["facility"].id
    response = client.post("/api/v1/predictions/availability", json={"facility_id": facility_id})
    assert response.status_code == 200
    payload = response.json()
    assert 0 <= payload["availability_probability"] <= 100
    assert payload["availability_class"] in ("available", "unavailable")
    assert 0 <= payload["confidence_score"] <= 100
    assert 0 <= payload["data_quality_score"] <= 100
    assert payload["model_probabilities"]
    assert payload["model_version"]
    assert payload["target_date"] == (date.today() + timedelta(days=1)).isoformat()


def test_availability_rejects_invalid_target(client, seeded):
    facility_id = seeded["facility"].id
    latest = date.today().isoformat()
    too_early = client.post(
        "/api/v1/predictions/availability",
        json={"facility_id": facility_id, "target_date": latest},
    )
    assert too_early.status_code == 422

    too_far = client.post(
        "/api/v1/predictions/availability",
        json={"facility_id": facility_id, "target_date": (date.today() + timedelta(days=60)).isoformat()},
    )
    assert too_far.status_code == 422


def test_reliability_scoring(client, seeded):
    facility_id = seeded["facility"].id
    response = client.post("/api/v1/predictions/reliability", json={"facility_id": facility_id})
    assert response.status_code == 200
    payload = response.json()
    assert 0 <= payload["reliability_score"] <= 100
    assert set(payload["components"]) == {
        "uptime",
        "service_continuity",
        "maintenance",
        "complaint_resolution",
    }
    assert abs(sum(payload["weights"].values()) - 1.0) < 1e-3
    assert payload["data_sufficiency"] in ("good", "limited")


def test_failure_risk_and_factors(client, seeded):
    facility_id = seeded["facility"].id
    response = client.post("/api/v1/predictions/failure-risk", json={"facility_id": facility_id})
    assert response.status_code == 200
    payload = response.json()
    assert 0 <= payload["failure_probability"] <= 100
    assert payload["risk_category"] in ("Low", "Moderate", "High", "Critical")
    assert payload["horizon_days"] == 7
    assert len(payload["contributing_factors"]) > 0
    factor = payload["contributing_factors"][0]
    assert {"feature", "label", "value", "direction", "influence"} <= set(factor)

    invalid_horizon = client.post(
        "/api/v1/predictions/failure-risk",
        json={"facility_id": facility_id, "horizon_days": 3},
    )
    assert invalid_horizon.status_code == 422


def test_prediction_history(client, seeded):
    facility_id = seeded["facility"].id
    response = client.get(f"/api/v1/predictions/{facility_id}")
    assert response.status_code == 200
    payload = response.json()
    assert payload["latest"] is not None
    assert payload["latest"]["facility_id"] == facility_id
    assert len(payload["history"]) >= 1


def test_predictions_for_unknown_and_empty_facilities(client, seeded):
    unknown = client.post("/api/v1/predictions/availability", json={"facility_id": 999999})
    assert unknown.status_code == 404

    empty = seeded["empty_facility"].id
    response = client.post("/api/v1/predictions/failure-risk", json={"facility_id": empty})
    assert response.status_code == 422
    assert "no operational records" in response.json()["detail"].lower()

    history = client.get(f"/api/v1/predictions/{empty}")
    assert history.status_code == 200
    assert history.json()["latest"] is None


def test_prediction_input_validation(client, seeded):
    assert client.post("/api/v1/predictions/availability", json={}).status_code == 422
    assert (
        client.post("/api/v1/predictions/availability", json={"facility_id": -5}).status_code == 422
    )
