"""Append-only audit trail helper."""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import AuditLog, User


def record(
    db: Session,
    action: str,
    *,
    actor: User | None = None,
    actor_email: str | None = None,
    target_type: str | None = None,
    target_id: int | str | None = None,
    detail: str | None = None,
    ip_address: str | None = None,
) -> AuditLog:
    entry = AuditLog(
        actor_id=actor.id if actor is not None else None,
        actor_email=actor.email if actor is not None else (actor_email or None),
        actor_role=actor.role if actor is not None else None,
        action=action,
        target_type=target_type,
        target_id=str(target_id) if target_id is not None else None,
        detail=(detail or "")[:1000] or None,
        ip_address=ip_address or None,
    )
    db.add(entry)
    return entry


def client_ip(request) -> str | None:
    """Best-effort client address. Forwarded headers are trusted only when configured."""
    if request is None:
        return None
    if settings.trust_proxy_headers:
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            return forwarded.split(",")[0].strip()[:64] or None
    return request.client.host[:64] if request.client else None
