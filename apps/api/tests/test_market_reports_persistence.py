"""Unit, transaction rollback, service, and live Supabase tests for market reports."""

import asyncio
from datetime import datetime, timezone
import os
import unittest
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

from psycopg.types.json import Jsonb

from app.core.config import get_settings
from app.core.database import build_pool
from app.repositories.market_reports import (
    build_metrics_snapshot,
    create_market_report,
    get_market_report,
    list_market_reports,
    parse_osm_feature_id,
)
from app.repositories.places import PlaceRecord, upsert_places
from app.schemas.discovery import (
    GeoJSONPoint,
    PlaceCategory,
    PlaceFeature,
    PlaceProperties,
)
from app.schemas.market import (
    BusinessType,
    CategoryCount,
    ClusteringSummary,
    DistanceStats,
    FacilityCounts,
    MarketAnalysisResponse,
    NearestBusinessItem,
)
from app.services.market_reports import generate_and_save_market_report
from app.services.overpass import clear_overpass_cache


def _sample_analysis() -> MarketAnalysisResponse:
    return MarketAnalysisResponse(
        lat=26.9261,
        lon=81.1862,
        radius_m=1000,
        area_sq_km=3.14,
        business_type=BusinessType.PHARMACY,
        business_label="Pharmacy",
        total_pois=2,
        matching_competitor_count=1,
        poi_density_per_sq_km=0.64,
        competitor_density_per_sq_km=0.32,
        category_distribution=[
            CategoryCount(category="hospitals", count=1, share_pct=50.0),
            CategoryCount(category="shops", count=1, share_pct=50.0),
        ],
        competitor_distance_stats=DistanceStats(
            count=1, min_m=120.0, median_m=120.0, mean_m=120.0, max_m=120.0
        ),
        nearest_competitors=[
            NearestBusinessItem(
                id="node/999900011",
                name="Test Janata Pharmacy",
                category="hospitals",
                lat=26.9265,
                lon=81.1865,
                distance_m=120.0,
                address="Main Road",
                matched_rule="amenity=pharmacy",
            )
        ],
        nearby_facilities=FacilityCounts(schools=0, hospitals=1, banks=0, shops=1),
        clustering=ClusteringSummary(
            eps_meters=250.0,
            min_samples=3,
            cluster_count=0,
            clustered_poi_count=0,
            noise_poi_count=2,
            clusters=[],
        ),
        data_timestamp="2026-12-12T14:00:00+00:00",
        cached=False,
        coverage_warnings=["OSM coverage varies."],
        explanations=[],
    )


def _sample_features() -> list[PlaceFeature]:
    return [
        PlaceFeature(
            geometry=GeoJSONPoint(coordinates=(81.1865, 26.9265)),
            properties=PlaceProperties(
                id="node/999900011",
                name="Test Janata Pharmacy",
                category="hospitals",
                osm_type="node",
                osm_id=999900011,
                tags={"amenity": "pharmacy"},
            ),
        ),
        PlaceFeature(
            geometry=GeoJSONPoint(coordinates=(81.1870, 26.9270)),
            properties=PlaceProperties(
                id="way/999900012",
                name="Unnamed shop",
                category="shops",
                osm_type="way",
                osm_id=999900012,
                tags={"shop": "general"},
            ),
        ),
    ]


