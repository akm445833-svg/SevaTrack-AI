"""Pydantic schemas for facilities."""
from __future__ import annotations

from datetime import datetime
import re
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.constants import FACILITY_TYPES
from app.schemas.verification import VerificationEventRead


def _clean_source_name(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned or None


def _clean_source_url(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    parsed = urlparse(cleaned)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("source_url must be a valid http(s) URL")
    return cleaned


class SourceFields(BaseModel):
    source_name: str | None = Field(default=None, max_length=200)
    source_url: str | None = Field(default=None, max_length=500)

    @field_validator("source_name")
    @classmethod
    def _strip_source_name(cls, value: str | None) -> str | None:
        return _clean_source_name(value)

    @field_validator("source_url")
    @classmethod
    def _validate_source_url(cls, value: str | None) -> str | None:
        return _clean_source_url(value)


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


class FacilityBase(SourceFields):
    facility_name: str = Field(min_length=2, max_length=200)
    facility_type: str
    state: str = Field(min_length=2, max_length=80)
    district: str = Field(min_length=2, max_length=120)
    city: str = Field(min_length=2, max_length=120)
    locality: str | None = Field(default=None, max_length=120)
    postal_code: str | None = Field(default=None, max_length=12)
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

    @field_validator("locality", "postal_code")
    @classmethod
    def _strip_optional_location(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @field_validator("postal_code")
    @classmethod
    def _validate_postal_code(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if not re.fullmatch(r"[1-9][0-9]{5}", value):
            raise ValueError(
                "postal_code must be a 6-digit Indian PIN supplied by the source"
            )
        return value


class FacilityCreate(FacilityBase):
    pass


class FacilityUpdate(SourceFields):
    facility_name: str | None = Field(default=None, min_length=2, max_length=200)
    facility_type: str | None = None
    state: str | None = Field(default=None, min_length=2, max_length=80)
    district: str | None = Field(default=None, min_length=2, max_length=120)
    city: str | None = Field(default=None, min_length=2, max_length=120)
    locality: str | None = Field(default=None, max_length=120)
    postal_code: str | None = Field(default=None, max_length=12)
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

    @field_validator("locality", "postal_code")
    @classmethod
    def _strip_optional_location(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @field_validator("postal_code")
    @classmethod
    def _validate_postal_code(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if not re.fullmatch(r"[1-9][0-9]{5}", value):
            raise ValueError(
                "postal_code must be a 6-digit Indian PIN supplied by the source"
            )
        return value


class FacilityRead(FacilityBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    verification_status: str = "unverified"
    data_origin: str = "other"
    data_source_id: int | None = None
    data_source_name: str | None = None
    data_source_provider: str | None = None
    external_id: str | None = None
    last_synced_at: datetime | None = None
    service_domain: str | None = None
    contact_phone: str | None = None
    contact_email: str | None = None
    contact_website: str | None = None
    verified_by: int | None = None
    verifier_name: str | None = None
    verified_at: datetime | None = None
    last_verified_at: datetime | None = None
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
    verification_history: list[VerificationEventRead] = Field(default_factory=list)


class FacilityListResponse(BaseModel):
    items: list[FacilityListItem]
    total: int
    page: int
    page_size: int
    pages: int


class NearbyFacility(FacilityListItem):
    distance_km: float = Field(ge=0)


class FacilityDeleteResponse(BaseModel):
    message: str
    facility_id: int
