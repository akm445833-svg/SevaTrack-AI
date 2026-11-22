"""Citizen complaint submission, tracking and administrator workflow schemas."""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field, field_validator, model_validator

from app.core.constants import (
    CITIZEN_COMPLAINT_CATEGORIES,
    COMPLAINT_PRIORITIES,
    COMPLAINT_STATUSES,
)


class ComplaintAttachmentRead(BaseModel):
    id: int
    original_filename: str
    content_type: str
    size_bytes: int
    created_at: datetime


class ComplaintFacilityBrief(BaseModel):
    id: int
    facility_name: str
    facility_type: str
    state: str
    district: str
    city: str


class ComplaintEventRead(BaseModel):
    id: int
    actor_id: int | None = None
    actor_name: str | None = None
    actor_role: str
    action: str
    previous_status: str | None = None
    new_status: str | None = None
    note: str | None = None
    created_at: datetime


class CitizenComplaintListItem(BaseModel):
    id: int
    reference_id: str
    facility_id: int
    facility_name: str
    category: str
    status: str
    priority: str | None = None
    assigned_admin_name: str | None = None
    attachment_count: int = 0
    admin_response: str | None = None
    last_status_at: datetime
    created_at: datetime
    updated_at: datetime


class CitizenComplaintDetail(CitizenComplaintListItem):
    description: str
    location_details: str | None = None
    citizen_id: int
    citizen_name: str
    facility: ComplaintFacilityBrief
    decision_reason: str | None = None
    resolution_details: str | None = None
    attachments: list[ComplaintAttachmentRead] = Field(default_factory=list)
    status_history: list[ComplaintEventRead] = Field(default_factory=list)
    available_transitions: list[str] = Field(default_factory=list)


class CitizenComplaintListResponse(BaseModel):
    items: list[CitizenComplaintListItem]
    total: int
    page: int
    page_size: int
    pages: int


class AdminComplaintListItem(CitizenComplaintListItem):
    citizen_id: int
    citizen_name: str
    citizen_email: str
    assigned_admin_id: int | None = None


class AdminComplaintDetail(CitizenComplaintDetail):
    citizen_email: str
    assigned_admin_id: int | None = None


class AdminComplaintListResponse(BaseModel):
    items: list[AdminComplaintListItem]
    total: int
    page: int
    page_size: int
    pages: int


class ComplaintDecisionRequest(BaseModel):
    """Administrator workflow update. All fields are optional but at least one is required."""

    status: str | None = None
    priority: str | None = None
    assigned_admin_id: int | None = Field(default=None, ge=1)
    decision_reason: str | None = Field(default=None, max_length=1000)
    resolution_details: str | None = Field(default=None, max_length=4000)
    note: str | None = Field(default=None, max_length=1000)

    @field_validator("decision_reason", "resolution_details", "note")
    @classmethod
    def _strip_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @model_validator(mode="after")
    def _validate_values(self) -> "ComplaintDecisionRequest":
        if self.status is not None and self.status not in COMPLAINT_STATUSES:
            raise ValueError(f"status must be one of: {', '.join(COMPLAINT_STATUSES)}")
        if self.priority is not None and self.priority not in COMPLAINT_PRIORITIES:
            raise ValueError(f"priority must be one of: {', '.join(COMPLAINT_PRIORITIES)}")
        if not any(
            value is not None
            for value in (
                self.status,
                self.priority,
                self.assigned_admin_id,
                self.decision_reason,
                self.resolution_details,
                self.note,
            )
        ):
            raise ValueError("Provide at least one workflow change")
        return self


class ComplaintMeta(BaseModel):
    categories: list[str]
    statuses: list[str]
    priorities: list[str]
    status_transitions: dict[str, list[str]]
    max_attachments: int
    max_attachment_bytes: int
    rate_limit_per_hour: int
    rate_limit_per_day: int


class AdminComplaintMeta(BaseModel):
    categories: list[str]
    statuses: list[str]
    priorities: list[str]
    status_transitions: dict[str, list[str]]
    administrators: list[dict]
    counts: dict[str, int]
    total: int


def valid_categories() -> list[str]:
    return list(CITIZEN_COMPLAINT_CATEGORIES)
