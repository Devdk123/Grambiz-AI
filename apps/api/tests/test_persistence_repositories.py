"""Unit, mocked repository, service fallback, and live Supabase persistence tests."""

import asyncio
from datetime import datetime, timedelta, timezone
import os
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from psycopg.types.json import Jsonb

from app.core.config import get_settings
from app.core.database import build_pool
from app.repositories.cache import (
    build_overpass_cache_key,
    get_location_search_cache,
    get_overpass_cache,
    normalize_location_query,
    upsert_location_search_cache,
    upsert_overpass_cache,
)
from app.repositories.places import extract_eligible_place_records, upsert_places
from app.schemas.discovery import (
    GeoJSONPoint,
    LocationCandidate,
    PlaceCategory,
    PlaceFeature,
    PlaceProperties,
)
from app.services.nominatim import clear_nominatim_cache, search_locations
from app.services.overpass import (
    _classify_place,
    _extract_coordinates,
    clear_overpass_cache,
    find_nearby_places_with_timestamp,
)


def _mock_pool_with_cursor(fetchone_result=None):
    mock_cursor = MagicMock()
    mock_cursor.execute = AsyncMock()
    mock_cursor.executemany = AsyncMock()
    mock_cursor.fetchone = AsyncMock(return_value=fetchone_result)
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
    return pool, mock_cursor


