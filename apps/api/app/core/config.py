"""Application configuration loaded from environment variables."""

import os
from functools import lru_cache
from pathlib import Path
from pydantic import BaseModel, Field

API_BASE_DIR = Path(__file__).resolve().parents[2]


def _load_local_env() -> None:
    """Load key=value pairs from apps/api/.env into os.environ if not already set."""
    env_path = API_BASE_DIR / ".env"
    if not env_path.is_file():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


_load_local_env()


def _parse_origins(raw: str) -> list[str]:
    """Parse a comma-separated list of CORS origins."""
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


class Settings(BaseModel):
    """Runtime settings for the GramBiz AI FastAPI service."""

    app_name: str = Field(default="GramBiz AI API")
    app_version: str = Field(default="0.1.0")
    environment: str = Field(default_factory=lambda: os.getenv("ENVIRONMENT", "development"))
    cors_origins: list[str] = Field(
        default_factory=lambda: _parse_origins(
            os.getenv("CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000")
        )
    )
    nominatim_base_url: str = Field(
        default_factory=lambda: os.getenv(
            "NOMINATIM_BASE_URL", "https://nominatim.openstreetmap.org"
        )
    )
    overpass_base_url: str = Field(
        default_factory=lambda: os.getenv(
            "OVERPASS_BASE_URL", "https://overpass-api.de/api/interpreter"
        )
    )
    osm_user_agent: str = Field(
        default_factory=lambda: os.getenv("OSM_USER_AGENT", "GramBizAI/0.1")
    )
    http_timeout_seconds: float = Field(default=15.0)
    nominatim_min_interval_seconds: float = Field(default=1.0)
    nominatim_cache_ttl_seconds: int = Field(default=3600)
    overpass_cache_ttl_seconds: int = Field(default=21600)
    max_radius_meters: int = Field(default=2000)
    cluster_radius_meters: float = Field(
        default_factory=lambda: float(os.getenv("CLUSTER_RADIUS_METERS", "250.0"))
    )
    cluster_min_samples: int = Field(
        default_factory=lambda: int(os.getenv("CLUSTER_MIN_SAMPLES", "3"))
    )
    database_url: str | None = Field(
        default_factory=lambda: os.getenv("DATABASE_URL") or None
    )
    database_ssl_root_cert: str | None = Field(
        default_factory=lambda: os.getenv("DATABASE_SSL_ROOT_CERT") or None
    )
    db_pool_min_size: int = Field(default=1)
    db_pool_max_size: int = Field(default=3)
    db_connect_timeout_seconds: float = Field(default=15.0)
    db_command_timeout_seconds: float = Field(default=15.0)
    supabase_url: str | None = Field(
        default_factory=lambda: (os.getenv("SUPABASE_URL") or "").strip().rstrip("/") or None
    )
    supabase_jwks_cache_ttl_seconds: int = Field(default=300)


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
