"""Train the SevaTrack AI models from the synthetic demonstration dataset.

Outputs a single joblib bundle consumed by the FastAPI backend:
    backend/app/ml/models/model_bundle.joblib

Models:
  * Availability: logistic regression, random forest, XGBoost (best ROC-AUC wins)
  * Failure risk: same comparison
  * Anomaly detection: Isolation Forest
"""
from __future__ import annotations

import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    brier_score_loss,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.ml.features import FEATURE_COLUMNS, build_training_frame  # noqa: E402

SEED = 42
RAW_DIR = ROOT / "ml" / "data" / "raw"
PROCESSED_DIR = ROOT / "ml" / "data" / "processed"
BACKEND_MODELS_DIR = ROOT / "backend" / "app" / "ml" / "models"
MIRROR_MODELS_DIR = ROOT / "ml" / "saved_models"
EVAL_DIR = ROOT / "ml" / "evaluation"


def _load_raw() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    facilities = pd.read_csv(RAW_DIR / "facilities.csv")
    ops = pd.read_csv(RAW_DIR / "operational_records.csv")
    maint = pd.read_csv(RAW_DIR / "maintenance_records.csv")
    comp = pd.read_csv(RAW_DIR / "complaints.csv")

    ops = ops.rename(columns={"recorded_at": "date"})
    maint = maint.rename(columns={"maintenance_date": "date"})
    comp = comp.rename(columns={"complaint_date": "date"})

    maint["is_completed"] = (maint["maintenance_status"] == "completed").astype(float)
    comp["is_resolved"] = (comp["resolution_status"] == "resolved").astype(float)
    comp["resolution_hours"] = comp["resolution_time"].fillna(0.0)
    return facilities, ops, maint, comp


def _metrics(y_true: np.ndarray, proba: np.ndarray, threshold: float = 0.5) -> dict:
    pred = (proba >= threshold).astype(int)
    return {
        "roc_auc": float(roc_auc_score(y_true, proba)),
        "accuracy": float(accuracy_score(y_true, pred)),
        "precision": float(precision_score(y_true, pred, zero_division=0)),
        "recall": float(recall_score(y_true, pred, zero_division=0)),
        "f1": float(f1_score(y_true, pred, zero_division=0)),
        "brier_score": float(brier_score_loss(y_true, proba)),
        "positive_rate": float(np.mean(y_true)),
    }


def _importances(model, feature_names: list[str]) -> dict[str, float]:
    values = None
    if hasattr(model, "feature_importances_"):
        values = np.asarray(model.feature_importances_, dtype=float)
    elif hasattr(model, "coef_"):
        values = np.abs(np.asarray(model.coef_, dtype=float)).ravel()
    elif isinstance(model, Pipeline):
        final = model.steps[-1][1]
        if hasattr(final, "coef_"):
            values = np.abs(np.asarray(final.coef_, dtype=float)).ravel()
    if values is None or len(values) != len(feature_names):
        return {}
    total = values.sum() or 1.0
    return {name: float(value / total) for name, value in zip(feature_names, values)}


def _candidate_models(y_train: np.ndarray) -> dict:
    pos = max(int(y_train.sum()), 1)
    neg = max(int(len(y_train) - pos), 1)
    models: dict = {
        "logistic_regression": Pipeline(
            [
                ("scaler", StandardScaler()),
                (
                    "clf",
                    LogisticRegression(
                        max_iter=2000, class_weight="balanced", random_state=SEED, n_jobs=-1
                    ),
                ),
            ]
        ),
        "random_forest": RandomForestClassifier(
            n_estimators=220,
            max_depth=14,
            min_samples_leaf=4,
            class_weight="balanced_subsample",
            n_jobs=-1,
            random_state=SEED,
        ),
    }
    try:
        from xgboost import XGBClassifier

        models["xgboost"] = XGBClassifier(
            n_estimators=260,
            max_depth=6,
            learning_rate=0.06,
            subsample=0.85,
            colsample_bytree=0.85,
            min_child_weight=3,
            scale_pos_weight=neg / pos,
            objective="binary:logistic",
            eval_metric="logloss",
            tree_method="hist",
            n_jobs=-1,
            random_state=SEED,
        )
    except Exception as exc:  # pragma: no cover - optional dependency
        print(f"[warn] XGBoost unavailable, continuing without it: {exc}")
    return models


def _train_target(
    name: str,
    X_train: pd.DataFrame,
    y_train: np.ndarray,
    X_test: pd.DataFrame,
    y_test: np.ndarray,
) -> dict:
    models = _candidate_models(y_train)
    results: dict = {"models": {}, "metrics": {}}
    best_name = None
    best_auc = -1.0

    for model_name, model in models.items():
        print(f"[train] {name}: {model_name} ...", flush=True)
        model.fit(X_train, y_train)
        proba = model.predict_proba(X_test)[:, 1]
        scores = _metrics(y_test, proba)
        results["models"][model_name] = model
        results["metrics"][model_name] = scores
        print(
            f"        ROC-AUC={scores['roc_auc']:.4f} F1={scores['f1']:.4f} "
            f"Recall={scores['recall']:.4f} Brier={scores['brier_score']:.4f}"
        )
        if scores["roc_auc"] > best_auc:
            best_auc = scores["roc_auc"]
            best_name = model_name

    assert best_name is not None
    results["selected"] = best_name
    results["selected_metrics"] = results["metrics"][best_name]
    results["importances"] = _importances(results["models"][best_name], FEATURE_COLUMNS)
    return results


