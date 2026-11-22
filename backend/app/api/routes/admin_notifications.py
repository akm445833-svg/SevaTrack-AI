"""Administrator email outbox status, processing and retry endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.database.session import get_db
from app.schemas.notification import (
    EmailDeliveryResult,
    EmailOutboxSummary,
    EmailRetryRequest,
)
from app.services import email_service, notification_service

router = APIRouter(
    prefix="/admin/notifications",
    tags=["Administrator"],
    dependencies=[Depends(require_admin)],
)


@router.get("/email/status", response_model=EmailOutboxSummary)
def email_outbox_status(
    recent: int = Query(default=20, ge=0, le=100),
    db: Session = Depends(get_db),
) -> EmailOutboxSummary:
    return EmailOutboxSummary(**notification_service.outbox_summary(db, recent))


@router.post("/email/process", response_model=EmailDeliveryResult)
def process_email_outbox(
    limit: int | None = Query(default=None, ge=1, le=100),
    db: Session = Depends(get_db),
) -> EmailDeliveryResult:
    return EmailDeliveryResult(**notification_service.deliver_pending_emails(db, limit))


@router.post("/email/retry", response_model=EmailDeliveryResult)
def retry_email_outbox(
    payload: EmailRetryRequest | None = None,
    limit: int | None = Query(default=None, ge=1, le=100),
    process: bool = Query(default=True),
    db: Session = Depends(get_db),
) -> EmailDeliveryResult:
    ids = payload.ids if payload else None
    requeued = notification_service.retry_failed_emails(db, ids)
    if not process:
        return EmailDeliveryResult(
            configured=email_service.is_configured(),
            processed=0,
            sent=0,
            failed=0,
            retrying=0,
            requeued=requeued,
            message=f"Requeued {requeued} failed email(s)",
        )
    result = notification_service.deliver_pending_emails(db, limit)
    result["requeued"] = requeued
    return EmailDeliveryResult(**result)
