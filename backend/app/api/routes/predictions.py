"""Prediction endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models import Facility, Prediction
from app.schemas.prediction import (
    AvailabilityRequest,
    AvailabilityResponse,
    FailureRiskRequest,
    FailureRiskResponse,
    PredictionHistoryResponse,
    PredictionRead,
    ReliabilityRequest,
    ReliabilityResponse,
)
from app.services.prediction_service import build_snapshot, get_facility

router = APIRouter(prefix="/predictions", tags=["Predictions"])


@router.post("/availability", response_model=AvailabilityResponse)
def predict_availability(
    payload: AvailabilityRequest, db: Session = Depends(get_db)
) -> AvailabilityResponse:
    facility = get_facility(db, payload.facility_id)
    prediction, details = build_snapshot(
        db, facility, target_date=payload.target_date, persist=True
    )
    return AvailabilityResponse(
        facility_id=facility.id,
        facility_name=facility.facility_name,
        target_date=details.target_date,
        availability_probability=round(details.availability_probability, 2),
        availability_class=prediction.availability_class or "unavailable",
        confidence_score=prediction.confidence_score or 0.0,
        data_quality_score=prediction.data_quality_score or 0.0,
        data_freshness_days=prediction.data_freshness_days or 0.0,
        model_probabilities=details.availability_probs,
        model_version=prediction.model_version,
        prediction_timestamp=prediction.prediction_timestamp,
        notes=details.notes,
    )


@router.post("/reliability", response_model=ReliabilityResponse)
def predict_reliability(
    payload: ReliabilityRequest, db: Session = Depends(get_db)
) -> ReliabilityResponse:
    facility = get_facility(db, payload.facility_id)
    prediction, details = build_snapshot(db, facility, persist=True)
    return ReliabilityResponse(
        facility_id=facility.id,
        facility_name=facility.facility_name,
        reliability_score=prediction.reliability_score or 0.0,
        components=details.reliability.components,
        weights=details.reliability.weights,
        data_sufficiency=details.reliability.data_sufficiency,
        prediction_timestamp=prediction.prediction_timestamp,
        notes=details.reliability.notes,
    )


@router.post("/failure-risk", response_model=FailureRiskResponse)
def predict_failure_risk(
    payload: FailureRiskRequest, db: Session = Depends(get_db)
) -> FailureRiskResponse:
    facility = get_facility(db, payload.facility_id)
    prediction, details = build_snapshot(
        db, facility, horizon_days=payload.horizon_days, persist=True
    )
    return FailureRiskResponse(
        facility_id=facility.id,
        facility_name=facility.facility_name,
        failure_probability=round(details.failure_probability, 2),
        risk_category=prediction.risk_category or "Low",
        horizon_days=prediction.horizon_days,
        contributing_factors=details.contributing_factors,
        anomaly_score=prediction.anomaly_score,
        is_anomaly=prediction.is_anomaly,
        anomaly_factors=details.anomaly_factors,
        confidence_score=prediction.confidence_score or 0.0,
        data_quality_score=prediction.data_quality_score or 0.0,
        model_probabilities=details.failure_probs,
        model_version=prediction.model_version,
        prediction_timestamp=prediction.prediction_timestamp,
        notes=details.notes,
    )


@router.get("/{facility_id}", response_model=PredictionHistoryResponse)
def prediction_history(
    facility_id: int, db: Session = Depends(get_db)
) -> PredictionHistoryResponse:
    facility = db.get(Facility, facility_id)
    if facility is None:
        raise HTTPException(status_code=404, detail=f"Facility {facility_id} was not found")

    history = (
        db.query(Prediction)
        .filter(Prediction.facility_id == facility_id)
        .order_by(Prediction.prediction_timestamp.desc(), Prediction.id.desc())
        .limit(30)
        .all()
    )
    latest = history[0] if history else None
    return PredictionHistoryResponse(
        facility_id=facility_id,
        latest=PredictionRead.model_validate(latest) if latest else None,
        history=[PredictionRead.model_validate(item) for item in history],
    )
