"""Shared pytest fixtures: isolated in-memory database and seeded demo data."""
from __future__ import annotations

import os

# Test isolation guard: must run before app.core.config is imported. Without
# this, TestClient startup inherits backend/.env (which may point at a deployed
# database) and runs create_all there. Real environment variables, as set by CI,
# still take precedence because setdefault never overwrites them.
os.environ.setdefault("ENVIRONMENT", "development")
os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("SEED_ON_STARTUP", "false")
os.environ.setdefault("EMAIL_PROVIDER", "none")
# Keep the suite hermetic: a developer's backend/.env may hold production
# values (disabled API docs, a real public URL, a strong secret) that would
# otherwise change what these tests assert.
os.environ.setdefault(
    "SECRET_KEY",
    "dev-only-change-me-2b4f1e6a9c8d7e5f3a1b0c2d4e6f8a9b",
)
os.environ.setdefault("ADMIN_PASSWORD", "Admin@12345")
os.environ.setdefault("ENABLE_API_DOCS", "true")
os.environ.setdefault("APP_PUBLIC_URL", "http://localhost:5173")
os.environ.setdefault(
    "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
)

from datetime import date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.constants import SYNTHETIC_SOURCE_NAME
from app.core.rate_limit import reset_rate_limits
from app.core.security import create_access_token, hash_password
from app.database.session import get_db
from app.main import app
from app.models import (
    Base,
    Complaint,
    Facility,
    MaintenanceRecord,
    OperationalRecord,
    User,
)
from app.services.prediction_service import build_snapshot
from app.services.geo_service import reset_coverage_cache, reset_geocoding_state


def build_session_factory():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    return sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def _seed_facility(
    db,
    name: str,
    with_records: bool = True,
    data_origin: str = "synthetic_demo",
    source_name: str | None = SYNTHETIC_SOURCE_NAME,
    source_url: str | None = None,
) -> Facility:
    facility = Facility(
        facility_name=name,
        facility_type="Government Hospital",
        state="Maharashtra",
        district="Pune",
        city="Pune",
        address="Test Road, Pune",
        latitude=18.5204,
        longitude=73.8567,
        operating_hours="24x7",
        total_capacity=200,
        source_name=source_name,
        source_url=source_url,
        data_origin=data_origin,
        verification_status="unverified",
    )
    db.add(facility)
    db.flush()

    if with_records:
        today = date.today()
        for offset in range(40, -1, -1):
            day = today - timedelta(days=offset)
            downtime = 6.0 if offset % 11 == 0 else 0.0
            if offset == 25:
                downtime = 14.0
            status = "operational" if downtime == 0 else ("down" if downtime >= 12 else "partial")
            db.add(
                OperationalRecord(
                    facility_id=facility.id,
                    recorded_at=datetime.combine(day, datetime.min.time()),
                    operational_status=status,
                    uptime_hours=24.0 - downtime,
                    downtime_hours=downtime,
                    utilization_rate=0.55,
                    data_source="test",
                    is_synthetic=True,
                )
            )
        for offset in (30, 15, 4):
            db.add(
                MaintenanceRecord(
                    facility_id=facility.id,
                    maintenance_date=today - timedelta(days=offset),
                    maintenance_type="preventive",
                    downtime_duration=2.0,
                    maintenance_status="completed",
                    is_synthetic=True,
                )
            )
        for offset in (20, 10, 2):
            db.add(
                Complaint(
                    facility_id=facility.id,
                    complaint_date=today - timedelta(days=offset),
                    complaint_category="cleanliness",
                    resolution_status="resolved",
                    resolution_time=12.0,
                    is_synthetic=True,
                )
            )
    db.commit()
    db.refresh(facility)
    return facility


@pytest.fixture()
def session_factory():
    return build_session_factory()


@pytest.fixture()
def db(session_factory):
    session = session_factory()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def seeded(db):
    admin = User(
        name="Test Admin",
        email="admin@test.example.com",
        hashed_password=hash_password("AdminPass123"),
        role="admin",
    )
    citizen = User(
        name="Test Citizen",
        email="citizen@test.example.com",
        hashed_password=hash_password("CitizenPass123"),
        role="citizen",
    )
    db.add_all([admin, citizen])
    db.commit()
    db.refresh(admin)
    db.refresh(citizen)

    facility = _seed_facility(db, "Pune Test General Hospital", with_records=True)
    empty_facility = _seed_facility(
        db,
        "Pune Empty Facility",
        with_records=False,
        data_origin="official",
        source_name="Test Official Registry",
        source_url="https://registry.example.gov.in/facilities",
    )
    build_snapshot(db, facility, persist=True)

    return {
        "admin": admin,
        "citizen": citizen,
        "facility": facility,
        "empty_facility": empty_facility,
        "admin_token": create_access_token(subject=str(admin.id), role="admin"),
        "citizen_token": create_access_token(subject=str(citizen.id), role="citizen"),
    }


@pytest.fixture()
def client(session_factory):
    def override_get_db():
        session = session_factory()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    reset_rate_limits()
    reset_geocoding_state()
    reset_coverage_cache()
    with TestClient(app) as test_client:
        yield test_client
    reset_rate_limits()
    reset_geocoding_state()
    reset_coverage_cache()
    app.dependency_overrides.clear()


def auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def admin_headers(seeded):
    return auth_header(seeded["admin_token"])


@pytest.fixture()
def citizen_headers(seeded):
    return auth_header(seeded["citizen_token"])
