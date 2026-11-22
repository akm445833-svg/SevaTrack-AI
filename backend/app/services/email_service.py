"""Configurable email delivery.

Only SMTP is implemented; ``EMAIL_PROVIDER=none`` means email is unavailable and
callers must report that honestly rather than claim a message was sent.
"""
from __future__ import annotations

import logging
from email.message import EmailMessage
from email.utils import formataddr
import smtplib

from app.core.config import settings

logger = logging.getLogger(__name__)


class EmailNotConfigured(Exception):
    """Raised when delivery is attempted without a configured provider."""

    detail = "Email notifications are not configured on this server"


class EmailDeliveryError(Exception):
    """Raised when a configured provider rejects or cannot reach the recipient."""


def provider_status() -> dict:
    provider = settings.email_provider.strip().lower() or "none"
    configured = settings.smtp_configured
    return {
        "provider": provider,
        "configured": configured,
        "from_email": settings.smtp_from_email if configured else None,
        "from_name": settings.smtp_from_name if configured else None,
        "delivery": "smtp" if configured else "unavailable",
        "message": (
            "Email delivery is configured."
            if configured
            else "Email delivery is not configured; notifications are in-app only."
        ),
    }


def is_configured() -> bool:
    return settings.smtp_configured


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
