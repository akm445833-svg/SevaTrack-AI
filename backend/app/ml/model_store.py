"""Loads the trained model bundle and serves inference for the API."""
from __future__ import annotations

import json
import logging
import threading
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

from app.core.config import settings
from app.ml.features import FEATURE_COLUMNS

logger = logging.getLogger(__name__)

FEATURE_LABELS = {
    "facility_type_code": "Facility category",
    "uptime_mean_7d": "Uptime (7-day average)",
    "uptime_mean_30d": "Uptime (30-day average)",
    "downtime_sum_7d": "Downtime hours (7-day)",
    "downtime_sum_30d": "Downtime hours (30-day)",
    "downtime_days_30d": "Downtime days (30-day)",
    "downtime_days_90d": "Downtime days (90-day)",
    "utilization_mean_7d": "Utilization (7-day average)",
    "utilization_mean_30d": "Utilization (30-day average)",
    "maintenance_count_30d": "Maintenance events (30-day)",
    "maintenance_downtime_90d": "Maintenance downtime (90-day)",
    "maintenance_completion_ratio_90d": "Maintenance completion rate (90-day)",
    "days_since_last_maintenance": "Days since last maintenance",
    "complaint_count_30d": "Complaints (30-day)",
    "complaint_count_90d": "Complaints (90-day)",
    "avg_resolution_hours_90d": "Average complaint resolution hours (90-day)",
    "open_complaint_ratio_90d": "Unresolved complaint ratio (90-day)",
    "days_since_last_complaint": "Days since last complaint",
    "record_count_30d": "Telemetry records (30-day)",
    "days_since_last_record": "Days since last telemetry record",
    "day_of_week": "Day of week",
    "is_weekend": "Weekend",
    "month": "Month",
}


class ModelUnavailableError(RuntimeError):
    """Raised when the trained model bundle cannot be loaded."""


