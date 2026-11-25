"""Citizen complaint intake, tracking and administrator workflow."""
from __future__ import annotations

import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, aliased

from app.core.config import settings
from app.core.constants import (
    CITIZEN_COMPLAINT_CATEGORIES,
    COMPLAINT_PRIORITIES,
    COMPLAINT_STATUSES,
    COMPLAINT_STATUS_TRANSITIONS,
    COMPLAINT_TERMINAL_STATUSES,
)
from app.models import (
    CitizenComplaint,
    ComplaintAttachment,
    ComplaintStatusEvent,
    Facility,
    User,
)
from app.services import notification_service
from app.services.image_validation import ImageValidationError, ValidatedImage, validate_image
from app.services.storage import StorageError, get_storage
from app.utils.dates import utcnow

REFERENCE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
MAX_DESCRIPTION = 2000
MIN_DESCRIPTION = 10
MAX_LOCATION = 300


class ComplaintError(Exception):
    """Domain error rendered by the application exception handler."""

    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


@dataclass
class IncomingAttachment:
    filename: str
    content_type: str
    data: bytes


def prepare_attachments(files: list[IncomingAttachment]) -> list[ValidatedImage]:
    """Validate MIME type, extension, magic bytes and size before anything is written."""
    limit = settings.complaint_max_attachments
    if len(files) > limit:
        raise ComplaintError(422, f"At most {limit} photo attachments are allowed per complaint")
    max_bytes = settings.complaint_attachment_max_bytes
    prepared: list[ValidatedImage] = []
    for index, incoming in enumerate(files, start=1):
        try:
            prepared.append(
                validate_image(
                    filename=incoming.filename,
                    content_type=incoming.content_type,
                    data=incoming.data,
                    max_bytes=max_bytes,
                    index=index,
                )
            )
        except ImageValidationError as exc:
            raise ComplaintError(422, str(exc)) from None
    return prepared


def _attachment_storage():
    return get_storage("complaints")


def _cleanup_keys(keys: list[str]) -> None:
    storage = _attachment_storage()
    for key in keys:
        try:
            storage.delete(key)
        except Exception:  # pragma: no cover - best-effort cleanup
            pass


def read_attachment_bytes(attachment: ComplaintAttachment) -> bytes:
    try:
        return _attachment_storage().read(attachment.stored_filename)
    except StorageError as exc:
        raise ComplaintError(exc.status_code, "Attachment file is unavailable") from None


def _generate_reference(db: Session) -> str:
    prefix = f"ST-{utcnow():%Y%m%d}"
    for _ in range(8):
        candidate = f"{prefix}-{''.join(secrets.choice(REFERENCE_ALPHABET) for _ in range(6))}"
        exists = (
            db.query(CitizenComplaint.id)
            .filter(CitizenComplaint.reference_id == candidate)
            .first()
        )
        if exists is None:
            return candidate
    raise ComplaintError(503, "Could not allocate a complaint reference, please retry")


def _check_rate_limit(db: Session, citizen_id: int, now: datetime) -> None:
    per_hour = settings.complaint_rate_limit_per_hour
    per_day = settings.complaint_rate_limit_per_day
    hour_count = (
        db.query(func.count(CitizenComplaint.id))
        .filter(
            CitizenComplaint.citizen_id == citizen_id,
            CitizenComplaint.created_at >= now - timedelta(hours=1),
        )
        .scalar()
        or 0
    )
    if hour_count >= per_hour:
        raise ComplaintError(
            429,
            f"Submission limit reached: at most {per_hour} complaints per hour. "
            "Please try again later.",
        )
    day_count = (
        db.query(func.count(CitizenComplaint.id))
        .filter(
            CitizenComplaint.citizen_id == citizen_id,
            CitizenComplaint.created_at >= now - timedelta(days=1),
        )
        .scalar()
        or 0
    )
    if day_count >= per_day:
        raise ComplaintError(
            429,
            f"Submission limit reached: at most {per_day} complaints per day. "
            "Please try again tomorrow.",
        )


