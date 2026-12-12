"""Async PostgreSQL connection pool manager using Psycopg 3 and verify-full TLS."""

from collections.abc import AsyncIterator
import logging
import socket
from pathlib import Path
from urllib.parse import unquote

from fastapi import FastAPI, HTTPException, Request
from psycopg import AsyncConnection, OperationalError
from psycopg_pool import AsyncConnectionPool

from app.core.config import API_BASE_DIR, Settings, get_settings

logger = logging.getLogger(__name__)


def _parse_postgres_uri(dsn: str) -> dict[str, str | int]:
    """Parse a PostgreSQL URI safely without logging credentials."""
    if not (dsn.startswith("postgresql://") or dsn.startswith("postgres://")):
        raise ValueError("DATABASE_URL must use postgresql:// or postgres:// scheme.")

    rest = dsn.split("://", 1)[1]
    if "@" not in rest or "/" not in rest.rsplit("@", 1)[1]:
        raise ValueError("DATABASE_URL format is invalid.")

    userinfo, hostpart = rest.rsplit("@", 1)
    if ":" not in userinfo:
        raise ValueError("DATABASE_URL must include username and password.")

    user, password = userinfo.split(":", 1)
    hostport, dbquery = hostpart.split("/", 1)
    dbname = dbquery.split("?", 1)[0]
    if ":" in hostport:
        host, port_str = hostport.rsplit(":", 1)
        port = int(port_str)
    else:
        host = hostport
        port = 5432

    if not host or not dbname or not user or not password:
        raise ValueError("DATABASE_URL is missing required connection fields.")

    return {
        "host": host,
        "port": port,
        "dbname": dbname,
        "user": unquote(user),
        "password": unquote(password),
    }


def _resolve_ssl_root_cert(cert_setting: str | None) -> Path:
    """Resolve and validate the Supabase CA certificate path."""
    if not cert_setting:
        raise ValueError("DATABASE_SSL_ROOT_CERT is required for verify-full TLS.")

    cert_path = Path(cert_setting)
    if not cert_path.is_absolute():
        cert_path = API_BASE_DIR / cert_path
    if not cert_path.is_file():
        raise FileNotFoundError("Configured DATABASE_SSL_ROOT_CERT file was not found.")
    return cert_path


def _resolve_ipv4_hostaddr(host: str, port: int) -> str:
    """Resolve an IPv4 address dynamically via AF_INET while keeping host for TLS SNI."""
    infos = socket.getaddrinfo(
        host,
        port,
        family=socket.AF_INET,
        type=socket.SOCK_STREAM,
    )
    if not infos:
        raise OSError("No IPv4 address resolved for database host.")
    return str(infos[0][4][0])


def build_pool(settings: Settings) -> AsyncConnectionPool:
    """Construct a configured AsyncConnectionPool (min=1, max=3) without opening it."""
    if not settings.database_url:
        raise ValueError("DATABASE_URL is not configured.")

    parsed = _parse_postgres_uri(settings.database_url)
    cert_path = _resolve_ssl_root_cert(settings.database_ssl_root_cert)
    host = str(parsed["host"])
    port = int(parsed["port"])
    hostaddr = _resolve_ipv4_hostaddr(host, port)
    timeout_ms = int(settings.db_command_timeout_seconds * 1000)

    conn_kwargs = {
        "host": host,
        "hostaddr": hostaddr,
        "port": port,
        "dbname": str(parsed["dbname"]),
        "user": str(parsed["user"]),
        "password": str(parsed["password"]),
        "sslmode": "verify-full",
        "sslrootcert": str(cert_path),
        "connect_timeout": int(settings.db_connect_timeout_seconds),
        "options": f"-c statement_timeout={timeout_ms}",
    }

    return AsyncConnectionPool(
        min_size=settings.db_pool_min_size,
        max_size=settings.db_pool_max_size,
        timeout=settings.db_connect_timeout_seconds,
        open=False,
        check=AsyncConnectionPool.check_connection,
        kwargs=conn_kwargs,
    )


async def init_db_pool(app: FastAPI) -> None:
    """Initialize and open the PostgreSQL pool on FastAPI startup."""
    settings = get_settings()
    app.state.db_pool = None
    app.state.db_error = None

    if not settings.database_url:
        app.state.db_error = "Database is not configured."
        return

    try:
        pool = build_pool(settings)
        await pool.open(wait=True, timeout=settings.db_connect_timeout_seconds)
        app.state.db_pool = pool
    except Exception as exc:
        logger.warning("Database pool startup failed: %s", type(exc).__name__)
        app.state.db_pool = None
        app.state.db_error = f"Database unavailable ({type(exc).__name__})."


async def close_db_pool(app: FastAPI) -> None:
    """Close the PostgreSQL pool cleanly on FastAPI shutdown."""
    pool: AsyncConnectionPool | None = getattr(app.state, "db_pool", None)
    if pool is not None:
        await pool.close()
        app.state.db_pool = None


async def get_db_connection(request: Request) -> AsyncIterator[AsyncConnection]:
    """FastAPI dependency yielding a pooled async PostgreSQL connection."""
    pool: AsyncConnectionPool | None = getattr(request.app.state, "db_pool", None)
    if pool is None:
        raise HTTPException(
            status_code=503,
            detail="Database connection pool is unavailable.",
        )

    async with pool.connection() as conn:
        yield conn


async def check_db_readiness(app: FastAPI) -> tuple[bool, str]:
    """Run a lightweight SELECT 1 against the pool and return a safe status."""
    pool: AsyncConnectionPool | None = getattr(app.state, "db_pool", None)
    if pool is None:
        reason = getattr(app.state, "db_error", None) or "Database pool is unavailable."
        return False, str(reason)

    try:
        async with pool.connection() as conn:
            async with conn.cursor() as cur:
                await cur.execute("SELECT 1")
                row = await cur.fetchone()
                if row and row[0] == 1:
                    return True, "connected"
        return False, "Unexpected readiness query result."
    except OperationalError as exc:
        logger.warning("Database readiness check failed: %s", type(exc).__name__)
        return False, "Database connection check failed."
    except Exception as exc:
        logger.warning("Database readiness error: %s", type(exc).__name__)
        return False, f"Database error ({type(exc).__name__})."
