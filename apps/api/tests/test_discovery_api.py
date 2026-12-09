"""Unit and endpoint tests for GramBiz AI location and nearby place discovery."""

import unittest
from unittest.mock import AsyncMock, patch
import httpx
from fastapi.testclient import TestClient

from app.main import app
from app.services.nominatim import clear_nominatim_cache
from app.services.overpass import clear_overpass_cache


class _MockResponse:
    """Minimal mock mimicking httpx.Response."""

    def __init__(self, status_code: int, payload: object) -> None:
        self.status_code = status_code
        self._payload = payload

    def json(self) -> object:
        return self._payload


class DiscoveryApiTests(unittest.TestCase):
    """Tests for /api/v1/locations/search and /api/v1/places/nearby."""

    def setUp(self) -> None:
        clear_nominatim_cache()
        clear_overpass_cache()
        self.client = TestClient(app)

    def test_health_endpoint(self) -> None:
        res = self.client.get("/health")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["status"], "ok")

    def test_location_search_success_and_cache(self) -> None:
        mock_payload = [
            {
                "display_name": "Barabanki, Uttar Pradesh, India",
                "lat": "26.9261",
                "lon": "81.1862",
                "type": "town",
                "osm_type": "node",
                "osm_id": 12345,
                "boundingbox": ["26.88", "26.97", "81.14", "81.23"],
            }
        ]

        with patch(
            "app.services.nominatim.httpx.AsyncClient.get",
            new_callable=AsyncMock,
            return_value=_MockResponse(200, mock_payload),
        ) as mock_get:
            first = self.client.get("/api/v1/locations/search", params={"q": "Barabanki"})
            self.assertEqual(first.status_code, 200)
            body = first.json()
            self.assertFalse(body["cached"])
            self.assertEqual(len(body["results"]), 1)
            self.assertAlmostEqual(body["results"][0]["lat"], 26.9261)
            self.assertAlmostEqual(body["results"][0]["lon"], 81.1862)
            self.assertEqual(mock_get.await_count, 1)

            # Second identical call should be served from cache without calling Nominatim.
            second = self.client.get("/api/v1/locations/search", params={"q": "Barabanki"})
            self.assertEqual(second.status_code, 200)
            self.assertTrue(second.json()["cached"])
            self.assertEqual(mock_get.await_count, 1)

    def test_location_search_validation_error(self) -> None:
        res = self.client.get("/api/v1/locations/search", params={"q": "a"})
        self.assertEqual(res.status_code, 422)

    def test_location_search_rate_limit_and_timeout(self) -> None:
        with patch(
            "app.services.nominatim.httpx.AsyncClient.get",
            new_callable=AsyncMock,
            return_value=_MockResponse(429, {}),
        ):
            res = self.client.get("/api/v1/locations/search", params={"q": "Nashik"})
            self.assertEqual(res.status_code, 429)
            self.assertEqual(res.json()["provider"], "nominatim")

        with patch(
            "app.services.nominatim.httpx.AsyncClient.get",
            new_callable=AsyncMock,
            side_effect=httpx.ReadTimeout("timed out"),
        ):
            res = self.client.get("/api/v1/locations/search", params={"q": "Madurai"})
            self.assertEqual(res.status_code, 504)
            self.assertEqual(res.json()["provider"], "nominatim")

    def test_nearby_places_geojson_normalization_and_cache(self) -> None:
        mock_overpass = {
            "elements": [
                {
                    "type": "node",
                    "id": 101,
                    "lat": 26.927,
                    "lon": 81.187,
                    "tags": {
                        "name": "Kisan Agro Mart",
                        "shop": "general",
                        "addr:city": "Barabanki",
                    },
                },
                {
                    "type": "way",
                    "id": 202,
                    "center": {"lat": 26.929, "lon": 81.189},
                    "tags": {
                        "name": "District Hospital",
                        "amenity": "hospital",
                    },
                },
            ]
        }

        with patch(
            "app.services.overpass.httpx.AsyncClient.post",
            new_callable=AsyncMock,
            return_value=_MockResponse(200, mock_overpass),
        ) as mock_post:
            first = self.client.get(
                "/api/v1/places/nearby",
                params={
                    "lat": 26.9261,
                    "lon": 81.1862,
                    "radius_m": 1000,
                    "category": "all",
                },
            )
            self.assertEqual(first.status_code, 200)
            data = first.json()
            self.assertEqual(data["type"], "FeatureCollection")
            self.assertFalse(data["metadata"]["cached"])
            self.assertEqual(data["metadata"]["count"], 2)
            self.assertIn("OpenStreetMap", data["metadata"]["attribution"])

            first_feature = data["features"][0]
            self.assertEqual(first_feature["geometry"]["type"], "Point")
            self.assertEqual(first_feature["geometry"]["coordinates"], [81.187, 26.927])
            self.assertEqual(first_feature["properties"]["category"], "shops")

            second_feature = data["features"][1]
            self.assertEqual(second_feature["geometry"]["coordinates"], [81.189, 26.929])
            self.assertEqual(second_feature["properties"]["category"], "hospitals")
            self.assertEqual(mock_post.await_count, 1)

            # Second identical request must hit the 6-hour cache.
            second = self.client.get(
                "/api/v1/places/nearby",
                params={
                    "lat": 26.9261,
                    "lon": 81.1862,
                    "radius_m": 1000,
                    "category": "all",
                },
            )
            self.assertEqual(second.status_code, 200)
            self.assertTrue(second.json()["metadata"]["cached"])
            self.assertEqual(mock_post.await_count, 1)

    def test_nearby_places_validation_limits(self) -> None:
        # Radius > 2000 must be rejected.
        res_radius = self.client.get(
            "/api/v1/places/nearby",
            params={"lat": 26.9, "lon": 81.1, "radius_m": 2500, "category": "all"},
        )
        self.assertEqual(res_radius.status_code, 422)

        # Invalid category must be rejected.
        res_cat = self.client.get(
            "/api/v1/places/nearby",
            params={"lat": 26.9, "lon": 81.1, "radius_m": 1000, "category": "invalid"},
        )
        self.assertEqual(res_cat.status_code, 422)

        # Invalid latitude must be rejected.
        res_lat = self.client.get(
            "/api/v1/places/nearby",
            params={"lat": 95.0, "lon": 81.1, "radius_m": 1000, "category": "all"},
        )
        self.assertEqual(res_lat.status_code, 422)

    def test_nearby_places_empty_and_429_no_retry(self) -> None:
        with patch(
            "app.services.overpass.httpx.AsyncClient.post",
            new_callable=AsyncMock,
            return_value=_MockResponse(200, {"elements": []}),
        ):
            empty_res = self.client.get(
                "/api/v1/places/nearby",
                params={"lat": 26.9, "lon": 81.1, "radius_m": 1000, "category": "banks"},
            )
            self.assertEqual(empty_res.status_code, 200)
            self.assertEqual(empty_res.json()["metadata"]["count"], 0)
            self.assertEqual(empty_res.json()["features"], [])

        with patch(
            "app.services.overpass.httpx.AsyncClient.post",
            new_callable=AsyncMock,
            return_value=_MockResponse(429, {}),
        ) as mock_post:
            rate_res = self.client.get(
                "/api/v1/places/nearby",
                params={"lat": 26.9, "lon": 81.1, "radius_m": 2000, "category": "shops"},
            )
            self.assertEqual(rate_res.status_code, 429)
            self.assertEqual(mock_post.await_count, 1)


if __name__ == "__main__":
    unittest.main()
