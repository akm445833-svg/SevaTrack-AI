"""Startup validation of security-relevant configuration.

Production deployments fail fast on unsafe settings; development surfaces the
same findings as warnings so local work is not blocked.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from urllib.parse import urlparse

from app.core.config import Settings

_DEV_SECRET_MARKER = "dev-only"
# Substrings that mark a secret as a sample value rather than a deployed one.
_PLACEHOLDER_MARKERS = (
    "change-me",
    "changeme",
    "placeholder",
    "replace-me",
    "example",
    "your-secret",
    "secret-key",
    "not-used-in-production",
    "not-for-production",
    "ci-only",
    "ci-admin",
)
_WEAK_SECRETS = {"secret", "supersecret", "mysecret", "password", "testing", "test"}
_WEAK_ADMIN_PASSWORDS = {
    "admin@12345",
    "admin@123",
    "admin12345",
    "password",
    "changeme",
    "admin",
}
SUPPORTED_STORAGE_BACKENDS = {"local", "s3"}
SUPPORTED_EMAIL_PROVIDERS = {"none", "smtp"}


@dataclass
class EnvironmentReport:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors


def _is_placeholder(value: str) -> bool:
    lowered = (value or "").strip().lower()
    return any(marker in lowered for marker in _PLACEHOLDER_MARKERS)


def _weak_admin_password(password: str) -> bool:
    candidate = (password or "").strip()
    return (
        candidate.lower() in _WEAK_ADMIN_PASSWORDS
        or len(candidate) < 12
        or _is_placeholder(candidate)
    )


def _secret_key_problem(secret: str) -> str | None:
    candidate = (secret or "").strip()
    if not candidate:
        return "SECRET_KEY is not set; configure a unique production secret"
    if _is_placeholder(candidate) or candidate.lower().startswith(_DEV_SECRET_MARKER):
        return (
            "SECRET_KEY is the development default or a placeholder; "
            "configure a unique production secret"
        )
    if candidate.lower() in _WEAK_SECRETS:
        return "SECRET_KEY is a known weak value; configure a unique production secret"
    if len(candidate) < 32:
        return "SECRET_KEY should be at least 32 characters"
    if len(set(candidate)) < 8:
        return "SECRET_KEY has too little entropy; configure a unique random secret"
    return None


def validate_environment(settings: Settings) -> EnvironmentReport:
    report = EnvironmentReport()
    production = settings.is_production

    def problem(message: str) -> None:
        if production:
            report.errors.append(message)
        else:
            report.warnings.append(message)

    secret_problem = _secret_key_problem(settings.secret_key or "")
    if secret_problem:
        problem(secret_problem)

    if _weak_admin_password(settings.admin_password):
        problem(
            "ADMIN_PASSWORD is a known default, a placeholder, or shorter than "
            "12 characters"
        )

    if "*" in settings.cors_origin_list:
        # Invalid with credentialed CORS and dangerous even without credentials.
        report.errors.append("CORS_ORIGINS cannot contain '*'")

    if production and settings.database_url.startswith("sqlite"):
        report.errors.append("DATABASE_URL must point to PostgreSQL in production")

    if production and settings.seed_on_startup:
        report.errors.append(
            "SEED_ON_STARTUP must be false in production; load demo data only with "
            "an explicit operator command"
        )
    if production and not settings.require_email_verification:
        report.errors.append(
            "REQUIRE_EMAIL_VERIFICATION must be true in production"
        )

    if settings.storage_backend not in SUPPORTED_STORAGE_BACKENDS:
        report.errors.append(
            f"STORAGE_BACKEND must be one of {sorted(SUPPORTED_STORAGE_BACKENDS)}"
        )
    elif settings.storage_backend == "s3" and not settings.storage_s3_bucket:
        report.errors.append("STORAGE_S3_BUCKET is required when STORAGE_BACKEND=s3")

    if settings.db_pool_mode.strip().lower() not in {"queue", "null"}:
        report.errors.append("DB_POOL_MODE must be 'queue' or 'null'")
    if settings.db_pool_size <= 0 or settings.db_pool_max_overflow < 0:
        report.errors.append(
            "DB_POOL_SIZE must be positive and DB_POOL_MAX_OVERFLOW non-negative"
        )
    if settings.db_connect_timeout_seconds <= 0:
        report.errors.append("DB_CONNECT_TIMEOUT_SECONDS must be positive")

    # Email delivery availability is an operational concern, not an authentication
    # control. An incomplete SMTP configuration therefore never blocks startup:
    # outbound email is reported as unavailable, one-time links are neither sent
    # nor exposed, and unverified accounts stay unverified. Genuine configuration
    # errors (an unknown provider, an out-of-range port) still fail closed.
    provider = settings.email_provider.strip().lower()
    if provider not in SUPPORTED_EMAIL_PROVIDERS:
        report.errors.append(
            f"EMAIL_PROVIDER must be one of {sorted(SUPPORTED_EMAIL_PROVIDERS)}"
        )
    elif provider == "smtp":
        missing = [
            name
            for name, value in (
                ("SMTP_HOST", settings.smtp_host),
                ("SMTP_FROM_EMAIL", settings.smtp_from_email),
            )
            if not value.strip()
        ]
        if missing:
            report.warnings.append(
                "EMAIL_PROVIDER=smtp is missing "
                + ", ".join(missing)
                + "; email delivery stays unavailable until it is configured. "
                "Signups are still created unverified and no message is reported as sent."
            )
        if not 0 < settings.smtp_port <= 65535:
            report.errors.append("SMTP_PORT must be between 1 and 65535")
        if settings.smtp_use_tls and settings.smtp_use_ssl:
            report.warnings.append(
                "SMTP_USE_TLS and SMTP_USE_SSL cannot both be enabled; email "
                "delivery is disabled until one is chosen"
            )
        if production and settings.smtp_configured and not settings.smtp_use_tls:
            report.warnings.append(
                "SMTP_USE_TLS must be true in production; email delivery is "
                "disabled so credentials and links never cross the network in clear text"
            )
        if settings.smtp_host.strip().lower() == "smtp.gmail.com":
            missing_auth = [
                name
                for name, value in (
                    ("SMTP_USERNAME", settings.smtp_username),
                    ("SMTP_PASSWORD", settings.smtp_password),
                )
                if not value.strip()
            ]
            if missing_auth:
                report.warnings.append(
                    "Gmail SMTP requires " + ", ".join(missing_auth)
                    + "; email delivery stays unavailable until those Render secrets exist"
                )
            if settings.smtp_port != 587:
                report.warnings.append(
                    "Gmail SMTP requires SMTP_PORT=587 (STARTTLS submission); "
                    "implicit TLS on port 465 is not supported, so email delivery is disabled"
                )
            if not settings.smtp_use_tls or settings.smtp_use_ssl:
                report.warnings.append(
                    "Gmail SMTP requires SMTP_USE_TLS=true and SMTP_USE_SSL=false; "
                    "email delivery is disabled until both match"
                )
    else:
        report.warnings.append(
            "Email notifications are disabled (EMAIL_PROVIDER=none); email is "
            "reported as unavailable and no delivery is attempted"
        )
    public_url = (settings.app_public_url or "").strip()
    parsed_public = urlparse(public_url)
    if parsed_public.scheme not in {"http", "https"} or not parsed_public.netloc:
        problem("APP_PUBLIC_URL must be an absolute http(s) URL")
    elif production and parsed_public.scheme != "https":
        report.errors.append(
            "APP_PUBLIC_URL must use HTTPS in production so verification and "
            "reset links are not sent over plain text"
        )
    if settings.email_verification_cooldown_seconds < 0:
        report.errors.append("EMAIL_VERIFICATION_COOLDOWN_SECONDS cannot be negative")
    if settings.password_reset_cooldown_seconds < 0:
        report.errors.append("PASSWORD_RESET_COOLDOWN_SECONDS cannot be negative")
    if settings.password_reset_max_requests_per_hour <= 0:
        report.errors.append("PASSWORD_RESET_MAX_REQUESTS_PER_HOUR must be positive")
    if settings.password_reset_rate_limit_per_minute <= 0:
        report.errors.append("PASSWORD_RESET_RATE_LIMIT_PER_MINUTE must be positive")
    if settings.notification_rate_limit_per_hour <= 0:
        report.errors.append("NOTIFICATION_RATE_LIMIT_PER_HOUR must be positive")
    if settings.notification_category_rate_limit_per_hour <= 0:
        report.errors.append("NOTIFICATION_CATEGORY_RATE_LIMIT_PER_HOUR must be positive")
    if settings.notification_email_rate_limit_per_hour <= 0:
        report.errors.append("NOTIFICATION_EMAIL_RATE_LIMIT_PER_HOUR must be positive")
    if settings.email_outbox_max_attempts <= 0:
        report.errors.append("EMAIL_OUTBOX_MAX_ATTEMPTS must be positive")
    if settings.email_verification_max_requests_per_hour <= 0:
        report.errors.append(
            "EMAIL_VERIFICATION_MAX_REQUESTS_PER_HOUR must be positive"
        )
    if settings.email_verification_rate_limit_per_minute <= 0:
        report.errors.append(
            "EMAIL_VERIFICATION_RATE_LIMIT_PER_MINUTE must be positive"
        )
    if production and settings.smtp_configured and settings.smtp_use_ssl:
        report.warnings.append(
            "SMTP_USE_SSL is unsupported; email delivery is disabled until "
            "STARTTLS (SMTP_USE_TLS=true, SMTP_USE_SSL=false) is configured"
        )

    if production and not settings.rate_limit_enabled:
        report.errors.append("RATE_LIMIT_ENABLED must remain on in production")
    if settings.api_rate_limit_per_minute <= 0 or settings.auth_rate_limit_per_minute <= 0:
        if production:
            report.errors.append("API and auth rate limits must be positive in production")
        else:
            report.warnings.append("A non-positive rate limit disables throttling for that scope")
    if settings.max_request_bytes <= 0:
        problem("MAX_REQUEST_BYTES must be positive so request bodies are bounded")

    if production and settings.expose_auth_tokens:
        report.warnings.append(
            "EXPOSE_AUTH_TOKENS is ignored outside development; configure an email "
            "provider before relying on verification or reset links"
        )
    if settings.require_email_verification and not settings.email_delivery_ready:
        report.warnings.append(
            "REQUIRE_EMAIL_VERIFICATION is on but email delivery is not configured; "
            "new signups stay unverified (never auto-verified) until SMTP is "
            "configured, existing verified accounts can still sign in"
        )
    if settings.access_token_expire_minutes > 1440:
        report.warnings.append("ACCESS_TOKEN_EXPIRE_MINUTES is longer than 24 hours")
    if settings.model_staleness_days <= 0:
        problem("MODEL_STALENESS_DAYS must be positive so stale models are reported")
    if settings.prediction_staleness_days <= 0:
        problem("PREDICTION_STALENESS_DAYS must be positive so stale snapshots are reported")
    if production and not settings.trust_proxy_headers:
        report.warnings.append(
            "TRUST_PROXY_HEADERS is off; client addresses behind a proxy will be "
            "recorded as the proxy instead"
        )

    if settings.geocoding_enabled:
        agent = (settings.geocoding_user_agent or "").strip()
        if not agent or "example" in agent.lower():
            problem(
                "GEOCODING_USER_AGENT must identify the deployment; the public "
                "Nominatim service blocks anonymous clients"
            )
        if settings.geocoding_cache_ttl_seconds <= 0:
            problem("GEOCODING_CACHE_TTL_SECONDS must be positive while geocoding is enabled")
        if settings.geocoding_rate_limit_per_minute <= 0:
            problem(
                "GEOCODING_RATE_LIMIT_PER_MINUTE must be positive while geocoding is enabled"
            )
        if (
            "nominatim" in settings.geocoding_base_url.lower()
            and settings.geocoding_min_interval_seconds < 1.0
        ):
            problem(
                "GEOCODING_MIN_INTERVAL_SECONDS below 1.0 violates the public "
                "Nominatim usage policy"
            )
        if not settings.geocoding_base_url.startswith("https://"):
            report.warnings.append("GEOCODING_BASE_URL is not HTTPS")
    return report
