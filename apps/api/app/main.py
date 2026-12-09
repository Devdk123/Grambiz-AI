"""FastAPI entrypoint for the GramBiz AI backend."""

from datetime import datetime, timezone
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app.api.v1.router import api_v1_router
from app.core.config import get_settings
from app.core.exceptions import UpstreamServiceError

settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "Business Intelligence API for small-town and rural entrepreneurs in India."
    ),
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_v1_router)


@app.exception_handler(UpstreamServiceError)
async def upstream_service_exception_handler(
    _request: Request, exc: UpstreamServiceError
) -> JSONResponse:
    """Return structured JSON errors for upstream Nominatim/Overpass failures."""
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.message, "provider": exc.provider},
    )


class HealthResponse(BaseModel):
    """Health check response schema."""

    status: str
    service: str
    version: str
    environment: str
    timestamp: str


class RootResponse(BaseModel):
    """Root metadata response schema."""

    service: str
    version: str
    docs: str
    health: str


@app.get("/", response_model=RootResponse, tags=["Meta"])
def read_root() -> RootResponse:
    """Return basic service metadata and documentation links."""
    return RootResponse(
        service=settings.app_name,
        version=settings.app_version,
        docs="/docs",
        health="/health",
    )


@app.get("/health", response_model=HealthResponse, tags=["Health"])
def health_check() -> HealthResponse:
    """Return service liveness and environment metadata."""
    return HealthResponse(
        status="ok",
        service="grambiz-ai-api",
        version=settings.app_version,
        environment=settings.environment,
        timestamp=datetime.now(timezone.utc).isoformat(),
    )
