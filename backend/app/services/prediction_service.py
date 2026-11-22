"""Builds prediction snapshots (availability, reliability, failure risk, anomaly)."""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.constants import RISK_CATEGORIES
from app.ml.features import STATUS_TO_NUM, build_inference_features
from app.ml.model_store import ModelUnavailableError, model_store
from app.models import Complaint, Facility, MaintenanceRecord, OperationalRecord, Prediction
from app.services.data_service import compute_quality
from app.services.reliability import ReliabilityResult, calculate_reliability
from app.utils.dates import utcnow

logger = logging.getLogger(__name__)

MAX_FORECAST_DAYS = 30


class PredictionError(Exception):
    status_code = 422


class FacilityNotFoundError(PredictionError):
    status_code = 404


class NoOperationalDataError(PredictionError):
    status_code = 422


class InsufficientDataError(PredictionError):
    status_code = 422


class ModelNotReadyError(PredictionError):
    status_code = 503


def risk_category(probability: float) -> str:
    for low, high, label in RISK_CATEGORIES:
        if low <= probability < high:
            return label
    return "Critical"


@dataclass
class FacilityContext:
    facility: Facility
    ops: list[OperationalRecord]
    maintenance: list[MaintenanceRecord]
    complaints: list[Complaint]
    last_record_date: date
    total_records: int
    records_last_30d: int
    days_since_last_record: int


@dataclass
class SnapshotDetails:
    availability_probability: float
    availability_probs: dict[str, float]
    failure_probability: float
    failure_probs: dict[str, float]
    reliability: ReliabilityResult
    quality: dict
    anomaly: dict
    contributing_factors: list[dict]
    anomaly_factors: list[dict] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    target_date: date | None = None
    availability_model: str = ""
    failure_model: str = ""


def get_facility(db: Session, facility_id: int) -> Facility:
    facility = db.get(Facility, facility_id)
    if facility is None:
        raise FacilityNotFoundError(f"Facility {facility_id} was not found")
    return facility


def collect_context(
    db: Session, facility: Facility, as_of: date | None = None, window_days: int = 130
) -> FacilityContext:
    last_recorded = (
        db.query(func.max(OperationalRecord.recorded_at))
        .filter(OperationalRecord.facility_id == facility.id)
        .scalar()
    )
    if last_recorded is None:
        raise NoOperationalDataError(
            f"Facility {facility.id} has no operational records; a prediction cannot be produced."
        )
    last_date = last_recorded.date()
    as_of = as_of or last_date

    window_start = datetime.combine(as_of - timedelta(days=window_days), datetime.min.time())
    window_end = datetime.combine(as_of + timedelta(days=1), datetime.min.time())

    ops = (
        db.query(OperationalRecord)
        .filter(
            OperationalRecord.facility_id == facility.id,
            OperationalRecord.recorded_at >= window_start,
            OperationalRecord.recorded_at < window_end,
        )
        .order_by(OperationalRecord.recorded_at.asc())
        .all()
    )
    maintenance = (
        db.query(MaintenanceRecord)
        .filter(
            MaintenanceRecord.facility_id == facility.id,
            MaintenanceRecord.maintenance_date >= as_of - timedelta(days=window_days),
            MaintenanceRecord.maintenance_date <= as_of,
        )
        .order_by(MaintenanceRecord.maintenance_date.asc())
        .all()
    )
    complaints = (
        db.query(Complaint)
        .filter(
            Complaint.facility_id == facility.id,
            Complaint.complaint_date >= as_of - timedelta(days=window_days),
            Complaint.complaint_date <= as_of,
        )
        .order_by(Complaint.complaint_date.asc())
        .all()
    )

    total_records = (
        db.query(func.count(OperationalRecord.id))
        .filter(OperationalRecord.facility_id == facility.id)
        .scalar()
        or 0
    )
    today = date.today()
    records_last_30 = (
        db.query(func.count(OperationalRecord.id))
        .filter(
            OperationalRecord.facility_id == facility.id,
            OperationalRecord.recorded_at >= datetime.combine(today - timedelta(days=30), datetime.min.time()),
        )
        .scalar()
        or 0
    )

    return FacilityContext(
        facility=facility,
        ops=ops,
        maintenance=maintenance,
        complaints=complaints,
        last_record_date=last_date,
        total_records=int(total_records),
        records_last_30d=int(records_last_30),
        days_since_last_record=max(0, (today - last_date).days),
    )


