"""FastAPI entrypoint for the GramBiz AI backend."""

import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timezone
import logging
import re
import sys
import time
from uuid import uuid4
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app.api.v1.router import api_v1_router
from app.core.config import get_settings, validate_production_settings
from app.core.database import check_db_readiness, close_db_pool, init_db_pool
from app.core.exceptions import UpstreamServiceError
from app.core.logging import configure_logging, request_id_ctx
from app.core.rate_limit import InMemoryRateLimitBackend

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

settings = get_settings()
configure_logging(settings.environment)
logger = logging.getLogger(__name__)
_REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


@asynccontextmanager
async def lifespan(app_instance: FastAPI):
    """Validate production config, then manage database pool and rate limiter lifecycle."""
    runtime_settings = get_settings()
    if runtime_settings.environment.lower() == "production":
        issues = validate_production_settings(runtime_settings)
        if issues:
            raise RuntimeError(
                "Missing or invalid production configuration: " + ", ".join(issues)
            )
    app_instance.state.rate_limiter = InMemoryRateLimitBackend()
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
    debug=False,
    docs_url="/docs" if settings.enable_api_docs else None,
    redoc_url="/redoc" if settings.enable_api_docs else None,
    openapi_url="/openapi.json" if settings.enable_api_docs else None,
    lifespan=lifespan,
)


class _RequestTooLargeError(Exception):
    """Internal sentinel raised when streamed request body exceeds limit."""


@app.middleware("http")
async def security_and_correlation_middleware(request: Request, call_next):
    """Bind request correlation ID, enforce body size limit, log latency, and set security headers."""
    raw_req_id = request.headers.get("x-request-id", "")
    req_id = raw_req_id if _REQUEST_ID_PATTERN.match(raw_req_id) else uuid4().hex
    token = request_id_ctx.set(req_id)
    start_ts = time.perf_counter()
    status_code = 500

    try:
        max_bytes = get_settings().max_request_body_bytes
        content_length = request.headers.get("content-length")
        if content_length is not None:
            try:
                if int(content_length) > max_bytes:
                    status_code = 413
                    resp = JSONResponse(
                        status_code=413,
                        content={
                            "detail": "Request body exceeds maximum allowed size.",
                            "code": "payload_too_large",
                            "request_id": req_id,
                        },
                    )
                    resp.headers["X-Request-ID"] = req_id
                    return resp
            except ValueError:
                status_code = 400
                resp = JSONResponse(
                    status_code=400,
                    content={
                        "detail": "Invalid Content-Length header.",
                        "code": "invalid_content_length",
                        "request_id": req_id,
                    },
                )
                resp.headers["X-Request-ID"] = req_id
                return resp

        if request.method in {"POST", "PUT", "PATCH"}:
            original_receive = request._receive
            received_bytes = 0

            async def limited_receive():
                nonlocal received_bytes
                message = await original_receive()
                if message.get("type") == "http.request":
                    body_chunk = message.get("body", b"")
                    received_bytes += len(body_chunk)
                    if received_bytes > max_bytes:
                        raise _RequestTooLargeError()
                return message

            request._receive = limited_receive

        try:
            response = await call_next(request)
        except _RequestTooLargeError:
            response = JSONResponse(
                status_code=413,
                content={
                    "detail": "Request body exceeds maximum allowed size.",
                    "code": "payload_too_large",
                    "request_id": req_id,
                },
            )

        status_code = response.status_code
        response.headers["X-Request-ID"] = req_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = (
            "geolocation=(), microphone=(), camera=()"
        )
        return response
    finally:
        duration_ms = (time.perf_counter() - start_ts) * 1000.0
        route = request.scope.get("route")
        route_path = getattr(route, "path", request.url.path)
        error_class = (
            "server_error"
            if status_code >= 500
            else "client_error"
            if status_code >= 400
            else "none"
        )
        log_fn = logger.error if status_code >= 500 else logger.info
        log_fn(
            "http_request method=%s route=%s status=%s duration_ms=%.2f error_class=%s",
            request.method,
            route_path,
            status_code,
            duration_ms,
            error_class,
        )
        request_id_ctx.reset(token)


app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept", "X-Request-ID"],
    expose_headers=["X-Request-ID", "Retry-After"],
)

if settings.allowed_hosts:
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.allowed_hosts)

app.include_router(api_v1_router)


@app.exception_handler(UpstreamServiceError)
async def upstream_service_exception_handler(
    _request: Request, exc: UpstreamServiceError
) -> JSONResponse:
    """Return structured JSON errors for upstream Nominatim/Overpass failures."""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "detail": exc.message,
            "provider": exc.provider,
            "request_id": request_id_ctx.get("-"),
        },
    )


@app.exception_handler(HTTPException)
async def http_exception_handler(
    _request: Request, exc: HTTPException
) -> JSONResponse:
    """Return consistent JSON error payloads for HTTPException without leaking internals."""
    content: dict[str, object] = {
        "detail": exc.detail,
        "request_id": request_id_ctx.get("-"),
    }
    if exc.status_code == 429:
        content["code"] = "rate_limit_exceeded"
    return JSONResponse(
        status_code=exc.status_code,
        content=content,
        headers=exc.headers,
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    _request: Request, exc: RequestValidationError
) -> JSONResponse:
    """Return safe 422 validation errors without exposing internal input values."""
    sanitized_errors = [
        {"loc": err.get("loc", []), "msg": err.get("msg", "Invalid input"), "type": err.get("type", "value_error")}
        for err in exc.errors()
    ]
    return JSONResponse(
        status_code=422,
        content={
            "detail": sanitized_errors,
            "code": "validation_error",
            "request_id": request_id_ctx.get("-"),
        },
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(
    _request: Request, exc: Exception
) -> JSONResponse:
    """Fail safely on unhandled errors without exposing stack traces or SQL details."""
    logger.error("Unhandled API exception: %s", type(exc).__name__)
    return JSONResponse(
        status_code=500,
        content={
            "detail": "An internal server error occurred.",
            "code": "internal_server_error",
            "request_id": request_id_ctx.get("-"),
        },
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


@app.get("/health/live", response_model=HealthResponse, tags=["Health"])
def liveness_check() -> HealthResponse:
    """Process liveness probe independent of PostgreSQL connectivity."""
    return HealthResponse(
        status="alive",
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
