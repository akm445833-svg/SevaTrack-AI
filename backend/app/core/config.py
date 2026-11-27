"""Application configuration loaded from environment variables / .env files."""
import os
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_DIR = BACKEND_DIR.parent

# Vercel sets VERCEL=1 in both the build and the function runtime. Only /tmp is
# writable there, so file-backed defaults must not point inside the bundle.
ON_VERCEL = bool(os.environ.get("VERCEL"))
EPHEMERAL_DIR = Path("/tmp/sevatrack") if ON_VERCEL else BACKEND_DIR


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(PROJECT_DIR / ".env"), str(BACKEND_DIR / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "SevaTrack AI"
    app_description: str = (
        "AI-based public facility availability and reliability prediction system."
    )
    environment: str = "development"
    api_v1_prefix: str = "/api/v1"
    version: str = "1.0.0"

    database_url: str = f"sqlite:///{BACKEND_DIR / 'sevatrack.db'}"
    sql_echo: bool = False

    # Database connection pooling. Serverless platforms (Vercel) should use a
    # small pool or DB_POOL_MODE=null so concurrent function instances do not
    # exhaust PostgreSQL's connection limit. A pooled Neon endpoint (a
    # "-pooler" host) pairs well with DB_POOL_MODE=null.
    db_pool_mode: str = "null" if ON_VERCEL else "queue"  # queue | null
    db_pool_size: int = 5
    db_pool_max_overflow: int = 5
    db_pool_recycle_seconds: int = 300
    db_connect_timeout_seconds: int = 10

    secret_key: str = "dev-only-change-me-2b4f1e6a9c8d7e5f3a1b0c2d4e6f8a9b"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    refresh_token_expire_days: int = 30
    password_min_length: int = 10
    login_max_attempts: int = 5
    login_window_minutes: int = 15
    login_lockout_minutes: int = 15
    require_email_verification: bool = False
    email_verification_expire_hours: int = 24
    email_verification_max_requests_per_hour: int = 5
    email_verification_rate_limit_per_minute: int = 6
    # Per-address cooldown between successfully delivered messages. A failed
    # delivery does not start the cooldown, so the user can retry immediately.
    email_verification_cooldown_seconds: int = 300
    password_reset_expire_minutes: int = 30
    password_reset_max_requests_per_hour: int = 5
    password_reset_rate_limit_per_minute: int = 4
    password_reset_cooldown_seconds: int = 300
    # Development convenience: return one-time verification/reset tokens in the
    # API response because no email provider is configured yet. Never enabled
    # outside development, regardless of this flag.
    expose_auth_tokens: bool = True
    enable_api_docs: bool = True
    rate_limit_enabled: bool = True
    api_rate_limit_per_minute: int = 600
    auth_rate_limit_per_minute: int = 120
    assistant_rate_limit_per_minute: int = 20
    # Hard cap on a single request body. Streamed uploads are additionally
    # capped by their own limits; this rejects obviously oversized bodies even
    # when the endpoint limit is larger (for example a 25 MB GTFS archive).
    max_request_bytes: int = 64 * 1024 * 1024
    # Only enable behind a proxy you control (Render/Vercel) so X-Forwarded-For
    # cannot be spoofed by direct clients.
    trust_proxy_headers: bool = False

    # Location search. The default public Nominatim endpoint requires a
    # descriptive User-Agent and at most one request per second, so results are
    # cached and outbound calls are serialised.
    geocoding_enabled: bool = True
    geocoding_base_url: str = "https://nominatim.openstreetmap.org"
    geocoding_user_agent: str = "SevaTrackAI/1.0 (academic demonstration project)"
    geocoding_timeout_seconds: float = 8.0
    geocoding_cache_ttl_seconds: int = 86400
    geocoding_min_interval_seconds: float = 1.0
    geocoding_rate_limit_per_minute: int = 20
    geocoding_country_codes: str = "in"

    # OpenStreetMap Overpass import (Phase A). Previews are always explicit;
    # nothing is written until an administrator confirms a commit.
    osm_overpass_url: str = "https://overpass-api.de/api/interpreter"
    osm_user_agent: str = "SevaTrackAI/1.0 (academic demonstration project; OSM import)"
    osm_timeout_seconds: float = 25.0
    osm_max_preview_rows: int = 500
    # Resumable tiled imports. Each request processes a bounded number of tiles
    # within a wall-clock budget, persists progress to disk, and never accepts a
    # nationwide extract. Dense tiles are subdivided instead of being abandoned.
    osm_checkpoint_dir: str = str(EPHEMERAL_DIR / "import_checkpoints")
    osm_tile_default_degrees: float = 0.10
    osm_tile_min_degrees: float = 0.01
    osm_tile_max_degrees: float = 0.50
    osm_tile_max_area_square_degrees: float = 4.0
    osm_tile_max_total: int = 400
    osm_tile_max_per_request: int = 20
    osm_tile_request_budget_seconds: float = 20.0
    osm_tile_max_attempts: int = 3

    # Transport live feeds. These are adapters, not simulated data: when a URL
    # or credential is absent the API reports live tracking as unavailable and
    # the UI shows published schedules only.
    gtfs_realtime_url: str = ""
    gtfs_realtime_api_key: str = ""
    railway_live_api_url: str = ""
    railway_live_api_key: str = ""
    transport_live_max_age_minutes: int = 30

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    admin_name: str = "SevaTrack Administrator"
    admin_email: str = "admin@sevatrack.ai"
    admin_password: str = "Admin@12345"

    seed_on_startup: bool = False

    models_dir: str = str(BACKEND_DIR / "app" / "ml" / "models")
    model_staleness_days: int = 30
    prediction_staleness_days: int = 7
    reliability_weights: str = "0.40,0.25,0.20,0.15"

    # Citizen complaint intake. Uploads live outside any public/static directory.
    complaints_upload_dir: str = str(EPHEMERAL_DIR / "uploads" / "complaints")
    complaint_max_attachments: int = 3
    complaint_attachment_max_bytes: int = 5 * 1024 * 1024
    complaint_rate_limit_per_hour: int = 5
    complaint_rate_limit_per_day: int = 10

    # Storage abstraction. Local disk is the development default; S3-compatible
    # object storage is selected with STORAGE_BACKEND=s3 and never serves files
    # through a public static mount.
    storage_backend: str = "local"
    storage_local_dir: str = str(EPHEMERAL_DIR / "uploads")
    storage_s3_bucket: str = ""
    storage_s3_prefix: str = "sevatrack"
    storage_s3_region: str = ""
    storage_s3_endpoint_url: str = ""
    storage_s3_access_key_id: str = ""
    storage_s3_secret_access_key: str = ""
    storage_s3_use_ssl: bool = True
    facility_image_max_bytes: int = 5 * 1024 * 1024
    facility_image_max_count: int = 8
    orphan_grace_hours: int = 24

    # Notification delivery. In-app notifications always work. Email is only
    # sent when EMAIL_PROVIDER is configured; otherwise the API reports email as
    # unavailable instead of pretending a message was delivered.
    app_public_url: str = "http://localhost:5173"
    email_provider: str = "none"  # none | smtp
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from_email: str = ""
    smtp_from_name: str = "SevaTrack AI"
    smtp_use_tls: bool = True
    smtp_use_ssl: bool = False
    smtp_timeout_seconds: float = 10.0
    email_outbox_max_attempts: int = 3
    email_outbox_batch_size: int = 20
    email_retry_base_seconds: int = 300
    notification_rate_limit_per_hour: int = 60
    notification_category_rate_limit_per_hour: int = 20
    notification_email_rate_limit_per_hour: int = 10

    @property
    def smtp_configured(self) -> bool:
        return (
            self.email_provider.strip().lower() == "smtp"
            and bool(self.smtp_host.strip())
            and bool(self.smtp_from_email.strip())
        )

    @property
    def email_delivery_ready(self) -> bool:
        """Whether an email can actually be handed to a provider.

        Production requires STARTTLS, so a structurally complete but unencrypted
        SMTP configuration is reported as unavailable instead of silently used.
        """
        if not self.smtp_configured or self.smtp_use_ssl:
            return False
        if self.smtp_use_tls and self.smtp_use_ssl:
            return False
        if self.is_production and not self.smtp_use_tls:
            return False
        if self.smtp_host.strip().lower() == "smtp.gmail.com":
            if not self.smtp_username.strip() or not self.smtp_password.strip():
                return False
            if self.smtp_port != 587:
                return False
        return True

    @property
    def smtp_from_header(self) -> str:
        name = self.smtp_from_name.strip()
        address = self.smtp_from_email.strip()
        return f"{name} <{address}>" if name else address

    @property
    def facility_image_dir(self) -> str:
        return str(Path(self.storage_local_dir) / "facilities")

    @property
    def is_production(self) -> bool:
        return self.environment.strip().lower() in {"production", "prod"}

    @property
    def is_development(self) -> bool:
        return self.environment.strip().lower() in {"development", "dev", "testing", "test"}

    @property
    def dev_auth_tokens_enabled(self) -> bool:
        return self.expose_auth_tokens and self.is_development

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def reliability_weight_tuple(self) -> tuple[float, float, float, float]:
        parts = [float(p) for p in self.reliability_weights.split(",")]
        if len(parts) != 4:
            raise ValueError("RELIABILITY_WEIGHTS must contain 4 comma separated numbers")
        total = sum(parts)
        if total <= 0:
            raise ValueError("RELIABILITY_WEIGHTS must sum to a positive value")
        return tuple(p / total for p in parts)  # type: ignore[return-value]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
