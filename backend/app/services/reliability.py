"""Explainable reliability scoring for a facility."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from statistics import mean

from app.core.config import settings


@dataclass
class ReliabilityResult:
    score: float
    components: dict[str, float | None]
    weights: dict[str, float]
    data_sufficiency: str
    notes: list[str] = field(default_factory=list)


def _clip(value: float, low: float = 0.0, high: float = 100.0) -> float:
    return max(low, min(high, value))


def calculate_reliability(
    ops_records: list,
    maintenance_records: list,
    complaint_records: list,
    weights: tuple[float, float, float, float] | None = None,
) -> ReliabilityResult:
    """Weighted 0-100 reliability score.

    Components (weights configurable through RELIABILITY_WEIGHTS):
      * uptime              - historical uptime share (40%)
      * continuity          - share of days without meaningful downtime (25%)
      * maintenance         - completion rate + maintenance downtime (20%)
      * complaints          - resolution rate + speed (15%)
    """
    w_uptime, w_continuity, w_maintenance, w_complaint = weights or settings.reliability_weight_tuple

    daily = {}
    for record in ops_records:
        daily[record.recorded_at.date()] = record

    if not daily:
        return ReliabilityResult(
            score=0.0,
            components={
                "uptime": None,
                "service_continuity": None,
                "maintenance": None,
                "complaint_resolution": None,
            },
            weights={
                "uptime": w_uptime,
                "service_continuity": w_continuity,
                "maintenance": w_maintenance,
                "complaint_resolution": w_complaint,
            },
            data_sufficiency="insufficient",
            notes=["No operational records are available, so reliability cannot be scored."],
        )

    notes: list[str] = []
    records = list(daily.values())

    uptime_score = _clip(mean(record.uptime_hours for record in records) / 24.0 * 100.0)
    continuity_score = _clip(
        sum(1 for record in records if record.downtime_hours <= 0.5) / len(records) * 100.0
    )

    maintenance_score: float | None = None
    if maintenance_records:
        completed = sum(1 for m in maintenance_records if m.maintenance_status == "completed")
        completion = completed / len(maintenance_records) * 100.0
        avg_downtime = mean(m.downtime_duration for m in maintenance_records)
        downtime_score = _clip((1.0 - avg_downtime / 24.0) * 100.0)
        maintenance_score = _clip(0.6 * completion + 0.4 * downtime_score)
    else:
        notes.append("No maintenance records in the last 90 days; maintenance weight redistributed.")

    complaint_score: float | None = None
    if complaint_records:
        resolved = [c for c in complaint_records if c.resolution_status == "resolved"]
        resolution_rate = len(resolved) / len(complaint_records) * 100.0
        if resolved:
            avg_hours = mean(c.resolution_time or 168.0 for c in resolved)
            speed_score = _clip((1.0 - avg_hours / 168.0) * 100.0)
            complaint_score = _clip(0.7 * resolution_rate + 0.3 * speed_score)
        else:
            complaint_score = _clip(0.7 * resolution_rate)
    else:
        notes.append("No complaints recorded in the last 90 days; complaint weight redistributed.")

    components = {
        "uptime": round(uptime_score, 2),
        "service_continuity": round(continuity_score, 2),
        "maintenance": round(maintenance_score, 2) if maintenance_score is not None else None,
        "complaint_resolution": round(complaint_score, 2) if complaint_score is not None else None,
    }

    weights_map = {
        "uptime": w_uptime,
        "service_continuity": w_continuity,
        "maintenance": w_maintenance,
        "complaint_resolution": w_complaint,
    }
    available = {
        key: weights_map[key]
        for key, value in components.items()
        if value is not None and weights_map[key] > 0
    }
    total_weight = sum(available.values())
    if total_weight <= 0:
        relative_weights = {key: 0.0 for key in components}
        score = 0.0
    else:
        relative_weights = {key: (available.get(key, 0.0) / total_weight) for key in components}
        score = sum(components[key] * relative_weights[key] for key in available)

    if len(daily) >= 21:
        sufficiency = "good"
    elif len(daily) >= 7:
        sufficiency = "limited"
        notes.append("Reliability is based on fewer than 21 days of operational records.")
    else:
        sufficiency = "insufficient"
        notes.append("Fewer than 7 days of operational records available; treat with caution.")

    return ReliabilityResult(
        score=round(_clip(score), 2),
        components=components,
        weights={key: round(value, 4) for key, value in relative_weights.items()},
        data_sufficiency=sufficiency,
        notes=notes,
    )


def reliability_window(reference: date) -> tuple[date, date]:
    from datetime import timedelta

    return reference - timedelta(days=89), reference
