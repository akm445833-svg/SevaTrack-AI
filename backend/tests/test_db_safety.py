"""Startup schema creation must never run outside development."""
from __future__ import annotations

import sys

import pytest

from app.core.config import settings
from app.database import session as session_module
from app.services import seed as seed_service


def test_init_db_skips_create_all_outside_development(monkeypatch):
    called = {"count": 0}

    def fake_create_all(**kwargs):
        called["count"] += 1

    monkeypatch.setattr(session_module.Base.metadata, "create_all", fake_create_all)
    monkeypatch.setattr(settings, "environment", "production")

    session_module.init_db()

    assert called["count"] == 0


def test_init_db_runs_create_all_in_development(monkeypatch):
    called = {"count": 0}

    def fake_create_all(**kwargs):
        called["count"] += 1

    monkeypatch.setattr(session_module.Base.metadata, "create_all", fake_create_all)
    monkeypatch.setattr(settings, "environment", "development")

    session_module.init_db()

    assert called["count"] == 1


def test_automatic_seeding_is_disabled_outside_development(monkeypatch):
    monkeypatch.setattr(settings, "environment", "production")
    monkeypatch.setattr(
        seed_service,
        "SessionLocal",
        lambda: pytest.fail("production startup must not open a seed session"),
    )

    assert seed_service.seed_if_empty() is None


def test_seeded_demo_data_does_not_create_an_admin(tmp_path, db, monkeypatch):
    monkeypatch.setattr(seed_service, "RAW_DIR", tmp_path)
    monkeypatch.setattr(seed_service, "refresh_predictions", lambda _db: 0)
    (tmp_path / "facilities.csv").write_text(
        "facility_id,facility_name,facility_type,state,district,city,address,"
        "latitude,longitude,operating_hours,total_capacity\n"
        "1,Test Hospital,Hospital,State,District,City,Test Road,1,1,24x7,10\n",
        encoding="utf-8",
    )
    (tmp_path / "operational_records.csv").write_text(
        "facility_id,recorded_at,operational_status,uptime_hours,downtime_hours,"
        "utilization_rate,data_source,is_synthetic\n",
        encoding="utf-8",
    )
    (tmp_path / "maintenance_records.csv").write_text(
        "facility_id,maintenance_date,maintenance_type,downtime_duration,"
        "maintenance_status,is_synthetic\n",
        encoding="utf-8",
    )
    (tmp_path / "complaints.csv").write_text(
        "facility_id,complaint_date,complaint_category,resolution_status,"
        "resolution_time,is_synthetic\n",
        encoding="utf-8",
    )

    result = seed_service.seed_database(db)

    assert result["seeded"] is True
    assert db.query(seed_service.User).count() == 0


def test_seed_cli_refuses_all_production_writes(monkeypatch):
    from scripts import seed_database

    monkeypatch.setattr(sys, "argv", ["seed_database.py"])
    monkeypatch.setattr(
        seed_database, "get_settings", lambda: type("Settings", (), {"is_production": True})()
    )

    with pytest.raises(SystemExit, match="Refusing to seed a production database"):
        seed_database.main()
