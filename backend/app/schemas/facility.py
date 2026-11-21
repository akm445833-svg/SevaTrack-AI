"""Pydantic schemas for facilities."""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.constants import FACILITY_TYPES


class PredictionSummary(BaseModel):
    availability_probability: float | None = None
    availability_class: str | None = None
    reliability_score: float | None = None
    failure_probability: float | None = None
    risk_category: str | None = None
    confidence_score: float | None = None
    data_quality_score: float | None = None
    prediction_timestamp: datetime | None = None
    model_version: str | None = None


class FacilityBase(BaseModel):
    facility_name: str = Field(min_length=2, max_length=200)
    facility_type: str
    state: str = Field(min_length=2, max_length=80)
    district: str = Field(min_length=2, max_length=120)
    city: str = Field(min_length=2, max_length=120)
    address: str = Field(default="", max_length=300)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    operating_hours: str = Field(default="24x7", max_length=80)
    total_capacity: int = Field(default=0, ge=0, le=1_000_000)

    @field_validator("facility_type")
    @classmethod
    def _valid_type(cls, value: str) -> str:
        if value not in FACILITY_TYPES:
            raise ValueError(f"facility_type must be one of: {', '.join(FACILITY_TYPES)}")
        return value

    @field_validator("facility_name", "state", "district", "city")
    @classmethod
    def _strip(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("field cannot be blank")
        return cleaned


class FacilityCreate(FacilityBase):
    pass


class FacilityUpdate(BaseModel):
    facility_name: str | None = Field(default=None, min_length=2, max_length=200)
    facility_type: str | None = None
    state: str | None = Field(default=None, min_length=2, max_length=80)
    district: str | None = Field(default=None, min_length=2, max_length=120)
    city: str | None = Field(default=None, min_length=2, max_length=120)
    address: str | None = Field(default=None, max_length=300)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    operating_hours: str | None = Field(default=None, max_length=80)
    total_capacity: int | None = Field(default=None, ge=0, le=1_000_000)

    @field_validator("facility_type")
    @classmethod
    def _valid_type(cls, value: str | None) -> str | None:
        if value is not None and value not in FACILITY_TYPES:
            raise ValueError(f"facility_type must be one of: {', '.join(FACILITY_TYPES)}")
        return value


class FacilityRead(FacilityBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    updated_at: datetime


class FacilityListItem(FacilityRead):
    latest_prediction: PredictionSummary | None = None


class FacilityDetail(FacilityListItem):
    operational_records: int = 0
    maintenance_records: int = 0
    complaints: int = 0
    predictions: int = 0
    last_recorded_at: datetime | None = None


class FacilityListResponse(BaseModel):
    items: list[FacilityListItem]
    total: int
    page: int
    page_size: int
    pages: int


class FacilityDeleteResponse(BaseModel):
    message: str
    facility_id: int
