"""Phase 4 authentication, session, RBAC, audit and configuration tests."""
from __future__ import annotations

import jwt
import pytest
from datetime import timedelta

from app.core.config import settings
from app.core.security import create_access_token, hash_token
from app.services import email_service
from app.core.validation import validate_environment
from app.models import AuthToken
from app.utils.dates import utcnow
from tests.conftest import auth_header

STRONG = "StrongPass123"


def register(client, email: str, password: str = STRONG, name: str = "Security User"):
    return client.post(
        "/api/v1/auth/register",
        json={"name": name, "email": email, "password": password},
    )


def login(client, email: str, password: str):
    return client.post("/api/v1/auth/login", json={"email": email, "password": password})


def test_registration_issues_session_and_verification_token(client):
    response = register(client, "Phase4.User@Example.com")
    assert response.status_code == 201
    body = response.json()
    assert body["access_token"]
    assert body["refresh_token"].startswith("rt_")
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == settings.access_token_expire_minutes * 60
    assert body["user"]["email"] == "phase4.user@example.com"
    assert body["user"]["email_verified"] is False
    # Development builds return the one-time token because mail delivery is not configured.
    assert body["email_verification_token"].startswith("st_")

    me = client.get("/api/v1/auth/me", headers=auth_header(body["access_token"]))
    assert me.status_code == 200
    assert me.json()["role"] == "citizen"


@pytest.mark.parametrize(
    "password",
    ["short", "alllowercase1", "NOLOWERCASE1", "NoDigitsHere"],
)
def test_weak_passwords_are_rejected(client, password):
    response = register(client, "weak@example.com", password=password)
    assert response.status_code == 422


def test_lockout_after_repeated_failures_and_admin_unlock(
    client, seeded, admin_headers, monkeypatch
):
    monkeypatch.setattr(settings, "login_max_attempts", 3)
    email = seeded["citizen"].email
    for _ in range(3):
        assert login(client, email, "WrongPassword1").status_code == 401

    locked = login(client, email, "CitizenPass123")
    assert locked.status_code == 429
    assert int(locked.headers["Retry-After"]) >= 1

    unlock = client.patch(
        f"/api/v1/admin/users/{seeded['citizen'].id}",
        json={"is_locked": False},
        headers=admin_headers,
    )
    assert unlock.status_code == 200
    assert unlock.json()["is_locked"] is False

    restored = login(client, email, "CitizenPass123")
    assert restored.status_code == 200


def test_refresh_rotation_and_reuse_detection(client):
    first = register(client, "rotate@example.com").json()
    old_refresh = first["refresh_token"]

    rotated = client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh})
    assert rotated.status_code == 200
    new_refresh = rotated.json()["refresh_token"]
    assert new_refresh != old_refresh

    reused = client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh})
    assert reused.status_code == 401

    # Reuse revokes the whole family, so the rotated token is dead too.
    revoked = client.post("/api/v1/auth/refresh", json={"refresh_token": new_refresh})
    assert revoked.status_code == 401


def test_logout_invalidates_access_and_refresh_tokens(client):
    body = register(client, "logout@example.com").json()
    headers = auth_header(body["access_token"])

    out = client.post(
        "/api/v1/auth/logout",
        json={"refresh_token": body["refresh_token"]},
        headers=headers,
    )
    assert out.status_code == 200

    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401
    assert (
        client.post(
            "/api/v1/auth/refresh", json={"refresh_token": body["refresh_token"]}
        ).status_code
        == 401
    )
    assert login(client, "logout@example.com", STRONG).status_code == 200


def test_password_reset_is_single_use_and_revokes_sessions(client):
    body = register(client, "reset@example.com").json()
    old_access = body["access_token"]
    old_refresh = body["refresh_token"]

    requested = client.post(
        "/api/v1/auth/password-reset/request", json={"email": "reset@example.com"}
    )
    assert requested.status_code == 200
    token = requested.json()["token"]
    assert token.startswith("st_")

    changed = client.post(
        "/api/v1/auth/password-reset/confirm",
        json={"token": token, "new_password": "BrandNewPass123"},
    )
    assert changed.status_code == 200

    again = client.post(
        "/api/v1/auth/password-reset/confirm",
        json={"token": token, "new_password": "AnotherPass123"},
    )
    assert again.status_code == 400

    assert client.get("/api/v1/auth/me", headers=auth_header(old_access)).status_code == 401
    assert (
        client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh}).status_code
        == 401
    )
    assert login(client, "reset@example.com", STRONG).status_code == 401
    assert login(client, "reset@example.com", "BrandNewPass123").status_code == 200


def test_password_reset_request_does_not_reveal_accounts(client):
    response = client.post(
        "/api/v1/auth/password-reset/request", json={"email": "missing@example.com"}
    )
    assert response.status_code == 200
    assert response.json()["token"] is None


