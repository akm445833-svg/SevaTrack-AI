"""Facility bulk-import preview and result schemas."""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class ImportRunRead(BaseModel):
    id: int
    data_source_id: int | None = None
    source_name: str | None = None
    kind: str
    status: str
    filename: str | None = None
    total_rows: int = 0
    accepted: int = 0
    duplicates: int = 0
    rejected: int = 0
    message: str | None = None
    issues: list[dict] = Field(default_factory=list)
    created_by_id: int | None = None
    created_by_name: str | None = None
    started_at: datetime
    finished_at: datetime | None = None
    created_at: datetime


class ImportHistorySummary(BaseModel):
    total: int
    by_status: dict[str, int] = Field(default_factory=dict)
    failures: int = 0
    partial: int = 0
    last_run_at: datetime | None = None
    last_run_status: str | None = None


class ImportHistoryResponse(BaseModel):
    summary: ImportHistorySummary
    items: list[ImportRunRead] = Field(default_factory=list)


class FacilityImportValues(BaseModel):
    facility_name: str
    facility_type: str
    state: str
    district: str
    city: str
    locality: str | None = None
    postal_code: str | None = None
    address: str
    latitude: float
    longitude: float
    operating_hours: str
    total_capacity: int
    source_name: str
    source_url: str | None = None


class FacilityImportRow(BaseModel):
    row_number: int
    status: Literal["valid", "duplicate", "error"]
    errors: list[str] = Field(default_factory=list)
    duplicate_of: int | None = None
    duplicate_of_name: str | None = None
    duplicate_reason: str | None = None
    values: FacilityImportValues | None = None


class ImportSummary(BaseModel):
    total: int
    accepted: int
    rejected: int
    duplicates: int


class FacilityImportPreview(BaseModel):
    filename: str
    format: Literal["csv", "json"]
    source_name: str | None = None
    source_url: str | None = None
    data_origin: str
    summary: ImportSummary
    rows: list[FacilityImportRow]


class FacilityImportIssue(BaseModel):
    row_number: int
    status: Literal["duplicate", "rejected"]
    errors: list[str] = Field(default_factory=list)
    duplicate_of: int | None = None
    duplicate_of_name: str | None = None
    duplicate_reason: str | None = None
    facility_name: str | None = None


class FacilityImportResult(BaseModel):
    filename: str
    format: Literal["csv", "json"]
    source_name: str | None = None
    source_url: str | None = None
    data_origin: str
    summary: ImportSummary
    created_ids: list[int] = Field(default_factory=list)
    issues: list[FacilityImportIssue] = Field(default_factory=list)
