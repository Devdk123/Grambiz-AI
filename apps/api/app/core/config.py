"""Application configuration loaded from environment variables."""

import os
from functools import lru_cache
from pathlib import Path
from pydantic import BaseModel, Field, field_validator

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


def _parse_csv_list(raw: str) -> list[str]:
    """Parse a comma-separated environment setting into stripped non-empty items."""
    return [item.strip() for item in raw.split(",") if item.strip()]


def _parse_bool(raw: str, default: bool = False) -> bool:
    val = raw.strip().lower()
    if val in {"1", "true", "yes", "on"}:
        return True
    if val in {"0", "false", "no", "off"}:
        return False
    return default


class Settings(BaseModel):
    """Runtime settings for the GramBiz AI FastAPI service."""

    app_name: str = Field(default="GramBiz AI API")
    app_version: str = Field(default="0.1.0")
    environment: str = Field(default_factory=lambda: os.getenv("ENVIRONMENT", "development"))
    enable_api_docs: bool = Field(
        default_factory=lambda: _parse_bool(
            os.getenv("ENABLE_API_DOCS", "true" if os.getenv("ENVIRONMENT", "development") != "production" else "false")
        )
    )
    cors_origins: list[str] = Field(
        default_factory=lambda: _parse_csv_list(
            os.getenv("CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000")
        )
    )
    allowed_hosts: list[str] = Field(
        default_factory=lambda: _parse_csv_list(
            os.getenv("ALLOWED_HOSTS", "localhost,127.0.0.1,testserver")
        )
    )
    trusted_proxy_ips: list[str] = Field(
        default_factory=lambda: _parse_csv_list(os.getenv("TRUSTED_PROXY_IPS", ""))
    )
    max_request_body_bytes: int = Field(
        default_factory=lambda: int(os.getenv("MAX_REQUEST_BODY_BYTES", "65536"))
    )
    rate_limit_enabled: bool = Field(
        default_factory=lambda: _parse_bool(os.getenv("RATE_LIMIT_ENABLED", "true"), default=True)
    )
    rate_limit_window_seconds: int = Field(
        default_factory=lambda: int(os.getenv("RATE_LIMIT_WINDOW_SECONDS", "60"))
    )
    rate_limit_locations_per_window: int = Field(
        default_factory=lambda: int(os.getenv("RATE_LIMIT_LOCATIONS_PER_MIN", "30"))
    )
    rate_limit_places_per_window: int = Field(
        default_factory=lambda: int(os.getenv("RATE_LIMIT_PLACES_PER_MIN", "30"))
    )
    rate_limit_market_per_window: int = Field(
        default_factory=lambda: int(os.getenv("RATE_LIMIT_MARKET_PER_MIN", "20"))
    )
    rate_limit_feasibility_per_window: int = Field(
        default_factory=lambda: int(os.getenv("RATE_LIMIT_FEASIBILITY_PER_MIN", "60"))
    )
    rate_limit_reports_read_per_window: int = Field(
        default_factory=lambda: int(os.getenv("RATE_LIMIT_REPORTS_READ_PER_MIN", "60"))
    )
    rate_limit_reports_write_per_window: int = Field(
        default_factory=lambda: int(os.getenv("RATE_LIMIT_REPORTS_WRITE_PER_MIN", "15"))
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

    @field_validator("cors_origins")
    @classmethod
    def validate_cors_origins(cls, origins: list[str]) -> list[str]:
        """Disallow wildcard origins because credentialed requests are enabled."""
        if any(origin == "*" for origin in origins):
            raise ValueError("Wildcard '*' CORS origin is not allowed with credentials.")
        return origins


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()


def validate_production_settings(settings: Settings) -> list[str]:
    """Return names of missing or unsafe settings for production (never values)."""
    issues: list[str] = []
    if not settings.database_url:
        issues.append("DATABASE_URL")
    if not settings.database_ssl_root_cert:
        issues.append("DATABASE_SSL_ROOT_CERT")
    if not settings.supabase_url:
        issues.append("SUPABASE_URL")
    if not settings.cors_origins:
        issues.append("CORS_ORIGINS")
    if not settings.allowed_hosts:
        issues.append("ALLOWED_HOSTS")

    admin_url = os.getenv("DATABASE_ADMIN_URL")
    if admin_url and settings.database_url and admin_url.strip() == settings.database_url.strip():
        issues.append("DATABASE_URL (must not use DATABASE_ADMIN_URL)")
    return issues