def test_email_verification_flow(client):
    body = register(client, "verify@example.com").json()
    token = body["email_verification_token"]

    confirmed = client.post("/api/v1/auth/verify-email/confirm", json={"token": token})
    assert confirmed.status_code == 200

    me = client.get("/api/v1/auth/me", headers=auth_header(body["access_token"]))
    assert me.json()["email_verified"] is True

    reused = client.post("/api/v1/auth/verify-email/confirm", json={"token": token})
    assert reused.status_code == 400


def test_email_verification_requirement_blocks_login(client, monkeypatch):
    monkeypatch.setattr(settings, "require_email_verification", True)
    body = register(client, "gated@example.com").json()

    blocked = login(client, "gated@example.com", STRONG)
    assert blocked.status_code == 403

    client.post(
        "/api/v1/auth/verify-email/confirm",
        json={"token": body["email_verification_token"]},
    )
    assert login(client, "gated@example.com", STRONG).status_code == 200


def test_required_verification_withholds_session_until_confirmation(client, monkeypatch):
    monkeypatch.setattr(settings, "require_email_verification", True)
    response = register(client, "pending@example.com")
    assert response.status_code == 201
    body = response.json()
    assert body["access_token"] is None
    assert body["refresh_token"] is None
    assert body["user"]["email_verified"] is False
    assert login(client, "pending@example.com", STRONG).status_code == 403

    confirmed = client.post(
        "/api/v1/auth/verify-email/confirm",
        json={"token": body["email_verification_token"]},
    )
    assert confirmed.status_code == 200
    assert login(client, "pending@example.com", STRONG).status_code == 200


def test_configured_smtp_delivers_verification_without_returning_token(
    client, monkeypatch
):
    monkeypatch.setattr(settings, "require_email_verification", True)
    monkeypatch.setattr(settings, "email_provider", "smtp")
    monkeypatch.setattr(settings, "smtp_host", "smtp.gmail.com")
    monkeypatch.setattr(settings, "smtp_from_email", "noreply@example.com")
    monkeypatch.setattr(settings, "smtp_username", "noreply@example.com")
    monkeypatch.setattr(settings, "smtp_password", "test-app-password")
    deliveries = []
    monkeypatch.setattr(
        email_service,
        "send_verification_email",
        lambda **kwargs: deliveries.append(kwargs),
    )

    response = register(client, "mailed@example.com")
    assert response.status_code == 201
    assert response.json()["access_token"] is None
    assert response.json()["email_verification_token"] is None
    assert len(deliveries) == 1
    assert deliveries[0]["to"] == "mailed@example.com"
    assert deliveries[0]["token"].startswith("st_")

    resent = client.post(
        "/api/v1/auth/verify-email/request",
        json={"email": "mailed@example.com"},
    )
    assert resent.status_code == 200
    assert resent.json()["token"] is None
    assert resent.json()["email_sent"] is False
    assert resent.json()["email_retry_after_seconds"] > 0
    assert len(deliveries) == 1

    # A successful send starts a per-address cooldown; once it elapses the
    # request path works again.
    monkeypatch.setattr(settings, "email_verification_cooldown_seconds", 0)
    retried = client.post(
        "/api/v1/auth/verify-email/request",
        json={"email": "mailed@example.com"},
    )
    assert retried.status_code == 200
    assert retried.json()["email_sent"] is True
    assert len(deliveries) == 2


def test_verification_resend_and_attempt_limits(client, monkeypatch):
    monkeypatch.setattr(settings, "require_email_verification", True)
    monkeypatch.setattr(settings, "email_verification_max_requests_per_hour", 2)
    body = register(client, "limited-verification@example.com").json()

    first_resend = client.post(
        "/api/v1/auth/verify-email/request",
        json={"email": "limited-verification@example.com"},
    )
    assert first_resend.status_code == 200
    assert first_resend.json()["token"]
    limited_resend = client.post(
        "/api/v1/auth/verify-email/request",
        json={"email": "limited-verification@example.com"},
    )
    assert limited_resend.status_code == 200
    assert limited_resend.json()["token"] is None

    monkeypatch.setattr(settings, "email_verification_rate_limit_per_minute", 2)
    for _ in range(2):
        response = client.post(
            "/api/v1/auth/verify-email/confirm",
            json={"token": "not-a-valid-token"},
        )
        assert response.status_code == 400
    blocked = client.post(
        "/api/v1/auth/verify-email/confirm",
        json={"token": "not-a-valid-token"},
    )
    assert blocked.status_code == 429
    assert body["user"]["email_verified"] is False


