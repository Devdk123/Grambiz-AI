"""Nominatim geocoding service with rate limiting and caching."""

import asyncio
import time
import httpx

from app.core.config import get_settings
from app.core.exceptions import UpstreamServiceError
from app.schemas.discovery import LocationCandidate, LocationSearchResponse
from app.services.cache import TTLCache

_nominatim_cache = TTLCache(max_entries=256)
_nominatim_lock = asyncio.Lock()
_last_nominatim_request_ts: float = 0.0


def clear_nominatim_cache() -> None:
    """Clear the Nominatim search cache (primarily for tests)."""
    _nominatim_cache.clear()


def _parse_boundingbox(raw_box: object) -> list[float] | None:
    if not isinstance(raw_box, list) or len(raw_box) != 4:
        return None
    try:
        return [float(coord) for coord in raw_box]
    except (TypeError, ValueError):
        return None


async def search_locations(query: str, limit: int = 5) -> LocationSearchResponse:
    """Search for Indian/global locations via Nominatim after explicit submission."""
    normalized_query = " ".join(query.strip().split())
    cache_key = f"nominatim:{normalized_query.lower()}:{limit}"

    cached_results = _nominatim_cache.get(cache_key)
    if cached_results is not None:
        return LocationSearchResponse(
            query=normalized_query,
            results=cached_results,
            cached=True,
        )

    settings = get_settings()

    async with _nominatim_lock:
        # Re-check cache in case a concurrent request populated it while waiting.
        cached_after_wait = _nominatim_cache.get(cache_key)
        if cached_after_wait is not None:
            return LocationSearchResponse(
                query=normalized_query,
                results=cached_after_wait,
                cached=True,
            )

        global _last_nominatim_request_ts
        elapsed = time.monotonic() - _last_nominatim_request_ts
        wait_needed = settings.nominatim_min_interval_seconds - elapsed
        if wait_needed > 0:
            await asyncio.sleep(wait_needed)

        params = {
            "q": normalized_query,
            "format": "jsonv2",
            "limit": str(limit),
            "countrycodes": "in",
            "addressdetails": "1",
        }
        headers = {
            "User-Agent": settings.osm_user_agent,
            "Accept": "application/json",
        }

        try:
            async with httpx.AsyncClient(
                timeout=settings.http_timeout_seconds,
                headers=headers,
            ) as client:
                _last_nominatim_request_ts = time.monotonic()
                response = await client.get(
                    f"{settings.nominatim_base_url}/search",
                    params=params,
                )
        except httpx.TimeoutException as exc:
            raise UpstreamServiceError(
                status_code=504,
                message="Location search timed out while contacting Nominatim.",
                provider="nominatim",
            ) from exc
        except httpx.RequestError as exc:
            raise UpstreamServiceError(
                status_code=503,
                message="Location search provider is currently unavailable.",
                provider="nominatim",
            ) from exc

    if response.status_code == 429:
        raise UpstreamServiceError(
            status_code=429,
            message="Location search rate limit reached. Please wait a moment and try again.",
            provider="nominatim",
        )
    if response.status_code >= 400:
        raise UpstreamServiceError(
            status_code=502,
            message=f"Location search provider returned HTTP {response.status_code}.",
            provider="nominatim",
        )

    raw_items = response.json()
    if not isinstance(raw_items, list):
        raise UpstreamServiceError(
            status_code=502,
            message="Unexpected response format from location search provider.",
            provider="nominatim",
        )

    candidates: list[LocationCandidate] = []
    for item in raw_items:
        if not isinstance(item, dict):
            continue
        try:
            lat = float(item["lat"])
            lon = float(item["lon"])
        except (KeyError, TypeError, ValueError):
            continue

        osm_id_raw = item.get("osm_id")
        osm_id = int(osm_id_raw) if isinstance(osm_id_raw, int) else None

        candidates.append(
            LocationCandidate(
                display_name=str(item.get("display_name", normalized_query)),
                lat=lat,
                lon=lon,
                place_type=str(item["type"]) if item.get("type") else None,
                osm_type=str(item["osm_type"]) if item.get("osm_type") else None,
                osm_id=osm_id,
                boundingbox=_parse_boundingbox(item.get("boundingbox")),
            )
        )

    _nominatim_cache.set(cache_key, candidates, settings.nominatim_cache_ttl_seconds)

    return LocationSearchResponse(
        query=normalized_query,
        results=candidates,
        cached=False,
    )
