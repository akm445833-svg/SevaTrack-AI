"""Citizen complaint submission and personal tracking endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, Query, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.file_responses import inline_file_response
from app.api.uploads import read_upload_limited
from app.core.config import settings
from app.database.session import get_db
from app.models import User
from app.schemas.complaints import (
    CitizenComplaintDetail,
    CitizenComplaintListResponse,
    ComplaintMeta,
)
from app.services import complaint_service
from app.services.complaint_service import IncomingAttachment

router = APIRouter(prefix="/complaints", tags=["Complaints"])

STATUS_PATTERN = "^(submitted|under_review|approved|rejected|assigned|in_progress|resolved|closed)$"


@router.get("/meta", response_model=ComplaintMeta)
def complaint_meta() -> ComplaintMeta:
    return ComplaintMeta(**complaint_service.complaint_meta())


@router.post("", response_model=CitizenComplaintDetail, status_code=status.HTTP_201_CREATED)
async def submit_complaint(
    facility_id: int = Form(...),
    category: str = Form(...),
    description: str = Form(...),
    location_details: str | None = Form(default=None),
    files: list[UploadFile] | None = File(default=None),
    db: Session = Depends(get_db),
    citizen: User = Depends(get_current_user),
) -> CitizenComplaintDetail:
    incoming: list[IncomingAttachment] = []
    for upload in files or []:
        if not upload.filename:
            continue
        incoming.append(
            IncomingAttachment(
                filename=upload.filename,
                content_type=upload.content_type or "",
                data=await read_upload_limited(
                    upload, max_bytes=settings.complaint_attachment_max_bytes
                ),
            )
        )
    detail = complaint_service.create_complaint(
        db,
        citizen,
        facility_id=facility_id,
        category=category,
        description=description,
        location_details=location_details,
        incoming=incoming,
    )
    return CitizenComplaintDetail(**detail)


@router.get("/mine", response_model=CitizenComplaintListResponse)
def my_complaints(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=50),
    status_filter: str | None = Query(default=None, alias="status", pattern=STATUS_PATTERN),
    sort: str = Query(default="updated", pattern="^(updated|created)$"),
    db: Session = Depends(get_db),
    citizen: User = Depends(get_current_user),
) -> CitizenComplaintListResponse:
    items, total, pages = complaint_service.list_citizen_complaints(
        db,
        citizen.id,
        page=page,
        page_size=page_size,
        status=status_filter,
        sort=sort,
    )
    return CitizenComplaintListResponse(
        items=items, total=total, page=page, page_size=page_size, pages=pages
    )


@router.get("/mine/{complaint_id}", response_model=CitizenComplaintDetail)
def my_complaint(
    complaint_id: int,
    db: Session = Depends(get_db),
    citizen: User = Depends(get_current_user),
) -> CitizenComplaintDetail:
    detail = complaint_service.get_citizen_complaint(db, citizen.id, complaint_id)
    if detail is None:
        raise complaint_service.ComplaintError(404, "Complaint not found")
    return CitizenComplaintDetail(**detail)


@router.get("/mine/{complaint_id}/attachments/{attachment_id}")
def my_complaint_attachment(
    complaint_id: int,
    attachment_id: int,
    db: Session = Depends(get_db),
    citizen: User = Depends(get_current_user),
) -> Response:
    attachment = complaint_service.get_citizen_attachment(
        db, citizen.id, complaint_id, attachment_id
    )
    return inline_file_response(
        complaint_service.read_attachment_bytes(attachment),
        attachment.content_type,
        attachment.original_filename,
    )


@router.delete(
    "/mine/{complaint_id}/attachments/{attachment_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_my_complaint_attachment(
    complaint_id: int,
    attachment_id: int,
    db: Session = Depends(get_db),
    citizen: User = Depends(get_current_user),
) -> Response:
    complaint_service.delete_attachment(
        db, complaint_id, attachment_id, actor=citizen, citizen_id=citizen.id
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
