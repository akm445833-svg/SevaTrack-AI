"""Facility browsing, detail and history queries."""
from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import func, nulls_last
from sqlalchemy.orm import Session

from app.models import (
    Complaint,
    Facility,
    MaintenanceRecord,
    OperationalRecord,
    Prediction,
)
from app.services.dashboard_service import latest_prediction_subquery


def prediction_summary(prediction: Prediction | None) -> dict | None:
    if prediction is None:
        return None
    return {
        "availability_probability": prediction.availability_probability,
        "availability_class": prediction.availability_class,
        "reliability_score": prediction.reliability_score,
        "failure_probability": prediction.failure_probability,
        "risk_category": prediction.risk_category,
        "confidence_score": prediction.confidence_score,
        "data_quality_score": prediction.data_quality_score,
        "prediction_timestamp": prediction.prediction_timestamp,
        "model_version": prediction.model_version,
    }


def facility_dict(facility: Facility) -> dict:
    return {
        "id": facility.id,
        "facility_name": facility.facility_name,
        "facility_type": facility.facility_type,
        "state": facility.state,
        "district": facility.district,
        "city": facility.city,
        "address": facility.address,
        "latitude": facility.latitude,
        "longitude": facility.longitude,
        "operating_hours": facility.operating_hours,
        "total_capacity": facility.total_capacity,
        "created_at": facility.created_at,
        "updated_at": facility.updated_at,
    }


