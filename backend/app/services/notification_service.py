"""Notification delivery: in-app feed, email outbox, preferences and alerts.

In-app delivery always works and is the primary channel. Email is queued only
when an SMTP provider is configured, the recipient opted in and the address is
verified; the API reports email as unavailable rather than claiming delivery.
"""
from __future__ import annotations

import logging
from datetime import timedelta

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import (
    EmailOutbox,
    Facility,
    FacilityWatch,
    Notification,
    NotificationPreference,
    User,
)
from app.models.email_outbox import EMAIL_FAILED, EMAIL_PENDING, EMAIL_SENT
from app.services import email_service
from app.utils.dates import utcnow

NOTIFICATION_CATEGORIES = ["complaint", "facility", "service", "model", "system"]
DEFAULT_PREFERENCES = {
    "in_app_enabled": True,
    "email_enabled": False,
    "muted_categories": [],
}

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


def _preference_row(db: Session, user_id: int) -> NotificationPreference | None:
    return db.get(NotificationPreference, user_id)


def get_preferences(db: Session, user_id: int) -> dict:
    row = _preference_row(db, user_id)
    if row is None:
        return dict(DEFAULT_PREFERENCES)
    muted = [
        category
        for category in (row.muted_categories or [])
        if category in NOTIFICATION_CATEGORIES
    ]
    return {
        "in_app_enabled": row.in_app_enabled,
        "email_enabled": row.email_enabled,
        "muted_categories": muted,
    }


def update_preferences(
    db: Session,
    user_id: int,
    *,
    in_app_enabled: bool | None = None,
    email_enabled: bool | None = None,
    muted_categories: list[str] | None = None,
) -> dict:
    if muted_categories is not None:
        unknown = sorted(set(muted_categories) - set(NOTIFICATION_CATEGORIES))
        if unknown:
            raise NotificationError(
                422,
                f"Unknown notification categories: {', '.join(unknown)}",
            )
        muted_categories = sorted(set(muted_categories))

    row = _preference_row(db, user_id)
    if row is None:
        row = NotificationPreference(
            user_id=user_id,
            in_app_enabled=True,
            email_enabled=False,
            muted_categories=[],
            created_at=utcnow(),
            updated_at=utcnow(),
        )
        db.add(row)
        try:
            db.flush()
        except IntegrityError:  # pragma: no cover - concurrent first save
            db.rollback()
            row = _preference_row(db, user_id)
            if row is None:
                raise NotificationError(
                    409, "Could not save notification preferences"
                ) from None

    if in_app_enabled is not None:
        row.in_app_enabled = in_app_enabled
    if email_enabled is not None:
        row.email_enabled = email_enabled
    if muted_categories is not None:
        row.muted_categories = muted_categories
    row.updated_at = utcnow()
    db.commit()
    return get_preferences(db, user_id)


def _in_app_rate_limited(db: Session, user_id: int, category: str, now) -> bool:
    window = now - timedelta(hours=1)
    total = (
        db.query(func.count(Notification.id))
        .filter(Notification.user_id == user_id, Notification.created_at >= window)
        .scalar()
        or 0
    )
    if total >= settings.notification_rate_limit_per_hour:
        return True
    category_total = (
        db.query(func.count(Notification.id))
        .filter(
            Notification.user_id == user_id,
            Notification.category == category[:30],
            Notification.created_at >= window,
        )
        .scalar()
        or 0
    )
    return category_total >= settings.notification_category_rate_limit_per_hour


def _email_rate_limited(db: Session, user_id: int, now) -> bool:
    window = now - timedelta(hours=1)
    total = (
        db.query(func.count(EmailOutbox.id))
        .filter(EmailOutbox.user_id == user_id, EmailOutbox.created_at >= window)
        .scalar()
        or 0
    )
    return total >= settings.notification_email_rate_limit_per_hour


def _email_body(message: str, link: str | None) -> str:
    lines = [message]
    if link:
        base = settings.app_public_url.rstrip("/")
        lines.append("")
        lines.append(f"View details: {base}{link}")
    lines.append("")
    lines.append(
        "You are receiving this message because email notifications are enabled "
        "for your SevaTrack AI account. You can change this in Notification settings."
    )
    return "\n".join(lines)


