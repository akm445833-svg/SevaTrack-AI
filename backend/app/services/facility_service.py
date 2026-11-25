"""Facility browsing, detail and history queries."""
from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import func, nulls_last
from sqlalchemy.orm import Session

from app.core.constants import DATA_ORIGINS, VERIFICATION_STATUSES
from app.models import (
    Complaint,
    Facility,
    FacilityVerificationEvent,
    MaintenanceRecord,
    OperationalRecord,
    Prediction,
    User,
)
from app.services.dashboard_service import latest_prediction_subquery
from app.services.geo_service import haversine_km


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
        "locality": facility.locality,
        "postal_code": facility.postal_code,
        "address": facility.address,
        "latitude": facility.latitude,
        "longitude": facility.longitude,
        "operating_hours": facility.operating_hours,
        "total_capacity": facility.total_capacity,
        "source_name": facility.source_name,
        "source_url": facility.source_url,
        "verification_status": facility.verification_status,
        "data_origin": facility.data_origin,
        "data_source_id": facility.data_source_id,
        "data_source_name": facility.data_source.name if facility.data_source else None,
        "data_source_provider": (
            facility.data_source.provider if facility.data_source else None
        ),
        "external_id": facility.external_id,
        "last_synced_at": facility.last_synced_at,
        "service_domain": facility.service_domain,
        "contact_phone": facility.contact_phone,
        "contact_email": facility.contact_email,
        "contact_website": facility.contact_website,
        "verified_by": facility.verified_by,
        "verified_at": facility.verified_at,
        "last_verified_at": facility.last_verified_at,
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
    verification_status: str | None = None,
    data_origin: str | None = None,
    exclude_synthetic: bool = False,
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
    if verification_status:
        filters.append(Facility.verification_status == verification_status)
    if data_origin:
        filters.append(Facility.data_origin == data_origin)
    if exclude_synthetic:
        filters.append(Facility.data_origin != "synthetic_demo")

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


def nearby_facilities(
    db: Session,
    *,
    latitude: float,
    longitude: float,
    radius_km: float,
    limit: int = 20,
    facility_type: str | None = None,
    availability: str | None = None,
    search: str | None = None,
    verification_status: str | None = None,
    data_origin: str | None = None,
) -> list[dict]:
    """Facilities within ``radius_km`` of a point, nearest first.

    Distances are great-circle estimates from stored coordinates. The
    availability filter uses the latest stored prediction (>= 50% is
    "available"); facilities without a prediction only appear when no
    availability filter is requested or ``unknown`` is selected.
    """
    filters = []
    if facility_type:
        filters.append(Facility.facility_type == facility_type)
    if verification_status:
        filters.append(Facility.verification_status == verification_status)
    if data_origin:
        filters.append(Facility.data_origin == data_origin)
    if search:
        like = f"%{search.strip()}%"
        filters.append(
            Facility.facility_name.ilike(like)
            | Facility.city.ilike(like)
            | Facility.district.ilike(like)
        )

    latest = latest_prediction_subquery(db)
    rows = (
        db.query(Facility, Prediction)
        .outerjoin(latest, Facility.id == latest.c.facility_id)
        .outerjoin(Prediction, Prediction.id == latest.c.prediction_id)
        .filter(*filters)
        .all()
    )

    results: list[dict] = []
    for facility, prediction in rows:
        if facility.latitude is None or facility.longitude is None:
            continue
        distance = haversine_km(latitude, longitude, facility.latitude, facility.longitude)
        if distance > radius_km:
            continue
        probability = prediction.availability_probability if prediction else None
        if availability == "unknown":
            if probability is not None:
                continue
        elif availability == "available":
            if probability is None or probability < 50:
                continue
        elif availability == "unavailable":
            if probability is None or probability >= 50:
                continue
        payload = facility_dict(facility)
        payload["latest_prediction"] = prediction_summary(prediction)
        payload["distance_km"] = round(distance, 2)
        results.append(payload)

    results.sort(key=lambda item: (item["distance_km"], item["facility_name"]))
    return results[:limit]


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
    verifier_name = None
    if facility.verified_by is not None:
        verifier_name = (
            db.query(User.name).filter(User.id == facility.verified_by).scalar()
        )
    payload["verifier_name"] = verifier_name
    payload["verification_history"] = [
        {
            "id": event.id,
            "facility_id": event.facility_id,
            "admin_id": event.admin_id,
            "admin_name": admin_name,
            "action": event.action,
            "previous_status": event.previous_status,
            "note": event.note,
            "created_at": event.created_at,
        }
        for event, admin_name in db.query(FacilityVerificationEvent, User.name)
        .outerjoin(User, User.id == FacilityVerificationEvent.admin_id)
        .filter(FacilityVerificationEvent.facility_id == facility_id)
        .order_by(FacilityVerificationEvent.created_at.desc(), FacilityVerificationEvent.id.desc())
        .limit(20)
        .all()
    ]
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
    verification_counts = {
        status: int(count)
        for status, count in db.query(Facility.verification_status, func.count(Facility.id))
        .group_by(Facility.verification_status)
    }
    origin_counts = {
        origin: int(count)
        for origin, count in db.query(Facility.data_origin, func.count(Facility.id))
        .group_by(Facility.data_origin)
    }
    verification_statuses = [
        {"status": status, "count": verification_counts.get(status, 0)}
        for status in VERIFICATION_STATUSES
    ]
    data_origins = [
        {"origin": origin, "count": origin_counts.get(origin, 0)} for origin in DATA_ORIGINS
    ]
    total_facilities = db.query(func.count(Facility.id)).scalar() or 0
    return {
        "states": states,
        "districts": districts,
        "facility_types": types,
        "verification_statuses": verification_statuses,
        "data_origins": data_origins,
        "total": int(total_facilities),
    }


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
