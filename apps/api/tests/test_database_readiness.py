"""Unit, readiness, and live integration tests for Psycopg 3 database integration."""

import os
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.database import (
    build_pool,
    check_db_readiness,
    close_db_pool,
    init_db_pool,
)
from app.main import app


class DatabaseUnitTests(unittest.TestCase):
    """Unit tests for pool configuration, lifespan, and readiness responses."""

    def test_build_pool_requires_database_url_and_ssl_cert(self) -> None:
        with self.assertRaises(ValueError):
            build_pool(Settings(database_url=None, database_ssl_root_cert="certs/prod-ca-2021.crt"))

        with self.assertRaises(ValueError):
            build_pool(
                Settings(
                    database_url="postgresql://postgres.ref:pw@aws-1-ap-northeast-2.pooler.supabase.com:5432/postgres",
                    database_ssl_root_cert=None,
                )
            )

    def test_build_pool_resolves_ipv4_and_preserves_verify_full_tls(self) -> None:
        settings = Settings(
            database_url="postgresql://postgres.ref:p%40ss@aws-1-ap-northeast-2.pooler.supabase.com:5432/postgres",
            database_ssl_root_cert="tests/__init__.py",  # any existing readable file path for unit test
        )
        with patch(
            "app.core.database._resolve_ipv4_hostaddr",
            return_value="15.164.188.235",
        ):
            pool = build_pool(settings)
            self.assertEqual(pool.min_size, 1)
            self.assertEqual(pool.max_size, 3)
            self.assertEqual(pool.kwargs["host"], "aws-1-ap-northeast-2.pooler.supabase.com")
            self.assertEqual(pool.kwargs["hostaddr"], "15.164.188.235")
            self.assertEqual(pool.kwargs["sslmode"], "verify-full")
            self.assertEqual(pool.kwargs["password"], "p@ss")

    def test_readiness_returns_503_without_credentials_when_db_unavailable(self) -> None:
        test_app = FastAPI()
        test_app.state.db_pool = None
        test_app.state.db_error = "Database is not configured."

        with patch("app.main.init_db_pool", new_callable=AsyncMock), patch(
            "app.main.close_db_pool", new_callable=AsyncMock
        ):
            app.state.db_pool = None
            app.state.db_error = "Database is not configured."
            with TestClient(app) as client:
                health = client.get("/health")
                self.assertEqual(health.status_code, 200)
                self.assertEqual(health.json()["status"], "ok")

                ready = client.get("/health/ready")
                self.assertEqual(ready.status_code, 503)
                body = ready.json()
                self.assertEqual(body["status"], "unavailable")
                self.assertEqual(body["database"], "unavailable")
                self.assertNotIn("postgresql://", str(body))
                self.assertNotIn("pooler.supabase.com", str(body))

    def test_pool_startup_shutdown_and_readiness_mocked(self) -> None:
        mock_pool = MagicMock()
        mock_pool.open = AsyncMock()
        mock_pool.close = AsyncMock()

        mock_cursor = MagicMock()
        mock_cursor.execute = AsyncMock()
        mock_cursor.fetchone = AsyncMock(return_value=(1,))
        mock_cursor_cm = MagicMock()
        mock_cursor_cm.__aenter__ = AsyncMock(return_value=mock_cursor)
        mock_cursor_cm.__aexit__ = AsyncMock(return_value=False)

        mock_conn = MagicMock()
        mock_conn.cursor.return_value = mock_cursor_cm
        mock_conn_cm = MagicMock()
        mock_conn_cm.__aenter__ = AsyncMock(return_value=mock_conn)
        mock_conn_cm.__aexit__ = AsyncMock(return_value=False)
        mock_pool.connection.return_value = mock_conn_cm

        dummy_app = FastAPI()
        with patch("app.core.database.build_pool", return_value=mock_pool):
            import asyncio

            async def _run() -> None:
                await init_db_pool(dummy_app)
                self.assertIs(dummy_app.state.db_pool, mock_pool)
                ok, detail = await check_db_readiness(dummy_app)
                self.assertTrue(ok)
                self.assertEqual(detail, "connected")
                await close_db_pool(dummy_app)
                self.assertIsNone(dummy_app.state.db_pool)

            asyncio.run(_run())
            mock_pool.open.assert_awaited_once()
            mock_pool.close.assert_awaited_once()


class DatabaseLiveIntegrationTests(unittest.TestCase):
    """Live Supabase readiness check when DATABASE_URL and CA cert are configured."""

    def test_live_supabase_readiness(self) -> None:
        if not os.getenv("DATABASE_URL") or not os.getenv("DATABASE_SSL_ROOT_CERT"):
            self.skipTest("DATABASE_URL or DATABASE_SSL_ROOT_CERT not configured.")

        with TestClient(app) as client:
            health = client.get("/health")
            self.assertEqual(health.status_code, 200)
            ready = client.get("/health/ready")
            self.assertEqual(ready.status_code, 200)
            body = ready.json()
            self.assertEqual(body["status"], "ready")
            self.assertEqual(body["database"], "connected")


if __name__ == "__main__":
    unittest.main()