def main() -> None:
    for directory in (PROCESSED_DIR, BACKEND_MODELS_DIR, MIRROR_MODELS_DIR, EVAL_DIR):
        directory.mkdir(parents=True, exist_ok=True)

    print("Loading synthetic dataset ...", flush=True)
    facilities, ops, maint, comp = _load_raw()
    print(f"  facilities={len(facilities)} ops={len(ops)} maintenance={len(maint)} complaints={len(comp)}")

    print("Building leak-free rolling features ...", flush=True)
    frame = build_training_frame(facilities, ops, maint, comp)
    if frame.empty:
        raise SystemExit("Training frame is empty - check the dataset")
    frame = frame.sort_values("as_of_date").reset_index(drop=True)
    print(f"  feature rows: {len(frame):,}")

    dates = np.sort(frame["as_of_date"].unique())
    cutoff = pd.Timestamp(dates[int(len(dates) * 0.8)])
    purge = pd.Timedelta(days=7)
    train = frame[frame["as_of_date"] < cutoff - purge]
    test = frame[frame["as_of_date"] >= cutoff]
    if train.empty or test.empty:
        raise SystemExit("Chronological split produced an empty partition")
    print(f"  train={len(train):,} (< {cutoff.date()}) test={len(test):,} (>= {cutoff.date()})")

    X_train = train[FEATURE_COLUMNS].astype(float)
    X_test = test[FEATURE_COLUMNS].astype(float)

    availability = _train_target(
        "availability",
        X_train,
        train["availability_label"].astype(int).to_numpy(),
        X_test,
        test["availability_label"].astype(int).to_numpy(),
    )
    failure = _train_target(
        "failure_risk",
        X_train,
        train["failure_label"].astype(int).to_numpy(),
        X_test,
        test["failure_label"].astype(int).to_numpy(),
    )

    print("[train] Isolation Forest ...", flush=True)
    iso = IsolationForest(
        n_estimators=250, contamination=0.03, random_state=SEED, n_jobs=-1
    )
    iso.fit(X_train)
    decision = iso.decision_function(X_train)
    anomaly = {
        "model": iso,
        "decision_mean": float(np.mean(decision)),
        "decision_std": float(np.std(decision) or 1.0),
        "contamination": 0.03,
    }

    version = f"sevatrack-{datetime.now(timezone.utc).strftime('%Y%m%d')}-1.0"
    feature_stats = {
        col: {
            "mean": float(X_train[col].mean()),
            "std": float(X_train[col].std() or 1.0),
        }
        for col in FEATURE_COLUMNS
    }
    bundle = {
        "version": version,
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "feature_columns": FEATURE_COLUMNS,
        "feature_stats": feature_stats,
        "availability": availability,
        "failure": failure,
        "anomaly": anomaly,
        "training": {
            "rows": int(len(frame)),
            "train_rows": int(len(train)),
            "test_rows": int(len(test)),
            "facilities": int(facilities["facility_id"].nunique()),
            "train_end": str((cutoff - purge).date()),
            "test_start": str(cutoff.date()),
            "availability_positive_rate": float(frame["availability_label"].mean()),
            "failure_positive_rate": float(frame["failure_label"].mean()),
            "split": "chronological (80/20 with 7-day purge)",
        },
    }

    target = BACKEND_MODELS_DIR / "model_bundle.joblib"
    joblib.dump(bundle, target, compress=3)
    shutil.copyfile(target, MIRROR_MODELS_DIR / "model_bundle.joblib")

    metrics_payload = {
        "version": version,
        "trained_at": bundle["trained_at"],
        "training": bundle["training"],
        "availability": {
            "selected": availability["selected"],
            "selected_metrics": availability["selected_metrics"],
            "models": availability["metrics"],
            "feature_importance": availability["importances"],
        },
        "failure": {
            "selected": failure["selected"],
            "selected_metrics": failure["selected_metrics"],
            "models": failure["metrics"],
            "feature_importance": failure["importances"],
        },
    }
    (EVAL_DIR / "model_metrics.json").write_text(json.dumps(metrics_payload, indent=2), encoding="utf-8")
    (BACKEND_MODELS_DIR / "model_metrics.json").write_text(
        json.dumps(metrics_payload, indent=2), encoding="utf-8"
    )
    frame[FEATURE_COLUMNS + ["facility_id", "as_of_date", "availability_label", "failure_label"]].to_csv(
        PROCESSED_DIR / "features.csv", index=False
    )

    print("\nModel bundle written:", target)
    print("Selected availability model:", availability["selected"])
    print("Selected failure model     :", failure["selected"])
    print(f"Availability ROC-AUC       : {availability['selected_metrics']['roc_auc']:.4f}")
    print(f"Failure ROC-AUC            : {failure['selected_metrics']['roc_auc']:.4f}")


if __name__ == "__main__":
    main()
