"""Aggregations that power the dashboards."""
from __future__ import annotations

from datetime import datetime, timedelta
from statistics import mean

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.constants import COMPLAINT_STATUSES, COMPLAINT_TERMINAL_STATUSES
from app.ml.model_store import model_store
from app.models import (
    CitizenComplaint,
    Facility,
    FacilityVerificationEvent,
    MaintenanceRecord,
    OperationalRecord,
    Prediction,
)
from app.services.data_service import DISCLAIMER
from app.utils.dates import utcnow


def latest_prediction_subquery(db: Session):
    return (
        db.query(
            Prediction.facility_id.label("facility_id"),
            func.max(Prediction.id).label("prediction_id"),
        )
        .group_by(Prediction.facility_id)
        .subquery()
    )


def latest_prediction_rows(db: Session) -> list[tuple[Prediction, Facility]]:
    latest = latest_prediction_subquery(db)
    return (
        db.query(Prediction, Facility)
        .join(latest, Prediction.id == latest.c.prediction_id)
        .join(Facility, Facility.id == Prediction.facility_id)
        .all()
    )


def _avg(values: list[float | None]) -> float | None:
    clean = [value for value in values if value is not None]
    return round(mean(clean), 2) if clean else None


def _bucket_counts(values: list[float], buckets: list[tuple[float, float, str]]) -> list[dict]:
    result = []
    for low, high, label in buckets:
        count = sum(1 for value in values if low <= value < high)
        result.append({"label": label, "count": count})
    return result


def build_summary(db: Session) -> dict:
    total_facilities = db.query(func.count(Facility.id)).scalar() or 0
    rows = latest_prediction_rows(db)

    availabilities = [p.availability_probability for p, _ in rows if p.availability_probability is not None]
    reliabilities = [p.reliability_score for p, _ in rows if p.reliability_score is not None]
    failures = [p.failure_probability for p, _ in rows if p.failure_probability is not None]

    category_rows = (
        db.query(Facility.facility_type, func.count(Facility.id))
        .group_by(Facility.facility_type)
        .order_by(func.count(Facility.id).desc())
        .all()
    )

    recent = sorted(
        rows,
        key=lambda item: (item[0].prediction_timestamp or datetime.min, item[0].id),
        reverse=True,
    )[:8]

    predictions_count = db.query(func.count(Prediction.id)).scalar() or 0
    latest_timestamp = max((p.prediction_timestamp for p, _ in rows if p.prediction_timestamp), default=None)

    return {
        "total_facilities": int(total_facilities),
        "predicted_available": sum(1 for value in availabilities if value >= 50.0),
        "high_risk_facilities": sum(1 for value in failures if value >= 50.0),
        "average_reliability": _avg(reliabilities),
        "average_availability": _avg(availabilities),
        "predictions_count": int(predictions_count),
        "facilities_with_predictions": len(rows),
        "category_distribution": [
            {"facility_type": ftype, "count": int(count)} for ftype, count in category_rows
        ],
        "recent_predictions": [
            {
                "facility_id": facility.id,
                "facility_name": facility.facility_name,
                "facility_type": facility.facility_type,
                "state": facility.state,
                "availability_probability": prediction.availability_probability,
                "reliability_score": prediction.reliability_score,
                "failure_probability": prediction.failure_probability,
                "risk_category": prediction.risk_category,
                "prediction_timestamp": prediction.prediction_timestamp,
            }
            for prediction, facility in recent
        ],
        "last_updated": latest_timestamp,
        "disclaimer": DISCLAIMER,
    }


