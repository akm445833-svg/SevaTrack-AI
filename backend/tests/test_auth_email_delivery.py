"""Truthful email delivery reporting, cooldowns and delivery configuration."""
from __future__ import annotations

import pytest

from app.core.config import settings
from app.core.validation import validate_environment
from app.models import AuthToken
from app.services import email_service

STRONG = "StrongPass123"


def _enable_smtp(monkeypatch) -> None:
    monkeypatch.setattr(settings, "email_provider", "smtp")
    monkeypatch.setattr(settings, "smtp_host", "smtp.gmail.com")
    monkeypatch.setattr(settings, "smtp_port", 587)
    monkeypatch.setattr(settings, "smtp_use_tls", True)
    monkeypatch.setattr(settings, "smtp_use_ssl", False)
    monkeypatch.setattr(settings, "smtp_from_email", "noreply@example.com")
    monkeypatch.setattr(settings, "smtp_username", "noreply@example.com")
    monkeypatch.setattr(settings, "smtp_password", "app-password-not-real")
    # Registration sends a verification message; keep tests off the network.
    monkeypatch.setattr(
        email_service, "send_verification_email", lambda **kwargs: None
    )


def _register(client, email: str):
    return client.post(
        "/api/v1/auth/register",
        json={"name": "Delivery Tester", "email": email, "password": STRONG},
    )


def test_register_reports_unavailable_without_provider(client, monkeypatch):
    monkeypatch.setattr(settings, "require_email_verification", True)
    monkeypatch.setattr(settings, "email_provider", "none")

    response = _register(client, "no-provider@example.com")
    assert response.status_code == 201
    body = response.json()
    assert body["verification_email_sent"] is False
    assert body["email_delivery"] == "unavailable"
    assert "not configured" in body["email_message"].lower()
    # Development still exposes the token, but the response does not claim a send.
    assert body["email_verification_token"].startswith("st_")


def test_register_reports_sent_only_after_provider_accepts(
    client, monkeypatch, session_factory
):
    monkeypatch.setattr(settings, "require_email_verification", True)
    _enable_smtp(monkeypatch)
    deliveries: list[dict] = []
    monkeypatch.setattr(
        email_service,
        "send_verification_email",
        lambda **kwargs: deliveries.append(kwargs),
    )

    response = _register(client, "accepted@example.com")
    assert response.status_code == 201
    body = response.json()
    assert body["verification_email_sent"] is True
    assert body["email_delivery"] == "sent"
    assert body["email_verification_token"] is None
    assert len(deliveries) == 1

    db = session_factory()
    try:
        token = db.query(AuthToken).filter(AuthToken.purpose == "email_verification").one()
        assert token.delivered_at is not None
    finally:
        db.close()


def test_failed_delivery_is_reported_and_can_retry_immediately(
    client, monkeypatch, session_factory
):
    monkeypatch.setattr(settings, "require_email_verification", True)
    _enable_smtp(monkeypatch)

    def failing(**kwargs):
        raise email_service.EmailDeliveryError("SMTP rejected the message")

    monkeypatch.setattr(email_service, "send_verification_email", failing)

    response = _register(client, "failed-send@example.com")
    assert response.status_code == 201
    body = response.json()
    assert body["verification_email_sent"] is False
    assert body["email_delivery"] == "failed"
    assert body["access_token"] is None
    assert body["email_verification_token"] is None

    deliveries: list[dict] = []
    monkeypatch.setattr(
        email_service,
        "send_verification_email",
        lambda **kwargs: deliveries.append(kwargs),
    )
    retried = client.post(
        "/api/v1/auth/verify-email/request",
        json={"email": "failed-send@example.com"},
    )
    assert retried.status_code == 200
    assert retried.json()["email_sent"] is True
    assert retried.json()["email_retry_after_seconds"] is None
    assert len(deliveries) == 1

    db = session_factory()
    try:
        delivered = (
            db.query(AuthToken)
            .filter(
                AuthToken.purpose == "email_verification",
                AuthToken.delivered_at.isnot(None),
            )
            .count()
        )
        assert delivered == 1
    finally:
        db.close()


