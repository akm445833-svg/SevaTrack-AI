"""Health, root and OpenAPI tests."""
from __future__ import annotations


def test_root_metadata(client):
    response = client.get("/")
    assert response.status_code == 200
    payload = response.json()
    assert payload["name"] == "SevaTrack AI"
    assert payload["docs"] == "/docs"


def test_health_reports_database_and_models(client):
    response = client.get("/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "healthy"
    assert payload["database"]["status"] == "connected"
    assert payload["models"]["status"] == "loaded"


def test_health_exposes_schema_revision_and_email_delivery(client):
    payload = client.get("/health").json()
    schema = payload["database"]["schema"]
    assert schema["status"] in {"current", "mismatch", "not_applied", "unavailable"}
    assert "expected" in schema
    assert payload["email"]["delivery"] in {"smtp", "unavailable"}
    assert payload["email"]["provider"] in {"none", "smtp"}


def test_openapi_schema_available(client):
    response = client.get("/openapi.json")
    assert response.status_code == 200
    schema = response.json()
    assert "/api/v1/facilities" in schema["paths"]
    assert "/api/v1/predictions/availability" in schema["paths"]