def _model_performance(metrics: dict | None, target: str) -> dict | None:
    if not metrics or target not in metrics:
        return None
    section = metrics[target]
    importance = section.get("feature_importance", {})
    top_features = sorted(importance.items(), key=lambda item: item[1], reverse=True)[:8]
    selected = section.get("selected", "unknown")
    scores = [
        {"model": name, **model_scores}
        for name, model_scores in section.get("models", {}).items()
    ]
    # The served probabilities may be calibrated, so the selected row reports the
    # calibrated hold-out metrics rather than its raw candidate scores.
    selected_metrics = section.get("selected_metrics")
    if selected_metrics:
        for row in scores:
            if row["model"] == selected:
                row.update(selected_metrics)
    return {
        "version": metrics.get("version", "unknown"),
        "trained_at": metrics.get("trained_at"),
        "selected": selected,
        "calibrated": bool(section.get("calibrated")),
        "scores": scores,
        "baselines": [
            {"model": name, **model_scores}
            for name, model_scores in section.get("baselines", {}).items()
        ],
        "top_features": [{"feature": name, "importance": round(value, 4)} for name, value in top_features],
        "training": metrics.get("training", {}),
    }


def build_analytics(db: Session) -> dict:
    rows = latest_prediction_rows(db)
    availabilities = [p.availability_probability for p, _ in rows if p.availability_probability is not None]
    reliabilities = [p.reliability_score for p, _ in rows if p.reliability_score is not None]
    failures = [p.failure_probability for p, _ in rows if p.failure_probability is not None]
    confidences = [p.confidence_score for p, _ in rows if p.confidence_score is not None]

    risk_counter = {"Low": 0, "Moderate": 0, "High": 0, "Critical": 0}
    for prediction, _ in rows:
        if prediction.risk_category in risk_counter:
            risk_counter[prediction.risk_category] += 1

    category_groups: dict[str, list[tuple[Prediction, Facility]]] = {}
    state_groups: dict[str, list[tuple[Prediction, Facility]]] = {}
    for prediction, facility in rows:
        category_groups.setdefault(facility.facility_type, []).append((prediction, facility))
        state_groups.setdefault(facility.state, []).append((prediction, facility))

    category_comparison = []
    for ftype, items in category_groups.items():
        category_comparison.append(
            {
                "facility_type": ftype,
                "facilities": len(items),
                "avg_availability": _avg([p.availability_probability for p, _ in items]),
                "avg_reliability": _avg([p.reliability_score for p, _ in items]),
                "avg_failure": _avg([p.failure_probability for p, _ in items]),
                "high_risk": sum(1 for p, _ in items if (p.failure_probability or 0) >= 50.0),
            }
        )
    category_comparison.sort(key=lambda row: row["facilities"], reverse=True)

    state_summary = []
    for state, items in state_groups.items():
        state_summary.append(
            {
                "state": state,
                "facilities": len(items),
                "avg_reliability": _avg([p.reliability_score for p, _ in items]),
                "high_risk": sum(1 for p, _ in items if (p.failure_probability or 0) >= 50.0),
            }
        )
    state_summary.sort(key=lambda row: row["facilities"], reverse=True)

    trend_rows = (
        db.query(
            func.date(Prediction.prediction_timestamp).label("day"),
            func.avg(Prediction.availability_probability),
            func.avg(Prediction.reliability_score),
            func.avg(Prediction.failure_probability),
            func.count(Prediction.id),
        )
        .group_by(func.date(Prediction.prediction_timestamp))
        .order_by(func.date(Prediction.prediction_timestamp))
        .limit(45)
        .all()
    )
    trend = [
        {
            "date": str(day),
            "avg_availability": round(float(avail) if avail is not None else 0.0, 2),
            "avg_reliability": round(float(rel) if rel is not None else 0.0, 2),
            "avg_failure": round(float(fail) if fail is not None else 0.0, 2),
            "predictions": int(count),
        }
        for day, avail, rel, fail, count in trend_rows
    ]

    metrics = model_store.metrics()
    return {
        "availability_distribution": _bucket_counts(
            availabilities,
            [(0, 20, "0-20"), (20, 40, "20-40"), (40, 60, "40-60"), (60, 80, "60-80"), (80, 100.01, "80-100")],
        ),
        "reliability_distribution": _bucket_counts(
            reliabilities,
            [(0, 20, "0-20"), (20, 40, "20-40"), (40, 60, "40-60"), (60, 80, "60-80"), (80, 100.01, "80-100")],
        ),
        "risk_distribution": [
            {"label": label, "count": count} for label, count in risk_counter.items()
        ],
        "confidence_distribution": _bucket_counts(
            confidences,
            [(0, 25, "0-25"), (25, 50, "25-50"), (50, 75, "50-75"), (75, 100.01, "75-100")],
        ),
        "category_comparison": category_comparison,
        "state_summary": state_summary,
        "availability_model": _model_performance(metrics, "availability"),
        "failure_model": _model_performance(metrics, "failure"),
        "prediction_trend": trend,
        "disclaimer": DISCLAIMER,
    }


