"""Model registry: candidate registration, approval and controlled activation."""
from __future__ import annotations

import json
import os
import re
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import joblib
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import settings
from app.ml.model_store import model_store
from app.models import Facility, ModelRegistryEntry, Prediction, User
from app.utils.dates import utcnow

_VERSION_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,59}$")
_METRIC_KEYS = ("roc_auc", "brier_score", "ece", "mae", "rmse", "positive_rate")


class RegistryError(Exception):
    status_code = 400


class RegistryNotFoundError(RegistryError):
    status_code = 404


class RegistryConflictError(RegistryError):
    status_code = 409


def _models_dir() -> Path:
    return Path(model_store.models_dir)


def _candidates_dir() -> Path:
    return _models_dir() / "candidates"


def _parse_timestamp(value: Any) -> datetime | None:
    if not value:
        return None
    if isinstance(value, datetime):
        parsed = value
    else:
        try:
            parsed = datetime.fromisoformat(str(value))
        except ValueError:
            return None
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(timezone.utc).replace(tzinfo=None)
    return parsed


def _safe_candidate_dir(version: str) -> Path:
    if not _VERSION_PATTERN.match(version):
        raise RegistryError("Invalid model version name")
    path = (_candidates_dir() / version).resolve()
    root = _candidates_dir().resolve()
    if root not in path.parents:
        raise RegistryError("Candidate path escapes the model directory")
    return path


