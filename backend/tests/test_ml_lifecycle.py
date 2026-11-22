"""Phase 6: dataset validation, evaluation metrics and the model registry lifecycle."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest

from app.ml.dataset import (
    DATASET_FILES,
    DatasetValidationError,
    fingerprint_files,
    validate_frames,
)
from app.ml.evaluation import classification_metrics, expected_calibration_error
from app.ml.model_store import FEATURE_COLUMNS, model_store
from app.services import model_registry_service


def _frames() -> dict[str, pd.DataFrame]:
    return {
        "facilities": pd.DataFrame(
            [
                {
                    "facility_id": 1,
                    "facility_type": "Government Hospital",
                    "state": "Maharashtra",
                    "district": "Pune",
                    "city": "Pune",
                    "latitude": 18.5204,
                    "longitude": 73.8567,
                }
            ]
        ),
        "operational_records": pd.DataFrame(
            [
                {
                    "facility_id": 1,
                    "recorded_at": "2026-01-01",
                    "operational_status": "operational",
                    "uptime_hours": 24.0,
                    "downtime_hours": 0.0,
                    "utilization_rate": 0.55,
                    "is_synthetic": "True",
                },
                {
                    "facility_id": 1,
                    "recorded_at": "2026-01-02",
                    "operational_status": "partial",
                    "uptime_hours": 18.0,
                    "downtime_hours": 6.0,
                    "utilization_rate": 0.4,
                    "is_synthetic": "True",
                },
            ]
        ),
        "maintenance_records": pd.DataFrame(
            [
                {
                    "facility_id": 1,
                    "maintenance_date": "2026-01-02",
                    "downtime_duration": 2.0,
                    "maintenance_status": "completed",
                    "is_synthetic": "True",
                }
            ]
        ),
        "complaints": pd.DataFrame(
            [
                {
                    "facility_id": 1,
                    "complaint_date": "2026-01-02",
                    "resolution_status": "resolved",
                    "resolution_time": 5.0,
                    "is_synthetic": "True",
                }
            ]
        ),
    }


# ----------------------------------------------------------------- dataset ----


def test_validate_frames_accepts_a_well_formed_dataset():
    report = validate_frames(_frames())
    assert report["validated"] is True
    assert report["facilities"] == 1
    assert report["rows"]["operational_records"] == 2
    assert report["date_range"] == ["2026-01-01", "2026-01-02"]
    assert report["synthetic_ratio"] == pytest.approx(1.0)
    assert report["warnings"] == []
    assert "generated CSV" in report["separation"]


def test_validate_frames_rejects_leaky_or_corrupt_rows():
    frames = _frames()
    frames["operational_records"].loc[0, "uptime_hours"] = 30.0
    frames["complaints"].loc[0, "resolution_time"] = -1.0
    frames["maintenance_records"].loc[0, "facility_id"] = 99
    with pytest.raises(DatasetValidationError) as exc:
        validate_frames(frames)
    message = str(exc.value)
    assert "uptime_hours must be within" in message
    assert "resolution_time must be non-negative" in message
    assert "unknown facilities" in message


def test_validate_frames_rejects_duplicate_facility_days():
    frames = _frames()
    duplicate = frames["operational_records"].iloc[[0]].copy()
    frames["operational_records"] = pd.concat(
        [frames["operational_records"], duplicate], ignore_index=True
    )
    with pytest.raises(DatasetValidationError) as exc:
        validate_frames(frames)
    assert "duplicate facility-day" in str(exc.value)


def test_fingerprint_files_is_stable_and_versioned(tmp_path: Path):
    for name in DATASET_FILES:
        (tmp_path / name).write_text("facility_id\n1\n", encoding="utf-8")
    first = fingerprint_files(tmp_path)
    second = fingerprint_files(tmp_path)
    assert first["sha256"] == second["sha256"]
    assert len(first["sha256"]) == 64
    assert first["dataset_version"] == f"synthetic-{first['sha256'][:12]}"
    assert first["files"] == list(DATASET_FILES)


def test_fingerprint_files_requires_every_dataset_file(tmp_path: Path):
    (tmp_path / "facilities.csv").write_text("facility_id\n1\n", encoding="utf-8")
    with pytest.raises(DatasetValidationError):
        fingerprint_files(tmp_path)


# -------------------------------------------------------------- evaluation ----


def test_classification_metrics_match_hand_computation():
    y_true = np.array([0, 0, 1, 1])
    proba = np.array([0.1, 0.2, 0.8, 0.9])
    metrics = classification_metrics(y_true, proba)
    assert metrics["roc_auc"] == pytest.approx(1.0)
    assert metrics["accuracy"] == pytest.approx(1.0)
    assert metrics["mae"] == pytest.approx(0.15)
    assert metrics["rmse"] == pytest.approx(np.sqrt(0.025))
    assert metrics["positive_rate"] == pytest.approx(0.5)
    assert metrics["ece"] < 0.2


def test_ece_is_zero_for_a_perfectly_calibrated_extreme_split():
    y_true = np.array([0, 0, 1, 1])
    proba = np.array([0.0, 0.0, 1.0, 1.0])
    assert expected_calibration_error(y_true, proba) == pytest.approx(0.0)


def test_single_class_slice_falls_back_to_chance_auc():
    metrics = classification_metrics(np.array([1, 1, 1]), np.array([0.9, 0.8, 0.7]))
    assert metrics["roc_auc"] == 0.5


# --------------------------------------------------------------- anomaly -------


def test_anomaly_contributions_rank_deviations(monkeypatch):
    stats = {column: {"mean": 10.0, "std": 2.0} for column in FEATURE_COLUMNS}
    monkeypatch.setattr(
        model_store,
        "_bundle",
        {"version": "test", "feature_stats": stats, "training": {}},
    )
    vector = {column: 10.0 for column in FEATURE_COLUMNS}
    vector["uptime_mean_7d"] = 24.0
    vector["complaint_count_30d"] = 2.0
    factors = model_store.anomaly_contributions(vector, top_n=3)
    assert len(factors) == 3
    assert factors[0]["feature"] == "uptime_mean_7d"
    assert factors[0]["influence"] == pytest.approx(100.0)
    assert factors[0]["direction"] == "above_average"
    assert factors[1]["feature"] == "complaint_count_30d"
    assert factors[1]["direction"] == "below_average"
    assert {"feature", "label", "value", "average", "direction", "influence"} <= set(
        factors[0]
    )


# -------------------------------------------------------------- registry ------


@pytest.fixture()
def models_tmp(tmp_path, monkeypatch):
    models_dir = tmp_path / "models"
    models_dir.mkdir()
    monkeypatch.setattr(model_store, "models_dir", models_dir)
    monkeypatch.setattr(model_store, "_bundle", None)
    monkeypatch.setattr(model_store, "_error", None)
    return models_dir


def _write_candidate(
    models_dir: Path,
    version: str = "sevatrack-test-1.0",
    trained_at: datetime | None = None,
) -> Path:
    trained_at = trained_at or datetime.now(timezone.utc)
    candidate_dir = models_dir / "candidates" / version
    candidate_dir.mkdir(parents=True, exist_ok=True)
    bundle = {
        "version": version,
        "trained_at": trained_at.isoformat(),
        "dataset": {"dataset_version": "synthetic-test", "sha256": "a" * 64},
        "feature_columns": FEATURE_COLUMNS,
        "feature_stats": {
            column: {"mean": 0.0, "std": 1.0} for column in FEATURE_COLUMNS
        },
        "training": {},
    }
    joblib.dump(bundle, candidate_dir / "model_bundle.joblib")
    metrics = {
        "version": version,
        "trained_at": trained_at.isoformat(),
        "dataset": {"dataset_version": "synthetic-test", "sha256": "a" * 64},
        "training": {},
        "availability": {
            "selected": "logistic_regression",
            "selected_metrics": {
                "roc_auc": 0.82,
                "brier_score": 0.11,
                "ece": 0.02,
                "mae": 0.1,
                "rmse": 0.2,
                "positive_rate": 0.7,
            },
            "models": {},
        },
        "failure": {
            "selected": "random_forest",
            "selected_metrics": {
                "roc_auc": 0.78,
                "brier_score": 0.14,
                "ece": 0.03,
                "mae": 0.12,
                "rmse": 0.24,
                "positive_rate": 0.2,
            },
            "models": {},
        },
        "anomaly": {"contamination": 0.03, "train_flag_rate": 0.03},
    }
    (candidate_dir / "model_metrics.json").write_text(
        json.dumps(metrics), encoding="utf-8"
    )
    return candidate_dir


def test_status_is_public_and_reports_monitoring(client, seeded):
    response = client.get("/api/v1/ml/status")
    assert response.status_code == 200
    body = response.json()
    assert {"model_version", "registry_status", "monitoring", "staleness_days"} <= set(body)
    monitoring = body["monitoring"]
    assert monitoring["total_facilities"] == 2
    assert monitoring["facilities_covered"] >= 1
    assert 0 <= monitoring["coverage_ratio"] <= 1


def test_registry_requires_admin(client, seeded, models_tmp):
    _write_candidate(models_tmp)
    assert client.get("/api/v1/admin/ml/registry").status_code == 401
    citizen = {"Authorization": f"Bearer {seeded['citizen_token']}"}
    assert client.get("/api/v1/admin/ml/registry", headers=citizen).status_code == 403
    assert (
        client.post("/api/v1/admin/ml/candidates/register", json={}, headers=citizen)
        .status_code
        == 403
    )


def test_register_approve_and_activate_candidate(client, seeded, models_tmp, admin_headers):
    _write_candidate(models_tmp, version="sevatrack-test-1.0")

    response = client.post(
        "/api/v1/admin/ml/candidates/register", json={}, headers=admin_headers
    )
    assert response.status_code == 201, response.text
    entry = response.json()
    assert entry["version"] == "sevatrack-test-1.0"
    assert entry["status"] == "candidate"
    assert entry["dataset_version"] == "synthetic-test"
    entry_id = entry["id"]

    duplicate = client.post(
        "/api/v1/admin/ml/candidates/register",
        json={"version": "sevatrack-test-1.0"},
        headers=admin_headers,
    )
    assert duplicate.status_code == 409

    unapproved = client.post(
        f"/api/v1/admin/ml/registry/{entry_id}/activate", headers=admin_headers
    )
    assert unapproved.status_code == 409

    approved = client.post(
        f"/api/v1/admin/ml/registry/{entry_id}/approve",
        json={"notes": "Reviewed metrics"},
        headers=admin_headers,
    )
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"
    assert approved.json()["approved_by_id"] == seeded["admin"].id
    assert approved.json()["notes"] == "Reviewed metrics"

    activated = client.post(
        f"/api/v1/admin/ml/registry/{entry_id}/activate", headers=admin_headers
    )
    assert activated.status_code == 200
    assert activated.json()["status"] == "active"
    assert activated.json()["is_active"] is True

    assert (models_tmp / "model_bundle.joblib").is_file()
    assert (models_tmp / "model_metrics.json").is_file()

    status = client.get("/api/v1/ml/status").json()
    assert status["registry_status"] == "active"
    assert status["model_version"] == "sevatrack-test-1.0"
    assert status["availability"]["selected"] == "logistic_regression"
    assert status["availability"]["roc_auc"] == pytest.approx(0.82)
    assert status["is_stale"] is False

    listing = client.get("/api/v1/admin/ml/registry", headers=admin_headers)
    assert listing.status_code == 200
    assert len(listing.json()["items"]) == 1

    duplicate_activation = client.post(
        f"/api/v1/admin/ml/registry/{entry_id}/activate", headers=admin_headers
    )
    assert duplicate_activation.status_code == 200

    audit = client.get(
        "/api/v1/admin/audit-logs",
        params={"action": "model.activate"},
        headers=admin_headers,
    )
    assert audit.status_code == 200
    assert audit.json()["total"] >= 1
    assert audit.json()["items"][0]["target_type"] == "model_registry"


def test_rejected_candidate_cannot_be_approved(client, seeded, models_tmp, admin_headers):
    _write_candidate(models_tmp, version="sevatrack-test-reject")
    entry = client.post(
        "/api/v1/admin/ml/candidates/register", json={}, headers=admin_headers
    ).json()
    rejected = client.post(
        f"/api/v1/admin/ml/registry/{entry['id']}/reject",
        json={"notes": "AUC regression"},
        headers=admin_headers,
    )
    assert rejected.status_code == 200
    assert rejected.json()["status"] == "rejected"

    approve = client.post(
        f"/api/v1/admin/ml/registry/{entry['id']}/approve",
        json={},
        headers=admin_headers,
    )
    assert approve.status_code == 409


def test_stale_active_model_is_flagged(client, seeded, models_tmp, admin_headers):
    old = datetime.now(timezone.utc) - timedelta(days=90)
    _write_candidate(models_tmp, version="sevatrack-test-old", trained_at=old)
    entry = client.post(
        "/api/v1/admin/ml/candidates/register", json={}, headers=admin_headers
    ).json()
    client.post(
        f"/api/v1/admin/ml/registry/{entry['id']}/approve", json={}, headers=admin_headers
    )
    client.post(
        f"/api/v1/admin/ml/registry/{entry['id']}/activate", headers=admin_headers
    )
    status = client.get("/api/v1/ml/status").json()
    assert status["is_stale"] is True
    assert status["age_days"] > status["staleness_days"]


def test_register_without_candidates_returns_404(client, seeded, models_tmp, admin_headers):
    response = client.post(
        "/api/v1/admin/ml/candidates/register", json={}, headers=admin_headers
    )
    assert response.status_code == 404


def test_failure_risk_response_includes_anomaly_explanation(client, seeded):
    response = client.post(
        "/api/v1/predictions/failure-risk",
        json={"facility_id": seeded["facility"].id, "horizon_days": 7},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert "anomaly_score" in body
    assert "is_anomaly" in body
    assert isinstance(body["anomaly_factors"], list)
    assert len(body["anomaly_factors"]) <= 4
    for factor in body["anomaly_factors"]:
        assert {"feature", "label", "value", "average", "direction", "influence"} <= set(
            factor
        )
