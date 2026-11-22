"""Shared validation for uploaded images (complaint photos and facility images)."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
import uuid

from app.core.constants import COMPLAINT_IMAGE_TYPES

CANONICAL_EXTENSION = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}


class ImageValidationError(ValueError):
    """Validation failure safe to show back to the caller."""


@dataclass(frozen=True)
class ValidatedImage:
    original_filename: str
    content_type: str
    size_bytes: int
    data: bytes
    stored_filename: str


def detect_image_type(data: bytes) -> str | None:
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def safe_original_name(filename: str | None) -> str:
    name = Path(filename or "attachment").name
    name = re.sub(r"[\x00-\x1f\x7f]", "", name).strip()
    return name[:255] or "attachment"


def validate_image(
    *,
    filename: str | None,
    content_type: str | None,
    data: bytes,
    max_bytes: int,
    index: int = 1,
    label: str = "Attachment",
) -> ValidatedImage:
    declared = (content_type or "").split(";")[0].strip().lower()
    original = safe_original_name(filename)
    extension = Path(original).suffix.lower()

    if declared not in COMPLAINT_IMAGE_TYPES:
        raise ImageValidationError(
            f"{label} {index}: only JPEG, PNG or WebP images are accepted "
            f"(received '{declared or 'unknown'}')"
        )
    if extension not in COMPLAINT_IMAGE_TYPES[declared]:
        allowed = ", ".join(COMPLAINT_IMAGE_TYPES[declared])
        raise ImageValidationError(
            f"{label} {index}: file extension '{extension or 'none'}' does not match "
            f"{declared}; allowed extensions: {allowed}"
        )
    if not data:
        raise ImageValidationError(f"{label} {index}: the file is empty")
    if len(data) > max_bytes:
        raise ImageValidationError(
            f"{label} {index}: file exceeds the {max_bytes // (1024 * 1024)} MB limit"
        )
    if detect_image_type(data) != declared:
        raise ImageValidationError(
            f"{label} {index}: file contents do not match the declared {declared} type"
        )
    return ValidatedImage(
        original_filename=original,
        content_type=declared,
        size_bytes=len(data),
        data=data,
        stored_filename=f"{uuid.uuid4().hex}{CANONICAL_EXTENSION[declared]}",
    )
