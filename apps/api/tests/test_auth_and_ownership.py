"""Tests for Supabase ES256 JWKS JWT verification and user-owned report APIs."""

import asyncio
from datetime import datetime, timedelta, timezone
import json
import unittest
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import UUID, uuid4

from cryptography.hazmat.primitives.asymmetric import ec
from fastapi import HTTPException
from fastapi.testclient import TestClient
import httpx
import jwt

from app.core.auth import AuthenticatedUser, SupabaseJwksVerifier, get_current_user
from app.core.config import Settings
from app.main import app
from app.schemas.market import BusinessType, ClusteringSummary, DistanceStats, FacilityCounts, MarketAnalysisResponse
from app.schemas.market_reports import (
    MarketReportDetail,
    MarketReportSaveResult,
    MarketReportSummary,
    PaginatedMarketReports,
)


def _generate_ec_keypair(kid: str):
    private_key = ec.generate_private_key(ec.SECP256R1())
    jwk_json = json.loads(jwt.algorithms.ECAlgorithm.to_jwk(private_key.public_key()))
    jwk_json["kid"] = kid
    jwk_json["alg"] = "ES256"
    jwk_json["use"] = "sig"
    return private_key, jwk_json


def _sign_token(
    private_key,
    kid: str,
    *,
    sub: str,
    iss: str = "https://example.supabase.co/auth/v1",
    aud: str = "authenticated",
    role: str = "authenticated",
    is_anonymous: bool = False,
    exp_delta_seconds: int = 300,
    alg: str = "ES256",
) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": sub,
        "iss": iss,
        "aud": aud,
        "role": role,
        "is_anonymous": is_anonymous,
        "email": "founder@grambiz.test",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(seconds=exp_delta_seconds)).timestamp()),
    }
    return jwt.encode(payload, private_key, algorithm=alg, headers={"kid": kid})


