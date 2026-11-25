"""Database seeding from the synthetic demonstration dataset."""
from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path

import pandas as pd
from sqlalchemy.orm import Session

from app.core.config import PROJECT_DIR, settings
from app.core.constants import SYNTHETIC_SOURCE_NAME
from app.core.security import hash_password
from app.database.session import SessionLocal
from app.models import (
    Complaint,
    Facility,
    MaintenanceRecord,
    OperationalRecord,
    Prediction,
    User,
)
from app.services.prediction_service import refresh_predictions
from app.utils.dates import utcnow

logger = logging.getLogger(__name__)

RAW_DIR = PROJECT_DIR / "ml" / "data" / "raw"
CHUNK_SIZE = 5000


def dataset_available() -> bool:
    required = [
        "facilities.csv",
        "operational_records.csv",
        "maintenance_records.csv",
        "complaints.csv",
    ]
    return all((RAW_DIR / name).exists() for name in required)


def ensure_admin(db: Session) -> bool:
    existing = db.query(User).filter(User.email == settings.admin_email.lower()).first()
    if existing is not None:
        return False
    admin = User(
        name=settings.admin_name,
        email=settings.admin_email.lower(),
        hashed_password=hash_password(settings.admin_password),
        role="admin",
        # The bootstrap administrator is created by a trusted deployment step.
        email_verified_at=utcnow(),
    )
    db.add(admin)
    db.commit()
    logger.warning(
        "Created administrator account %s. Change ADMIN_PASSWORD before production use.",
        settings.admin_email,
    )
    return True


def _clear_database(db: Session) -> None:
    for model in (Prediction, Complaint, MaintenanceRecord, OperationalRecord, Facility):
        db.query(model).delete()
    db.commit()


def seed_database(db: Session, reset: bool = False) -> dict:
    existing = db.query(Facility).count()
    if existing and not reset:
        return {"seeded": False, "reason": f"{existing} facilities already present"}
    if not dataset_available():
        raise FileNotFoundError(
            f"Synthetic dataset not found in {RAW_DIR}. Run `python ml/generate_dataset.py` first."
        )

    if reset:
        logger.info("Clearing existing facilities and records ...")
        _clear_database(db)

    facilities_df = pd.read_csv(RAW_DIR / "facilities.csv")
    ops_df = pd.read_csv(RAW_DIR / "operational_records.csv")
    maint_df = pd.read_csv(RAW_DIR / "maintenance_records.csv")
    comp_df = pd.read_csv(RAW_DIR / "complaints.csv")

    id_map: dict[int, int] = {}
    facilities = []
    for row in facilities_df.itertuples(index=False):
        facility = Facility(
            facility_name=row.facility_name,
            facility_type=row.facility_type,
            state=row.state,
            district=row.district,
            city=row.city,
            address=row.address,
            latitude=float(row.latitude),
            longitude=float(row.longitude),
            operating_hours=row.operating_hours,
            total_capacity=int(row.total_capacity),
            source_name=SYNTHETIC_SOURCE_NAME,
            source_url=None,
            data_origin="synthetic_demo",
            verification_status="unverified",
        )
        db.add(facility)
        facilities.append(facility)
    db.flush()
    for original_id, facility in zip(facilities_df["facility_id"], facilities):
        id_map[int(original_id)] = facility.id
    db.commit()
    logger.info("Inserted %s facilities", len(facilities))

    op_rows = [
        {
            "facility_id": id_map[int(row.facility_id)],
            "recorded_at": datetime.fromisoformat(str(row.recorded_at)),
            "operational_status": row.operational_status,
            "uptime_hours": float(row.uptime_hours),
            "downtime_hours": float(row.downtime_hours),
            "utilization_rate": float(row.utilization_rate),
            "data_source": row.data_source,
            "is_synthetic": bool(row.is_synthetic),
        }
        for row in ops_df.itertuples(index=False)
    ]
    for start in range(0, len(op_rows), CHUNK_SIZE):
        db.bulk_insert_mappings(OperationalRecord, op_rows[start : start + CHUNK_SIZE])
        db.commit()
    logger.info("Inserted %s operational records", len(op_rows))

    maint_rows = [
        {
            "facility_id": id_map[int(row.facility_id)],
            "maintenance_date": datetime.fromisoformat(str(row.maintenance_date)).date(),
            "maintenance_type": row.maintenance_type,
            "downtime_duration": float(row.downtime_duration),
            "maintenance_status": row.maintenance_status,
            "is_synthetic": bool(row.is_synthetic),
        }
        for row in maint_df.itertuples(index=False)
    ]
    for start in range(0, len(maint_rows), CHUNK_SIZE):
        db.bulk_insert_mappings(MaintenanceRecord, maint_rows[start : start + CHUNK_SIZE])
        db.commit()
    logger.info("Inserted %s maintenance records", len(maint_rows))

    comp_rows = [
        {
            "facility_id": id_map[int(row.facility_id)],
            "complaint_date": datetime.fromisoformat(str(row.complaint_date)).date(),
            "complaint_category": row.complaint_category,
            "resolution_status": row.resolution_status,
            "resolution_time": None if pd.isna(row.resolution_time) else float(row.resolution_time),
            "is_synthetic": bool(row.is_synthetic),
        }
        for row in comp_df.itertuples(index=False)
    ]
    for start in range(0, len(comp_rows), CHUNK_SIZE):
        db.bulk_insert_mappings(Complaint, comp_rows[start : start + CHUNK_SIZE])
        db.commit()
    logger.info("Inserted %s complaint records", len(comp_rows))

    predictions = 0
    try:
        logger.info("Generating prediction snapshots ...")
        predictions = refresh_predictions(db)
        logger.info("Generated %s prediction snapshots", predictions)
    except Exception as exc:  # pragma: no cover - model bundle issues
        logger.warning("Predictions were not generated during seeding: %s", exc)

    return {
        "seeded": True,
        "facilities": len(facilities),
        "operational_records": len(op_rows),
        "maintenance_records": len(maint_rows),
        "complaints": len(comp_rows),
        "predictions": predictions,
    }


def seed_if_empty() -> dict | None:
    if settings.environment.strip().lower() != "development":
        logger.info(
            "Automatic seeding is disabled outside development (environment=%s)",
            settings.environment,
        )
        return None
    if not dataset_available():
        logger.info("SEED_ON_STARTUP enabled but no dataset found; skipping auto-seed")
        return None
    db = SessionLocal()
    try:
        result = seed_database(db)
        if result.get("seeded"):
            logger.info("Auto-seed complete: %s", result)
        return result
    finally:
        db.close()
