"""Feature engineering shared by model training and online inference.

The same daily aggregation + rolling window logic is used in both paths so that
training and serving cannot drift apart. All windows only look backwards from the
as-of date, which prevents target leakage.
"""
from __future__ import annotations

from datetime import date, timedelta

import numpy as np
import pandas as pd

from app.core.constants import (
    DEFAULT_UPTIME_HOURS,
    DEFAULT_UTILIZATION_RATE,
    FACILITY_TYPE_CODES,
)

FEATURE_COLUMNS: list[str] = [
    "facility_type_code",
    "uptime_mean_7d",
    "uptime_mean_30d",
    "downtime_sum_7d",
    "downtime_sum_30d",
    "downtime_days_30d",
    "downtime_days_90d",
    "utilization_mean_7d",
    "utilization_mean_30d",
    "maintenance_count_30d",
    "maintenance_downtime_90d",
    "maintenance_completion_ratio_90d",
    "days_since_last_maintenance",
    "complaint_count_30d",
    "complaint_count_90d",
    "avg_resolution_hours_90d",
    "open_complaint_ratio_90d",
    "days_since_last_complaint",
    "record_count_30d",
    "days_since_last_record",
    "day_of_week",
    "is_weekend",
    "month",
]

# Fallbacks applied identically at train and serve time for sparse facilities.
FEATURE_DEFAULTS: dict[str, float] = {
    "facility_type_code": 9,
    "uptime_mean_7d": DEFAULT_UPTIME_HOURS,
    "uptime_mean_30d": DEFAULT_UPTIME_HOURS,
    "downtime_sum_7d": 0.0,
    "downtime_sum_30d": 0.0,
    "downtime_days_30d": 0.0,
    "downtime_days_90d": 0.0,
    "utilization_mean_7d": DEFAULT_UTILIZATION_RATE,
    "utilization_mean_30d": DEFAULT_UTILIZATION_RATE,
    "maintenance_count_30d": 0.0,
    "maintenance_downtime_90d": 0.0,
    "maintenance_completion_ratio_90d": 0.5,
    "days_since_last_maintenance": 999.0,
    "complaint_count_30d": 0.0,
    "complaint_count_90d": 0.0,
    "avg_resolution_hours_90d": 24.0,
    "open_complaint_ratio_90d": 0.0,
    "days_since_last_complaint": 999.0,
    "record_count_30d": 0.0,
    "days_since_last_record": 999.0,
    "day_of_week": 0.0,
    "is_weekend": 0.0,
    "month": 1.0,
}

OPS_COLUMNS = ["uptime_hours", "downtime_hours", "utilization_rate", "operational_num"]

STATUS_TO_NUM = {"operational": 1.0, "partial": 0.5, "down": 0.0}


def _normalise_dates(frame: pd.DataFrame) -> pd.DataFrame:
    if frame.empty:
        return frame.copy()
    out = frame.copy()
    out["date"] = pd.to_datetime(out["date"]).dt.normalize()
    return out


def _last_event_gap(index: pd.DatetimeIndex, event_dates: pd.Series) -> pd.Series:
    """Days since the most recent event for each day in the index (999 if none)."""
    idx_series = pd.Series(index, index=index)
    last = event_dates.ffill()
    gap = (idx_series - last).dt.days
    return gap.fillna(999.0).clip(upper=999.0)


def build_daily_frame(
    ops: pd.DataFrame,
    maint: pd.DataFrame,
    comp: pd.DataFrame,
    start: date,
    end: date,
) -> pd.DataFrame:
    """Combine ops/maintenance/complaints into one row-per-day frame."""
    if end < start:
        end = start
    index = pd.date_range(start=pd.Timestamp(start), end=pd.Timestamp(end), freq="D")
    daily = pd.DataFrame(index=index)

    ops = _normalise_dates(ops)
    if not ops.empty:
        ops = ops.drop_duplicates(subset="date", keep="last").set_index("date").sort_index()
        ops = ops.reindex(index)
        for col in OPS_COLUMNS:
            daily[col] = ops[col]
    else:
        for col in OPS_COLUMNS:
            daily[col] = np.nan

    daily["has_record"] = daily["uptime_hours"].notna()

    maint = _normalise_dates(maint)
    daily["maint_count_daily"] = 0.0
    daily["maint_downtime_daily"] = 0.0
    daily["maint_completed_daily"] = 0.0
    if not maint.empty:
        grouped = maint.groupby("date").agg(
            maint_count_daily=("is_completed", "size"),
            maint_completed_daily=("is_completed", "sum"),
            maint_downtime_daily=("downtime_duration", "sum"),
        )
        grouped = grouped.reindex(index)
        for col in ("maint_count_daily", "maint_downtime_daily", "maint_completed_daily"):
            daily[col] = grouped[col].fillna(0.0)

    comp = _normalise_dates(comp)
    daily["complaint_count_daily"] = 0.0
    daily["complaint_resolved_daily"] = 0.0
    daily["complaint_resolution_hours_daily"] = 0.0
    if not comp.empty:
        grouped = comp.groupby("date").agg(
            complaint_count_daily=("is_resolved", "size"),
            complaint_resolved_daily=("is_resolved", "sum"),
            complaint_resolution_hours_daily=("resolution_hours", "sum"),
        )
        grouped = grouped.reindex(index)
        for col in (
            "complaint_count_daily",
            "complaint_resolved_daily",
            "complaint_resolution_hours_daily",
        ):
            daily[col] = grouped[col].fillna(0.0)

    return daily


