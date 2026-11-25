"""Facility image metadata, validation and storage."""
from __future__ import annotations

from datetime import datetime
import hashlib
from urllib.parse import urlparse

from sqlalchemy.orm import Session, aliased

from app.core.config import settings
from app.core.constants import PHOTO_PROVENANCE_TYPES
from app.models import ComplaintAttachment, Facility, FacilityImage, User
from app.services.image_validation import ImageValidationError, validate_image
from app.services.storage import StorageError, get_storage
from app.utils.dates import utcnow


class FacilityImageError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


def _storage():
    return get_storage("facilities")


def _payload(
    image: FacilityImage,
    uploader_name: str | None = None,
    confirmer_name: str | None = None,
    reviewer_name: str | None = None,
    facility_name: str | None = None,
) -> dict:
    return {
        "id": image.id,
        "facility_id": image.facility_id,
        "facility_name": facility_name,
        "original_filename": image.original_filename,
        "content_type": image.content_type,
        "size_bytes": image.size_bytes,
        "caption": image.caption,
        "uploaded_by_id": image.uploaded_by_id,
        "uploaded_by_name": uploader_name,
        "provenance_type": image.provenance_type,
        "source_url": image.source_url,
        "provider": image.provider,
        "license_name": image.license_name,
        "license_url": image.license_url,
        "attribution": image.attribution,
        "sha256": image.sha256,
        "rights_confirmed_by": image.rights_confirmed_by,
        "rights_confirmed_by_name": confirmer_name,
        "rights_confirmed_at": image.rights_confirmed_at,
        "approval_status": image.approval_status,
        "verified_facility_match": image.verified_facility_match,
        "reviewed_by_id": image.reviewed_by_id,
        "reviewed_by_name": reviewer_name,
        "reviewed_at": image.reviewed_at,
        "review_note": image.review_note,
        "created_at": image.created_at,
    }


def _clean_optional(value: str | None, limit: int, field: str) -> str | None:
    cleaned = (value or "").strip()
    if not cleaned:
        return None
    if len(cleaned) > limit:
        raise FacilityImageError(422, f"{field} must be at most {limit} characters")
    return cleaned


def _clean_url(value: str | None, field: str) -> str | None:
    cleaned = _clean_optional(value, 500, field)
    if cleaned is None:
        return None
    parsed = urlparse(cleaned)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise FacilityImageError(422, f"{field} must be a valid http(s) URL")
    return cleaned


def _facility_or_404(db: Session, facility_id: int) -> Facility:
    facility = db.get(Facility, facility_id)
    if facility is None:
        raise FacilityImageError(404, f"Facility {facility_id} was not found")
    return facility


def list_images(db: Session, facility_id: int) -> list[dict]:
    _facility_or_404(db, facility_id)
    uploader = aliased(User)
    confirmer = aliased(User)
    reviewer = aliased(User)
    rows = (
        db.query(FacilityImage, uploader.name, confirmer.name, reviewer.name)
        .outerjoin(uploader, uploader.id == FacilityImage.uploaded_by_id)
        .outerjoin(confirmer, confirmer.id == FacilityImage.rights_confirmed_by)
        .outerjoin(reviewer, reviewer.id == FacilityImage.reviewed_by_id)
        .filter(
            FacilityImage.facility_id == facility_id,
            FacilityImage.approval_status == "approved",
        )
        .order_by(FacilityImage.created_at.desc(), FacilityImage.id.desc())
        .all()
    )
    return [
        _payload(image, uploader_name, confirmer_name, reviewer_name)
        for image, uploader_name, confirmer_name, reviewer_name in rows
    ]


