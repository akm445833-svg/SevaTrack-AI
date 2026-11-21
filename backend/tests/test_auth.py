"""Authentication and authorization tests."""
from __future__ import annotations

from tests.conftest import auth_header


def test_register_login_and_me(client):
    register = client.post(
        "/api/v1/auth/register",
        json={"name": "New Citizen", "email": "New.Citizen@Example.com", "password": "StrongPass123"},
    )
    assert register.status_code == 201
    body = register.json()
    assert body["token_type"] == "bearer"
    assert body["user"]["email"] == "new.citizen@example.com"
    assert body["user"]["role"] == "citizen"
    token = body["access_token"]

    me = client.get("/api/v1/auth/me", headers=auth_header(token))
    assert me.status_code == 200
    assert me.json()["name"] == "New Citizen"

    login = client.post(
        "/api/v1/auth/login",
        json={"email": "new.citizen@example.com", "password": "StrongPass123"},
    )
    assert login.status_code == 200
    assert login.json()["access_token"]


def test_duplicate_registration_conflicts(client):
    payload = {"name": "Duplicate", "email": "dupe@example.com", "password": "StrongPass123"}
    assert client.post("/api/v1/auth/register", json=payload).status_code == 201
    again = client.post("/api/v1/auth/register", json=payload)
    assert again.status_code == 409


def test_invalid_credentials_rejected(client, seeded):
    wrong = client.post(
        "/api/v1/auth/login",
        json={"email": seeded["admin"].email, "password": "WrongPassword1"},
    )
    assert wrong.status_code == 401

    unknown = client.post(
        "/api/v1/auth/login",
        json={"email": "missing@example.com", "password": "Whatever123"},
    )
    assert unknown.status_code == 401


def test_me_requires_token(client):
    assert client.get("/api/v1/auth/me").status_code == 401
    assert client.get("/api/v1/auth/me", headers={"Authorization": "Bearer nonsense"}).status_code == 401


def test_registration_validation(client):
    response = client.post(
        "/api/v1/auth/register",
        json={"name": "A", "email": "not-an-email", "password": "short"},
    )
    assert response.status_code == 422


def test_admin_endpoint_requires_admin_role(client, seeded, citizen_headers, admin_headers):
    assert client.get("/api/v1/admin/risks").status_code == 401
    assert client.get("/api/v1/admin/risks", headers=citizen_headers).status_code == 403
    assert client.get("/api/v1/admin/risks", headers=admin_headers).status_code == 200
