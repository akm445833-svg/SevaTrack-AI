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
    # Phase A additions for imported open-data records. Appending keeps existing
    # FACILITY_TYPE_CODES indexes stable; inference clamps codes above 9 because
    # the served model was trained on the original ten categories.
    "Hospital",
    "Clinic",
    "Bus Stop",
    "Railway Station",
    # Public-service categories introduced with the open-data facility module.
    # As above, appending keeps the original ten model category codes stable.
    "College",
    "University",
    "Community Centre",
    "Government Office",
    "Public Shelter",
    "School",
    "Police Station",
    "Fire Station",
    "Metro Station",
    "Bus Route",
    "Metro Route",
    "Train",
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

# Citizen-report workflow (Phase 2). The seeded historical complaint records above
# remain unchanged for ML features; citizen submissions use these categories.
CITIZEN_COMPLAINT_CATEGORIES: list[str] = [
    "unavailable",
    "damaged",
    "cleanliness_issue",
    "maintenance_required",
    "safety_concern",
    "other",
    # Public-service reporting categories. Stored in the same workflow so that
    # every report keeps one audit trail and one moderation process.
    "facility_closed",
    "incorrect_address",
    "incorrect_phone",
    "water_not_working",
    "toilet_not_working",
    "bus_disruption",
    "incorrect_schedule",
    "incorrect_photo",
]

COMPLAINT_STATUSES: list[str] = [
    "submitted",
    "under_review",
    "approved",
    "rejected",
    "assigned",
    "in_progress",
    "resolved",
    "closed",
]

COMPLAINT_STATUS_TRANSITIONS: dict[str, list[str]] = {
    "submitted": ["under_review", "rejected"],
    "under_review": ["approved", "rejected"],
    "approved": ["assigned", "in_progress"],
    "assigned": ["in_progress"],
    "in_progress": ["resolved"],
    "resolved": ["closed"],
    "rejected": [],
    "closed": [],
}

COMPLAINT_PRIORITIES: list[str] = ["low", "medium", "high", "critical"]
COMPLAINT_TERMINAL_STATUSES: list[str] = ["rejected", "closed"]

# Attachment validation: declared MIME type must map to an allowed extension and
# the file's magic bytes must match the declared type.
COMPLAINT_IMAGE_TYPES: dict[str, tuple[str, ...]] = {
    "image/jpeg": (".jpg", ".jpeg"),
    "image/png": (".png",),
    "image/webp": (".webp",),
}
COMPLAINT_IMAGE_EXTENSIONS: dict[str, str] = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}

RISK_CATEGORIES = [
    (0.0, 0.25, "Low"),
    (0.25, 0.50, "Moderate"),
    (0.50, 0.75, "High"),
    (0.75, 1.01, "Critical"),
]

DATA_SOURCE_SYNTHETIC = "demo-simulation"

# Authentication and RBAC (Phase 4). Tokens are stored hashed; plaintext values
# only ever exist in the response that creates them.
USER_ROLES: list[str] = ["citizen", "admin"]
AUTH_TOKEN_PURPOSES: list[str] = ["email_verification", "password_reset"]
AUDIT_ACTIONS: list[str] = [
    "register",
    "login_success",
    "login_failed",
    "login_locked",
    "logout",
    "token_refreshed",
    "refresh_reuse_detected",
    "email_verification_requested",
    "email_verified",
    "password_reset_requested",
    "password_reset",
    "password_changed",
    "user_role_changed",
    "user_locked",
    "user_unlocked",
    "storage_cleanup",
    "data_source_created",
    "data_source_updated",
    "data_source_deleted",
    "facility_import_committed",
]

# Data provenance and trust. Verification is always an explicit administrator action;
# imported or seeded records are never promoted automatically.
DATA_ORIGINS: list[str] = [
    "official",
    "admin",
    "citizen_report",
    "synthetic_demo",
    "open_data",
    "authorized_feed",
    "other",
]
VERIFICATION_STATUSES: list[str] = ["unverified", "verified", "rejected"]

# Data-source registry (Phase A). Open-data sources are imported under their
# published licence; authorized feeds require documented provider permission.
DATA_SOURCE_KINDS: list[str] = ["open_data", "authorized_feed"]
DATA_SOURCE_TYPES: list[str] = [
    "openstreetmap",
    "gtfs",
    "open_government",
    "authorized_api",
    "manual_entry",
    "citizen_reports",
]
SERVICE_DOMAINS: list[str] = ["healthcare", "transport", "public_facilities", "other"]
PHOTO_PROVENANCE_TYPES: list[str] = ["admin_upload", "licensed_source"]
PHOTO_APPROVAL_STATUSES: list[str] = ["pending", "approved", "rejected"]
IMPORT_KINDS: list[str] = ["osm_overpass", "facility_csv", "doctor_csv", "gtfs", "railway_csv"]
IMPORT_STATUSES: list[str] = ["succeeded", "partial", "failed"]
LIVE_FEED_UNAVAILABLE = (
    "Live tracking is currently unavailable. Showing published schedules."
)
RAILWAY_LIVE_UNAVAILABLE = "Live railway information is not currently configured."
HEALTHCARE_LIVE_UNAVAILABLE = (
    "Live bed, blood-bank and emergency availability is not currently configured. "
    "Values are shown only when supported by an authorised, timestamped source."
)
OFFICIAL_OPD_DISCLAIMER = (
    "OPD schedules are published timetables, not live availability. Confirm with the "
    "hospital before travelling."
)
TRANSPORT_MODES: list[str] = ["bus", "train", "metro", "ferry"]
GTFS_ROUTE_TYPES: list[str] = [
    "tram",
    "metro",
    "rail",
    "bus",
    "ferry",
    "cable_tram",
    "aerial_lift",
    "funicular",
    "trolleybus",
    "monorail",
]
SCHEDULE_DISCLAIMER = (
    "Times shown come from published source timetables. They are not live "
    "vehicle positions, running status or guaranteed arrival times."
)
OSM_ATTRIBUTION = "© OpenStreetMap contributors, ODbL 1.0"
OSM_LICENSE_NAME = "Open Database License (ODbL) 1.0"
OSM_LICENSE_URL = "https://opendatacommons.org/licenses/odbl/1-0/"
VERIFICATION_ACTIONS: list[str] = ["verified", "rejected"]
SYNTHETIC_SOURCE_NAME = "SevaTrack synthetic demonstration dataset (seed 42)"

# Reasonable per-day values used as fallbacks when a facility has sparse history.
DEFAULT_UPTIME_HOURS = 20.0
DEFAULT_UTILIZATION_RATE = 0.55
