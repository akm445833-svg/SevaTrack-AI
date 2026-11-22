"""Schemas for in-app and email notifications."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class NotificationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    category: str
    event: str
    title: str
    message: str
    link: str | None
    payload: dict[str, Any] | None
    is_read: bool
    created_at: datetime
    read_at: datetime | None


class NotificationListResponse(BaseModel):
    items: list[NotificationRead]
    total: int
    page: int
    page_size: int
    pages: int
    unread: int


class NotificationUnreadCount(BaseModel):
    unread: int


class NotificationMarkAllResult(BaseModel):
    updated: int
    unread: int


class NotificationPreferenceRead(BaseModel):
    in_app_enabled: bool
    email_enabled: bool
    muted_categories: list[str]
    categories: list[str]
    email_available: bool
    email_verified: bool
    message: str


class NotificationPreferenceUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    in_app_enabled: bool | None = None
    email_enabled: bool | None = None
    muted_categories: list[str] | None = Field(default=None, max_length=20)


class FacilityWatchRead(BaseModel):
    facility_id: int
    facility_name: str
    facility_type: str
    city: str
    state: str
    verification_status: str
    data_origin: str
    created_at: datetime


class FacilityWatchResult(BaseModel):
    facility_id: int
    watching: bool
    message: str


class EmailOutboxItem(BaseModel):
    id: int
    recipient_email: str
    subject: str
    status: str
    attempts: int
    max_attempts: int
    last_error: str | None
    next_attempt_at: datetime | None
    sent_at: datetime | None
    created_at: datetime


class EmailProviderStatus(BaseModel):
    provider: str
    configured: bool
    from_email: str | None
    from_name: str | None
    delivery: str
    message: str


class EmailOutboxCounts(BaseModel):
    pending: int
    sent: int
    failed: int
    total: int


class EmailOutboxSummary(BaseModel):
    email: EmailProviderStatus
    counts: EmailOutboxCounts
    recent: list[EmailOutboxItem]


class EmailDeliveryResult(BaseModel):
    configured: bool
    processed: int
    sent: int
    failed: int
    retrying: int
    requeued: int = 0
    message: str


class EmailRetryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ids: list[int] | None = None
