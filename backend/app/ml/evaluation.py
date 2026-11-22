"""Calibration and error metrics shared by training and the test suite."""
from __future__ import annotations

from typing import Any

import numpy as np
from sklearn.metrics import (
    accuracy_score,
    brier_score_loss,
    f1_score,
    log_loss,
    precision_score,
    recall_score,
    roc_auc_score,
)

METRIC_THRESHOLD = 0.5
CALIBRATION_BINS = 10


def expected_calibration_error(
    y_true: np.ndarray, proba: np.ndarray, bins: int = CALIBRATION_BINS
) -> float:
    """Mean absolute gap between predicted and observed rates across score bins."""
    y_true = np.asarray(y_true, dtype=float)
    proba = np.asarray(proba, dtype=float)
    if len(y_true) == 0:
        return 0.0
    edges = np.linspace(0.0, 1.0, bins + 1)
    total = 0.0
    for index in range(bins):
        low, high = edges[index], edges[index + 1]
        last = index == bins - 1
        mask = (proba >= low) & (proba <= high) if last else (proba >= low) & (proba < high)
        if not mask.any():
            continue
        gap = abs(float(proba[mask].mean()) - float(y_true[mask].mean()))
        total += gap * float(mask.mean())
    return float(total)


def calibration_table(
    y_true: np.ndarray, proba: np.ndarray, bins: int = CALIBRATION_BINS
) -> list[dict[str, Any]]:
    y_true = np.asarray(y_true, dtype=float)
    proba = np.asarray(proba, dtype=float)
    edges = np.linspace(0.0, 1.0, bins + 1)
    table = []
    for index in range(bins):
        low, high = edges[index], edges[index + 1]
        last = index == bins - 1
        mask = (proba >= low) & (proba <= high) if last else (proba >= low) & (proba < high)
        count = int(mask.sum())
        table.append(
            {
                "lower": round(float(low), 2),
                "upper": round(float(high), 2),
                "count": count,
                "mean_probability": round(float(proba[mask].mean()), 4) if count else None,
                "observed_rate": round(float(y_true[mask].mean()), 4) if count else None,
            }
        )
    return table


def classification_metrics(
    y_true: np.ndarray, proba: np.ndarray, threshold: float = METRIC_THRESHOLD
) -> dict[str, float]:
    """Probability quality metrics on the 0–1 scale, including calibration error."""
    y_true = np.asarray(y_true, dtype=int)
    proba = np.asarray(proba, dtype=float)
    pred = (proba >= threshold).astype(int)
    try:
        auc = float(roc_auc_score(y_true, proba))
        if not np.isfinite(auc):
            auc = 0.5
    except ValueError:
        auc = 0.5  # single-class slice; AUC is undefined, report chance
    errors = np.abs(proba - y_true)
    return {
        "roc_auc": auc,
        "accuracy": float(accuracy_score(y_true, pred)),
        "precision": float(precision_score(y_true, pred, zero_division=0)),
        "recall": float(recall_score(y_true, pred, zero_division=0)),
        "f1": float(f1_score(y_true, pred, zero_division=0)),
        "brier_score": float(brier_score_loss(y_true, proba)),
        "log_loss": float(log_loss(y_true, np.clip(proba, 1e-6, 1 - 1e-6), labels=[0, 1])),
        "ece": expected_calibration_error(y_true, proba),
        "mae": float(errors.mean()),
        "rmse": float(np.sqrt(np.mean(errors**2))),
        "positive_rate": float(np.mean(y_true)),
    }