def build_risk_list(db: Session, limit: int = 50, risk: str | None = None) -> list[dict]:
    latest = latest_prediction_subquery(db)
    query = (
        db.query(Prediction, Facility)
        .join(Facility, Facility.id == Prediction.facility_id)
        .join(latest, Prediction.id == latest.c.prediction_id)
    )
    if risk:
        query = query.filter(Prediction.risk_category == risk)
    query = query.order_by(Prediction.failure_probability.desc().nulls_last()).limit(limit)

    return [
        {
            "facility_id": facility.id,
            "facility_name": facility.facility_name,
            "facility_type": facility.facility_type,
            "state": facility.state,
            "district": facility.district,
            "failure_probability": prediction.failure_probability,
            "risk_category": prediction.risk_category,
            "availability_probability": prediction.availability_probability,
            "reliability_score": prediction.reliability_score,
            "confidence_score": prediction.confidence_score,
            "data_quality_score": prediction.data_quality_score,
            "anomaly_score": prediction.anomaly_score,
            "is_anomaly": prediction.is_anomaly,
            "prediction_timestamp": prediction.prediction_timestamp,
        }
        for prediction, facility in query.all()
    ]


def build_operations_summary(db: Session) -> dict:
    """Consolidated admin operations view: complaints, maintenance, verification,
    data freshness and the latest prediction risk mix."""
    now = utcnow()
    today = now.date()

    active_statuses = [
        status
        for status in COMPLAINT_STATUSES
        if status not in COMPLAINT_TERMINAL_STATUSES
    ]
    pending_filter = CitizenComplaint.status.in_(active_statuses)
    pending_count = db.query(func.count(CitizenComplaint.id)).filter(pending_filter).scalar() or 0
    unassigned_count = (
        db.query(func.count(CitizenComplaint.id))
        .filter(pending_filter, CitizenComplaint.assigned_admin_id.is_(None))
        .scalar()
        or 0
    )
    oldest_pending = (
        db.query(func.min(CitizenComplaint.created_at)).filter(pending_filter).scalar()
    )
    pending_over_week = (
        db.query(func.count(CitizenComplaint.id))
        .filter(pending_filter, CitizenComplaint.created_at <= now - timedelta(days=7))
        .scalar()
        or 0
    )
    status_rows = (
        db.query(CitizenComplaint.status, func.count(CitizenComplaint.id))
        .group_by(CitizenComplaint.status)
        .all()
    )

    maintenance_cutoff = today - timedelta(days=30)
    recent_maintenance = (
        db.query(MaintenanceRecord, Facility.facility_name)
        .join(Facility, Facility.id == MaintenanceRecord.facility_id)
        .filter(MaintenanceRecord.maintenance_date >= maintenance_cutoff)
        .order_by(MaintenanceRecord.maintenance_date.desc(), MaintenanceRecord.id.desc())
        .all()
    )
    maintenance_status_counts: dict[str, int] = {}
    maintenance_type_counts: dict[str, int] = {}
    for record, _ in recent_maintenance:
        maintenance_status_counts[record.maintenance_status] = (
            maintenance_status_counts.get(record.maintenance_status, 0) + 1
        )
        maintenance_type_counts[record.maintenance_type] = (
            maintenance_type_counts.get(record.maintenance_type, 0) + 1
        )
    upcoming_scheduled = sum(
        1
        for record, _ in recent_maintenance
        if record.maintenance_status == "scheduled" and record.maintenance_date >= today
    )

    verification_counts = {
        status: int(count)
        for status, count in db.query(
            Facility.verification_status, func.count(Facility.id)
        )
        .group_by(Facility.verification_status)
        .all()
    }
    synthetic_count = (
        db.query(func.count(Facility.id))
        .filter(Facility.data_origin == "synthetic_demo")
        .scalar()
        or 0
    )
    verified_last_30 = (
        db.query(func.count(FacilityVerificationEvent.id))
        .filter(
            FacilityVerificationEvent.action == "verified",
            FacilityVerificationEvent.created_at >= now - timedelta(days=30),
        )
        .scalar()
        or 0
    )

    last_records = dict(
        db.query(
            OperationalRecord.facility_id,
            func.max(OperationalRecord.recorded_at),
        )
        .group_by(OperationalRecord.facility_id)
        .all()
    )
    freshness = {"within_7_days": 0, "within_30_days": 0, "older_than_30_days": 0, "never": 0}
    for (facility_id,) in db.query(Facility.id).all():
        last = last_records.get(facility_id)
        if last is None:
            freshness["never"] += 1
        elif last >= now - timedelta(days=7):
            freshness["within_7_days"] += 1
        elif last >= now - timedelta(days=30):
            freshness["within_30_days"] += 1
        else:
            freshness["older_than_30_days"] += 1

    rows = latest_prediction_rows(db)
    risk_counts = {"Low": 0, "Moderate": 0, "High": 0, "Critical": 0}
    for prediction, _ in rows:
        if prediction.risk_category in risk_counts:
            risk_counts[prediction.risk_category] += 1
    stale_cutoff = now - timedelta(days=settings.prediction_staleness_days)
    stale_predictions = sum(
        1
        for prediction, _ in rows
        if prediction.prediction_timestamp is None or prediction.prediction_timestamp < stale_cutoff
    )

    return {
        "generated_at": now,
        "pending_complaints": {
            "active": int(pending_count),
            "unassigned": int(unassigned_count),
            "older_than_7_days": int(pending_over_week),
            "oldest_created_at": oldest_pending,
            "by_status": {str(status): int(count) for status, count in status_rows},
        },
        "maintenance": {
            "last_30_days": len(recent_maintenance),
            "upcoming_scheduled": int(upcoming_scheduled),
            "total_downtime_hours": round(
                sum(record.downtime_duration for record, _ in recent_maintenance), 2
            ),
            "by_status": maintenance_status_counts,
            "by_type": maintenance_type_counts,
            "recent": [
                {
                    "facility_id": record.facility_id,
                    "facility_name": facility_name,
                    "maintenance_date": record.maintenance_date,
                    "maintenance_type": record.maintenance_type,
                    "maintenance_status": record.maintenance_status,
                    "downtime_duration": record.downtime_duration,
                    "is_synthetic": record.is_synthetic,
                }
                for record, facility_name in recent_maintenance[:10]
            ],
        },
        "verification": {
            "by_status": {
                "unverified": verification_counts.get("unverified", 0),
                "verified": verification_counts.get("verified", 0),
                "rejected": verification_counts.get("rejected", 0),
            },
            "verified_last_30_days": int(verified_last_30),
            "synthetic_labelled": int(synthetic_count),
        },
        "freshness": freshness,
        "predictions": {
            "facilities_with_predictions": len(rows),
            "risk_distribution": [
                {"label": label, "count": count} for label, count in risk_counts.items()
            ],
            "high_or_critical": risk_counts["High"] + risk_counts["Critical"],
            "stale": int(stale_predictions),
            "staleness_days": settings.prediction_staleness_days,
        },
        "disclaimer": DISCLAIMER,
    }
