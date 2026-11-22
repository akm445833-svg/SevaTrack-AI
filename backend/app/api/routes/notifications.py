"""Personal in-app notification feed."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models import User
from app.schemas.notification import (
    NotificationListResponse,
    NotificationMarkAllResult,
    NotificationRead,
    NotificationUnreadCount,
)
from app.services import notification_service

router = APIRouter(prefix="/notifications", tags=["Notifications"])


@router.get("", response_model=NotificationListResponse)
def list_notifications(
    unread_only: bool = Query(default=False),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NotificationListResponse:
    result = notification_service.list_for_user(
        db, user.id, unread_only=unread_only, page=page, page_size=page_size
    )
    return NotificationListResponse(
        items=[NotificationRead.model_validate(item) for item in result["items"]],
        total=result["total"],
        page=result["page"],
        page_size=result["page_size"],
        pages=result["pages"],
        unread=result["unread"],
    )


@router.get("/unread-count", response_model=NotificationUnreadCount)
def notification_unread_count(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> NotificationUnreadCount:
    return NotificationUnreadCount(unread=notification_service.unread_count(db, user.id))


@router.post("/{notification_id}/read", response_model=NotificationRead)
def mark_notification_read(
    notification_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NotificationRead:
    return NotificationRead.model_validate(
        notification_service.mark_read(db, user.id, notification_id)
    )


@router.post("/read-all", response_model=NotificationMarkAllResult)
def mark_all_notifications_read(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> NotificationMarkAllResult:
    updated = notification_service.mark_all_read(db, user.id)
    return NotificationMarkAllResult(
        updated=updated, unread=notification_service.unread_count(db, user.id)
    )