def create_image(
    db: Session,
    facility_id: int,
    *,
    admin: User,
    filename: str | None,
    content_type: str | None,
    data: bytes,
    caption: str | None,
    provenance_type: str = "admin_upload",
    source_url: str | None = None,
    provider: str | None = None,
    license_name: str | None = None,
    license_url: str | None = None,
    attribution: str | None = None,
    rights_confirmed: bool = False,
) -> dict:
    _facility_or_404(db, facility_id)
    existing = (
        db.query(FacilityImage.id).filter(FacilityImage.facility_id == facility_id).count()
    )
    if existing >= settings.facility_image_max_count:
        raise FacilityImageError(
            422,
            f"At most {settings.facility_image_max_count} images are allowed per facility",
        )
    cleaned_caption = (caption or "").strip() or None
    if cleaned_caption and len(cleaned_caption) > 300:
        raise FacilityImageError(422, "caption must be at most 300 characters")

    provenance_type = (provenance_type or "admin_upload").strip()
    if provenance_type not in PHOTO_PROVENANCE_TYPES:
        raise FacilityImageError(
            422, f"provenance_type must be one of: {', '.join(PHOTO_PROVENANCE_TYPES)}"
        )
    cleaned_source_url = _clean_url(source_url, "source_url")
    cleaned_provider = _clean_optional(provider, 160, "provider")
    cleaned_license = _clean_optional(license_name, 120, "license_name")
    cleaned_license_url = _clean_url(license_url, "license_url")
    cleaned_attribution = _clean_optional(attribution, 300, "attribution")
    if not rights_confirmed:
        raise FacilityImageError(
            422,
            "Confirm that you have the right to publish this photo before uploading it",
        )
    if provenance_type == "licensed_source":
        missing = [
            label
            for label, value in (
                ("source_url", cleaned_source_url),
                ("provider", cleaned_provider),
                ("license_name", cleaned_license),
            )
            if not value
        ]
        if missing:
            raise FacilityImageError(
                422,
                "Licensed-source photos require: " + ", ".join(missing),
            )
    try:
        validated = validate_image(
            filename=filename,
            content_type=content_type,
            data=data,
            max_bytes=settings.facility_image_max_bytes,
            label="Image",
        )
    except ImageValidationError as exc:
        raise FacilityImageError(422, str(exc)) from None

    storage = _storage()
    try:
        storage.save(validated.stored_filename, validated.data, validated.content_type)
    except StorageError as exc:
        raise FacilityImageError(503, exc.detail) from None

    image = FacilityImage(
        facility_id=facility_id,
        uploaded_by_id=admin.id,
        original_filename=validated.original_filename,
        storage_key=validated.stored_filename,
        content_type=validated.content_type,
        size_bytes=validated.size_bytes,
        caption=cleaned_caption,
        provenance_type=provenance_type,
        source_url=cleaned_source_url,
        provider=cleaned_provider,
        license_name=cleaned_license,
        license_url=cleaned_license_url,
        attribution=cleaned_attribution,
        sha256=hashlib.sha256(validated.data).hexdigest(),
        rights_confirmed_by=admin.id if rights_confirmed else None,
        rights_confirmed_at=utcnow() if rights_confirmed else None,
        approval_status="approved" if provenance_type == "admin_upload" else "pending",
        verified_facility_match=False,
        created_at=utcnow(),
    )
    try:
        db.add(image)
        db.commit()
        db.refresh(image)
    except Exception:
        db.rollback()
        try:
            storage.delete(validated.stored_filename)
        except StorageError:
            pass
        raise
    return _payload(image, admin.name, admin.name)


def get_image(
    db: Session,
    facility_id: int,
    image_id: int,
    *,
    approved_only: bool = True,
) -> FacilityImage:
    """Return one image; unapproved photos are hidden from public callers."""
    _facility_or_404(db, facility_id)
    query = db.query(FacilityImage).filter(
        FacilityImage.id == image_id, FacilityImage.facility_id == facility_id
    )
    if approved_only:
        query = query.filter(FacilityImage.approval_status == "approved")
    image = query.first()
    if image is None:
        raise FacilityImageError(404, "Facility image not found")
    return image


def read_image_bytes(image: FacilityImage) -> bytes:
    try:
        return _storage().read(image.storage_key)
    except StorageError as exc:
        raise FacilityImageError(exc.status_code, "Facility image file is unavailable") from None


def delete_image(db: Session, facility_id: int, image_id: int) -> None:
    image = get_image(db, facility_id, image_id, approved_only=False)
    key = image.storage_key
    db.delete(image)
    db.commit()
    try:
        _storage().delete(key)
    except StorageError:  # pragma: no cover - orphan cleanup handles leftovers
        pass


def image_metadata(db: Session, facility_ids: list[int]) -> dict[int, list[dict]]:
    """Attach image metadata to facility detail/list payloads in one query."""
    if not facility_ids:
        return {}
    rows = (
        db.query(FacilityImage)
        .filter(
            FacilityImage.facility_id.in_(facility_ids),
            FacilityImage.approval_status == "approved",
        )
        .order_by(FacilityImage.created_at.desc(), FacilityImage.id.desc())
        .all()
    )
    grouped: dict[int, list[dict]] = {}
    for image in rows:
        grouped.setdefault(image.facility_id, []).append(_payload(image))
    return grouped