def list_facilities(
    db: Session,
    page: int = 1,
    page_size: int = 20,
    search: str | None = None,
    state: str | None = None,
    district: str | None = None,
    facility_type: str | None = None,
    sort: str = "name",
) -> tuple[list[dict], int, int]:
    filters = []
    if search:
        like = f"%{search.strip()}%"
        filters.append(
            Facility.facility_name.ilike(like)
            | Facility.city.ilike(like)
            | Facility.district.ilike(like)
        )
    if state:
        filters.append(Facility.state == state)
    if district:
        filters.append(Facility.district == district)
    if facility_type:
        filters.append(Facility.facility_type == facility_type)

    total = db.query(func.count(Facility.id)).filter(*filters).scalar() or 0

    latest = latest_prediction_subquery(db)
    query = (
        db.query(Facility, Prediction)
        .outerjoin(latest, Facility.id == latest.c.facility_id)
        .outerjoin(Prediction, Prediction.id == latest.c.prediction_id)
        .filter(*filters)
    )

    sort_map = {
        "name": [Facility.facility_name.asc()],
        "state": [Facility.state.asc(), Facility.facility_name.asc()],
        "reliability": [nulls_last(Prediction.reliability_score.desc()), Facility.facility_name.asc()],
        "risk": [nulls_last(Prediction.failure_probability.desc()), Facility.facility_name.asc()],
        "availability": [nulls_last(Prediction.availability_probability.desc()), Facility.facility_name.asc()],
    }
    query = query.order_by(*sort_map.get(sort, sort_map["name"]))
    query = query.offset((page - 1) * page_size).limit(page_size)

    items = []
    for facility, prediction in query.all():
        payload = facility_dict(facility)
        payload["latest_prediction"] = prediction_summary(prediction)
        items.append(payload)

    pages = max(1, (total + page_size - 1) // page_size)
    return items, int(total), pages


def get_facility_detail(db: Session, facility_id: int) -> dict | None:
    facility = db.get(Facility, facility_id)
    if facility is None:
        return None

    latest = latest_prediction_subquery(db)
    prediction = (
        db.query(Prediction)
        .join(latest, Prediction.id == latest.c.prediction_id)
        .filter(Prediction.facility_id == facility_id)
        .first()
    )

    payload = facility_dict(facility)
    payload["latest_prediction"] = prediction_summary(prediction)
    payload["operational_records"] = (
        db.query(func.count(OperationalRecord.id))
        .filter(OperationalRecord.facility_id == facility_id)
        .scalar()
        or 0
    )
    payload["maintenance_records"] = (
        db.query(func.count(MaintenanceRecord.id))
        .filter(MaintenanceRecord.facility_id == facility_id)
        .scalar()
        or 0
    )
    payload["complaints"] = (
        db.query(func.count(Complaint.id)).filter(Complaint.facility_id == facility_id).scalar() or 0
    )
    payload["predictions"] = (
        db.query(func.count(Prediction.id)).filter(Prediction.facility_id == facility_id).scalar() or 0
    )
    last_recorded = (
        db.query(func.max(OperationalRecord.recorded_at))
        .filter(OperationalRecord.facility_id == facility_id)
        .scalar()
    )
    payload["last_recorded_at"] = last_recorded
    return payload


def facility_meta(db: Session) -> dict:
    states = [row[0] for row in db.query(Facility.state).distinct().order_by(Facility.state)]
    districts = [
        {"state": state, "district": district}
        for state, district in db.query(Facility.state, Facility.district)
        .distinct()
        .order_by(Facility.state, Facility.district)
    ]
    types = [
        {"facility_type": ftype, "count": int(count)}
        for ftype, count in db.query(Facility.facility_type, func.count(Facility.id))
        .group_by(Facility.facility_type)
        .order_by(func.count(Facility.id).desc())
    ]
    return {"states": states, "districts": districts, "facility_types": types, "total": len(states)}


def facility_history(db: Session, facility_id: int, days: int = 120) -> dict | None:
    facility = db.get(Facility, facility_id)
    if facility is None:
        return None
    cutoff = datetime.utcnow() - timedelta(days=days)

    ops = (
        db.query(OperationalRecord)
        .filter(
            OperationalRecord.facility_id == facility_id,
            OperationalRecord.recorded_at >= cutoff,
        )
        .order_by(OperationalRecord.recorded_at.asc())
        .all()
    )
    maintenance = (
        db.query(MaintenanceRecord)
        .filter(
            MaintenanceRecord.facility_id == facility_id,
            MaintenanceRecord.maintenance_date >= cutoff.date(),
        )
        .order_by(MaintenanceRecord.maintenance_date.desc())
        .limit(50)
        .all()
    )
    complaints = (
        db.query(Complaint)
        .filter(
            Complaint.facility_id == facility_id,
            Complaint.complaint_date >= cutoff.date(),
        )
        .order_by(Complaint.complaint_date.desc())
        .limit(50)
        .all()
    )
    predictions = (
        db.query(Prediction)
        .filter(Prediction.facility_id == facility_id)
        .order_by(Prediction.prediction_timestamp.desc(), Prediction.id.desc())
        .limit(30)
        .all()
    )

    return {
        "facility_id": facility_id,
        "facility_name": facility.facility_name,
        "operational_records": [
            {
                "recorded_at": record.recorded_at,
                "operational_status": record.operational_status,
                "uptime_hours": record.uptime_hours,
                "downtime_hours": record.downtime_hours,
                "utilization_rate": record.utilization_rate,
                "data_source": record.data_source,
                "is_synthetic": record.is_synthetic,
            }
            for record in ops
        ],
        "maintenance_records": [
            {
                "maintenance_date": record.maintenance_date,
                "maintenance_type": record.maintenance_type,
                "downtime_duration": record.downtime_duration,
                "maintenance_status": record.maintenance_status,
            }
            for record in maintenance
        ],
        "complaints": [
            {
                "complaint_date": record.complaint_date,
                "complaint_category": record.complaint_category,
                "resolution_status": record.resolution_status,
                "resolution_time": record.resolution_time,
            }
            for record in complaints
        ],
        "predictions": [
            {
                "prediction_timestamp": record.prediction_timestamp,
                "target_date": record.target_date,
                "availability_probability": record.availability_probability,
                "reliability_score": record.reliability_score,
                "failure_probability": record.failure_probability,
                "risk_category": record.risk_category,
                "confidence_score": record.confidence_score,
                "data_quality_score": record.data_quality_score,
                "model_version": record.model_version,
            }
            for record in predictions
        ],
    }
