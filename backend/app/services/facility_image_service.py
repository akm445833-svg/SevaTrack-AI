"""Facility image metadata, validation and storage."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import Session

from app.core.config import settings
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


def _payload(image: FacilityImage, uploader_name: str | None = None) -> dict:
    return {
        "id": image.id,
        "facility_id": image.facility_id,
        "original_filename": image.original_filename,
        "content_type": image.content_type,
        "size_bytes": image.size_bytes,
        "caption": image.caption,
        "uploaded_by_id": image.uploaded_by_id,
        "uploaded_by_name": uploader_name,
        "created_at": image.created_at,
    }


def _facility_or_404(db: Session, facility_id: int) -> Facility:
    facility = db.get(Facility, facility_id)
    if facility is None:
        raise FacilityImageError(404, f"Facility {facility_id} was not found")
    return facility


def list_images(db: Session, facility_id: int) -> list[dict]:
    _facility_or_404(db, facility_id)
    rows = (
        db.query(FacilityImage, User.name)
        .outerjoin(User, User.id == FacilityImage.uploaded_by_id)
        .filter(FacilityImage.facility_id == facility_id)
        .order_by(FacilityImage.created_at.desc(), FacilityImage.id.desc())
        .all()
    )
    return [_payload(image, uploader) for image, uploader in rows]


def create_image(
    db: Session,
    facility_id: int,
    *,
    admin: User,
    filename: str | None,
    content_type: str | None,
    data: bytes,
    caption: str | None,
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
    return _payload(image, admin.name)


def get_image(db: Session, facility_id: int, image_id: int) -> FacilityImage:
    _facility_or_404(db, facility_id)
    image = (
        db.query(FacilityImage)
        .filter(FacilityImage.id == image_id, FacilityImage.facility_id == facility_id)
        .first()
    )
    if image is None:
        raise FacilityImageError(404, "Facility image not found")
    return image


def read_image_bytes(image: FacilityImage) -> bytes:
    try:
        return _storage().read(image.storage_key)
    except StorageError as exc:
        raise FacilityImageError(exc.status_code, "Facility image file is unavailable") from None


def delete_image(db: Session, facility_id: int, image_id: int) -> None:
    image = get_image(db, facility_id, image_id)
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
        .filter(FacilityImage.facility_id.in_(facility_ids))
        .order_by(FacilityImage.created_at.desc(), FacilityImage.id.desc())
        .all()
    )
    grouped: dict[int, list[dict]] = {}
    for image in rows:
        grouped.setdefault(image.facility_id, []).append(_payload(image))
    return grouped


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
