"""Security tests for CORS, rate limiting, proxy trust, validation, body limits, and logging."""

import logging
import unittest
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

from fastapi import Request
from fastapi.testclient import TestClient

from app.core.auth import AuthenticatedUser, get_current_user
from app.core.config import Settings
from app.core.logging import SecretRedactingFilter, redact_secrets
from app.core.rate_limit import InMemoryRateLimitBackend, extract_client_ip
from app.main import app


class ApiHardeningTests(unittest.TestCase):
    """Verify CORS, TrustedHost, rate limits, body limits, validation, and redaction."""

    def setUp(self) -> None:
        app.state.rate_limiter = InMemoryRateLimitBackend()
        app.dependency_overrides.clear()

    def tearDown(self) -> None:
        app.dependency_overrides.clear()

    def test_cors_wildcard_rejected_in_settings(self) -> None:
        with self.assertRaises(ValueError):
            Settings(cors_origins=["*"])

    def test_cors_allowed_rejected_and_options_preflight(self) -> None:
        with patch("app.main.init_db_pool", new_callable=AsyncMock), patch(
            "app.main.close_db_pool", new_callable=AsyncMock
        ):
            with TestClient(app) as client:
                allowed = client.get(
                    "/health", headers={"Origin": "http://localhost:3000"}
                )
                self.assertEqual(allowed.status_code, 200)
                self.assertEqual(
                    allowed.headers.get("access-control-allow-origin"),
                    "http://localhost:3000",
                )
                self.assertEqual(
                    allowed.headers.get("access-control-allow-credentials"), "true"
                )
                self.assertEqual(
                    allowed.headers.get("x-content-type-options"), "nosniff"
                )
                self.assertEqual(allowed.headers.get("x-frame-options"), "DENY")
                self.assertTrue(allowed.headers.get("x-request-id"))

                rejected = client.get(
                    "/health", headers={"Origin": "https://evil.example"}
                )
                self.assertEqual(rejected.status_code, 200)
                self.assertIsNone(rejected.headers.get("access-control-allow-origin"))

                preflight_ok = client.options(
                    "/api/v1/market/reports",
                    headers={
                        "Origin": "http://localhost:3000",
                        "Access-Control-Request-Method": "POST",
                        "Access-Control-Request-Headers": "Authorization, Content-Type",
                    },
                )
                self.assertEqual(preflight_ok.status_code, 200)
                self.assertEqual(
                    preflight_ok.headers.get("access-control-allow-origin"),
                    "http://localhost:3000",
                )

                preflight_bad = client.options(
                    "/api/v1/market/reports",
                    headers={
                        "Origin": "https://evil.example",
                        "Access-Control-Request-Method": "POST",
                    },
                )
                self.assertEqual(preflight_bad.status_code, 400)

    def test_trusted_host_rejects_unconfigured_host(self) -> None:
        with patch("app.main.init_db_pool", new_callable=AsyncMock), patch(
            "app.main.close_db_pool", new_callable=AsyncMock
        ):
            with TestClient(app) as client:
                bad = client.get("/health", headers={"Host": "evil.example"})
                self.assertEqual(bad.status_code, 400)

    def test_rate_limit_threshold_and_retry_after_by_ip(self) -> None:
        tight_settings = Settings(
            rate_limit_enabled=True,
            rate_limit_window_seconds=60,
            rate_limit_feasibility_per_window=2,
        )
        payload = {
            "business_type": "pharmacy",
            "startup_capex_inr": 300000,
            "working_capital_inr": 100000,
            "monthly_fixed_cost_inr": 40000,
            "avg_ticket_size_inr": 250,
            "gross_margin_pct": 22,
            "estimated_daily_customers": 35,
            "operating_days_per_month": 26,
        }
        with patch("app.main.init_db_pool", new_callable=AsyncMock), patch(
            "app.main.close_db_pool", new_callable=AsyncMock
        ), patch("app.core.rate_limit.get_settings", return_value=tight_settings):
            with TestClient(app) as client:
                self.assertEqual(
                    client.post("/api/v1/feasibility/calculate", json=payload).status_code,
                    200,
                )
                self.assertEqual(
                    client.post("/api/v1/feasibility/calculate", json=payload).status_code,
                    200,
                )
                blocked = client.post("/api/v1/feasibility/calculate", json=payload)
                self.assertEqual(blocked.status_code, 429)
                self.assertGreaterEqual(int(blocked.headers.get("retry-after", "0")), 1)
                self.assertEqual(blocked.json().get("code"), "rate_limit_exceeded")

    def test_authenticated_rate_limit_is_isolated_per_verified_user(self) -> None:
        user_a = AuthenticatedUser(user_id=uuid4(), email="a@test.local")
        user_b = AuthenticatedUser(user_id=uuid4(), email="b@test.local")
        active_user = {"current": user_a}
        app.dependency_overrides[get_current_user] = lambda: active_user["current"]

        tight_settings = Settings(
            rate_limit_enabled=True,
            rate_limit_window_seconds=60,
            rate_limit_reports_read_per_window=1,
        )
        with patch("app.main.init_db_pool", new_callable=AsyncMock), patch(
            "app.main.close_db_pool", new_callable=AsyncMock
        ), patch("app.core.rate_limit.get_settings", return_value=tight_settings), patch(
            "app.api.v1.market_reports.fetch_market_report_history",
            new_callable=AsyncMock,
            return_value={
                "items": [],
                "page": 1,
                "page_size": 20,
                "total_count": 0,
                "total_pages": 0,
            },
        ):
            with TestClient(app) as client:
                app.state.db_pool = MagicMock()
                self.assertEqual(client.get("/api/v1/market/reports").status_code, 200)
                self.assertEqual(client.get("/api/v1/market/reports").status_code, 429)

                # Switching to User B should NOT be blocked by User A's bucket
                active_user["current"] = user_b
                self.assertEqual(client.get("/api/v1/market/reports").status_code, 200)

    def test_untrusted_forwarded_ip_spoofing_ignored(self) -> None:
        mock_req = MagicMock(spec=Request)
        mock_req.client = MagicMock(host="203.0.113.10")
        mock_req.headers = {"x-forwarded-for": "198.51.100.99"}

        # Untrusted peer: X-Forwarded-For must be ignored
        self.assertEqual(extract_client_ip(mock_req, []), "203.0.113.10")
        self.assertEqual(extract_client_ip(mock_req, ["10.0.0.1"]), "203.0.113.10")

        # Trusted proxy peer: X-Forwarded-For is honored
        self.assertEqual(extract_client_ip(mock_req, ["203.0.113.10"]), "198.51.100.99")

    def test_oversized_request_rejected_with_413(self) -> None:
        small_limit = Settings(max_request_body_bytes=64)
        with patch("app.main.init_db_pool", new_callable=AsyncMock), patch(
            "app.main.close_db_pool", new_callable=AsyncMock
        ), patch("app.main.get_settings", return_value=small_limit):
            with TestClient(app) as client:
                resp = client.post(
                    "/api/v1/feasibility/calculate",
                    json={"business_type": "pharmacy", "pad": "x" * 200},
                )
                self.assertEqual(resp.status_code, 413)
                self.assertEqual(resp.json().get("code"), "payload_too_large")

    def test_coordinate_and_radius_validation(self) -> None:
        with patch("app.main.init_db_pool", new_callable=AsyncMock), patch(
            "app.main.close_db_pool", new_callable=AsyncMock
        ):
            with TestClient(app) as client:
                bad_lat = client.get(
                    "/api/v1/places/nearby?lat=99.0&lon=81.0&radius_m=1000"
                )
                self.assertEqual(bad_lat.status_code, 422)
                bad_rad = client.get(
                    "/api/v1/places/nearby?lat=26.9&lon=81.0&radius_m=2500"
                )
                self.assertEqual(bad_rad.status_code, 422)

    def test_safe_error_response_and_secret_redaction_filter(self) -> None:
        raw = (
            "Failed connecting to postgresql://user:SuperSecret123@host:5432/db "
            "with Authorization Bearer eyJhbGciOiJFUzI1NiJ9.abc.def password=topsecret"
        )
        redacted = redact_secrets(raw)
        self.assertNotIn("SuperSecret123", redacted)
        self.assertNotIn("eyJhbGciOiJFUzI1NiJ9", redacted)
        self.assertNotIn("topsecret", redacted)

        filt = SecretRedactingFilter()
        rec = logging.LogRecord(
            name="test",
            level=logging.ERROR,
            pathname=__file__,
            lineno=1,
            msg=raw,
            args=(),
            exc_info=None,
        )
        self.assertTrue(filt.filter(rec))
        self.assertNotIn("SuperSecret123", rec.getMessage())

        with patch("app.main.init_db_pool", new_callable=AsyncMock), patch(
            "app.main.close_db_pool", new_callable=AsyncMock
        ), patch(
            "app.api.v1.feasibility.calculate_feasibility",
            side_effect=RuntimeError("SECRET_INTERNAL_SQL_STATE"),
        ):
            with TestClient(app, raise_server_exceptions=False) as client:
                resp = client.post(
                    "/api/v1/feasibility/calculate",
                    json={
                        "business_type": "pharmacy",
                        "startup_capex_inr": 300000,
                        "working_capital_inr": 100000,
                        "monthly_fixed_cost_inr": 40000,
                        "avg_ticket_size_inr": 250,
                        "gross_margin_pct": 22,
                        "estimated_daily_customers": 35,
                        "operating_days_per_month": 26,
                    },
                )
                self.assertEqual(resp.status_code, 500)
                body = resp.json()
                self.assertEqual(body.get("code"), "internal_server_error")
                self.assertNotIn("SECRET_INTERNAL_SQL_STATE", str(body))


if __name__ == "__main__":
    unittest.main()
