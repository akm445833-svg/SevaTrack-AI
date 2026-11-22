"""Dashboard and analytics response schemas."""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class CategoryCount(BaseModel):
    facility_type: str
    count: int


class RecentPrediction(BaseModel):
    facility_id: int
    facility_name: str
    facility_type: str
    state: str
    availability_probability: float | None
    reliability_score: float | None
    failure_probability: float | None
    risk_category: str | None
    prediction_timestamp: datetime


class DashboardSummary(BaseModel):
    total_facilities: int
    predicted_available: int
    high_risk_facilities: int
    average_reliability: float | None
    average_availability: float | None
    predictions_count: int
    facilities_with_predictions: int
    category_distribution: list[CategoryCount]
    recent_predictions: list[RecentPrediction]
    last_updated: datetime | None
    disclaimer: str


class DistributionBucket(BaseModel):
    label: str
    count: int


class CategoryComparison(BaseModel):
    facility_type: str
    facilities: int
    avg_availability: float | None
    avg_reliability: float | None
    avg_failure: float | None
    high_risk: int


class StateSummary(BaseModel):
    state: str
    facilities: int
    avg_reliability: float | None
    high_risk: int


class ModelScore(BaseModel):
    model: str
    roc_auc: float
    accuracy: float
    precision: float
    recall: float
    f1: float
    brier_score: float
    log_loss: float | None = None
    ece: float | None = None
    mae: float | None = None
    rmse: float | None = None


class FeatureImportance(BaseModel):
    feature: str
    importance: float


class ModelPerformance(BaseModel):
    version: str
    trained_at: str | None
    selected: str
    calibrated: bool = False
    scores: list[ModelScore]
    baselines: list[ModelScore] = []
    top_features: list[FeatureImportance]
    training: dict[str, object]


class TrendPoint(BaseModel):
    date: str
    avg_availability: float | None
    avg_reliability: float | None
    avg_failure: float | None
    predictions: int


class AnalyticsResponse(BaseModel):
    availability_distribution: list[DistributionBucket]
    reliability_distribution: list[DistributionBucket]
    risk_distribution: list[DistributionBucket]
    confidence_distribution: list[DistributionBucket]
    category_comparison: list[CategoryComparison]
    state_summary: list[StateSummary]
    availability_model: ModelPerformance | None
    failure_model: ModelPerformance | None
    prediction_trend: list[TrendPoint]
    disclaimer: str


class RiskItem(BaseModel):
    facility_id: int
    facility_name: str
    facility_type: str
    state: str
    district: str
    failure_probability: float | None
    risk_category: str | None
    availability_probability: float | None
    reliability_score: float | None
    confidence_score: float | None
    data_quality_score: float | None
    anomaly_score: float | None
    is_anomaly: bool | None
    prediction_timestamp: datetime