def _ops_feature_rows(records: list[OperationalRecord]) -> list[dict]:
    return [
        {
            "date": record.recorded_at.date(),
            "uptime_hours": record.uptime_hours,
            "downtime_hours": record.downtime_hours,
            "utilization_rate": record.utilization_rate,
            "operational_num": STATUS_TO_NUM.get(record.operational_status, 0.5),
        }
        for record in records
    ]


def _maintenance_feature_rows(records: list[MaintenanceRecord]) -> list[dict]:
    return [
        {
            "date": record.maintenance_date,
            "downtime_duration": record.downtime_duration,
            "is_completed": 1.0 if record.maintenance_status == "completed" else 0.0,
        }
        for record in records
    ]


def _complaint_feature_rows(records: list[Complaint]) -> list[dict]:
    return [
        {
            "date": record.complaint_date,
            "resolution_hours": record.resolution_time or 0.0,
            "is_resolved": 1.0 if record.resolution_status == "resolved" else 0.0,
        }
        for record in records
    ]


def _confidence(availability_probs: dict[str, float], failure_probs: dict[str, float], quality: float) -> float:
    agreement = (model_store.agreement(availability_probs) + model_store.agreement(failure_probs)) / 2.0
    confidence = 100.0 * (0.6 * agreement + 0.4 * (quality / 100.0))
    return round(max(0.0, min(99.0, confidence)), 2)