def _validate_submission(
    db: Session, facility_id: int, category: str, description: str, location: str | None
) -> Facility:
    facility = db.get(Facility, facility_id)
    if facility is None:
        raise ComplaintError(404, f"Facility {facility_id} was not found")
    if category not in CITIZEN_COMPLAINT_CATEGORIES:
        raise ComplaintError(
            422,
            f"category must be one of: {', '.join(CITIZEN_COMPLAINT_CATEGORIES)}",
        )
    cleaned = (description or "").strip()
    if len(cleaned) < MIN_DESCRIPTION:
        raise ComplaintError(422, f"description must be at least {MIN_DESCRIPTION} characters")
    if len(cleaned) > MAX_DESCRIPTION:
        raise ComplaintError(422, f"description must be at most {MAX_DESCRIPTION} characters")
    if location and len(location.strip()) > MAX_LOCATION:
        raise ComplaintError(422, f"location_details must be at most {MAX_LOCATION} characters")
    return facility


def create_complaint(
    db: Session,
    citizen: User,
    *,
    facility_id: int,
    category: str,
    description: str,
    location_details: str | None,
    incoming: list[IncomingAttachment],
) -> dict:
    facility = _validate_submission(db, facility_id, category, description, location_details)
    now = utcnow()
    _check_rate_limit(db, citizen.id, now)
    prepared = prepare_attachments(incoming)

    complaint = CitizenComplaint(
        reference_id=_generate_reference(db),
        facility_id=facility_id,
        citizen_id=citizen.id,
        category=category,
        description=description.strip(),
        location_details=location_details.strip() if location_details else None,
        status="submitted",
        last_status_at=now,
        created_at=now,
        updated_at=now,
    )
    db.add(complaint)
    db.flush()

    written: list[str] = []
    storage = _attachment_storage()
    try:
        for item in prepared:
            storage.save(item.stored_filename, item.data, item.content_type)
            written.append(item.stored_filename)
        for item in prepared:
            db.add(
                ComplaintAttachment(
                    complaint_id=complaint.id,
                    original_filename=item.original_filename,
                    stored_filename=item.stored_filename,
                    content_type=item.content_type,
                    size_bytes=item.size_bytes,
                    created_at=now,
                )
            )
        db.add(
            ComplaintStatusEvent(
                complaint_id=complaint.id,
                actor_id=citizen.id,
                actor_role=citizen.role,
                action="submitted",
                previous_status=None,
                new_status="submitted",
                note=None,
                created_at=now,
            )
        )
        db.commit()
    except IntegrityError:
        db.rollback()
        _cleanup_keys(written)
        raise ComplaintError(409, "The complaint could not be saved, please retry") from None
    except StorageError as exc:
        db.rollback()
        _cleanup_keys(written)
        raise ComplaintError(503, exc.detail) from None
    except Exception:
        db.rollback()
        _cleanup_keys(written)
        raise

    db.refresh(complaint)
    notification_service.notify_admins(
        db,
        category="complaint",
        event="complaint_submitted",
        title=f"New citizen report at {facility.facility_name}",
        message=(
            f"{citizen.name} reported '{category}' at {facility.facility_name} "
            f"({facility.city}, {facility.state}). Reference {complaint.reference_id}."
        ),
        link="/admin/complaints",
        payload={
            "complaint_id": complaint.id,
            "reference_id": complaint.reference_id,
            "facility_id": facility.id,
        },
        exclude_user_id=citizen.id,
    )
    detail = get_citizen_complaint(db, citizen.id, complaint.id)
    if detail is None:  # pragma: no cover - defensive
        raise ComplaintError(500, "Complaint was saved but could not be read back")
    return detail


def _admin_response(complaint: CitizenComplaint) -> str | None:
    return complaint.resolution_details or complaint.decision_reason


def _facility_brief(facility: Facility) -> dict:
    return {
        "id": facility.id,
        "facility_name": facility.facility_name,
        "facility_type": facility.facility_type,
        "state": facility.state,
        "district": facility.district,
        "city": facility.city,
    }


def _attachment_payload(attachment: ComplaintAttachment) -> dict:
    return {
        "id": attachment.id,
        "original_filename": attachment.original_filename,
        "content_type": attachment.content_type,
        "size_bytes": attachment.size_bytes,
        "created_at": attachment.created_at,
    }


def _event_payload(event: ComplaintStatusEvent, actor_name: str | None) -> dict:
    return {
        "id": event.id,
        "actor_id": event.actor_id,
        "actor_name": actor_name,
        "actor_role": event.actor_role,
        "action": event.action,
        "previous_status": event.previous_status,
        "new_status": event.new_status,
        "note": event.note,
        "created_at": event.created_at,
    }