def _atomic_copy(source: Path, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(f".{target.name}.tmp")
    shutil.copyfile(source, temporary)
    os.replace(temporary, target)


def register_candidate(db: Session, version: str | None = None) -> ModelRegistryEntry:
    """Add a trained candidate artifact to the registry (no activation)."""
    candidates = _candidates_dir()
    if version:
        candidate_dir = _safe_candidate_dir(version)
    else:
        available = [
            path
            for path in candidates.glob("*")
            if path.is_dir() and (path / "model_bundle.joblib").is_file()
        ]
        if not available:
            raise RegistryNotFoundError(
                "No trained candidates found. Run `python ml/train.py` first."
            )
        candidate_dir = max(available, key=lambda path: path.stat().st_mtime)
        version = candidate_dir.name

    artifact = candidate_dir / "model_bundle.joblib"
    metrics_path = candidate_dir / "model_metrics.json"
    if not artifact.is_file():
        raise RegistryNotFoundError(f"Candidate {version} has no model_bundle.joblib")
    if not metrics_path.is_file():
        raise RegistryNotFoundError(f"Candidate {version} has no model_metrics.json")

    existing = (
        db.query(ModelRegistryEntry).filter(ModelRegistryEntry.version == version).first()
    )
    if existing is not None:
        raise RegistryConflictError(f"Model version {version} is already registered")

    metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
    if str(metrics.get("version", version)) != version:
        raise RegistryError("Candidate directory name does not match its metrics version")

    dataset = metrics.get("dataset") or {}
    entry = ModelRegistryEntry(
        version=version,
        status="candidate",
        trained_at=_parse_timestamp(metrics.get("trained_at")),
        dataset_version=dataset.get("dataset_version"),
        dataset_sha256=dataset.get("sha256"),
        artifact_path=f"candidates/{version}/model_bundle.joblib",
        metrics=metrics,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


def _entry(db: Session, entry_id: int) -> ModelRegistryEntry:
    entry = db.get(ModelRegistryEntry, entry_id)
    if entry is None:
        raise RegistryNotFoundError(f"Registry entry {entry_id} was not found")
    return entry


def approve_entry(
    db: Session, entry_id: int, admin: User | None = None, notes: str | None = None
) -> ModelRegistryEntry:
    entry = _entry(db, entry_id)
    if entry.status == "rejected":
        raise RegistryConflictError("A rejected candidate cannot be approved")
    if entry.status == "active":
        return entry
    entry.status = "approved"
    if entry.approved_by_id is None:
        entry.approved_by_id = admin.id if admin else None
        entry.approved_at = utcnow()
    if notes:
        entry.notes = notes
    db.commit()
    db.refresh(entry)
    return entry


def reject_entry(
    db: Session, entry_id: int, notes: str | None = None
) -> ModelRegistryEntry:
    entry = _entry(db, entry_id)
    if entry.status == "active":
        raise RegistryConflictError("The active model cannot be rejected")
    entry.status = "rejected"
    if notes:
        entry.notes = notes
    db.commit()
    db.refresh(entry)
    return entry


def activate_entry(db: Session, entry_id: int) -> ModelRegistryEntry:
    """Copy an approved artifact into service and mark it active."""
    entry = _entry(db, entry_id)
    if entry.status == "active":
        return entry
    if entry.status != "approved":
        raise RegistryConflictError("Only an approved candidate can be activated")

    models_dir = _models_dir()
    source = (models_dir / entry.artifact_path).resolve()
    if models_dir.resolve() not in source.parents or not source.is_file():
        raise RegistryNotFoundError("Registered artifact is missing on disk")
    if source.stat().st_size == 0:
        raise RegistryError("Registered artifact is empty")

    try:
        bundle = joblib.load(source)
    except Exception as exc:  # pragma: no cover - corrupt artifact guard
        raise RegistryError(f"Candidate artifact cannot be loaded: {exc}") from exc
    if not isinstance(bundle, dict) or not bundle.get("version"):
        raise RegistryError("Candidate artifact is not a SevaTrack model bundle")

    target = models_dir / "model_bundle.joblib"
    target_metrics = models_dir / "model_metrics.json"
    metrics_source = source.parent / "model_metrics.json"
    previous_bundle = target.read_bytes() if target.is_file() else None
    previous_metrics = target_metrics.read_bytes() if target_metrics.is_file() else None

    try:
        _atomic_copy(source, target)
        if metrics_source.is_file():
            _atomic_copy(metrics_source, target_metrics)

        db.query(ModelRegistryEntry).filter(ModelRegistryEntry.is_active.is_(True)).update(
            {ModelRegistryEntry.is_active: False}
        )
        entry.is_active = True
        entry.status = "active"
        entry.activated_at = utcnow()
        db.commit()
        db.refresh(entry)
        model_store.load(force=True)
    except Exception as exc:  # pragma: no cover - filesystem/reload safety
        db.rollback()
        if previous_bundle is not None:
            target.write_bytes(previous_bundle)
        elif target.exists():
            target.unlink()
        if previous_metrics is not None:
            target_metrics.write_bytes(previous_metrics)
        elif target_metrics.exists():
            target_metrics.unlink()
        raise RegistryError(f"Activation failed and was rolled back: {exc}") from exc
    return entry


def list_entries(db: Session, limit: int = 50) -> list[ModelRegistryEntry]:
    return (
        db.query(ModelRegistryEntry)
        .order_by(ModelRegistryEntry.created_at.desc())
        .limit(limit)
        .all()
    )


def _metrics_summary(metrics: dict[str, Any] | None, target: str) -> dict | None:
    if not metrics or not isinstance(metrics.get(target), dict):
        return None
    section = metrics[target]
    selected_metrics = section.get("selected_metrics") or {}
    return {
        "selected": section.get("selected", "unknown"),
        **{key: selected_metrics.get(key) for key in _METRIC_KEYS},
    }


def _monitoring(db: Session) -> dict:
    total_facilities = db.query(Facility).count()
    latest = (
        db.query(
            Prediction.facility_id,
            func.max(Prediction.prediction_timestamp).label("last_at"),
        )
        .group_by(Prediction.facility_id)
        .all()
    )
    total_predictions = db.query(Prediction).count()
    cutoff = utcnow() - timedelta(days=settings.prediction_staleness_days)
    stale = sum(1 for _, last_at in latest if last_at is not None and last_at < cutoff)
    last_prediction_at = max((last_at for _, last_at in latest if last_at), default=None)
    covered = len(latest)
    return {
        "total_predictions": int(total_predictions),
        "facilities_covered": covered,
        "total_facilities": int(total_facilities),
        "coverage_ratio": round(covered / total_facilities, 4) if total_facilities else 0.0,
        "last_prediction_at": last_prediction_at,
        "stale_predictions": int(stale),
        "stale_after_days": settings.prediction_staleness_days,
    }


def build_status(db: Session) -> dict[str, Any]:
    active = (
        db.query(ModelRegistryEntry)
        .filter(ModelRegistryEntry.is_active.is_(True))
        .first()
    )
    bundle = model_store.summary()
    metrics = active.metrics if active else model_store.metrics()

    if active is not None:
        registry_status = "active"
        version = active.version
        trained_at = active.trained_at
    elif bundle is not None:
        registry_status = "unregistered"
        version = str(bundle.get("version") or "unknown")
        trained_at = _parse_timestamp(bundle.get("trained_at"))
    else:
        registry_status = "missing"
        version = "unavailable"
        trained_at = None

    age_days = None
    if trained_at is not None:
        age_days = round(max(0.0, (utcnow() - trained_at).total_seconds() / 86_400), 2)

    dataset = None
    if isinstance(metrics, dict) and metrics.get("dataset"):
        dataset = metrics["dataset"]
    elif bundle and bundle.get("dataset"):
        dataset = bundle["dataset"]

    return {
        "model_version": version,
        "registry_status": registry_status,
        "trained_at": trained_at,
        "age_days": age_days,
        "staleness_days": settings.model_staleness_days,
        "is_stale": age_days is not None and age_days > settings.model_staleness_days,
        "dataset": dataset,
        "availability": _metrics_summary(metrics, "availability"),
        "failure": _metrics_summary(metrics, "failure"),
        "anomaly": metrics.get("anomaly") if isinstance(metrics, dict) else None,
        "monitoring": _monitoring(db),
    }
