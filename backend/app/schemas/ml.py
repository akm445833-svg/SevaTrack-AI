"""Schemas for the model lifecycle and monitoring endpoints."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class DatasetSummary(BaseModel):
    dataset_version: str | None = None
    sha256: str | None = None
    generated_at: str | None = None
    date_range: list[str] | None = None
    facilities: int | None = None
    rows: dict[str, int] | None = None
    synthetic_ratio: float | None = None


class MetricsSummary(BaseModel):
    selected: str
    roc_auc: float | None = None
    brier_score: float | None = None
    ece: float | None = None
    mae: float | None = None
    rmse: float | None = None
    positive_rate: float | None = None


class PredictionCoverage(BaseModel):
    total_predictions: int
    facilities_covered: int
    total_facilities: int
    coverage_ratio: float
    last_prediction_at: datetime | None = None
    stale_predictions: int
    stale_after_days: int


class MLStatusResponse(BaseModel):
    model_version: str
    registry_status: str
    trained_at: datetime | None = None
    age_days: float | None = None
    staleness_days: int
    is_stale: bool
    dataset: DatasetSummary | None = None
    availability: MetricsSummary | None = None
    failure: MetricsSummary | None = None
    anomaly: dict[str, Any] | None = None
    monitoring: PredictionCoverage


class ModelRegistryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    version: str
    status: str
    trained_at: datetime | None
    dataset_version: str | None
    dataset_sha256: str | None
    artifact_path: str
    notes: str | None
    created_at: datetime
    approved_by_id: int | None
    approved_at: datetime | None
    activated_at: datetime | None
    is_active: bool


class ModelRegistryList(BaseModel):
    items: list[ModelRegistryRead]


class RegisterCandidateRequest(BaseModel):
    version: str | None = Field(
        default=None,
        description="Candidate directory name. Defaults to the most recently written candidate.",
    )


class RegistryDecisionRequest(BaseModel):
    notes: str | None = Field(default=None, max_length=500)