def _base_payload(
    complaint: CitizenComplaint,
    facility: Facility,
    assigned_admin_name: str | None,
    attachment_count: int,
) -> dict:
    return {
        "id": complaint.id,
        "reference_id": complaint.reference_id,
        "facility_id": complaint.facility_id,
        "facility_name": facility.facility_name,
        "category": complaint.category,
        "status": complaint.status,
        "priority": complaint.priority,
        "assigned_admin_name": assigned_admin_name,
        "attachment_count": attachment_count,
        "admin_response": _admin_response(complaint),
        "last_status_at": complaint.last_status_at,
        "created_at": complaint.created_at,
        "updated_at": complaint.updated_at,
    }


def _attachment_counts(db: Session, complaint_ids: list[int]) -> dict[int, int]:
    if not complaint_ids:
        return {}
    rows = (
        db.query(ComplaintAttachment.complaint_id, func.count(ComplaintAttachment.id))
        .filter(ComplaintAttachment.complaint_id.in_(complaint_ids))
        .group_by(ComplaintAttachment.complaint_id)
        .all()
    )
    return {complaint_id: int(count) for complaint_id, count in rows}


def list_citizen_complaints(
    db: Session,
    citizen_id: int,
    *,
    page: int = 1,
    page_size: int = 10,
    status: str | None = None,
    sort: str = "updated",
    reference_id: str | None = None,
) -> tuple[list[dict], int, int]:
    filters = [CitizenComplaint.citizen_id == citizen_id]
    if status:
        filters.append(CitizenComplaint.status == status)
    if reference_id:
        filters.append(CitizenComplaint.reference_id == reference_id)
    total = db.query(func.count(CitizenComplaint.id)).filter(*filters).scalar() or 0

    assigned = aliased(User)
    query = (
        db.query(CitizenComplaint, Facility, assigned.name)
        .join(Facility, Facility.id == CitizenComplaint.facility_id)
        .outerjoin(assigned, assigned.id == CitizenComplaint.assigned_admin_id)
        .filter(*filters)
        .order_by(
            CitizenComplaint.last_status_at.desc()
            if sort == "updated"
            else CitizenComplaint.created_at.desc(),
            CitizenComplaint.id.desc(),
        )
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    rows = query.all()
    counts = _attachment_counts(db, [complaint.id for complaint, _, _ in rows])
    items = [
        _base_payload(complaint, facility, admin_name, counts.get(complaint.id, 0))
        for complaint, facility, admin_name in rows
    ]
    pages = max(1, (int(total) + page_size - 1) // page_size)
    return items, int(total), pages


def get_citizen_complaint(db: Session, citizen_id: int, complaint_id: int) -> dict | None:
    complaint = (
        db.query(CitizenComplaint)
        .filter(
            CitizenComplaint.id == complaint_id,
            CitizenComplaint.citizen_id == citizen_id,
        )
        .first()
    )
    if complaint is None:
        return None
    return _detail_payload(db, complaint)


def _detail_payload(db: Session, complaint: CitizenComplaint) -> dict:
    facility = db.get(Facility, complaint.facility_id)
    citizen = db.get(User, complaint.citizen_id)
    assigned = (
        db.get(User, complaint.assigned_admin_id)
        if complaint.assigned_admin_id is not None
        else None
    )
    attachments = (
        db.query(ComplaintAttachment)
        .filter(ComplaintAttachment.complaint_id == complaint.id)
        .order_by(ComplaintAttachment.id.asc())
        .all()
    )
    events = (
        db.query(ComplaintStatusEvent, User.name)
        .outerjoin(User, User.id == ComplaintStatusEvent.actor_id)
        .filter(ComplaintStatusEvent.complaint_id == complaint.id)
        .order_by(ComplaintStatusEvent.created_at.asc(), ComplaintStatusEvent.id.asc())
        .all()
    )
    payload = _base_payload(complaint, facility, assigned.name if assigned else None, len(attachments))
    payload.update(
        {
            "description": complaint.description,
            "location_details": complaint.location_details,
            "citizen_name": citizen.name if citizen else "Unknown citizen",
            "citizen_id": complaint.citizen_id,
            "citizen_email": citizen.email if citizen else "",
            "assigned_admin_id": complaint.assigned_admin_id,
            "decision_reason": complaint.decision_reason,
            "resolution_details": complaint.resolution_details,
            "facility": _facility_brief(facility),
            "attachments": [_attachment_payload(item) for item in attachments],
            "status_history": [
                _event_payload(event, actor_name) for event, actor_name in events
            ],
            "available_transitions": list(
                COMPLAINT_STATUS_TRANSITIONS.get(complaint.status, [])
            ),
        }
    )
    return payload


def list_admin_complaints(
    db: Session,
    *,
    page: int = 1,
    page_size: int = 20,
    status: str | None = None,
    category: str | None = None,
    priority: str | None = None,
    facility_id: int | None = None,
    assigned_admin_id: int | None = None,
    search: str | None = None,
) -> tuple[list[dict], int, int]:
    filters = []
    if status:
        filters.append(CitizenComplaint.status == status)
    if category:
        filters.append(CitizenComplaint.category == category)
    if priority:
        filters.append(CitizenComplaint.priority == priority)
    if facility_id:
        filters.append(CitizenComplaint.facility_id == facility_id)
    if assigned_admin_id:
        filters.append(CitizenComplaint.assigned_admin_id == assigned_admin_id)

    citizen = aliased(User)
    assigned = aliased(User)
    base = (
        db.query(CitizenComplaint, Facility, citizen, assigned)
        .join(Facility, Facility.id == CitizenComplaint.facility_id)
        .join(citizen, citizen.id == CitizenComplaint.citizen_id)
        .outerjoin(assigned, assigned.id == CitizenComplaint.assigned_admin_id)
    )
    if search:
        like = f"%{search.strip()}%"
        base = base.filter(
            or_(
                CitizenComplaint.reference_id.ilike(like),
                CitizenComplaint.description.ilike(like),
                Facility.facility_name.ilike(like),
                citizen.name.ilike(like),
            )
        )
    base = base.filter(*filters)
    total = base.with_entities(func.count(CitizenComplaint.id)).scalar() or 0

    rows = (
        base
        .order_by(CitizenComplaint.last_status_at.desc(), CitizenComplaint.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    counts = _attachment_counts(db, [row[0].id for row in rows])
    items = []
    for complaint, facility, citizen_row, assigned_row in rows:
        payload = _base_payload(
            complaint,
            facility,
            assigned_row.name if assigned_row else None,
            counts.get(complaint.id, 0),
        )
        payload.update(
            {
                "citizen_id": citizen_row.id,
                "citizen_name": citizen_row.name,
                "citizen_email": citizen_row.email,
                "assigned_admin_id": complaint.assigned_admin_id,
            }
        )
        items.append(payload)
    pages = max(1, (int(total) + page_size - 1) // page_size)
    return items, int(total), pages


def get_admin_complaint(db: Session, complaint_id: int) -> dict | None:
    complaint = db.get(CitizenComplaint, complaint_id)
    if complaint is None:
        return None
    return _detail_payload(db, complaint)


def _require_reason(payload_reason: str | None, target: str) -> None:
    if target == "rejected" and not payload_reason:
        raise ComplaintError(422, "A decision reason is required when rejecting a complaint")


def update_complaint(
    db: Session,
    complaint_id: int,
    *,
    admin: User,
    status: str | None = None,
    priority: str | None = None,
    assigned_admin_id: int | None = None,
    decision_reason: str | None = None,
    resolution_details: str | None = None,
    note: str | None = None,
) -> dict:
    """Apply one administrator workflow update transactionally and append history."""
    complaint = (
        db.query(CitizenComplaint)
        .filter(CitizenComplaint.id == complaint_id)
        .with_for_update()
        .first()
    )
    if complaint is None:
        raise ComplaintError(404, f"Complaint {complaint_id} was not found")
    if complaint.status in COMPLAINT_TERMINAL_STATUSES:
        raise ComplaintError(
            409,
            f"Complaint {complaint.reference_id} is already {complaint.status} and cannot be changed",
        )

    now = utcnow()
    events: list[ComplaintStatusEvent] = []
    changed = False
    status_transition: tuple[str, str] | None = None
    note_text: str | None = None

    if status is not None and status != complaint.status:
        allowed = COMPLAINT_STATUS_TRANSITIONS.get(complaint.status, [])
        if status not in allowed:
            raise ComplaintError(
                409,
                f"Cannot move a complaint from '{complaint.status}' to '{status}'. "
                f"Allowed next statuses: {', '.join(allowed) or 'none'}",
            )
        _require_reason(decision_reason, status)
        if status == "resolved" and not (resolution_details or complaint.resolution_details):
            raise ComplaintError(
                422, "Resolution details are required before marking a complaint resolved"
            )
        effective_admin = (
            assigned_admin_id if assigned_admin_id is not None else complaint.assigned_admin_id
        )
        if status == "assigned" and effective_admin is None:
            raise ComplaintError(
                422, "Assign a responsible administrator before moving a complaint to assigned"
            )
        previous = complaint.status
        complaint.status = status
        status_transition = (previous, status)
        complaint.last_status_at = now
        if decision_reason is not None:
            complaint.decision_reason = decision_reason
        if resolution_details is not None:
            complaint.resolution_details = resolution_details
        events.append(
            ComplaintStatusEvent(
                complaint_id=complaint.id,
                actor_id=admin.id,
                actor_role=admin.role,
                action=status,
                previous_status=previous,
                new_status=status,
                note=note or decision_reason or resolution_details,
                created_at=now,
            )
        )
        changed = True
    else:
        if decision_reason is not None:
            complaint.decision_reason = decision_reason
            changed = True
        if resolution_details is not None:
            complaint.resolution_details = resolution_details
            changed = True

    if priority is not None and priority != complaint.priority:
        previous_priority = complaint.priority
        complaint.priority = priority
        events.append(
            ComplaintStatusEvent(
                complaint_id=complaint.id,
                actor_id=admin.id,
                actor_role=admin.role,
                action="priority_changed",
                previous_status=complaint.status,
                new_status=complaint.status,
                note=f"Priority set to {priority} (was {previous_priority or 'unset'})",
                created_at=now,
            )
        )
        changed = True

    if assigned_admin_id is not None and assigned_admin_id != complaint.assigned_admin_id:
        assignee = db.get(User, assigned_admin_id)
        if assignee is None or assignee.role != "admin":
            raise ComplaintError(422, "assigned_admin_id must reference an existing administrator")
        complaint.assigned_admin_id = assignee.id
        events.append(
            ComplaintStatusEvent(
                complaint_id=complaint.id,
                actor_id=admin.id,
                actor_role=admin.role,
                action="assignment_changed",
                previous_status=complaint.status,
                new_status=complaint.status,
                note=f"Assigned to {assignee.name}",
                created_at=now,
            )
        )
        changed = True

    if note and not any(event.action == complaint.status for event in events):
        note_text = note
        events.append(
            ComplaintStatusEvent(
                complaint_id=complaint.id,
                actor_id=admin.id,
                actor_role=admin.role,
                action="note_added",
                previous_status=complaint.status,
                new_status=complaint.status,
                note=note,
                created_at=now,
            )
        )
        changed = True

    if not changed:
        raise ComplaintError(422, "No workflow changes were provided")

    complaint.updated_at = now
    db.add_all(events)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ComplaintError(409, "The complaint update conflicted with another change") from None

    complaint_id = complaint.id
    reference_id = complaint.reference_id
    if status_transition is not None:
        previous, current = status_transition
        message = (
            f"Complaint {reference_id} moved from '{previous.replace('_', ' ')}' "
            f"to '{current.replace('_', ' ')}'."
        )
        response_text = _admin_response(complaint)
        if response_text:
            message = f"{message} Administrator response: {response_text}"
        notification_service.send(
            db,
            complaint.citizen_id,
            category="complaint",
            event="complaint_status_changed",
            title=f"Complaint {reference_id}: {current.replace('_', ' ')}",
            message=message,
            link=f"/complaints/{complaint_id}",
            payload={
                "complaint_id": complaint_id,
                "reference_id": reference_id,
                "previous_status": previous,
                "status": current,
            },
        )
    elif note_text:
        notification_service.send(
            db,
            complaint.citizen_id,
            category="complaint",
            event="complaint_note_added",
            title=f"New update on complaint {reference_id}",
            message=note_text,
            link=f"/complaints/{complaint_id}",
            payload={"complaint_id": complaint_id, "reference_id": reference_id},
        )

    detail = get_admin_complaint(db, complaint_id)
    if detail is None:  # pragma: no cover - defensive
        raise ComplaintError(500, "Complaint was updated but could not be read back")
    return detail


def complaint_meta() -> dict:
    return {
        "categories": list(CITIZEN_COMPLAINT_CATEGORIES),
        "statuses": list(COMPLAINT_STATUSES),
        "priorities": list(COMPLAINT_PRIORITIES),
        "status_transitions": {
            status: list(next_statuses)
            for status, next_statuses in COMPLAINT_STATUS_TRANSITIONS.items()
        },
        "max_attachments": settings.complaint_max_attachments,
        "max_attachment_bytes": settings.complaint_attachment_max_bytes,
        "rate_limit_per_hour": settings.complaint_rate_limit_per_hour,
        "rate_limit_per_day": settings.complaint_rate_limit_per_day,
    }


def admin_meta(db: Session) -> dict:
    counts = {
        status: int(count)
        for status, count in db.query(CitizenComplaint.status, func.count(CitizenComplaint.id))
        .group_by(CitizenComplaint.status)
        .all()
    }
    administrators = [
        {"id": user.id, "name": user.name, "email": user.email}
        for user in db.query(User)
        .filter(User.role == "admin")
        .order_by(User.name.asc())
        .all()
    ]
    return {
        "categories": list(CITIZEN_COMPLAINT_CATEGORIES),
        "statuses": list(COMPLAINT_STATUSES),
        "priorities": list(COMPLAINT_PRIORITIES),
        "status_transitions": {
            status: list(next_statuses)
            for status, next_statuses in COMPLAINT_STATUS_TRANSITIONS.items()
        },
        "administrators": administrators,
        "counts": counts,
        "total": sum(counts.values()),
    }


def get_attachment(db: Session, complaint_id: int, attachment_id: int) -> tuple[
    ComplaintAttachment, CitizenComplaint
]:
    attachment = (
        db.query(ComplaintAttachment)
        .filter(
            ComplaintAttachment.id == attachment_id,
            ComplaintAttachment.complaint_id == complaint_id,
        )
        .first()
    )
    if attachment is None:
        raise ComplaintError(404, "Attachment not found")
    complaint = db.get(CitizenComplaint, complaint_id)
    if complaint is None:
        raise ComplaintError(404, "Complaint not found")
    return attachment, complaint


def get_citizen_attachment(
    db: Session, citizen_id: int, complaint_id: int, attachment_id: int
) -> ComplaintAttachment:
    attachment, complaint = get_attachment(db, complaint_id, attachment_id)
    if complaint.citizen_id != citizen_id:
        # 404 rather than 403 so citizens cannot probe other people's references.
        raise ComplaintError(404, "Attachment not found")
    return attachment


CITIZEN_DELETABLE_ATTACHMENT_STATUSES = {"submitted", "under_review"}


def delete_attachment(
    db: Session,
    complaint_id: int,
    attachment_id: int,
    *,
    actor: User,
    citizen_id: int | None = None,
) -> None:
    """Delete attachment metadata then the stored object (best effort)."""
    attachment, complaint = get_attachment(db, complaint_id, attachment_id)
    if citizen_id is not None:
        if complaint.citizen_id != citizen_id:
            raise ComplaintError(404, "Attachment not found")
        if complaint.status not in CITIZEN_DELETABLE_ATTACHMENT_STATUSES:
            raise ComplaintError(
                409,
                "Attachments can only be removed before an administrator starts the review",
            )
    if complaint.status in COMPLAINT_TERMINAL_STATUSES:
        raise ComplaintError(409, f"Complaint {complaint.reference_id} is read-only")
    original = attachment.original_filename
    stored = attachment.stored_filename
    now = utcnow()
    db.delete(attachment)
    db.add(
        ComplaintStatusEvent(
            complaint_id=complaint.id,
            actor_id=actor.id,
            actor_role=actor.role,
            action="attachment_removed",
            previous_status=complaint.status,
            new_status=complaint.status,
            note=f"Removed attachment {original}"[:1000],
            created_at=now,
        )
    )
    complaint.updated_at = now
    db.commit()
    try:
        _attachment_storage().delete(stored)
    except StorageError:  # pragma: no cover - orphan cleanup handles leftovers
        pass
