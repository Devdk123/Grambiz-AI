"""Application configuration loaded from environment variables."""

import os
from functools import lru_cache
from pydantic import BaseModel, Field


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


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
