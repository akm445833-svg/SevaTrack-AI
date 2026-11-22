"""Facility image response schemas."""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class FacilityImageRead(BaseModel):
    id: int
    facility_id: int
    original_filename: str
    content_type: str
    size_bytes: int
    caption: str | None = None
    uploaded_by_id: int | None = None
    uploaded_by_name: str | None = None
    created_at: datetime
