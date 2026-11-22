"""Facility bulk-import preview and result schemas."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class FacilityImportValues(BaseModel):
    facility_name: str
    facility_type: str
    state: str
    district: str
    city: str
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
