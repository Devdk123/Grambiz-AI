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


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
