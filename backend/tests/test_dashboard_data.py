"""Dashboard, analytics and data quality tests."""
from __future__ import annotations


def test_dashboard_summary(client, seeded):
    response = client.get("/api/v1/dashboard/summary")
    assert response.status_code == 200
    payload = response.json()
    assert payload["total_facilities"] == 2
    assert payload["facilities_with_predictions"] == 1
    assert len(payload["category_distribution"]) == 1
    assert payload["recent_predictions"][0]["facility_id"] == seeded["facility"].id
    assert "synthetic" in payload["disclaimer"].lower()


def test_dashboard_analytics(client, seeded):
    response = client.get("/api/v1/dashboard/analytics")
    assert response.status_code == 200
    payload = response.json()
    assert len(payload["availability_distribution"]) == 5
    assert len(payload["risk_distribution"]) == 4
    assert payload["category_comparison"][0]["facilities"] == 1
    assert payload["availability_model"] is not None
    assert payload["availability_model"]["selected"] in (
        "logistic_regression",
        "random_forest",
        "xgboost",
    )
    assert payload["availability_model"]["scores"]


def test_admin_risk_monitoring(client, seeded, admin_headers):
    response = client.get("/api/v1/admin/risks?limit=10", headers=admin_headers)
    assert response.status_code == 200
    payload = response.json()
    assert len(payload) == 1
    assert payload[0]["facility_id"] == seeded["facility"].id

    filtered = client.get("/api/v1/admin/risks?risk=Critical", headers=admin_headers)
    assert filtered.status_code == 200


def test_data_quality(client, seeded):
    response = client.get("/api/v1/data/quality")
    assert response.status_code == 200
    payload = response.json()
    assert 0 <= payload["average_quality"] <= 100
    assert sum(payload["counts"].values()) == 2
    assert len(payload["facilities"]) == 2
    item = payload["facilities"][0]
    assert item["data_status"] in ("Excellent", "Good", "Fair", "Poor")

    filtered = client.get("/api/v1/data/quality?status=Poor").json()
    assert all(item["data_status"] == "Poor" for item in filtered["facilities"])


def test_data_statistics(client, seeded):
    response = client.get("/api/v1/data/statistics")
    assert response.status_code == 200
    payload = response.json()
    assert payload["facilities"] == 2
    assert payload["operational_records"] > 30
    assert payload["synthetic_ratio"] == 1.0
    assert payload["coverage_start"] is not None
