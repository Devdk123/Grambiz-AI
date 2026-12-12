"""FastAPI entrypoint for the GramBiz AI backend."""

import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timezone
import sys
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app.api.v1.router import api_v1_router
from app.core.config import get_settings
from app.core.database import check_db_readiness, close_db_pool, init_db_pool
from app.core.exceptions import UpstreamServiceError

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

settings = get_settings()


@asynccontextmanager
async def lifespan(app_instance: FastAPI):
    """Manage startup and shutdown of the database connection pool."""
    await init_db_pool(app_instance)
    try:
        yield
    finally:
        await close_db_pool(app_instance)


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "Business Intelligence API for small-town and rural entrepreneurs in India."
    ),
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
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


class ReadinessResponse(BaseModel):
    """Database readiness response schema."""

    status: str
    database: str
    detail: str
    timestamp: str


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


@app.get(
    "/health/ready",
    response_model=ReadinessResponse,
    tags=["Health"],
    responses={503: {"model": ReadinessResponse}},
)
async def readiness_check(request: Request) -> JSONResponse:
    """Verify PostgreSQL readiness via SELECT 1 without exposing credentials."""
    is_ready, detail = await check_db_readiness(request.app)
    payload = ReadinessResponse(
        status="ready" if is_ready else "unavailable",
        database="connected" if is_ready else "unavailable",
        detail=detail,
        timestamp=datetime.now(timezone.utc).isoformat(),
    )
    return JSONResponse(
        status_code=200 if is_ready else 503,
        content=payload.model_dump(),
    )
