"""Administrator complaint queue, detail and workflow endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.api.file_responses import inline_file_response
from app.database.session import get_db
from app.models import User
from app.schemas.complaints import (
    AdminComplaintDetail,
    AdminComplaintListResponse,
    AdminComplaintMeta,
    ComplaintDecisionRequest,
)
from app.services import complaint_service

router = APIRouter(
    prefix="/admin/complaints", tags=["Administrator"], dependencies=[Depends(require_admin)]
)

STATUS_PATTERN = "^(submitted|under_review|approved|rejected|assigned|in_progress|resolved|closed)$"
CATEGORY_PATTERN = (
    "^(unavailable|damaged|cleanliness_issue|maintenance_required|safety_concern|other)$"
)
PRIORITY_PATTERN = "^(low|medium|high|critical)$"


@router.get("/meta", response_model=AdminComplaintMeta)
def complaint_admin_meta(db: Session = Depends(get_db)) -> AdminComplaintMeta:
    return AdminComplaintMeta(**complaint_service.admin_meta(db))


@router.get("", response_model=AdminComplaintListResponse)
def list_complaints(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    status_filter: str | None = Query(default=None, alias="status", pattern=STATUS_PATTERN),
    category: str | None = Query(default=None, pattern=CATEGORY_PATTERN),
    priority: str | None = Query(default=None, pattern=PRIORITY_PATTERN),
    facility_id: int | None = Query(default=None, ge=1),
    assigned_admin_id: int | None = Query(default=None, ge=1),
    search: str | None = Query(default=None, max_length=120),
    db: Session = Depends(get_db),
) -> AdminComplaintListResponse:
    items, total, pages = complaint_service.list_admin_complaints(
        db,
        page=page,
        page_size=page_size,
        status=status_filter,
        category=category,
        priority=priority,
        facility_id=facility_id,
        assigned_admin_id=assigned_admin_id,
        search=search,
    )
    return AdminComplaintListResponse(
        items=items, total=total, page=page, page_size=page_size, pages=pages
    )


@router.get("/{complaint_id}", response_model=AdminComplaintDetail)
def complaint_detail(complaint_id: int, db: Session = Depends(get_db)) -> AdminComplaintDetail:
    detail = complaint_service.get_admin_complaint(db, complaint_id)
    if detail is None:
        raise complaint_service.ComplaintError(404, "Complaint not found")
    return AdminComplaintDetail(**detail)


@router.patch("/{complaint_id}", response_model=AdminComplaintDetail)
def update_complaint(
    complaint_id: int,
    payload: ComplaintDecisionRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> AdminComplaintDetail:
    detail = complaint_service.update_complaint(
        db,
        complaint_id,
        admin=admin,
        status=payload.status,
        priority=payload.priority,
        assigned_admin_id=payload.assigned_admin_id,
        decision_reason=payload.decision_reason,
        resolution_details=payload.resolution_details,
        note=payload.note,
    )
    return AdminComplaintDetail(**detail)


@router.get("/{complaint_id}/attachments/{attachment_id}")
def complaint_attachment(
    complaint_id: int,
    attachment_id: int,
    db: Session = Depends(get_db),
) -> Response:
    attachment, _ = complaint_service.get_attachment(db, complaint_id, attachment_id)
    return inline_file_response(
        complaint_service.read_attachment_bytes(attachment),
        attachment.content_type,
        attachment.original_filename,
    )


@router.delete(
    "/{complaint_id}/attachments/{attachment_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_complaint_attachment(
    complaint_id: int,
    attachment_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> Response:
    complaint_service.delete_attachment(db, complaint_id, attachment_id, actor=admin)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
