"""Pydantic schemas for predictions."""
from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class AvailabilityRequest(BaseModel):
    facility_id: int = Field(gt=0)
    target_date: date | None = Field(
        default=None,
        description="Day to forecast. Must be the day after the latest operational record.",
    )


class ReliabilityRequest(BaseModel):
    facility_id: int = Field(gt=0)


class FailureRiskRequest(BaseModel):
    facility_id: int = Field(gt=0)
    horizon_days: int = Field(default=7, ge=7, le=7, description="Fixed 7-day model horizon")


class AvailabilityResponse(BaseModel):
    facility_id: int
    facility_name: str
    target_date: date
    availability_probability: float
    availability_class: str
    confidence_score: float
    data_quality_score: float
    data_freshness_days: float
    model_probabilities: dict[str, float]
    model_version: str
    prediction_timestamp: datetime
    notes: list[str] = []


class ReliabilityResponse(BaseModel):
    facility_id: int
    facility_name: str
    reliability_score: float
    components: dict[str, float | None]
    weights: dict[str, float]
    data_sufficiency: str
    prediction_timestamp: datetime
    notes: list[str] = []


class ContributingFactor(BaseModel):
    feature: str
    label: str
    value: float
    average: float
    direction: str
    influence: float


class FailureRiskResponse(BaseModel):
    facility_id: int
    facility_name: str
    failure_probability: float
    risk_category: str
    horizon_days: int
    contributing_factors: list[ContributingFactor]
    anomaly_score: float | None = None
    is_anomaly: bool | None = None
    anomaly_factors: list[ContributingFactor] = []
    confidence_score: float
    data_quality_score: float
    model_probabilities: dict[str, float]
    model_version: str
    prediction_timestamp: datetime
    notes: list[str] = []


class PredictionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    facility_id: int
    prediction_timestamp: datetime
    target_date: date | None
    availability_probability: float | None
    availability_class: str | None
    reliability_score: float | None
    failure_probability: float | None
    risk_category: str | None
    confidence_score: float | None
    data_quality_score: float | None
    data_freshness_days: float | None
    anomaly_score: float | None
    is_anomaly: bool | None
    horizon_days: int
    model_version: str
    contributing_factors: list[dict[str, Any]] | None = None
    anomaly_factors: list[dict[str, Any]] | None = None


class PredictionHistoryResponse(BaseModel):
    facility_id: int
    latest: PredictionRead | None
    history: list[PredictionRead]