def test_password_reset_sends_and_reports_delivery(client, monkeypatch):
    _enable_smtp(monkeypatch)
    _register(client, "reset-sent@example.com")
    deliveries: list[dict] = []
    monkeypatch.setattr(
        email_service,
        "send_password_reset_email",
        lambda **kwargs: deliveries.append(kwargs),
    )

    response = client.post(
        "/api/v1/auth/password-reset/request",
        json={"email": "reset-sent@example.com"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["email_sent"] is True
    assert body["email_delivery"] == "sent"
    assert body["token"] is None
    assert deliveries[0]["to"] == "reset-sent@example.com"
    assert deliveries[0]["token"].startswith("st_")


def test_password_reset_reports_unavailable_without_provider(client, monkeypatch):
    monkeypatch.setattr(settings, "email_provider", "none")
    _register(client, "reset-unavailable@example.com")

    response = client.post(
        "/api/v1/auth/password-reset/request",
        json={"email": "reset-unavailable@example.com"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["email_sent"] is False
    assert body["email_delivery"] == "unavailable"
    assert "not configured" in body["email_message"].lower()


def test_password_reset_cooldown_blocks_immediate_resend(client, monkeypatch):
    _enable_smtp(monkeypatch)
    _register(client, "reset-cooldown@example.com")
    deliveries: list[dict] = []
    monkeypatch.setattr(
        email_service,
        "send_password_reset_email",
        lambda **kwargs: deliveries.append(kwargs),
    )

    first = client.post(
        "/api/v1/auth/password-reset/request",
        json={"email": "reset-cooldown@example.com"},
    )
    assert first.json()["email_sent"] is True
    second = client.post(
        "/api/v1/auth/password-reset/request",
        json={"email": "reset-cooldown@example.com"},
    )
    assert second.status_code == 200
    assert second.json()["email_sent"] is False
    assert second.json()["email_retry_after_seconds"] > 0
    assert len(deliveries) == 1


def test_password_reset_rate_limit_is_endpoint_specific(client, monkeypatch):
    monkeypatch.setattr(settings, "password_reset_rate_limit_per_minute", 2)
    for _ in range(2):
        response = client.post(
            "/api/v1/auth/password-reset/request",
            json={"email": "rate-limit@example.com"},
        )
        assert response.status_code == 200
    blocked = client.post(
        "/api/v1/auth/password-reset/request",
        json={"email": "rate-limit@example.com"},
    )
    assert blocked.status_code == 429
    assert "Retry-After" in blocked.headers


def test_production_requires_https_public_url():
    unsafe = settings.model_copy(
        update={
            "environment": "production",
            "app_public_url": "http://sevatrack.example.com",
        }
    )
    report = validate_environment(unsafe)
    assert any("APP_PUBLIC_URL" in error and "HTTPS" in error for error in report.errors)

    safe = settings.model_copy(
        update={
            "environment": "production",
            "app_public_url": "https://sevatrack.example.com",
        }
    )
    assert not any("APP_PUBLIC_URL" in error for error in validate_environment(safe).errors)


def test_gmail_smtp_configuration_is_reported_without_blocking_startup():
    unsafe = settings.model_copy(
        update={
            "environment": "production",
            "email_provider": "smtp",
            "smtp_host": "smtp.gmail.com",
            "smtp_port": 465,
            "smtp_use_tls": False,
            "smtp_use_ssl": True,
            "smtp_username": "",
            "smtp_password": "",
            "smtp_from_email": "noreply@example.com",
        }
    )
    report = validate_environment(unsafe)
    joined = " ".join(report.warnings)
    assert "SMTP_PORT=587" in joined
    assert "SMTP_USERNAME" in joined
    assert "SMTP_PASSWORD" in joined
    assert "SMTP_USE_TLS=true" in joined
    # Delivery configuration is reported, never fatal: the API must boot and
    # report email as unavailable instead of accepting unverified signups.
    assert not any("SMTP" in error for error in report.errors)
    assert unsafe.email_delivery_ready is False

    safe = settings.model_copy(
        update={
            "environment": "production",
            "app_public_url": "https://sevatrack.example.com",
            "email_provider": "smtp",
            "smtp_host": "smtp.gmail.com",
            "smtp_port": 587,
            "smtp_use_tls": True,
            "smtp_use_ssl": False,
            "smtp_username": "noreply@example.com",
            "smtp_password": "app-password-not-real",
            "smtp_from_email": "noreply@example.com",
        }
    )
    assert not any("SMTP" in error for error in validate_environment(safe).errors)
    assert safe.email_delivery_ready is True


def test_production_boots_with_verification_required_and_no_smtp():
    degraded = settings.model_copy(
        update={
            "environment": "production",
            "app_public_url": "https://sevatrack.example.com",
            "require_email_verification": True,
            "email_provider": "none",
        }
    )
    report = validate_environment(degraded)
    assert not any("SMTP" in error for error in report.errors)
    assert not any("EMAIL_PROVIDER" in error for error in report.errors)
    assert any(
        "REQUIRE_EMAIL_VERIFICATION" in warning for warning in report.warnings
    )
    assert degraded.email_delivery_ready is False


def test_incomplete_smtp_never_marks_delivery_ready():
    missing_sender = settings.model_copy(
        update={
            "environment": "production",
            "email_provider": "smtp",
            "smtp_host": "smtp.gmail.com",
            "smtp_from_email": "",
        }
    )
    report = validate_environment(missing_sender)
    assert any("SMTP_FROM_EMAIL" in warning for warning in report.warnings)
    assert not any("SMTP" in error for error in report.errors)
    assert missing_sender.email_delivery_ready is False