class MarketReportUnitTests(unittest.TestCase):
    """Unit tests for serialization, linking, rollback, and validation."""

    def setUp(self) -> None:
        clear_overpass_cache()

    def test_parse_osm_feature_id_and_snapshot_serialization(self) -> None:
        self.assertEqual(parse_osm_feature_id("node/123"), ("node", 123))
        self.assertEqual(parse_osm_feature_id("way/456"), ("way", 456))
        self.assertEqual(parse_osm_feature_id("relation/789"), ("relation", 789))
        self.assertIsNone(parse_osm_feature_id("invalid/123"))
        self.assertIsNone(parse_osm_feature_id("node/-5"))
        self.assertIsNone(parse_osm_feature_id("node123"))

        snap = build_metrics_snapshot(_sample_analysis())
        self.assertEqual(snap["total_pois"], 2)
        self.assertEqual(snap["business_label"], "Pharmacy")
        self.assertEqual(len(snap["nearest_competitors"]), 1)

    def test_create_market_report_links_only_existing_places_and_records_unlinked(self) -> None:
        report_uuid = uuid4()
        place_uuid = uuid4()
        created_at = datetime.now(timezone.utc)

        mock_cursor = MagicMock()
        mock_cursor.execute = AsyncMock()
        mock_cursor.executemany = AsyncMock()
        mock_cursor.fetchone = AsyncMock(return_value=(report_uuid, created_at))
        mock_cursor.fetchall = AsyncMock(
            return_value=[(place_uuid, "node", 999900011)]
        )
        cursor_cm = MagicMock()
        cursor_cm.__aenter__ = AsyncMock(return_value=mock_cursor)
        cursor_cm.__aexit__ = AsyncMock(return_value=False)

        mock_conn = MagicMock()
        mock_conn.cursor.return_value = cursor_cm
        tx_cm = MagicMock()
        tx_cm.__aenter__ = AsyncMock(return_value=None)
        tx_cm.__aexit__ = AsyncMock(return_value=False)
        mock_conn.transaction.return_value = tx_cm

        conn_cm = MagicMock()
        conn_cm.__aenter__ = AsyncMock(return_value=mock_conn)
        conn_cm.__aexit__ = AsyncMock(return_value=False)
        pool = MagicMock()
        pool.connection.return_value = conn_cm

        res = asyncio.run(
            create_market_report(
                pool,
                user_id=uuid4(),
                analysis=_sample_analysis(),
                searched_location="Barabanki",
                nearby_features=_sample_features(),
            )
        )
        self.assertEqual(res.report_id, report_uuid)
        self.assertEqual(res.linked_competitor_count, 1)
        self.assertEqual(res.linked_nearby_poi_count, 1)
        self.assertEqual(res.unlinked_place_ids, ["way/999900012"])
        mock_cursor.executemany.assert_awaited_once()
        # Verify set_config('grambiz.user_id', ..., true) ran first, then JSONB insert params
        set_cfg_sql = mock_cursor.execute.call_args_list[0][0][0]
        self.assertIn("set_config('grambiz.user_id'", set_cfg_sql)
        insert_params = mock_cursor.execute.call_args_list[1][0][1]
        self.assertIsInstance(insert_params[6], Jsonb)
        self.assertIsInstance(insert_params[7], Jsonb)

    def test_create_market_report_rolls_back_transaction_on_link_failure(self) -> None:
        report_uuid = uuid4()
        place_uuid = uuid4()
        mock_cursor = MagicMock()
        mock_cursor.execute = AsyncMock()
        mock_cursor.executemany = AsyncMock(side_effect=RuntimeError("link insert failed"))
        mock_cursor.fetchone = AsyncMock(return_value=(report_uuid, datetime.now(timezone.utc)))
        mock_cursor.fetchall = AsyncMock(return_value=[(place_uuid, "node", 999900011)])

        cursor_cm = MagicMock()
        cursor_cm.__aenter__ = AsyncMock(return_value=mock_cursor)
        cursor_cm.__aexit__ = AsyncMock(return_value=False)

        tx_exit = AsyncMock(return_value=False)
        tx_cm = MagicMock()
        tx_cm.__aenter__ = AsyncMock(return_value=None)
        tx_cm.__aexit__ = tx_exit

        mock_conn = MagicMock()
        mock_conn.cursor.return_value = cursor_cm
        mock_conn.transaction.return_value = tx_cm

        conn_cm = MagicMock()
        conn_cm.__aenter__ = AsyncMock(return_value=mock_conn)
        conn_cm.__aexit__ = AsyncMock(return_value=False)
        pool = MagicMock()
        pool.connection.return_value = conn_cm

        with self.assertRaises(RuntimeError):
            asyncio.run(
                create_market_report(
                    pool,
                    user_id=uuid4(),
                    analysis=_sample_analysis(),
                    nearby_features=_sample_features(),
                )
            )
        # Transaction __aexit__ must be called with the exception so Psycopg rolls back.
        self.assertIsNotNone(tx_exit.call_args[0][0])

    def test_pagination_and_uuid_validation(self) -> None:
        pool = MagicMock()
        uid = uuid4()
        with self.assertRaises(ValueError):
            asyncio.run(list_market_reports(pool, user_id=uid, page=0, page_size=20))
        with self.assertRaises(ValueError):
            asyncio.run(list_market_reports(pool, user_id=uid, page=1, page_size=101))
        with self.assertRaises(ValueError):
            asyncio.run(get_market_report(pool, "not-a-uuid", user_id=uid))

    def test_get_market_report_missing_returns_none(self) -> None:
        mock_cursor = MagicMock()
        mock_cursor.execute = AsyncMock()
        mock_cursor.fetchone = AsyncMock(return_value=None)
        cursor_cm = MagicMock()
        cursor_cm.__aenter__ = AsyncMock(return_value=mock_cursor)
        cursor_cm.__aexit__ = AsyncMock(return_value=False)

        mock_conn = MagicMock()
        mock_conn.cursor.return_value = cursor_cm
        tx_cm = MagicMock()
        tx_cm.__aenter__ = AsyncMock(return_value=None)
        tx_cm.__aexit__ = AsyncMock(return_value=False)
        mock_conn.transaction.return_value = tx_cm
        conn_cm = MagicMock()
        conn_cm.__aenter__ = AsyncMock(return_value=mock_conn)
        conn_cm.__aexit__ = AsyncMock(return_value=False)
        pool = MagicMock()
        pool.connection.return_value = conn_cm

        res = asyncio.run(get_market_report(pool, uuid4(), user_id=uuid4()))
        self.assertIsNone(res)

    def test_service_reuses_overpass_without_duplicate_http_calls(self) -> None:
        mock_overpass_response = MagicMock()
        mock_overpass_response.status_code = 200
        mock_overpass_response.json.return_value = {
            "elements": [
                {
                    "type": "node",
                    "id": 999900011,
                    "lat": 26.9265,
                    "lon": 81.1865,
                    "tags": {"name": "Test Janata Pharmacy", "amenity": "pharmacy"},
                }
            ]
        }

        report_uuid = uuid4()
        mock_save = MagicMock()
        mock_save.report_id = report_uuid

        pool = MagicMock()
        pool.connection.side_effect = RuntimeError("skip db cache")

        with patch(
            "app.services.overpass.httpx.AsyncClient.post",
            new_callable=AsyncMock,
            return_value=mock_overpass_response,
        ) as mock_post, patch(
            "app.services.market_reports.create_market_report",
            new_callable=AsyncMock,
            return_value=mock_save,
        ) as mock_create:
            analysis, saved = asyncio.run(
                generate_and_save_market_report(
                    pool,
                    user_id=uuid4(),
                    lat=26.9261,
                    lon=81.1862,
                    radius_m=1000,
                    business_type=BusinessType.PHARMACY,
                    searched_location="Barabanki",
                )
            )
            self.assertEqual(mock_post.await_count, 1)
            self.assertEqual(analysis.matching_competitor_count, 1)
            self.assertEqual(saved.report_id, report_uuid)
            mock_create.assert_awaited_once()


class MarketReportLiveIntegrationTests(unittest.TestCase):
    """Live Supabase schema & ownership isolation verification without creating Auth users."""

    def test_live_unowned_or_other_user_reports_never_returned(self) -> None:
        if not os.getenv("DATABASE_URL") or not os.getenv("DATABASE_SSL_ROOT_CERT"):
            self.skipTest("DATABASE_URL or DATABASE_SSL_ROOT_CERT not configured.")

        settings = get_settings()

        async def _run() -> None:
            pool = build_pool(settings)
            await pool.open(wait=True, timeout=15.0)
            try:
                random_user = uuid4()
                history = await list_market_reports(
                    pool, user_id=random_user, page=1, page_size=10
                )
                self.assertEqual(history.total_count, 0)
                self.assertEqual(history.items, [])
                missing = await get_market_report(pool, uuid4(), user_id=random_user)
                self.assertIsNone(missing)
            finally:
                await pool.close()

        asyncio.run(_run(), loop_factory=asyncio.SelectorEventLoop)


if __name__ == "__main__":
    unittest.main()
