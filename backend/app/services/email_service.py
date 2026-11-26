"""Configurable email delivery.

Only SMTP is implemented; ``EMAIL_PROVIDER=none`` means email is unavailable and
callers must report that honestly rather than claim a message was sent.
"""
from __future__ import annotations

import logging
from email.message import EmailMessage
from email.utils import formataddr
import smtplib
from urllib.parse import quote

from app.core.config import settings

logger = logging.getLogger(__name__)


class EmailNotConfigured(Exception):
    """Raised when delivery is attempted without a configured provider."""

    detail = "Email notifications are not configured on this server"


class EmailDeliveryError(Exception):
    """Raised when a configured provider rejects or cannot reach the recipient."""


def provider_status() -> dict:
    provider = settings.email_provider.strip().lower() or "none"
    configured = is_configured()
    return {
        "provider": provider,
        "configured": configured,
        "from_email": settings.smtp_from_email if configured else None,
        "from_name": settings.smtp_from_name if configured else None,
        "delivery": "smtp" if configured else "unavailable",
        "message": (
            "Email delivery is configured."
            if configured
            else (
                "Email delivery is not configured; notifications are in-app only "
                "and outbound email is never reported as sent."
                if not settings.smtp_configured
                else (
                    "Email delivery is configured but disabled because the SMTP "
                    "transport is unsafe or incomplete; no message is sent."
                )
            )
        ),
    }


def is_configured() -> bool:
    """True only when a message can actually be delivered.

    A structurally complete SMTP configuration is still treated as unavailable
    when it would send over an insecure or unsupported transport, so startup and
    the API report the truth rather than failing a send halfway through.
    """
    return settings.email_delivery_ready


def send_verification_email(*, to: str, token: str) -> None:
    verification_url = (
        f"{settings.app_public_url.rstrip('/')}/verify-email"
        f"?token={quote(token, safe='')}"
    )
    send_email(
        to=to,
        subject=f"[{settings.app_name}] Verify your email address",
        body=(
            "Verify your SevaTrack AI email address using this link:\n\n"
            f"{verification_url}\n\n"
            f"This link expires in {settings.email_verification_expire_hours} hours "
            "and can be used once. If you did not create this account, ignore this email."
        ),
    )


def send_password_reset_email(*, to: str, token: str) -> None:
    reset_url = (
        f"{settings.app_public_url.rstrip('/')}/reset-password"
        f"?token={quote(token, safe='')}"
    )
    send_email(
        to=to,
        subject=f"[{settings.app_name}] Reset your password",
        body=(
            "Reset your SevaTrack AI password using this link:\n\n"
            f"{reset_url}\n\n"
            f"This link expires in {settings.password_reset_expire_minutes} minutes "
            "and can be used once. If you did not request a reset, ignore this email."
        ),
    )


def send_email(*, to: str, subject: str, body: str) -> None:
    """Send a plain-text email synchronously. Raises on failure."""
    if not is_configured():
        raise EmailNotConfigured(EmailNotConfigured.detail)
    if not to or "@" not in to:
        raise EmailDeliveryError("Recipient address is not valid")
    if settings.smtp_use_ssl:
        raise EmailDeliveryError(
            "SMTP_USE_SSL is enabled but implicit TLS delivery is not supported; "
            "use STARTTLS (SMTP_USE_TLS=true) or a submission relay"
        )

    message = EmailMessage()
    message["Subject"] = subject[:255]
    message["From"] = formataddr((settings.smtp_from_name, settings.smtp_from_email))
    message["To"] = to
    message.set_content(body)

    try:
        with smtplib.SMTP(
            settings.smtp_host,
            settings.smtp_port,
            timeout=max(1.0, settings.smtp_timeout_seconds),
        ) as smtp:
            if settings.smtp_use_tls:
                smtp.starttls()
            if settings.smtp_username:
                smtp.login(settings.smtp_username, settings.smtp_password)
            smtp.send_message(message)
    except (smtplib.SMTPException, OSError) as exc:
        logger.warning("SMTP delivery to %s failed: %s", to, exc)
        raise EmailDeliveryError(str(exc) or "SMTP delivery failed") from exc
