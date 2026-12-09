"""Unit and endpoint tests for spatial calculations, DBSCAN clustering, and /api/v1/market/analyze."""

import unittest
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient

from app.main import app
from app.schemas.discovery import GeoJSONPoint, PlaceFeature, PlaceProperties
from app.services.overpass import clear_overpass_cache
from app.services.spatial import (
    circle_area_sq_km,
    cluster_pois_dbscan,
    haversine_meters,
)


class _MockResponse:
    """Minimal mock mimicking httpx.Response."""

    def __init__(self, status_code: int, payload: object) -> None:
        self.status_code = status_code
        self._payload = payload

    def json(self) -> object:
        return self._payload


def _make_feature(
    feature_id: str,
    name: str,
    category: str,
    lat: float,
    lon: float,
    tags: dict[str, str] | None = None,
) -> PlaceFeature:
    return PlaceFeature(
        geometry=GeoJSONPoint(coordinates=(lon, lat)),
        properties=PlaceProperties(
            id=feature_id,
            name=name,
            category=category,
            osm_type="node",
            osm_id=int(feature_id.split("/")[-1]),
            tags=tags or {},
        ),
    )


class SpatialAndMarketTests(unittest.TestCase):
    """Tests for spatial math, DBSCAN clustering, and market intelligence endpoint."""

    def setUp(self) -> None:
        clear_overpass_cache()
        self.client = TestClient(app)

    def test_haversine_and_area(self) -> None:
        self.assertAlmostEqual(haversine_meters(26.9, 81.1, 26.9, 81.1), 0.0, places=3)
        # 0.01 deg latitude is ~1,111.9 metres.
        dist = haversine_meters(26.90, 81.10, 26.91, 81.10)
        self.assertGreater(dist, 1100.0)
        self.assertLess(dist, 1125.0)

        self.assertAlmostEqual(circle_area_sq_km(1000), 3.14159, places=3)
        self.assertAlmostEqual(circle_area_sq_km(2000), 12.56637, places=3)

    def test_dbscan_clustering_with_noise_exclusion(self) -> None:
        # 4 tight POIs within ~60 m of each other + 1 distant outlier (~1.5 km away).
        features = [
            _make_feature("node/1", "Shop A", "shops", 26.9260, 81.1860),
            _make_feature("node/2", "Shop B", "shops", 26.9262, 81.1862),
            _make_feature("node/3", "Bank C", "banks", 26.9261, 81.1863),
            _make_feature("node/4", "School D", "schools", 26.9263, 81.1861),
            _make_feature("node/5", "Outlier E", "shops", 26.9400, 81.1860),
        ]

        summary = cluster_pois_dbscan(features, eps_meters=250.0, min_samples=3)
        self.assertEqual(summary.cluster_count, 1)
        self.assertEqual(summary.clustered_poi_count, 4)
        self.assertEqual(summary.noise_poi_count, 1)
        cluster = summary.clusters[0]
        self.assertEqual(cluster.member_count, 4)
        self.assertAlmostEqual(cluster.centroid_lat, 26.92615, places=4)
        self.assertAlmostEqual(cluster.centroid_lon, 81.18615, places=4)

    def test_dbscan_insufficient_data(self) -> None:
        features = [
            _make_feature("node/1", "Only A", "shops", 26.9260, 81.1860),
            _make_feature("node/2", "Only B", "shops", 26.9261, 81.1861),
        ]
        summary = cluster_pois_dbscan(features, eps_meters=250.0, min_samples=3)
        self.assertEqual(summary.cluster_count, 0)
        self.assertEqual(summary.clustered_poi_count, 0)
        self.assertEqual(summary.noise_poi_count, 2)

    def test_market_analyze_and_overpass_cache_reuse(self) -> None:
        mock_overpass = {
            "elements": [
                {
                    "type": "node",
                    "id": 101,
                    "lat": 26.9262,
                    "lon": 81.1863,
                    "tags": {"name": "Janata Pharmacy", "amenity": "pharmacy"},
                },
                {
                    "type": "node",
                    "id": 102,
                    "lat": 26.9264,
                    "lon": 81.1865,
                    "tags": {"name": "Arogya Medical", "shop": "chemist"},
                },
                {
                    "type": "node",
                    "id": 103,
                    "lat": 26.9263,
                    "lon": 81.1864,
                    "tags": {"name": "Town High School", "amenity": "school"},
                },
                {
                    "type": "node",
                    "id": 104,
                    "lat": 26.9280,
                    "lon": 81.1880,
                    "tags": {"name": "District Hospital", "amenity": "hospital"},
                },
                {
                    "type": "node",
                    "id": 105,
                    "lat": 26.9290,
                    "lon": 81.1890,
                    "tags": {"name": "Gramin Bank", "amenity": "bank"},
                },
            ]
        }

        with patch(
            "app.services.overpass.httpx.AsyncClient.post",
            new_callable=AsyncMock,
            return_value=_MockResponse(200, mock_overpass),
        ) as mock_post:
            # 1. Existing discovery endpoint populates Overpass cache for category=all.
            nearby = self.client.get(
                "/api/v1/places/nearby",
                params={
                    "lat": 26.9261,
                    "lon": 81.1862,
                    "radius_m": 1000,
                    "category": "all",
                },
            )
            self.assertEqual(nearby.status_code, 200)
            self.assertEqual(mock_post.await_count, 1)

            # 2. Market analysis must reuse the cached Overpass response (no duplicate HTTP call).
            market = self.client.get(
                "/api/v1/market/analyze",
                params={
                    "lat": 26.9261,
                    "lon": 81.1862,
                    "radius_m": 1000,
                    "business_type": "pharmacy",
                },
            )
            self.assertEqual(market.status_code, 200)
            self.assertEqual(mock_post.await_count, 1)

            body = market.json()
            self.assertTrue(body["cached"])
            self.assertEqual(body["total_pois"], 5)
            self.assertEqual(body["matching_competitor_count"], 2)
            self.assertEqual(body["nearby_facilities"]["schools"], 1)
            self.assertEqual(body["nearby_facilities"]["hospitals"], 1)
            self.assertEqual(body["nearby_facilities"]["banks"], 1)
            self.assertEqual(body["nearby_facilities"]["shops"], 1)
            self.assertEqual(body["clustering"]["cluster_count"], 1)
            self.assertEqual(len(body["nearest_competitors"]), 2)
            self.assertGreaterEqual(len(body["coverage_warnings"]), 2)
            self.assertGreaterEqual(len(body["explanations"]), 4)


if __name__ == "__main__":
    unittest.main()