class SupabaseJwtVerificationTests(unittest.TestCase):
    """Unit tests for ES256 JWKS JWT verification and key rotation."""

    def setUp(self) -> None:
        self.verifier = SupabaseJwksVerifier()
        self.test_settings = Settings(supabase_url="https://example.supabase.co")
        self.priv_1, self.jwk_1 = _generate_ec_keypair("kid-1")
        self.priv_2, self.jwk_2 = _generate_ec_keypair("kid-2")

    def _jwks_response(self, keys: list[dict]) -> MagicMock:
        resp = MagicMock()
        resp.status_code = 200
        resp.json.return_value = {"keys": keys}
        return resp

    def test_valid_es256_token_succeeds(self) -> None:
        uid = str(uuid4())
        token = _sign_token(self.priv_1, "kid-1", sub=uid)

        with patch("app.core.auth.get_settings", return_value=self.test_settings), patch(
            "app.core.auth.httpx.AsyncClient.get",
            new_callable=AsyncMock,
            return_value=self._jwks_response([self.jwk_1]),
        ):
            principal = asyncio.run(self.verifier.verify_token(token))
            self.assertEqual(principal.user_id, UUID(uid))
            self.assertEqual(principal.email, "founder@grambiz.test")

    def test_expired_wrong_iss_wrong_aud_bad_sig_and_anonymous_rejected(self) -> None:
        uid = str(uuid4())
        other_priv, _ = _generate_ec_keypair("kid-1")

        cases = [
            _sign_token(self.priv_1, "kid-1", sub=uid, exp_delta_seconds=-60),
            _sign_token(self.priv_1, "kid-1", sub=uid, iss="https://evil.example/auth/v1"),
            _sign_token(self.priv_1, "kid-1", sub=uid, aud="anon"),
            _sign_token(other_priv, "kid-1", sub=uid),  # invalid signature
            _sign_token(self.priv_1, "kid-1", sub=uid, is_anonymous=True),
            jwt.encode({"sub": uid}, "secret", algorithm="HS256", headers={"kid": "kid-1"}),
            "not.a.jwt",
        ]

        with patch("app.core.auth.get_settings", return_value=self.test_settings), patch(
            "app.core.auth.httpx.AsyncClient.get",
            new_callable=AsyncMock,
            return_value=self._jwks_response([self.jwk_1]),
        ):
            for bad_token in cases:
                with self.assertRaises(HTTPException) as ctx:
                    asyncio.run(self.verifier.verify_token(bad_token))
                self.assertEqual(ctx.exception.status_code, 401)

    def test_jwks_key_rotation_refreshes_on_new_kid(self) -> None:
        uid = str(uuid4())
        token_1 = _sign_token(self.priv_1, "kid-1", sub=uid)
        token_2 = _sign_token(self.priv_2, "kid-2", sub=uid)

        with patch("app.core.auth.get_settings", return_value=self.test_settings), patch(
            "app.core.auth.httpx.AsyncClient.get",
            new_callable=AsyncMock,
            side_effect=[
                self._jwks_response([self.jwk_1]),
                self._jwks_response([self.jwk_1, self.jwk_2]),
            ],
        ) as mock_get:
            p1 = asyncio.run(self.verifier.verify_token(token_1))
            self.assertEqual(p1.user_id, UUID(uid))

            # Force cooldown elapsed so key rotation refresh triggers immediately.
            self.verifier._last_fetch_at -= 20.0
            p2 = asyncio.run(self.verifier.verify_token(token_2))
            self.assertEqual(p2.user_id, UUID(uid))
            self.assertEqual(mock_get.await_count, 2)

    def test_jwks_unavailable_fails_closed_with_503(self) -> None:
        token = _sign_token(self.priv_1, "kid-1", sub=str(uuid4()))
        with patch("app.core.auth.get_settings", return_value=self.test_settings), patch(
            "app.core.auth.httpx.AsyncClient.get",
            new_callable=AsyncMock,
            side_effect=httpx.ConnectTimeout("timeout"),
        ):
            with self.assertRaises(HTTPException) as ctx:
                asyncio.run(self.verifier.verify_token(token))
            self.assertEqual(ctx.exception.status_code, 503)


