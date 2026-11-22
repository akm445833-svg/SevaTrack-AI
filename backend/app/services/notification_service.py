"""In-app notification delivery and per-user read state."""
from __future__ import annotations

import logging

from sqlalchemy.orm import Session

from app.models import Notification, User
from app.utils.dates import utcnow

logger = logging.getLogger(__name__)


class NotificationError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


def _build(
    user_id: int,
    category: str,
    event: str,
    title: str,
    message: str,
    link: str | None,
    payload: dict | None,
) -> Notification:
    return Notification(
        user_id=user_id,
        category=category[:30],
        event=event[:50],
        title=title[:140],
        message=message[:500],
        link=link[:255] if link else None,
        payload=payload,
        is_read=False,
        created_at=utcnow(),
    )


def send(
    db: Session,
    user_id: int,
    *,
    category: str,
    event: str,
    title: str,
    message: str,
    link: str | None = None,
    payload: dict | None = None,
) -> Notification | None:
    """Best-effort delivery: a notification failure never rolls back the source event."""
    notification = _build(user_id, category, event, title, message, link, payload)
    db.add(notification)
    try:
        db.commit()
    except Exception:  # pragma: no cover - resilience guard
        db.rollback()
        logger.exception("Failed to deliver notification to user %s", user_id)
        return None
    db.refresh(notification)
    return notification


def send_many(
    db: Session,
    user_ids: list[int],
    *,
    category: str,
    event: str,
    title: str,
    message: str,
    link: str | None = None,
    payload: dict | None = None,
) -> int:
    recipients = sorted({user_id for user_id in user_ids if user_id})
    if not recipients:
        return 0
    db.add_all(
        [
            _build(user_id, category, event, title, message, link, payload)
            for user_id in recipients
        ]
    )
    try:
        db.commit()
    except Exception:  # pragma: no cover - resilience guard
        db.rollback()
        logger.exception("Failed to deliver notifications to %s users", len(recipients))
        return 0
    return len(recipients)


def notify_admins(
    db: Session,
    *,
    category: str,
    event: str,
    title: str,
    message: str,
    link: str | None = None,
    payload: dict | None = None,
    exclude_user_id: int | None = None,
) -> int:
    query = db.query(User.id).filter(User.role == "admin", User.disabled_at.is_(None))
    if exclude_user_id is not None:
        query = query.filter(User.id != exclude_user_id)
    return send_many(
        db,
        [row[0] for row in query.all()],
        category=category,
        event=event,
        title=title,
        message=message,
        link=link,
        payload=payload,
    )


def unread_count(db: Session, user_id: int) -> int:
    return (
        db.query(Notification)
        .filter(Notification.user_id == user_id, Notification.is_read.is_(False))
        .count()
    )


def list_for_user(
    db: Session,
    user_id: int,
    *,
    unread_only: bool = False,
    page: int = 1,
    page_size: int = 20,
) -> dict:
    query = db.query(Notification).filter(Notification.user_id == user_id)
    if unread_only:
        query = query.filter(Notification.is_read.is_(False))
    total = query.count()
    items = (
        query.order_by(Notification.created_at.desc(), Notification.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "pages": (total + page_size - 1) // page_size if page_size else 0,
        "unread": unread_count(db, user_id),
    }


def mark_read(db: Session, user_id: int, notification_id: int) -> Notification:
    notification = db.get(Notification, notification_id)
    if notification is None or notification.user_id != user_id:
        raise NotificationError(404, f"Notification {notification_id} was not found")
    if not notification.is_read:
        notification.is_read = True
        notification.read_at = utcnow()
        db.commit()
        db.refresh(notification)
    return notification


def mark_all_read(db: Session, user_id: int) -> int:
    updated = (
        db.query(Notification)
        .filter(Notification.user_id == user_id, Notification.is_read.is_(False))
        .update(
            {Notification.is_read: True, Notification.read_at: utcnow()},
            synchronize_session=False,
        )
    )
    db.commit()
    return int(updated)