def _queue_email(
    db: Session,
    user: User,
    *,
    title: str,
    message: str,
    link: str | None,
    notification_id: int | None,
) -> EmailOutbox | None:
    """Queue an email when a provider, opt-in and verified address are all present."""
    if not email_service.is_configured():
        return None
    if not user.email or user.email_verified_at is None:
        return None
    now = utcnow()
    if _email_rate_limited(db, user.id, now):
        logger.info(
            "Email rate limit reached for user %s; notification kept in-app", user.id
        )
        return None
    row = EmailOutbox(
        notification_id=notification_id,
        user_id=user.id,
        recipient_email=user.email,
        subject=f"[{settings.app_name}] {title}"[:255],
        body=_email_body(message, link),
        status=EMAIL_PENDING,
        attempts=0,
        max_attempts=max(1, settings.email_outbox_max_attempts),
        next_attempt_at=now,
        created_at=now,
        updated_at=now,
    )
    db.add(row)
    return row


def _deliver(
    db: Session,
    user_id: int,
    *,
    category: str,
    event: str,
    title: str,
    message: str,
    link: str | None,
    payload: dict | None,
) -> Notification | None:
    now = utcnow()
    prefs = get_preferences(db, user_id)
    if category in prefs["muted_categories"]:
        return None

    notification: Notification | None = None
    if prefs["in_app_enabled"] and not _in_app_rate_limited(
        db, user_id, category, now
    ):
        notification = _build(user_id, category, event, title, message, link, payload)
        db.add(notification)
        try:
            db.flush()
        except Exception:  # pragma: no cover - resilience guard
            db.rollback()
            logger.exception("Failed to persist notification for user %s", user_id)
            return None

    user = db.get(User, user_id)
    if prefs["email_enabled"] and user is not None:
        _queue_email(
            db,
            user,
            title=title,
            message=message,
            link=link,
            notification_id=notification.id if notification is not None else None,
        )

    try:
        db.commit()
    except Exception:  # pragma: no cover - resilience guard
        db.rollback()
        logger.exception("Failed to deliver notification to user %s", user_id)
        return None
    if notification is not None:
        db.refresh(notification)
    return notification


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
    return _deliver(
        db,
        user_id,
        category=category,
        event=event,
        title=title,
        message=message,
        link=link,
        payload=payload,
    )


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
    delivered = 0
    for user_id in recipients:
        if (
            send(
                db,
                user_id,
                category=category,
                event=event,
                title=title,
                message=message,
                link=link,
                payload=payload,
            )
            is not None
        ):
            delivered += 1
    return delivered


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


def watch_facility(db: Session, user_id: int, facility_id: int) -> dict:
    facility = db.get(Facility, facility_id)
    if facility is None:
        raise NotificationError(404, f"Facility {facility_id} was not found")
    exists = (
        db.query(FacilityWatch.id)
        .filter(
            FacilityWatch.user_id == user_id, FacilityWatch.facility_id == facility_id
        )
        .first()
    )
    if exists is None:
        db.add(
            FacilityWatch(
                user_id=user_id, facility_id=facility_id, created_at=utcnow()
            )
        )
        db.commit()
    return {
        "facility_id": facility_id,
        "watching": True,
        "message": f"You will receive updates about {facility.facility_name}",
    }


def unwatch_facility(db: Session, user_id: int, facility_id: int) -> dict:
    deleted = (
        db.query(FacilityWatch)
        .filter(
            FacilityWatch.user_id == user_id, FacilityWatch.facility_id == facility_id
        )
        .delete(synchronize_session=False)
    )
    db.commit()
    return {
        "facility_id": facility_id,
        "watching": False,
        "message": (
            "Facility updates are no longer sent to this account"
            if deleted
            else "This facility was not being watched"
        ),
    }


def is_watching(db: Session, user_id: int, facility_id: int) -> bool:
    return (
        db.query(FacilityWatch.id)
        .filter(
            FacilityWatch.user_id == user_id, FacilityWatch.facility_id == facility_id
        )
        .first()
        is not None
    )


def list_watches(db: Session, user_id: int) -> list[dict]:
    rows = (
        db.query(FacilityWatch, Facility)
        .join(Facility, Facility.id == FacilityWatch.facility_id)
        .filter(FacilityWatch.user_id == user_id)
        .order_by(FacilityWatch.created_at.desc())
        .all()
    )
    return [
        {
            "facility_id": facility.id,
            "facility_name": facility.facility_name,
            "facility_type": facility.facility_type,
            "city": facility.city,
            "state": facility.state,
            "verification_status": facility.verification_status,
            "data_origin": facility.data_origin,
            "created_at": watch.created_at,
        }
        for watch, facility in rows
    ]