def compute_rolling_features(
    daily: pd.DataFrame, facility_type_code: int, target_dates: pd.Series
) -> pd.DataFrame:
    """Rolling aggregates as of each day; calendar features from the target date."""
    feats = pd.DataFrame(index=daily.index)
    uptime = daily["uptime_hours"]
    downtime = daily["downtime_hours"]
    utilization = daily["utilization_rate"]

    feats["uptime_mean_7d"] = uptime.rolling("7D", min_periods=1).mean()
    feats["uptime_mean_30d"] = uptime.rolling("30D", min_periods=1).mean()
    feats["downtime_sum_7d"] = downtime.rolling("7D", min_periods=1).sum()
    feats["downtime_sum_30d"] = downtime.rolling("30D", min_periods=1).sum()

    downtime_days = downtime.apply(
        lambda v: np.nan if pd.isna(v) else float(v > 0.5)
    )
    feats["downtime_days_30d"] = downtime_days.rolling("30D", min_periods=1).sum()
    feats["downtime_days_90d"] = downtime_days.rolling("90D", min_periods=1).sum()

    feats["utilization_mean_7d"] = utilization.rolling("7D", min_periods=1).mean()
    feats["utilization_mean_30d"] = utilization.rolling("30D", min_periods=1).mean()

    feats["maintenance_count_30d"] = (
        daily["maint_count_daily"].rolling("30D", min_periods=1).sum()
    )
    feats["maintenance_downtime_90d"] = (
        daily["maint_downtime_daily"].rolling("90D", min_periods=1).sum()
    )
    maint_count_90 = daily["maint_count_daily"].rolling("90D", min_periods=1).sum()
    maint_completed_90 = daily["maint_completed_daily"].rolling("90D", min_periods=1).sum()
    ratio = maint_completed_90 / maint_count_90.replace(0, np.nan)
    feats["maintenance_completion_ratio_90d"] = ratio.fillna(0.5)

    idx_series = pd.Series(daily.index, index=daily.index)
    maint_event = idx_series.where(daily["maint_count_daily"] > 0)
    feats["days_since_last_maintenance"] = _last_event_gap(daily.index, maint_event)

    feats["complaint_count_30d"] = (
        daily["complaint_count_daily"].rolling("30D", min_periods=1).sum()
    )
    feats["complaint_count_90d"] = (
        daily["complaint_count_daily"].rolling("90D", min_periods=1).sum()
    )
    resolved_90 = daily["complaint_resolved_daily"].rolling("90D", min_periods=1).sum()
    resolution_hours_90 = (
        daily["complaint_resolution_hours_daily"].rolling("90D", min_periods=1).sum()
    )
    avg_resolution = resolution_hours_90 / resolved_90.replace(0, np.nan)
    feats["avg_resolution_hours_90d"] = avg_resolution.fillna(24.0)
    complaints_90 = feats["complaint_count_90d"].replace(0, np.nan)
    feats["open_complaint_ratio_90d"] = (
        (1.0 - (resolved_90 / complaints_90)).fillna(0.0).clip(lower=0.0, upper=1.0)
    )

    comp_event = idx_series.where(daily["complaint_count_daily"] > 0)
    feats["days_since_last_complaint"] = _last_event_gap(daily.index, comp_event)

    feats["record_count_30d"] = (
        daily["has_record"].astype(float).rolling("30D", min_periods=1).sum()
    )
    record_event = idx_series.where(daily["has_record"])
    feats["days_since_last_record"] = _last_event_gap(daily.index, record_event)

    feats["facility_type_code"] = float(facility_type_code)

    target = pd.to_datetime(
        pd.Series(list(target_dates), index=getattr(target_dates, "index", daily.index))
    )
    if len(target) != len(daily):
        target = target.reindex(daily.index)
    feats["day_of_week"] = target.dt.dayofweek.astype(float)
    feats["is_weekend"] = (target.dt.dayofweek >= 5).astype(float)
    feats["month"] = target.dt.month.astype(float)

    return feats[FEATURE_COLUMNS]


def add_future_labels(daily: pd.DataFrame) -> pd.DataFrame:
    """Next-day availability and next-7-day failure labels (never used as features)."""
    labels = pd.DataFrame(index=daily.index)
    next_operational = daily["operational_num"].shift(-1)
    next_downtime = daily["downtime_hours"].shift(-1)
    availability = ((next_operational >= 1.0) & (next_downtime <= 0.5)).astype(float)
    availability[next_operational.isna()] = np.nan
    labels["availability_label"] = availability

    shifted = daily["downtime_hours"].shift(-1)
    future_max = shifted.iloc[::-1].rolling(7, min_periods=1).max().iloc[::-1]
    failure = (future_max > 2.0).astype(float)
    failure[future_max.isna()] = np.nan
    labels["failure_label"] = failure
    return labels