def list_review_queue(db: Session, status_filter: str | None = "pending") -> list[dict]:
    reviewer = aliased(User)
    uploader = aliased(User)
    confirmer = aliased(User)
    query = (
        db.query(
            FacilityImage,
            Facility.facility_name,
            uploader.name,
            confirmer.name,
            reviewer.name,
        )
        .join(Facility, Facility.id == FacilityImage.facility_id)
        .outerjoin(uploader, uploader.id == FacilityImage.uploaded_by_id)
        .outerjoin(confirmer, confirmer.id == FacilityImage.rights_confirmed_by)
        .outerjoin(reviewer, reviewer.id == FacilityImage.reviewed_by_id)
        .order_by(FacilityImage.created_at.asc(), FacilityImage.id.asc())
    )
    if status_filter:
        query = query.filter(FacilityImage.approval_status == status_filter)
    return [
        _payload(
            image,
            uploader_name=uploader_name,
            facility_name=facility_name,
            confirmer_name=confirmer_name,
            reviewer_name=reviewer_name,
        )
        for image, facility_name, uploader_name, confirmer_name, reviewer_name in (
            query.limit(500).all()
        )
    ]


def review_image(
    db: Session,
    image_id: int,
    *,
    admin: User,
    decision: str,
    verified_facility_match: bool,
    note: str | None = None,
) -> dict:
    if decision not in {"approved", "rejected"}:
        raise FacilityImageError(422, "decision must be 'approved' or 'rejected'")
    if decision == "approved" and not verified_facility_match:
        raise FacilityImageError(
            422,
            "Approving a photo requires confirming it depicts this exact facility",
        )
    image = db.get(FacilityImage, image_id)
    if image is None:
        raise FacilityImageError(404, f"Facility image {image_id} was not found")
    image.approval_status = decision
    image.verified_facility_match = verified_facility_match
    image.reviewed_by_id = admin.id
    image.reviewed_at = utcnow()
    image.review_note = (note or "").strip()[:500] or None
    db.commit()
    db.refresh(image)
    facility_name = (
        db.query(Facility.facility_name).filter(Facility.id == image.facility_id).scalar()
    )
    return _payload(image, reviewer_name=admin.name, facility_name=facility_name)


def missing_photo_facility_count(db: Session) -> int:
    return int(
        db.query(Facility.id)
        .outerjoin(FacilityImage, FacilityImage.facility_id == Facility.id)
        .filter(FacilityImage.id.is_(None))
        .count()
    )


def orphan_candidates(db: Session, grace_hours: int) -> list[dict]:
    """Return stored objects that have no database row and are past the grace period.

    This is read-only: callers decide whether to delete. Missing database files are
    reported separately so administrators can investigate instead of losing evidence.
    """
    now = utcnow()
    results: list[dict] = []

    complaint_storage = get_storage("complaints")
    live_complaint_keys = {
        key for (key,) in db.query(ComplaintAttachment.stored_filename).all()
    }
    for obj in complaint_storage.list_objects():
        age_hours = (now - _naive(obj.modified_at)).total_seconds() / 3600.0
        if obj.key not in live_complaint_keys and age_hours >= grace_hours:
            results.append(
                {"scope": "complaints", "key": obj.key, "size_bytes": obj.size_bytes}
            )

    facility_storage = get_storage("facilities")
    live_image_keys = {key for (key,) in db.query(FacilityImage.storage_key).all()}
    for obj in facility_storage.list_objects():
        age_hours = (now - _naive(obj.modified_at)).total_seconds() / 3600.0
        if obj.key not in live_image_keys and age_hours >= grace_hours:
            results.append(
                {"scope": "facilities", "key": obj.key, "size_bytes": obj.size_bytes}
            )

    return results


def missing_database_files(db: Session) -> list[dict]:
    missing: list[dict] = []
    complaint_storage = get_storage("complaints")
    for attachment in db.query(ComplaintAttachment).all():
        if not complaint_storage.exists(attachment.stored_filename):
            missing.append(
                {
                    "scope": "complaints",
                    "id": attachment.id,
                    "key": attachment.stored_filename,
                }
            )
    facility_storage = get_storage("facilities")
    for image in db.query(FacilityImage).all():
        if not facility_storage.exists(image.storage_key):
            missing.append({"scope": "facilities", "id": image.id, "key": image.storage_key})
    return missing


def _naive(value: datetime) -> datetime:
    return value.replace(tzinfo=None)
