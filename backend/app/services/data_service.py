"""Dataset quality and statistics aggregation."""
from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.constants import DATA_ORIGINS, VERIFICATION_STATUSES
from app.models import Complaint, Facility, MaintenanceRecord, OperationalRecord

DISCLAIMER = (
    "SevaTrack AI data has mixed provenance. Synthetic demonstration records, imported "
    "records, administrator entries and citizen reports are kept distinct. A facility is "
    "shown as verified only after an explicit administrator review. Predictions are model "
    "estimates, not live government status."
)

# Weights for the composite data-quality score.
QUALITY_WEIGHTS = {"completeness": 0.4, "freshness": 0.3, "volume": 0.3}


def quality_status(score: float) -> str:
    if score >= 80:
        return "Excellent"
    if score >= 60:
        return "Good"
    if score >= 40:
        return "Fair"
    return "Poor"


def compute_quality(
    records_last_30d: int, total_records: int, days_since_last_record: int | None
) -> dict[str, float | str]:
    completeness = min(1.0, records_last_30d / 30.0)
    if days_since_last_record is None:
        freshness = 0.0
    else:
        freshness = max(0.0, min(1.0, 1.0 - days_since_last_record / 14.0))
    volume = min(1.0, total_records / 60.0)
    score = 100.0 * (
        QUALITY_WEIGHTS["completeness"] * completeness
        + QUALITY_WEIGHTS["freshness"] * freshness
        + QUALITY_WEIGHTS["volume"] * volume
    )
    return {
        "completeness": round(completeness, 4),
        "freshness": round(freshness, 4),
        "volume": round(volume, 4),
        "data_quality_score": round(score, 2),
        "data_status": quality_status(score),
    }


def batch_facility_quality(db: Session, today: date | None = None) -> list[dict]:
    today = today or date.today()
    cutoff = today - timedelta(days=30)

    last_map = {
        facility_id: (last_recorded, total)
        for facility_id, last_recorded, total in db.query(
            OperationalRecord.facility_id,
            func.max(OperationalRecord.recorded_at),
            func.count(OperationalRecord.id),
        ).group_by(OperationalRecord.facility_id)
    }
    count_map = {
        facility_id: count
        for facility_id, count in db.query(
            OperationalRecord.facility_id, func.count(OperationalRecord.id)
        )
        .filter(OperationalRecord.recorded_at >= cutoff)
        .group_by(OperationalRecord.facility_id)
    }

    results: list[dict] = []
    for facility in db.query(Facility).order_by(Facility.facility_name):
        last_recorded, total = last_map.get(facility.id, (None, 0))
        days_since = (today - last_recorded.date()).days if last_recorded else None
        quality = compute_quality(count_map.get(facility.id, 0), total or 0, days_since)
        results.append(
            {
                "facility_id": facility.id,
                "facility_name": facility.facility_name,
                "facility_type": facility.facility_type,
                "state": facility.state,
                "data_origin": facility.data_origin,
                "verification_status": facility.verification_status,
                "records_last_30d": int(count_map.get(facility.id, 0)),
                "total_records": int(total or 0),
                "last_record_date": last_recorded.date() if last_recorded else None,
                "days_since_last_record": days_since,
                **quality,
            }
        )
    return results


def data_statistics(db: Session) -> dict:
    facilities = db.query(func.count(Facility.id)).scalar() or 0
    states = db.query(func.count(func.distinct(Facility.state))).scalar() or 0
    districts = db.query(func.count(func.distinct(Facility.district))).scalar() or 0
    types = db.query(func.count(func.distinct(Facility.facility_type))).scalar() or 0

    ops = db.query(func.count(OperationalRecord.id)).scalar() or 0
    maint = db.query(func.count(MaintenanceRecord.id)).scalar() or 0
    complaints = db.query(func.count(Complaint.id)).scalar() or 0

    synthetic = (
        (db.query(func.count(OperationalRecord.id)).filter(OperationalRecord.is_synthetic.is_(True)).scalar() or 0)
        + (db.query(func.count(MaintenanceRecord.id)).filter(MaintenanceRecord.is_synthetic.is_(True)).scalar() or 0)
        + (db.query(func.count(Complaint.id)).filter(Complaint.is_synthetic.is_(True)).scalar() or 0)
    )
    total = ops + maint + complaints
    coverage_start, coverage_end = db.query(
        func.min(OperationalRecord.recorded_at), func.max(OperationalRecord.recorded_at)
    ).one()

    by_state = [
        {"state": state, "facilities": int(count)}
        for state, count in db.query(Facility.state, func.count(Facility.id))
        .group_by(Facility.state)
        .order_by(func.count(Facility.id).desc())
    ]

    type_rows = (
        db.query(Facility.facility_type, func.count(OperationalRecord.id))
        .join(OperationalRecord, OperationalRecord.facility_id == Facility.id)
        .group_by(Facility.facility_type)
    )
    records_by_type = [
        {"facility_type": ftype, "records": int(count)} for ftype, count in type_rows
    ]

    verification_counts = {status: 0 for status in VERIFICATION_STATUSES}
    for status, count in db.query(
        Facility.verification_status, func.count(Facility.id)
    ).group_by(Facility.verification_status):
        verification_counts[status] = int(count)

    data_origin_counts = {origin: 0 for origin in DATA_ORIGINS}
    for origin, count in db.query(
        Facility.data_origin, func.count(Facility.id)
    ).group_by(Facility.data_origin):
        data_origin_counts[origin] = int(count)

    return {
        "facilities": int(facilities),
        "states": int(states),
        "districts": int(districts),
        "facility_types": int(types),
        "operational_records": int(ops),
        "maintenance_records": int(maint),
        "complaints": int(complaints),
        "synthetic_records": int(synthetic),
        "total_records": int(total),
        "synthetic_ratio": round(synthetic / total, 4) if total else 0.0,
        "synthetic_facilities": data_origin_counts.get("synthetic_demo", 0),
        "verified_facilities": verification_counts.get("verified", 0),
        "verification_counts": verification_counts,
        "data_origin_counts": data_origin_counts,
        "coverage_start": coverage_start.date() if coverage_start else None,
        "coverage_end": coverage_end.date() if coverage_end else None,
        "facilities_by_state": by_state,
        "records_by_type": sorted(records_by_type, key=lambda item: item["records"], reverse=True),
        "disclaimer": DISCLAIMER,
    }