def _ops_frame(rows: list[dict]) -> pd.DataFrame:
    if not rows:
        return pd.DataFrame(columns=["date", *OPS_COLUMNS])
    frame = pd.DataFrame(rows)
    if "operational_num" not in frame:
        frame["operational_num"] = frame.get("operational_status", "").map(STATUS_TO_NUM)
    return frame[["date", *OPS_COLUMNS]]


def _maintenance_frame(rows: list[dict]) -> pd.DataFrame:
    if not rows:
        return pd.DataFrame(columns=["date", "downtime_duration", "is_completed"])
    return pd.DataFrame(rows)[["date", "downtime_duration", "is_completed"]]


def _complaints_frame(rows: list[dict]) -> pd.DataFrame:
    if not rows:
        return pd.DataFrame(columns=["date", "resolution_hours", "is_resolved"])
    return pd.DataFrame(rows)[["date", "resolution_hours", "is_resolved"]]


def build_training_frame(
    facilities: pd.DataFrame,
    ops: pd.DataFrame,
    maint: pd.DataFrame,
    comp: pd.DataFrame,
    min_history_days: int = 14,
    tail_days: int = 7,
) -> pd.DataFrame:
    """Build one feature row per facility per day plus future labels.

    `facilities` must contain columns: facility_id, facility_type.
    """
    ops = _normalise_dates(ops)
    maint = _normalise_dates(maint)
    comp = _normalise_dates(comp)

    if "operational_num" not in ops:
        ops["operational_num"] = ops["operational_status"].map(STATUS_TO_NUM)

    frames: list[pd.DataFrame] = []
    for row in facilities.itertuples(index=False):
        fid = row.facility_id
        f_ops = ops[ops["facility_id"] == fid]
        if f_ops.empty:
            continue
        f_maint = maint[maint["facility_id"] == fid]
        f_comp = comp[comp["facility_id"] == fid]

        start = f_ops["date"].min().date()
        end = f_ops["date"].max().date()
        daily = build_daily_frame(
            f_ops[["date", *OPS_COLUMNS]],
            f_maint[["date", "downtime_duration", "is_completed"]],
            f_comp[["date", "resolution_hours", "is_resolved"]],
            start,
            end,
        )
        if len(daily) <= min_history_days + tail_days:
            continue

        labels = add_future_labels(daily)
        target_dates = pd.Series(
            daily.index + pd.Timedelta(days=1), index=daily.index
        )
        code = FACILITY_TYPE_CODES.get(row.facility_type, 9)
        feats = compute_rolling_features(daily, code, target_dates)
        combined = feats.join(labels)
        combined["facility_id"] = fid
        combined["as_of_date"] = daily.index
        combined = combined.iloc[min_history_days : len(combined) - tail_days]
        frames.append(combined)

    if not frames:
        return pd.DataFrame()

    result = pd.concat(frames, ignore_index=True)
    result = result.dropna(subset=["availability_label", "failure_label"])
    for col in FEATURE_COLUMNS:
        result[col] = result[col].fillna(FEATURE_DEFAULTS[col])
    return result


def build_inference_features(
    facility_type: str,
    ops_rows: list[dict],
    maintenance_rows: list[dict],
    complaint_rows: list[dict],
    last_record_date: date,
    target_date: date,
) -> tuple[dict[str, float], dict[str, object]]:
    """Compute the feature vector used for a single facility forecast."""
    code = FACILITY_TYPE_CODES.get(facility_type, 9)
    as_of = target_date - timedelta(days=1)
    end = max(as_of, last_record_date)
    start = end - timedelta(days=89)
    if as_of < start:
        as_of = start

    ops = _ops_frame(ops_rows)
    maint = _maintenance_frame(maintenance_rows)
    comp = _complaints_frame(complaint_rows)

    daily = build_daily_frame(ops, maint, comp, start, end)
    target_series = pd.Series([pd.Timestamp(target_date)], index=daily.index[-1:])
    feats = compute_rolling_features(daily, code, target_series)
    row = feats.iloc[-1]
    vector = {
        col: float(row[col]) if pd.notna(row[col]) else FEATURE_DEFAULTS[col]
        for col in FEATURE_COLUMNS
    }
    vector["facility_type_code"] = float(code)
    vector["day_of_week"] = float(pd.Timestamp(target_date).dayofweek)
    vector["is_weekend"] = float(pd.Timestamp(target_date).dayofweek >= 5)
    vector["month"] = float(pd.Timestamp(target_date).month)

    history_days = int(daily["has_record"].sum())
    quality = {
        "history_days": history_days,
        "record_count_30d": vector["record_count_30d"],
        "days_since_last_record": max(0, (pd.Timestamp(as_of) - pd.Timestamp(last_record_date)).days),
        "sufficient_data": history_days >= 7,
    }
    return vector, quality
