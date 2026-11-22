"""Facility verification request and response schemas."""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class VerificationRequest(BaseModel):
    action: Literal["verify", "reject"]
    note: str | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def _reject_requires_note(self) -> "VerificationRequest":
        if self.note is not None:
            self.note = self.note.strip() or None
        if self.action == "reject" and not self.note:
            raise ValueError("A review note is required when rejecting a facility")
        return self


class VerificationEventRead(BaseModel):
    id: int
    facility_id: int
    admin_id: int
    admin_name: str | None = None
    action: str
    previous_status: str
    note: str | None = None
    created_at: datetime


class VerificationResult(BaseModel):
    facility_id: int
    facility_name: str
    verification_status: str
    data_origin: str
    verified_by: int | None = None
    verifier_name: str | None = None
    verified_at: datetime | None = None
    last_verified_at: datetime | None = None
    event: VerificationEventRead