class ProtectedReportOwnershipApiTests(unittest.TestCase):
    """Endpoint tests for auth enforcement, ownership isolation, and spoofing protection."""

    def tearDown(self) -> None:
        app.dependency_overrides.clear()

    def test_unauthenticated_requests_return_401(self) -> None:
        client = TestClient(app)
        self.assertEqual(
            client.post(
                "/api/v1/market/reports",
                json={
                    "lat": 26.9,
                    "lon": 81.1,
                    "radius_m": 1000,
                    "business_type": "pharmacy",
                },
            ).status_code,
            401,
        )
        self.assertEqual(client.get("/api/v1/market/reports").status_code, 401)
        self.assertEqual(client.get(f"/api/v1/market/reports/{uuid4()}").status_code, 401)

    def test_user_a_creates_and_lists_user_b_isolated_with_404(self) -> None:
        user_a = AuthenticatedUser(user_id=uuid4(), email="a@grambiz.test")
        user_b = AuthenticatedUser(user_id=uuid4(), email="b@grambiz.test")
        report_id = uuid4()
        now = datetime.now(timezone.utc)

        # In-memory store keyed by (report_id, owner_id) simulating DB ownership queries.
        store: dict[UUID, tuple[UUID, MarketReportDetail]] = {}

        async def fake_generate_and_save(
            db_pool, user_id, lat, lon, radius_m, business_type, searched_location=None
        ):
            analysis = MarketAnalysisResponse(
                lat=lat,
                lon=lon,
                radius_m=radius_m,
                area_sq_km=3.14,
                business_type=business_type,
                business_label="Pharmacy",
                total_pois=0,
                matching_competitor_count=0,
                poi_density_per_sq_km=0.0,
                competitor_density_per_sq_km=0.0,
                category_distribution=[],
                competitor_distance_stats=DistanceStats(count=0),
                nearest_competitors=[],
                nearby_facilities=FacilityCounts(schools=0, hospitals=0, banks=0, shops=0),
                clustering=ClusteringSummary(
                    eps_meters=250.0,
                    min_samples=3,
                    cluster_count=0,
                    clustered_poi_count=0,
                    noise_poi_count=0,
                    clusters=[],
                ),
                data_timestamp=now.isoformat(),
                cached=False,
                coverage_warnings=["OSM coverage varies."],
                explanations=[],
            )
            detail = MarketReportDetail(
                id=report_id,
                searched_location=searched_location,
                latitude=lat,
                longitude=lon,
                business_type=business_type,
                radius_meters=radius_m,
                metrics={"total_pois": 0},
                coverage_warnings=["OSM coverage varies."],
                source_timestamp=now,
                created_at=now,
                linked_places=[],
            )
            store[report_id] = (user_id, detail)
            save = MarketReportSaveResult(
                report_id=report_id,
                created_at=now,
                linked_competitor_count=0,
                linked_nearby_poi_count=0,
                unlinked_place_ids=[],
            )
            return analysis, save

        async def fake_list(db_pool, user_id, page=1, page_size=20, business_type=None):
            owned = [
                MarketReportSummary(
                    id=det.id,
                    searched_location=det.searched_location,
                    latitude=det.latitude,
                    longitude=det.longitude,
                    business_type=det.business_type,
                    radius_meters=det.radius_meters,
                    total_pois=0,
                    matching_competitor_count=0,
                    cluster_count=0,
                    source_timestamp=det.source_timestamp,
                    created_at=det.created_at,
                )
                for owner, det in store.values()
                if owner == user_id
            ]
            return PaginatedMarketReports(
                items=owned,
                page=page,
                page_size=page_size,
                total_count=len(owned),
                total_pages=1 if owned else 0,
            )

        async def fake_detail(db_pool, report_id, user_id):
            entry = store.get(report_id)
            if entry is None or entry[0] != user_id:
                return None
            return entry[1]

        app.state.db_pool = MagicMock()
        client = TestClient(app)

        with patch(
            "app.api.v1.market_reports.generate_and_save_market_report",
            side_effect=fake_generate_and_save,
        ), patch(
            "app.api.v1.market_reports.fetch_market_report_history",
            side_effect=fake_list,
        ), patch(
            "app.api.v1.market_reports.fetch_market_report_detail",
            side_effect=fake_detail,
        ):
            # User A creates report (even if payload attempts user_id spoofing, JWT principal wins)
            app.dependency_overrides[get_current_user] = lambda: user_a
            create_res = client.post(
                "/api/v1/market/reports",
                json={
                    "lat": 26.9261,
                    "lon": 81.1862,
                    "radius_m": 1000,
                    "business_type": "pharmacy",
                    "searched_location": "Barabanki",
                    "user_id": str(user_b.user_id),  # Spoof attempt must be ignored
                },
            )
            self.assertEqual(create_res.status_code, 201)
            self.assertEqual(create_res.headers.get("cache-control"), "private, no-store")
            self.assertEqual(store[report_id][0], user_a.user_id)

            list_a = client.get("/api/v1/market/reports")
            self.assertEqual(list_a.status_code, 200)
            self.assertEqual(list_a.json()["total_count"], 1)

            # User B cannot see User A's report in history or detail (404)
            app.dependency_overrides[get_current_user] = lambda: user_b
            list_b = client.get("/api/v1/market/reports")
            self.assertEqual(list_b.status_code, 200)
            self.assertEqual(list_b.json()["total_count"], 0)

            detail_b = client.get(f"/api/v1/market/reports/{report_id}")
            self.assertEqual(detail_b.status_code, 404)


if __name__ == "__main__":
    unittest.main()
