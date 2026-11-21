"""Application configuration loaded from environment variables / .env files."""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_DIR = BACKEND_DIR.parent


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

    secret_key: str = "dev-only-change-me-2b4f1e6a9c8d7e5f3a1b0c2d4e6f8a9b"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 24

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    admin_name: str = "SevaTrack Administrator"
    admin_email: str = "admin@sevatrack.ai"
    admin_password: str = "Admin@12345"

    seed_on_startup: bool = False

    models_dir: str = str(BACKEND_DIR / "app" / "ml" / "models")
    reliability_weights: str = "0.40,0.25,0.20,0.15"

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