class PersistenceUnitTests(unittest.TestCase):
    """Unit tests for normalization, OSM extraction, and mocked repositories."""

    def setUp(self) -> None:
        clear_nominatim_cache()
        clear_overpass_cache()

    def test_cache_key_normalization(self) -> None:
        self.assertEqual(
            normalize_location_query("  Barabanki,   UP  ", limit=5),
            "barabanki, up|limit=5",
        )
        self.assertEqual(
            build_overpass_cache_key(26.926101, 81.186204, 1000, PlaceCategory.ALL),
            "overpass:26.9261:81.1862:1000:all",
        )

    def test_extract_eligible_places_handles_node_way_relation_and_skips_unnamed(self) -> None:
        elements = [
            {
                "type": "node",
                "id": 101,
                "lat": 26.92,
                "lon": 81.18,
                "tags": {"name": "Kisan Kendra", "shop": "general"},
            },
            {
                "type": "way",
                "id": 202,
                "center": {"lat": 26.93, "lon": 81.19},
                "tags": {"brand": "Jan Aushadhi", "amenity": "pharmacy"},
            },
            {
                "type": "relation",
                "id": 303,
                "center": {"lat": 26.94, "lon": 81.20},
                "tags": {"name": "District Hospital", "amenity": "hospital"},
            },
            {
                "type": "node",
                "id": 404,
                "lat": 26.95,
                "lon": 81.21,
                "tags": {"shop": "convenience"},  # Unnamed -> must be skipped
            },
            {
                "type": "way",
                "id": 505,
                "tags": {"name": "Missing Coords"},  # No coords -> invalid
            },
        ]

        records, skipped_unnamed, skipped_invalid = extract_eligible_place_records(
            elements, _classify_place, _extract_coordinates
        )
        self.assertEqual(len(records), 3)
        self.assertEqual(skipped_unnamed, 1)
        self.assertEqual(skipped_invalid, 1)
        self.assertEqual([r.osm_type for r in records], ["node", "way", "relation"])
        self.assertEqual(records[0].longitude, 81.18)
        self.assertEqual(records[0].latitude, 26.92)

    def test_upsert_places_uses_longitude_first_and_jsonb_tags(self) -> None:
        pool, cur = _mock_pool_with_cursor()
        records, _, _ = extract_eligible_place_records(
            [
                {
                    "type": "node",
                    "id": 111,
                    "lat": 26.91,
                    "lon": 81.17,
                    "tags": {"name": "Test Mart", "shop": "supermarket"},
                }
            ],
            _classify_place,
            _extract_coordinates,
        )

        count = asyncio.run(upsert_places(pool, records))
        self.assertEqual(count, 1)
        cur.executemany.assert_awaited_once()
        sql, batch = cur.executemany.call_args[0]
        self.assertIn("ST_MakePoint(%s, %s)", sql)
        row_params = batch[0]
        # (source, osm_type, osm_id, name, category, lat, lon, lon, lat, Jsonb(tags), fetched_at)
        self.assertEqual(row_params[5], 26.91)
        self.assertEqual(row_params[6], 81.17)
        self.assertEqual(row_params[7], 81.17)
        self.assertEqual(row_params[8], 26.91)
        self.assertIsInstance(row_params[9], Jsonb)

    def test_location_search_db_cache_hit_skips_external_http(self) -> None:
        cached_payload = [
            {
                "display_name": "Barabanki, Uttar Pradesh, India",
                "lat": 26.9261,
                "lon": 81.1862,
                "place_type": "town",
                "osm_type": "node",
                "osm_id": 123,
                "boundingbox": None,
            }
        ]
        pool, _ = _mock_pool_with_cursor(fetchone_result=(cached_payload,))

        with patch(
            "app.services.nominatim.httpx.AsyncClient.get",
            new_callable=AsyncMock,
        ) as mock_get:
            res = asyncio.run(search_locations("Barabanki", db_pool=pool))
            self.assertTrue(res.cached)
            self.assertEqual(len(res.results), 1)
            mock_get.assert_not_awaited()

    def test_overpass_db_failure_falls_back_gracefully_without_fake_data(self) -> None:
        failing_pool = MagicMock()
        failing_pool.connection.side_effect = RuntimeError("db offline")

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "elements": [
                {
                    "type": "node",
                    "id": 901,
                    "lat": 26.92,
                    "lon": 81.18,
                    "tags": {"name": "Fallback Shop", "shop": "general"},
                },
                {
                    "type": "node",
                    "id": 902,
                    "lat": 26.93,
                    "lon": 81.19,
                    "tags": {"shop": "general"},  # Unnamed: preserved in response, not persisted
                },
            ]
        }

        with patch(
            "app.services.overpass.httpx.AsyncClient.post",
            new_callable=AsyncMock,
            return_value=mock_response,
        ):
            collection, _ = asyncio.run(
                find_nearby_places_with_timestamp(
                    26.92, 81.18, 1000, PlaceCategory.ALL, db_pool=failing_pool
                )
            )
            self.assertFalse(collection.metadata.cached)
            self.assertEqual(len(collection.features), 2)
            self.assertEqual(collection.features[1].properties.name, "Unnamed general")


