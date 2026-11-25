"""Facility image response schemas."""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class FacilityImageRead(BaseModel):
    id: int
    facility_id: int
    original_filename: str
    content_type: str
    size_bytes: int
    caption: str | None = None
    uploaded_by_id: int | None = None
    uploaded_by_name: str | None = None
    provenance_type: str | None = None
    source_url: str | None = None
    provider: str | None = None
    license_name: str | None = None
    license_url: str | None = None
    attribution: str | None = None
    sha256: str | None = None
    rights_confirmed_by: int | None = None
    rights_confirmed_by_name: str | None = None
    rights_confirmed_at: datetime | None = None
    approval_status: str = "approved"
    verified_facility_match: bool = False
    reviewed_by_id: int | None = None
    reviewed_by_name: str | None = None
    reviewed_at: datetime | None = None
    review_note: str | None = None
    facility_name: str | None = None
    created_at: datetime


class FacilityImageReview(BaseModel):
    decision: Literal["approved", "rejected"]
    verified_facility_match: bool = False
    note: str | None = Field(default=None, max_length=500)
