"""Shared constants used by the API and the ML pipeline."""
from __future__ import annotations

FACILITY_TYPES: list[str] = [
    "Government Hospital",
    "Government Clinic",
    "Public Toilet",
    "Drinking Water Facility",
    "Government School",
    "Bus Station",
    "Railway Facility",
    "Public Parking",
    "Community Shelter",
    "Other Public Infrastructure",
]

FACILITY_TYPE_CODES: dict[str, int] = {name: idx for idx, name in enumerate(FACILITY_TYPES)}

OPERATIONAL_STATUSES = ["operational", "partial", "down"]
MAINTENANCE_STATUSES = ["completed", "scheduled", "overdue"]
MAINTENANCE_TYPES = [
    "routine_inspection",
    "preventive",
    "corrective",
    "emergency_repair",
    "cleaning",
]
COMPLAINT_CATEGORIES = [
    "cleanliness",
    "water_supply",
    "electricity",
    "staff_behavior",
    "infrastructure_damage",
    "safety",
    "accessibility",
    "other",
]
RESOLUTION_STATUSES = ["resolved", "in_progress", "pending"]

RISK_CATEGORIES = [
    (0.0, 0.25, "Low"),
    (0.25, 0.50, "Moderate"),
    (0.50, 0.75, "High"),
    (0.75, 1.01, "Critical"),
]

DATA_SOURCE_SYNTHETIC = "demo-simulation"

# Data provenance and trust. Verification is always an explicit administrator action;
# imported or seeded records are never promoted automatically.
DATA_ORIGINS: list[str] = [
    "official",
    "admin",
    "citizen_report",
    "synthetic_demo",
    "other",
]
VERIFICATION_STATUSES: list[str] = ["unverified", "verified", "rejected"]
VERIFICATION_ACTIONS: list[str] = ["verified", "rejected"]
SYNTHETIC_SOURCE_NAME = "SevaTrack synthetic demonstration dataset (seed 42)"

# Reasonable per-day values used as fallbacks when a facility has sparse history.
DEFAULT_UPTIME_HOURS = 20.0
DEFAULT_UTILIZATION_RATE = 0.55
