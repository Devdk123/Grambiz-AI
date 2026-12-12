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
                _sample_analysis(),
                searched_location="Barabanki",
                nearby_features=_sample_features(),
            )
        )
        self.assertEqual(res.report_id, report_uuid)
        self.assertEqual(res.linked_competitor_count, 1)
        self.assertEqual(res.linked_nearby_poi_count, 1)
        self.assertEqual(res.unlinked_place_ids, ["way/999900012"])
        mock_cursor.executemany.assert_awaited_once()
        # Verify JSONB parameters passed
        insert_params = mock_cursor.execute.call_args_list[0][0][1]
        self.assertIsInstance(insert_params[5], Jsonb)
        self.assertIsInstance(insert_params[6], Jsonb)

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
                    _sample_analysis(),
                    nearby_features=_sample_features(),
                )
            )
        # Transaction __aexit__ must be called with the exception so Psycopg rolls back.
        self.assertIsNotNone(tx_exit.call_args[0][0])

    def test_pagination_and_uuid_validation(self) -> None:
        pool = MagicMock()
        with self.assertRaises(ValueError):
            asyncio.run(list_market_reports(pool, page=0, page_size=20))
        with self.assertRaises(ValueError):
            asyncio.run(list_market_reports(pool, page=1, page_size=101))
        with self.assertRaises(ValueError):
            asyncio.run(get_market_report(pool, "not-a-uuid"))

    def test_get_market_report_missing_returns_none(self) -> None:
        mock_cursor = MagicMock()
        mock_cursor.execute = AsyncMock()
        mock_cursor.fetchone = AsyncMock(return_value=None)
        cursor_cm = MagicMock()
        cursor_cm.__aenter__ = AsyncMock(return_value=mock_cursor)
        cursor_cm.__aexit__ = AsyncMock(return_value=False)

        mock_conn = MagicMock()
        mock_conn.cursor.return_value = cursor_cm
        conn_cm = MagicMock()
        conn_cm.__aenter__ = AsyncMock(return_value=mock_conn)
        conn_cm.__aexit__ = AsyncMock(return_value=False)
        pool = MagicMock()
        pool.connection.return_value = conn_cm

        res = asyncio.run(get_market_report(pool, uuid4()))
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
    """Live Supabase report creation, linking, pagination, and cascade cleanup test."""

    def test_live_market_report_roundtrip_pagination_and_cascade(self) -> None:
        if not os.getenv("DATABASE_URL") or not os.getenv("DATABASE_SSL_ROOT_CERT"):
            self.skipTest("DATABASE_URL or DATABASE_SSL_ROOT_CERT not configured.")

        settings = get_settings()
        osm_id_1 = 999900081
        test_loc = "GramBiz_LiveTest_999900081"

        async def _run() -> None:
            pool = build_pool(settings)
            await pool.open(wait=True, timeout=15.0)
            created_report_id = None
            try:
                # 1. Insert 1 synthetic named place in grambiz.places
                now_dt = datetime.now(timezone.utc)
                await upsert_places(
                    pool,
                    [
                        PlaceRecord(
                            source="osm",
                            osm_type="node",
                            osm_id=osm_id_1,
                            name="Test Synthetic Pharmacy",
                            category="hospitals",
                            latitude=26.9265,
                            longitude=81.1865,
                            tags={"amenity": "pharmacy"},
                            fetched_at=now_dt,
                        )
                    ],
                )

                analysis = _sample_analysis()
                analysis.nearest_competitors[0].id = f"node/{osm_id_1}"
                features = [
                    PlaceFeature(
                        geometry=GeoJSONPoint(coordinates=(81.1865, 26.9265)),
                        properties=PlaceProperties(
                            id=f"node/{osm_id_1}",
                            name="Test Synthetic Pharmacy",
                            category="hospitals",
                            osm_type="node",
                            osm_id=osm_id_1,
                            tags={"amenity": "pharmacy"},
                        ),
                    )
                ]

                # 2. Save report atomically
                save_res = await create_market_report(
                    pool,
                    analysis=analysis,
                    searched_location=test_loc,
                    nearby_features=features,
                )
                created_report_id = save_res.report_id
                self.assertEqual(save_res.linked_competitor_count, 1)
                self.assertEqual(save_res.linked_nearby_poi_count, 1)

                # 3. Pagination + filter check
                history = await list_market_reports(
                    pool, page=1, page_size=10, business_type=BusinessType.PHARMACY
                )
                self.assertGreaterEqual(history.total_count, 1)
                self.assertTrue(any(item.id == created_report_id for item in history.items))

                # 4. Detail + linked places check
                detail = await get_market_report(pool, created_report_id)
                self.assertIsNotNone(detail)
                self.assertEqual(detail.searched_location, test_loc)
                self.assertEqual(len(detail.linked_places), 2)
                self.assertEqual(detail.metrics["total_pois"], 2)

                # 5. Cascade delete check: deleting report removes market_report_places rows
                async with pool.connection() as conn:
                    async with conn.transaction():
                        async with conn.cursor() as cur:
                            await cur.execute(
                                "DELETE FROM grambiz.market_reports WHERE id = %s;",
                                (created_report_id,),
                            )
                            await cur.execute(
                                "SELECT count(*) FROM grambiz.market_report_places WHERE report_id = %s;",
                                (created_report_id,),
                            )
                            rem = await cur.fetchone()
                            self.assertEqual(rem[0], 0)
                created_report_id = None
            finally:
                async with pool.connection() as conn:
                    async with conn.transaction():
                        async with conn.cursor() as cur:
                            if created_report_id is not None:
                                await cur.execute(
                                    "DELETE FROM grambiz.market_reports WHERE id = %s;",
                                    (created_report_id,),
                                )
                            await cur.execute(
                                "DELETE FROM grambiz.places WHERE source = 'osm' AND osm_type = 'node' AND osm_id = %s;",
                                (osm_id_1,),
                            )
                await pool.close()

        asyncio.run(_run(), loop_factory=asyncio.SelectorEventLoop)


if __name__ == "__main__":
    unittest.main()