def notify_facility_watchers(
    db: Session,
    facility_id: int,
    *,
    category: str,
    event: str,
    title: str,
    message: str,
    link: str | None = None,
    payload: dict | None = None,
    exclude_user_id: int | None = None,
) -> int:
    query = db.query(FacilityWatch.user_id).filter(
        FacilityWatch.facility_id == facility_id
    )
    if exclude_user_id is not None:
        query = query.filter(FacilityWatch.user_id != exclude_user_id)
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


def deliver_pending_emails(db: Session, limit: int | None = None) -> dict:
    """Attempt due outbox rows. Returns counters; never raises to the caller."""
    status = email_service.provider_status()
    if not status["configured"]:
        return {
            "configured": False,
            "processed": 0,
            "sent": 0,
            "failed": 0,
            "retrying": 0,
            "message": status["message"],
        }

    now = utcnow()
    batch = limit if limit is not None else settings.email_outbox_batch_size
    rows = (
        db.query(EmailOutbox)
        .filter(
            EmailOutbox.status == EMAIL_PENDING,
            (EmailOutbox.next_attempt_at.is_(None))
            | (EmailOutbox.next_attempt_at <= now),
        )
        .order_by(EmailOutbox.created_at.asc(), EmailOutbox.id.asc())
        .limit(max(1, batch))
        .all()
    )

    sent = failed = retrying = 0
    for row in rows:
        row.attempts += 1
        try:
            email_service.send_email(
                to=row.recipient_email, subject=row.subject, body=row.body
            )
        except email_service.EmailDeliveryError as exc:
            row.last_error = str(exc)[:1000]
            if row.attempts >= row.max_attempts:
                row.status = EMAIL_FAILED
                row.next_attempt_at = None
                failed += 1
            else:
                row.status = EMAIL_PENDING
                delay = settings.email_retry_base_seconds * (2 ** (row.attempts - 1))
                row.next_attempt_at = now + timedelta(seconds=max(1, delay))
                retrying += 1
        else:
            row.status = EMAIL_SENT
            row.sent_at = now
            row.next_attempt_at = None
            row.last_error = None
            sent += 1
        row.updated_at = now

    try:
        db.commit()
    except Exception:  # pragma: no cover - resilience guard
        db.rollback()
        logger.exception("Failed to persist email outbox results")
        return {
            "configured": True,
            "processed": 0,
            "sent": 0,
            "failed": 0,
            "retrying": 0,
            "message": "Email results could not be saved",
        }

    return {
        "configured": True,
        "processed": len(rows),
        "sent": sent,
        "failed": failed,
        "retrying": retrying,
        "message": f"Processed {len(rows)} queued email(s)",
    }


def retry_failed_emails(db: Session, ids: list[int] | None = None) -> int:
    query = db.query(EmailOutbox).filter(EmailOutbox.status == EMAIL_FAILED)
    if ids:
        query = query.filter(EmailOutbox.id.in_(ids))
    now = utcnow()
    rows = query.all()
    for row in rows:
        row.status = EMAIL_PENDING
        row.attempts = 0
        row.next_attempt_at = now
        row.last_error = None
        row.updated_at = now
    db.commit()
    return len(rows)


def outbox_summary(db: Session, recent_limit: int = 20) -> dict:
    counts = {
        status: int(count)
        for status, count in db.query(EmailOutbox.status, func.count(EmailOutbox.id))
        .group_by(EmailOutbox.status)
        .all()
    }
    recent = (
        db.query(EmailOutbox)
        .order_by(EmailOutbox.created_at.desc(), EmailOutbox.id.desc())
        .limit(recent_limit)
        .all()
    )
    return {
        "email": email_service.provider_status(),
        "counts": {
            "pending": counts.get(EMAIL_PENDING, 0),
            "sent": counts.get(EMAIL_SENT, 0),
            "failed": counts.get(EMAIL_FAILED, 0),
            "total": sum(counts.values()),
        },
        "recent": [
            {
                "id": row.id,
                "recipient_email": row.recipient_email,
                "subject": row.subject,
                "status": row.status,
                "attempts": row.attempts,
                "max_attempts": row.max_attempts,
                "last_error": row.last_error,
                "next_attempt_at": row.next_attempt_at,
                "sent_at": row.sent_at,
                "created_at": row.created_at,
            }
            for row in recent
        ],
    }
