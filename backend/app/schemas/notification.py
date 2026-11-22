"""Schemas for in-app notifications."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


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
