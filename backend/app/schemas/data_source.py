"""Data-source registry request and response schemas."""
from __future__ import annotations

from datetime import datetime
from typing import Literal
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, field_validator

DataSourceKind = Literal["open_data", "authorized_feed"]
DataSourceType = Literal[
    "openstreetmap",
    "gtfs",
    "open_government",
    "authorized_api",
    "manual_entry",
    "citizen_reports",
]


def _optional_url(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    parsed = urlparse(cleaned)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("must be a valid http(s) URL")
    return cleaned


class DataSourceBase(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    kind: DataSourceKind = "open_data"
    provider: str = Field(default="", max_length=120)
    source_type: DataSourceType | None = None
    homepage_url: str | None = Field(default=None, max_length=500)
    api_endpoint: str | None = Field(default=None, max_length=500)
    terms_url: str | None = Field(default=None, max_length=500)
    terms_notes: str | None = Field(default=None, max_length=500)
    license_name: str | None = Field(default=None, max_length=120)
    license_url: str | None = Field(default=None, max_length=500)
    attribution: str | None = Field(default=None, max_length=300)
    is_authorized: bool = False
    authorization_notes: str | None = Field(default=None, max_length=500)

    @field_validator("name", "provider")
    @classmethod
    def _strip(cls, value: str) -> str:
        return value.strip()

    @field_validator("homepage_url", "api_endpoint", "terms_url", "license_url")
    @classmethod
    def _urls(cls, value: str | None) -> str | None:
        return _optional_url(value)

    @field_validator("license_name", "attribution", "authorization_notes", "terms_notes")
    @classmethod
    def _strip_optional(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class DataSourceCreate(DataSourceBase):
    pass


class DataSourceUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=150)
    kind: DataSourceKind | None = None
    provider: str | None = Field(default=None, max_length=120)
    source_type: DataSourceType | None = None
    homepage_url: str | None = Field(default=None, max_length=500)
    api_endpoint: str | None = Field(default=None, max_length=500)
    terms_url: str | None = Field(default=None, max_length=500)
    terms_notes: str | None = Field(default=None, max_length=500)
    license_name: str | None = Field(default=None, max_length=120)
    license_url: str | None = Field(default=None, max_length=500)
    attribution: str | None = Field(default=None, max_length=300)
    is_authorized: bool | None = None
    authorization_notes: str | None = Field(default=None, max_length=500)

    @field_validator("name", "provider")
    @classmethod
    def _strip(cls, value: str | None) -> str | None:
        return value.strip() if value is not None else None

    @field_validator("homepage_url", "api_endpoint", "terms_url", "license_url")
    @classmethod
    def _urls(cls, value: str | None) -> str | None:
        return _optional_url(value)

    @field_validator("license_name", "attribution", "authorization_notes", "terms_notes")
    @classmethod
    def _strip_optional(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class DataSourceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    kind: str
    provider: str
    source_type: str | None = None
    homepage_url: str | None = None
    api_endpoint: str | None = None
    terms_url: str | None = None
    terms_notes: str | None = None
    license_name: str | None = None
    license_url: str | None = None
    attribution: str | None = None
    is_authorized: bool = False
    authorization_notes: str | None = None
    last_sync_at: datetime | None = None
    last_sync_status: str | None = None
    last_sync_message: str | None = None
    last_sync_count: int | None = None
    created_by_id: int | None = None
    created_by_name: str | None = None
    updated_by_id: int | None = None
    updated_by_name: str | None = None
    facility_count: int = 0
    transport_count: int = 0
    record_count: int = 0
    city_coverage: list[str] = Field(default_factory=list)
    category_counts: dict[str, int] = Field(default_factory=dict)
    verified_count: int = 0
    unverified_count: int = 0
    created_at: datetime
    updated_at: datetime


class DataSourceDeleteResponse(BaseModel):
    message: str
    data_source_id: int
    detached_facilities: int = 0