def test_verification_expiry_and_invalid_tokens_have_distinct_messages(
    client, session_factory
):
    invalid = client.post(
        "/api/v1/auth/verify-email/confirm",
        json={"token": "not-a-valid-token"},
    )
    assert invalid.status_code == 400
    assert "invalid" in invalid.json()["detail"].lower()

    body = register(client, "expired-verification@example.com").json()
    db = session_factory()
    try:
        auth_token = (
            db.query(AuthToken)
            .filter(
                AuthToken.token_hash
                == hash_token(body["email_verification_token"])
            )
            .one()
        )
        auth_token.expires_at = utcnow() - timedelta(seconds=1)
        db.commit()
    finally:
        db.close()

    expired = client.post(
        "/api/v1/auth/verify-email/confirm",
        json={"token": body["email_verification_token"]},
    )
    assert expired.status_code == 400
    assert "expired" in expired.json()["detail"].lower()

def test_change_password_validates_and_reissues_session(client):
    body = register(client, "change@example.com").json()
    headers = auth_header(body["access_token"])

    wrong = client.post(
        "/api/v1/auth/change-password",
        json={"current_password": "Nope12345", "new_password": "AnotherPass123"},
        headers=headers,
    )
    assert wrong.status_code == 400

    weak = client.post(
        "/api/v1/auth/change-password",
        json={"current_password": STRONG, "new_password": "weak"},
        headers=headers,
    )
    assert weak.status_code == 422

    same = client.post(
        "/api/v1/auth/change-password",
        json={"current_password": STRONG, "new_password": STRONG},
        headers=headers,
    )
    assert same.status_code == 400

    changed = client.post(
        "/api/v1/auth/change-password",
        json={"current_password": STRONG, "new_password": "AnotherPass123"},
        headers=headers,
    )
    assert changed.status_code == 200
    new_access = changed.json()["access_token"]
    assert client.get("/api/v1/auth/me", headers=auth_header(new_access)).status_code == 200
    # The session that performed the change is gone.
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401
    assert login(client, "change@example.com", "AnotherPass123").status_code == 200


def test_admin_user_listing_filters_and_rbac(
    client, seeded, admin_headers, citizen_headers
):
    assert client.get("/api/v1/admin/users").status_code == 401
    assert client.get("/api/v1/admin/users", headers=citizen_headers).status_code == 403

    listing = client.get("/api/v1/admin/users", headers=admin_headers)
    assert listing.status_code == 200
    assert listing.json()["total"] >= 2

    search = client.get(
        "/api/v1/admin/users",
        params={"search": seeded["citizen"].email},
        headers=admin_headers,
    )
    assert search.json()["total"] == 1
    assert search.json()["items"][0]["role"] == "citizen"

    admins = client.get(
        "/api/v1/admin/users", params={"role": "admin"}, headers=admin_headers
    )
    assert all(item["role"] == "admin" for item in admins.json()["items"])

    options = client.get("/api/v1/admin/users/meta/options", headers=admin_headers)
    assert options.json()["roles"] == ["citizen", "admin"]


def test_admin_promotion_bumps_token_version(client, admin_headers):
    body = register(client, "promote@example.com").json()
    user_id = body["user"]["id"]
    old_headers = auth_header(body["access_token"])

    promoted = client.patch(
        f"/api/v1/admin/users/{user_id}",
        json={"role": "admin"},
        headers=admin_headers,
    )
    assert promoted.status_code == 200
    assert promoted.json()["role"] == "admin"
    # Existing access tokens encode the previous version and must stop working.
    assert client.get("/api/v1/auth/me", headers=old_headers).status_code == 401

    relogin = login(client, "promote@example.com", STRONG).json()
    new_headers = auth_header(relogin["access_token"])
    assert client.get("/api/v1/auth/me", headers=new_headers).status_code == 200

    demoted = client.patch(
        f"/api/v1/admin/users/{user_id}",
        json={"role": "citizen"},
        headers=admin_headers,
    )
    assert demoted.status_code == 200
    assert demoted.json()["role"] == "citizen"
    assert client.get("/api/v1/auth/me", headers=new_headers).status_code == 401


def test_admin_cannot_change_own_role_or_lock_state(client, seeded, admin_headers):
    own_role = client.patch(
        f"/api/v1/admin/users/{seeded['admin'].id}",
        json={"role": "citizen"},
        headers=admin_headers,
    )
    assert own_role.status_code == 400

    own_lock = client.patch(
        f"/api/v1/admin/users/{seeded['admin'].id}",
        json={"is_locked": True},
        headers=admin_headers,
    )
    assert own_lock.status_code == 400