def build_snapshot(
    db: Session,
    facility: Facility,
    target_date: date | None = None,
    horizon_days: int = 7,
    persist: bool = False,
) -> tuple[Prediction, SnapshotDetails]:
    if not model_store.is_available():
        raise ModelNotReadyError(
            model_store.error or "Prediction models are not available. Run `python ml/train.py`."
        )

    requested_target = target_date
    last_date: date | None = None
    if target_date is not None:
        last_recorded = (
            db.query(func.max(OperationalRecord.recorded_at))
            .filter(OperationalRecord.facility_id == facility.id)
            .scalar()
        )
        if last_recorded is None:
            raise NoOperationalDataError(
                f"Facility {facility.id} has no operational records; a prediction cannot be produced."
            )
        last_date = last_recorded.date()
        if target_date <= last_date:
            raise PredictionError(
                f"target_date must be after the latest operational record ({last_date.isoformat()})"
            )
        if (target_date - last_date).days > MAX_FORECAST_DAYS:
            raise PredictionError(
                f"target_date must be within {MAX_FORECAST_DAYS} days of the latest record"
            )

    context = collect_context(
        db,
        facility,
        as_of=(requested_target - timedelta(days=1)) if requested_target else None,
    )

    target = requested_target or context.last_record_date + timedelta(days=1)
    if target <= context.last_record_date:
        raise PredictionError(
            f"Target date {target.isoformat()} is not after the latest record "
            f"({context.last_record_date.isoformat()})"
        )

    features, feature_info = build_inference_features(
        facility.facility_type,
        _ops_feature_rows(context.ops),
        _maintenance_feature_rows(context.maintenance),
        _complaint_feature_rows(context.complaints),
        context.last_record_date,
        target,
    )
    if not feature_info["sufficient_data"]:
        raise InsufficientDataError(
            "Fewer than 7 days of operational history are available; refusing to fabricate a prediction."
        )

    bundle = model_store.load()
    availability_probs = model_store.predict_availability(features)
    failure_probs = model_store.predict_failure(features)
    availability_model = bundle["availability"]["selected"]
    failure_model = bundle["failure"]["selected"]
    availability_p = availability_probs.get(availability_model, sum(availability_probs.values()) / len(availability_probs))
    failure_p = failure_probs.get(failure_model, sum(failure_probs.values()) / len(failure_probs))

    quality = compute_quality(
        context.records_last_30d, context.total_records, context.days_since_last_record
    )

    ops_30 = [r for r in context.ops if r.recorded_at.date() >= context.last_record_date - timedelta(days=30)]
    maint_90 = [m for m in context.maintenance if m.maintenance_date >= context.last_record_date - timedelta(days=90)]
    comp_90 = [c for c in context.complaints if c.complaint_date >= context.last_record_date - timedelta(days=90)]
    reliability = calculate_reliability(ops_30, maint_90, comp_90)

    anomaly = model_store.anomaly(features)
    factors = model_store.contributions(features, "failure", top_n=5)
    anomaly_factors = model_store.anomaly_contributions(features, top_n=4)
    confidence = _confidence(availability_probs, failure_probs, float(quality["data_quality_score"]))

    notes = [
        "Availability probability refers to a single-day horizon starting on the target date.",
        "Failure risk uses a fixed 7-day prediction horizon.",
        "Confidence blends agreement between the three candidate models with data quality.",
    ]
    if context.days_since_last_record > 3:
        notes.append(
            f"The latest operational record is {context.days_since_last_record} days old; "
            "freshness is reflected in the data quality score."
        )

    prediction = Prediction(
        facility_id=facility.id,
        prediction_timestamp=utcnow(),
        target_date=target,
        availability_probability=round(float(availability_p) * 100.0, 2),
        availability_class="available" if availability_p >= 0.5 else "unavailable",
        reliability_score=reliability.score,
        failure_probability=round(float(failure_p) * 100.0, 2),
        risk_category=risk_category(float(failure_p)),
        confidence_score=confidence,
        data_quality_score=float(quality["data_quality_score"]),
        data_freshness_days=float(context.days_since_last_record),
        anomaly_score=anomaly.get("score"),
        is_anomaly=anomaly.get("is_anomaly"),
        horizon_days=horizon_days,
        model_version=str(bundle.get("version", "unknown")),
        contributing_factors=factors,
        anomaly_factors=anomaly_factors,
    )

    if persist:
        db.add(prediction)
        db.commit()
        db.refresh(prediction)

    details = SnapshotDetails(
        availability_probability=float(availability_p) * 100.0,
        availability_probs={name: round(value * 100.0, 2) for name, value in availability_probs.items()},
        failure_probability=float(failure_p) * 100.0,
        failure_probs={name: round(value * 100.0, 2) for name, value in failure_probs.items()},
        reliability=reliability,
        quality=quality,
        anomaly=anomaly,
        contributing_factors=factors,
        anomaly_factors=anomaly_factors,
        notes=notes,
        target_date=target,
        availability_model=availability_model,
        failure_model=failure_model,
    )
    return prediction, details


def refresh_predictions(
    db: Session, facility_ids: list[int] | None = None, only_missing: bool = False
) -> int:
    """Generate snapshots in bulk (used by seeding and the admin refresh action)."""
    query = db.query(Facility)
    if facility_ids:
        query = query.filter(Facility.id.in_(facility_ids))
    facilities = query.order_by(Facility.id).all()

    existing: set[int] = set()
    if only_missing:
        existing = {
            facility_id
            for (facility_id,) in db.query(Prediction.facility_id).distinct()
        }

    created = 0
    for index, facility in enumerate(facilities, start=1):
        if facility.id in existing:
            continue
        try:
            prediction, _ = build_snapshot(db, facility, persist=False)
        except PredictionError as exc:
            logger.debug("Skipping facility %s: %s", facility.id, exc)
            continue
        db.add(prediction)
        created += 1
        if index % 50 == 0:
            db.commit()
    db.commit()
    return created
