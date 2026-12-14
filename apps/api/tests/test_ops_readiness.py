"""Tests for production observability, liveness, config validation, and upstream diagnostics."""

import asyncio
import logging
import os
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi.testclient import TestClient

from app.core.config import Settings, validate_production_settings
from app.core.exceptions import UpstreamServiceError
from app.main import app
from app.services.nominatim import clear_nominatim_cache, search_locations
from app.services.overpass import clear_overpass_cache, find_nearby_places
from app.schemas.discovery import PlaceCategory


class _CaptureHandler(logging.Handler):
    def __init__(self) -> None:
        super().__init__()
        self.messages: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.messages.append(self.format(record))


class OpsReadinessTests(unittest.TestCase):
    """Verify /health/live, structured request logs, config checks, and upstream errors."""

    def setUp(self) -> None:
        clear_nominatim_cache()
        clear_overpass_cache()

    def test_liveness_succeeds_without_database(self) -> None:
        with patch("app.main.init_db_pool", new_callable=AsyncMock), patch(
            "app.main.close_db_pool", new_callable=AsyncMock
        ):
            app.state.db_pool = None
            with TestClient(app) as client:
                resp = client.get("/health/live")
                self.assertEqual(resp.status_code, 200)
                self.assertEqual(resp.json()["status"], "alive")

    def test_structured_request_log_includes_correlation_and_duration_without_query_or_auth(
        self,
    ) -> None:
        handler = _CaptureHandler()
        from app.core.logging import SecretRedactingFilter

        handler.addFilter(SecretRedactingFilter())
        handler.setFormatter(logging.Formatter("[req=%(request_id)s] %(message)s"))
        app_logger = logging.getLogger("app.main")
        app_logger.addHandler(handler)
        prev_level = app_logger.level
        app_logger.setLevel(logging.INFO)

        try:
            with patch("app.main.init_db_pool", new_callable=AsyncMock), patch(
                "app.main.close_db_pool", new_callable=AsyncMock
            ):
                with TestClient(app) as client:
                    resp = client.get(
                        "/health/live?secret_query=do_not_log_me",
                        headers={
                            "X-Request-ID": "req-ops-123",
                            "Authorization": "Bearer super-secret-jwt",
                        },
                    )
                    self.assertEqual(resp.status_code, 200)
                    self.assertEqual(resp.headers.get("x-request-id"), "req-ops-123")
        finally:
            app_logger.removeHandler(handler)
            app_logger.setLevel(prev_level)

        joined = "\n".join(handler.messages)
        self.assertIn("[req=req-ops-123]", joined)
        self.assertIn("http_request method=GET route=/health/live status=200", joined)
        self.assertIn("duration_ms=", joined)
        self.assertIn("error_class=none", joined)
        self.assertNotIn("do_not_log_me", joined)
        self.assertNotIn("super-secret-jwt", joined)

    def test_validate_production_settings_reports_missing_names_without_values(self) -> None:
        incomplete = Settings(
            environment="production",
            database_url=None,
            database_ssl_root_cert=None,
            supabase_url=None,
            cors_origins=[],
            allowed_hosts=[],
        )
        issues = validate_production_settings(incomplete)
        self.assertEqual(
            issues,
            [
                "DATABASE_URL",
                "DATABASE_SSL_ROOT_CERT",
                "SUPABASE_URL",
                "CORS_ORIGINS",
                "ALLOWED_HOSTS",
            ],
        )

        with patch.dict(
            os.environ,
            {"DATABASE_ADMIN_URL": "postgresql://admin:secret@host:5432/postgres"},
        ):
            same_dsn = Settings(
                environment="production",
                database_url="postgresql://admin:secret@host:5432/postgres",
                database_ssl_root_cert="certs/prod-ca-2021.crt",
                supabase_url="https://example.supabase.co",
                cors_origins=["https://app.example.com"],
                allowed_hosts=["api.example.com"],
            )
            dsn_issues = validate_production_settings(same_dsn)
            self.assertIn("DATABASE_URL (must not use DATABASE_ADMIN_URL)", dsn_issues)
            self.assertNotIn("secret", " ".join(dsn_issues))

    def test_upstream_invalid_json_classified_as_502(self) -> None:
        bad_resp = MagicMock()
        bad_resp.status_code = 200
        bad_resp.json.side_effect = ValueError("invalid json")

        with patch(
            "app.services.nominatim.httpx.AsyncClient.get",
            new_callable=AsyncMock,
            return_value=bad_resp,
        ):
            with self.assertRaises(UpstreamServiceError) as nom_ctx:
                asyncio.run(search_locations("Barabanki"))
            self.assertEqual(nom_ctx.exception.status_code, 502)
            self.assertEqual(nom_ctx.exception.provider, "nominatim")

        with patch(
            "app.services.overpass.httpx.AsyncClient.post",
            new_callable=AsyncMock,
            return_value=bad_resp,
        ):
            with self.assertRaises(UpstreamServiceError) as ov_ctx:
                asyncio.run(
                    find_nearby_places(
                        lat=26.9261,
                        lon=81.1862,
                        radius_m=1000,
                        category=PlaceCategory.ALL,
                    )
                )
            self.assertEqual(ov_ctx.exception.status_code, 502)
            self.assertEqual(ov_ctx.exception.provider, "overpass")


if __name__ == "__main__":
    unittest.main()