def test_disabled_user_cannot_sign_in(client, seeded, admin_headers):
    email = seeded["citizen"].email
    token = seeded["citizen_token"]

    disabled = client.patch(
        f"/api/v1/admin/users/{seeded['citizen'].id}",
        json={"is_locked": True},
        headers=admin_headers,
    )
    assert disabled.status_code == 200
    assert disabled.json()["is_disabled"] is True
    assert client.get("/api/v1/auth/me", headers=auth_header(token)).status_code == 401
    assert login(client, email, "CitizenPass123").status_code == 403

    client.patch(
        f"/api/v1/admin/users/{seeded['citizen'].id}",
        json={"is_locked": False},
        headers=admin_headers,
    )
    assert login(client, email, "CitizenPass123").status_code == 200


def test_audit_log_records_authentication_events(
    client, seeded, admin_headers, citizen_headers
):
    assert login(client, seeded["admin"].email, "AdminPass123").status_code == 200
    assert login(client, seeded["admin"].email, "WrongPassword1").status_code == 401

    logs = client.get(
        "/api/v1/admin/audit-logs",
        params={"action": "login_success"},
        headers=admin_headers,
    )
    assert logs.status_code == 200
    assert logs.json()["total"] >= 1
    assert logs.json()["items"][0]["action"] == "login_success"

    failed = client.get(
        "/api/v1/admin/audit-logs",
        params={"action": "login_failed"},
        headers=admin_headers,
    )
    assert failed.json()["total"] >= 1

    assert (
        client.get("/api/v1/admin/audit-logs", headers=citizen_headers).status_code == 403
    )
    actions = client.get("/api/v1/admin/audit-logs/meta/actions", headers=admin_headers)
    assert "password_reset" in actions.json()["actions"]


def test_auth_rate_limit_returns_retry_after(client, seeded, monkeypatch):
    monkeypatch.setattr(settings, "auth_rate_limit_per_minute", 3)

    first = login(client, "nobody@example.com", "WrongPassword1")
    assert first.status_code == 401
    assert first.headers["X-RateLimit-Limit"] == "3"
    assert int(first.headers["X-RateLimit-Remaining"]) == 2

    assert login(client, "nobody@example.com", "WrongPassword1").status_code == 401
    assert login(client, "nobody@example.com", "WrongPassword1").status_code == 401

    blocked = login(client, seeded["citizen"].email, "CitizenPass123")
    assert blocked.status_code == 429
    assert int(blocked.headers["Retry-After"]) >= 1


def test_health_and_root_are_exempt_from_rate_limiting(client, monkeypatch):
    monkeypatch.setattr(settings, "api_rate_limit_per_minute", 1)
    for _ in range(3):
        assert client.get("/health").status_code == 200
        assert client.get("/").status_code == 200


def test_token_with_stale_version_is_rejected(client, seeded):
    token = create_access_token(str(seeded["citizen"].id), "citizen", version=999)
    response = client.get("/api/v1/auth/me", headers=auth_header(token))
    assert response.status_code == 401
    assert "revoked" in response.json()["detail"].lower()


def test_access_token_requires_valid_signature(client, seeded):
    token = jwt.encode(
        {
            "sub": str(seeded["citizen"].id),
            "role": "admin",
            "ver": 0,
            "typ": "access",
        },
        "not-the-real-secret",
        algorithm="HS256",
    )
    assert client.get("/api/v1/auth/me", headers=auth_header(token)).status_code == 401


def test_environment_validation_rejects_unsafe_production_settings():
    unsafe = settings.model_copy(
        update={
            "environment": "production",
            "database_url": "sqlite:///./sevatrack.db",
            "cors_origins": "*",
            "storage_backend": "s3",
            "storage_s3_bucket": "",
        }
    )
    report = validate_environment(unsafe)
    assert not report.ok
    joined = " ".join(report.errors)
    assert "SECRET_KEY" in joined
    assert "ADMIN_PASSWORD" in joined
    assert "PostgreSQL" in joined
    assert "CORS_ORIGINS" in joined
    assert "STORAGE_S3_BUCKET" in joined


def test_environment_validation_only_warns_in_development():
    development = settings.model_copy(update={"environment": "development"})
    report = validate_environment(development)
    assert report.ok
    assert report.warnings
    assert all(
        "development default" in warning
        or "ADMIN_PASSWORD" in warning
        or "Email notifications are disabled" in warning
        for warning in report.warnings
    )


def test_admin_endpoints_validate_payloads(client, seeded, admin_headers):
    bad_role = client.patch(
        f"/api/v1/admin/users/{seeded['citizen'].id}",
        json={"role": "superuser"},
        headers=admin_headers,
    )
    assert bad_role.status_code == 422

    missing = client.patch(
        "/api/v1/admin/users/999999",
        json={"role": "citizen"},
        headers=admin_headers,
    )
    assert missing.status_code == 404