class ModelStore:
    def __init__(self, models_dir: str | Path | None = None) -> None:
        self.models_dir = Path(models_dir or settings.models_dir)
        self._bundle: dict[str, Any] | None = None
        self._error: str | None = None
        self._lock = threading.Lock()

    # ------------------------------------------------------------------ loading
    def load(self, force: bool = False) -> dict[str, Any]:
        with self._lock:
            if self._bundle is not None and not force:
                return self._bundle
            path = self.models_dir / "model_bundle.joblib"
            if not path.exists():
                self._error = f"Model bundle not found at {path}. Run `python ml/train.py`."
                raise ModelUnavailableError(self._error)
            logger.info("Loading model bundle from %s", path)
            try:
                self._bundle = joblib.load(path)
                self._error = None
            except Exception as exc:  # pragma: no cover - deployment safety
                self._error = f"Failed to load model bundle: {exc}"
                raise ModelUnavailableError(self._error) from exc
            return self._bundle

    @property
    def error(self) -> str | None:
        return self._error

    def is_available(self) -> bool:
        try:
            self.load()
            return True
        except ModelUnavailableError:
            return False

    # ------------------------------------------------------------------ helpers
    def _frame(self, vector: dict[str, float]) -> pd.DataFrame:
        bundle = self.load()
        columns = bundle.get("feature_columns", FEATURE_COLUMNS)
        missing = [col for col in columns if col not in vector]
        if missing:
            raise ValueError(f"Feature vector missing columns: {missing}")
        return pd.DataFrame([{col: float(vector[col]) for col in columns}])

    def _probs(self, target: str, vector: dict[str, float]) -> dict[str, float]:
        bundle = self.load()
        frame = self._frame(vector)
        section = bundle[target]
        selected = section.get("selected")
        calibrator = section.get("calibrator")
        result: dict[str, float] = {}
        for name, model in section["models"].items():
            try:
                if calibrator is not None and name == selected:
                    probability = float(calibrator.predict_proba(frame)[0, 1])
                else:
                    probability = float(model.predict_proba(frame)[0, 1])
                result[name] = float(np.clip(probability, 0.0, 1.0))
            except Exception as exc:  # pragma: no cover
                logger.warning("Model %s failed (%s): %s", name, target, exc)
        if not result:
            raise ModelUnavailableError(f"No {target} models could produce a prediction")
        return result

    def predict_availability(self, vector: dict[str, float]) -> dict[str, float]:
        return self._probs("availability", vector)

    def predict_failure(self, vector: dict[str, float]) -> dict[str, float]:
        return self._probs("failure", vector)

    def anomaly(self, vector: dict[str, float]) -> dict[str, Any]:
        bundle = self.load()
        frame = self._frame(vector)
        anomaly = bundle.get("anomaly")
        if not anomaly:
            return {"score": None, "is_anomaly": None}
        model = anomaly["model"]
        decision = float(model.decision_function(frame)[0])
        mean = float(anomaly.get("decision_mean", 0.0))
        std = float(anomaly.get("decision_std", 1.0) or 1.0)
        score = 100.0 * float(np.clip(0.5 + (mean - decision) / (6.0 * std), 0.0, 1.0))
        return {
            "score": round(score, 2),
            "is_anomaly": bool(decision < 0),
            "decision": decision,
        }

    @staticmethod
    def agreement(probabilities: dict[str, float]) -> float:
        if len(probabilities) <= 1:
            return 0.75
        values = np.array(list(probabilities.values()), dtype=float)
        spread = float(values.std())
        return float(np.clip(1.0 - 2.0 * spread, 0.0, 1.0))

    def contributions(
        self, vector: dict[str, float], target: str, top_n: int = 5
    ) -> list[dict[str, Any]]:
        bundle = self.load()
        stats = bundle.get("feature_stats", {})
        importances = bundle[target].get("importances", {})
        if not stats or not importances:
            return []
        scored = []
        for feature, importance in importances.items():
            if feature not in stats:
                continue
            mean = float(stats[feature]["mean"])
            std = float(stats[feature]["std"] or 1.0)
            value = float(vector.get(feature, mean))
            z = (value - mean) / std
            influence = abs(importance * z)
            scored.append(
                {
                    "feature": feature,
                    "label": FEATURE_LABELS.get(feature, feature),
                    "value": round(value, 4),
                    "average": round(mean, 4),
                    "direction": "above_average" if z >= 0 else "below_average",
                    "influence": influence,
                    "z_score": z,
                }
            )
        scored.sort(key=lambda item: item["influence"], reverse=True)
        top = scored[:top_n]
        max_influence = top[0]["influence"] if top and top[0]["influence"] > 0 else 1.0
        for item in top:
            item["influence"] = round(100.0 * item["influence"] / max_influence, 2)
            item.pop("z_score", None)
        return top

    def anomaly_contributions(
        self, vector: dict[str, float], top_n: int = 4
    ) -> list[dict[str, Any]]:
        """Explain an anomaly by the features furthest from the training baseline."""
        bundle = self.load()
        stats = bundle.get("feature_stats", {})
        if not stats:
            return []
        scored = []
        for feature, summary in stats.items():
            mean = float(summary["mean"])
            std = float(summary["std"] or 1.0)
            value = float(vector.get(feature, mean))
            z = (value - mean) / std
            scored.append(
                {
                    "feature": feature,
                    "label": FEATURE_LABELS.get(feature, feature),
                    "value": round(value, 4),
                    "average": round(mean, 4),
                    "direction": "above_average" if z >= 0 else "below_average",
                    "influence": abs(z),
                }
            )
        scored.sort(key=lambda item: item["influence"], reverse=True)
        top = scored[:top_n]
        max_influence = top[0]["influence"] if top and top[0]["influence"] > 0 else 1.0
        for item in top:
            item["influence"] = round(100.0 * item["influence"] / max_influence, 2)
        return top

    def summary(self) -> dict[str, Any] | None:
        try:
            bundle = self.load()
        except ModelUnavailableError:
            return None
        return {
            "version": bundle.get("version"),
            "trained_at": bundle.get("trained_at"),
            "dataset": bundle.get("dataset", {}),
            "training": bundle.get("training", {}),
        }

    def metrics(self) -> dict[str, Any] | None:
        path = self.models_dir / "model_metrics.json"
        if not path.exists():
            return None
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return None


model_store = ModelStore()
