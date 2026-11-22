"""Data quality and statistics schemas."""
from __future__ import annotations

from datetime import date

from pydantic import BaseModel


class FacilityQuality(BaseModel):
    facility_id: int
    facility_name: str
    facility_type: str
    state: str
    data_origin: str
    verification_status: str
    completeness: float
    freshness: float
    volume: float
    data_quality_score: float
    records_last_30d: int
    total_records: int
    last_record_date: date | None
    days_since_last_record: int | None
    data_status: str


class DataQualityResponse(BaseModel):
    average_quality: float
    facilities: list[FacilityQuality]
    counts: dict[str, int]
    disclaimer: str


class DataStatistics(BaseModel):
    facilities: int
    states: int
    districts: int
    facility_types: int
    operational_records: int
    maintenance_records: int
    complaints: int
    synthetic_records: int
    total_records: int
    synthetic_ratio: float
    synthetic_facilities: int
    verified_facilities: int
    verification_counts: dict[str, int]
    data_origin_counts: dict[str, int]
    coverage_start: date | None
    coverage_end: date | None
    facilities_by_state: list[dict[str, object]]
    records_by_type: list[dict[str, object]]
    disclaimer: str