class PersistenceLiveIntegrationTests(unittest.TestCase):
    """Live Supabase persistence tests using unique test IDs and strict cleanup."""

    def test_live_places_and_cache_roundtrip_and_expiry(self) -> None:
        if not os.getenv("DATABASE_URL") or not os.getenv("DATABASE_SSL_ROOT_CERT"):
            self.skipTest("DATABASE_URL or DATABASE_SSL_ROOT_CERT not configured.")

        settings = get_settings()
        test_query = "grambiz_test_query_999900001|limit=5"
        test_overpass_key = "test:overpass:999900001"
        test_osm_id = 99990000199

        async def _run() -> None:
            pool = build_pool(settings)
            await pool.open(wait=True, timeout=15.0)
            try:
                # 1. Upsert & dedup test on grambiz.places
                rec, skipped_u, skipped_i = extract_eligible_place_records(
                    [
                        {
                            "type": "node",
                            "id": test_osm_id,
                            "lat": 26.9261,
                            "lon": 81.1862,
                            "tags": {"name": "Test GramBiz POI", "shop": "general"},
                        }
                    ],
                    _classify_place,
                    _extract_coordinates,
                )
                self.assertEqual((len(rec), skipped_u, skipped_i), (1, 0, 0))
                await upsert_places(pool, rec)
                await upsert_places(pool, rec)  # Repeated upsert must not duplicate

                async with pool.connection() as conn:
                    async with conn.cursor() as cur:
                        await cur.execute(
                            "SELECT count(*), extensions.ST_X(location::extensions.geometry), extensions.ST_Y(location::extensions.geometry) "
                            "FROM grambiz.places WHERE source = 'osm' AND osm_type = 'node' AND osm_id = %s "
                            "GROUP BY location;",
                            (test_osm_id,),
                        )
                        row = await cur.fetchone()
                        self.assertIsNotNone(row)
                        self.assertEqual(row[0], 1)
                        self.assertAlmostEqual(row[1], 81.1862, places=4)
                        self.assertAlmostEqual(row[2], 26.9261, places=4)

                # 2. Location search cache roundtrip + expiry
                cand = [LocationCandidate(display_name="Test Town", lat=26.9, lon=81.1)]
                await upsert_location_search_cache(pool, test_query, cand, ttl_seconds=60)
                hit = await get_location_search_cache(pool, test_query)
                self.assertIsNotNone(hit)
                self.assertEqual(hit[0].display_name, "Test Town")

                await upsert_location_search_cache(pool, test_query, cand, ttl_seconds=-10)
                expired = await get_location_search_cache(pool, test_query)
                self.assertIsNone(expired)

                # 3. Overpass cache roundtrip + expiry
                feat = [
                    PlaceFeature(
                        geometry=GeoJSONPoint(coordinates=(81.1862, 26.9261)),
                        properties=PlaceProperties(
                            id=f"node/{test_osm_id}",
                            name="Test GramBiz POI",
                            category="shops",
                            osm_type="node",
                            osm_id=test_osm_id,
                            tags={"shop": "general"},
                        ),
                    )
                ]
                now_dt = datetime.now(timezone.utc)
                await upsert_overpass_cache(
                    pool, test_overpass_key, 26.9261, 81.1862, 1000, PlaceCategory.ALL, feat, now_dt, 60
                )
                o_hit = await get_overpass_cache(pool, test_overpass_key)
                self.assertIsNotNone(o_hit)
                self.assertEqual(len(o_hit[0]), 1)

                await upsert_overpass_cache(
                    pool,
                    test_overpass_key,
                    26.9261,
                    81.1862,
                    1000,
                    PlaceCategory.ALL,
                    feat,
                    now_dt - timedelta(hours=1),
                    10,
                )
                o_expired = await get_overpass_cache(pool, test_overpass_key)
                self.assertIsNone(o_expired)
            finally:
                # Strict cleanup of only our synthetic test rows using admin URI when available
                # because the runtime role intentionally lacks DELETE privileges.
                admin_url = os.getenv("DATABASE_ADMIN_URL")
                cleanup_pool = (
                    build_pool(settings.model_copy(update={"database_url": admin_url}))
                    if admin_url
                    else pool
                )
                if cleanup_pool is not pool:
                    await cleanup_pool.open(wait=True, timeout=15.0)
                try:
                    async with cleanup_pool.connection() as conn:
                        async with conn.transaction():
                            async with conn.cursor() as cur:
                                await cur.execute(
                                    "DELETE FROM grambiz.places WHERE source = 'osm' AND osm_type = 'node' AND osm_id = %s;",
                                    (test_osm_id,),
                                )
                                await cur.execute(
                                    "DELETE FROM grambiz.location_search_cache WHERE normalized_query = %s;",
                                    (test_query,),
                                )
                                await cur.execute(
                                    "DELETE FROM grambiz.overpass_cache WHERE cache_key = %s;",
                                    (test_overpass_key,),
                                )
                finally:
                    if cleanup_pool is not pool:
                        await cleanup_pool.close()
                await pool.close()

        asyncio.run(_run(), loop_factory=asyncio.SelectorEventLoop)


if __name__ == "__main__":
    unittest.main()
