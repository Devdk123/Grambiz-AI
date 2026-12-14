"""Overpass API service for bounded nearby OpenStreetMap POI discovery."""

import asyncio
from datetime import datetime, timezone
import logging
import httpx
from psycopg_pool import AsyncConnectionPool

from app.core.config import get_settings
from app.core.exceptions import UpstreamServiceError
from app.repositories.cache import (
    build_overpass_cache_key,
    get_overpass_cache,
    upsert_overpass_cache,
)
from app.repositories.places import extract_eligible_place_records, upsert_places
from app.schemas.discovery import (
    GeoJSONPoint,
    PlaceCategory,
    PlaceCollectionMetadata,
    PlaceFeature,
    PlaceFeatureCollection,
    PlaceProperties,
)
from app.services.cache import TTLCache

logger = logging.getLogger(__name__)
_overpass_cache = TTLCache(max_entries=256)
_overpass_lock = asyncio.Lock()


def clear_overpass_cache() -> None:
    """Clear the Overpass POI cache (primarily for tests)."""
    _overpass_cache.clear()


def _build_overpass_query(lat: float, lon: float, radius_m: int, category: PlaceCategory) -> str:
    """Build a small, bounded Overpass QL query for the requested category."""
    filters: list[str] = []

    if category == PlaceCategory.ALL:
        filters.append(f'nwr["shop"](around:{radius_m},{lat},{lon});')
        filters.append(
            f'nwr["amenity"~"^(school|hospital|clinic|bank|atm|pharmacy|restaurant|cafe|fast_food|college|training)$"](around:{radius_m},{lat},{lon});'
        )
    elif category == PlaceCategory.SHOPS:
        filters.append(f'nwr["shop"](around:{radius_m},{lat},{lon});')
    elif category == PlaceCategory.SCHOOLS:
        filters.append(f'nwr["amenity"="school"](around:{radius_m},{lat},{lon});')
    elif category == PlaceCategory.HOSPITALS:
        filters.append(f'nwr["amenity"~"^(hospital|clinic)$"](around:{radius_m},{lat},{lon});')
    elif category == PlaceCategory.BANKS:
        filters.append(f'nwr["amenity"~"^(bank|atm)$"](around:{radius_m},{lat},{lon});')

    body = "\n  ".join(filters)
    return (
        "[out:json][timeout:15];\n"
        "(\n"
        f"  {body}\n"
        ");\n"
        "out center 100;"
    )


def _classify_place(tags: dict[str, str]) -> str:
    """Map OSM tags to a GramBiz AI category label."""
    if "shop" in tags:
        return "shops"
    amenity = tags.get("amenity", "")
    if amenity == "school":
        return "schools"
    if amenity in ("hospital", "clinic"):
        return "hospitals"
    if amenity in ("bank", "atm"):
        return "banks"
    return "other"


def _extract_address(tags: dict[str, str]) -> str | None:
    """Construct a concise address string from OSM addr:* tags if present."""
    parts = [
        tags.get("addr:housenumber"),
        tags.get("addr:street"),
        tags.get("addr:suburb") or tags.get("addr:neighbourhood"),
        tags.get("addr:city") or tags.get("addr:town") or tags.get("addr:village"),
        tags.get("addr:postcode"),
    ]
    cleaned = [part.strip() for part in parts if part and part.strip()]
    return ", ".join(cleaned) if cleaned else None


def _extract_coordinates(element: dict[str, object]) -> tuple[float, float] | None:
    """Return (lon, lat) from an Overpass node, way, or relation element."""
    if "lon" in element and "lat" in element:
        try:
            return (float(element["lon"]), float(element["lat"]))  # type: ignore[arg-type]
        except (TypeError, ValueError):
            return None

    center = element.get("center")
    if isinstance(center, dict) and "lon" in center and "lat" in center:
        try:
            return (float(center["lon"]), float(center["lat"]))
        except (TypeError, ValueError):
            return None

    return None


def _normalize_elements(elements: list[object]) -> list[PlaceFeature]:
    """Normalize raw Overpass elements into GeoJSON PlaceFeature objects."""
    features: list[PlaceFeature] = []
    seen_ids: set[str] = set()

    for element in elements:
        if not isinstance(element, dict):
            continue

        coords = _extract_coordinates(element)
        if coords is None:
            continue

        osm_type = str(element.get("type", "node"))
        raw_id = element.get("id")
        if not isinstance(raw_id, int):
            continue

        feature_id = f"{osm_type}/{raw_id}"
        if feature_id in seen_ids:
            continue
        seen_ids.add(feature_id)

        raw_tags = element.get("tags")
        tags: dict[str, str] = {}
        if isinstance(raw_tags, dict):
            tags = {str(k): str(v) for k, v in raw_tags.items() if v is not None}

        category_label = _classify_place(tags)
        fallback_name = (
            tags.get("shop")
            or tags.get("amenity")
            or category_label.rstrip("s").capitalize()
        )
        name = tags.get("name") or tags.get("brand") or f"Unnamed {fallback_name}"

        features.append(
            PlaceFeature(
                geometry=GeoJSONPoint(coordinates=coords),
                properties=PlaceProperties(
                    id=feature_id,
                    name=name,
                    category=category_label,
                    osm_type=osm_type,
                    osm_id=raw_id,
                    address=_extract_address(tags),
                    tags={
                        k: v
                        for k, v in tags.items()
                        if k in ("shop", "amenity", "brand", "phone", "opening_hours")
                    },
                ),
            )
        )

    return features


async def _read_overpass_db_cache(
    db_pool: AsyncConnectionPool | None, cache_key: str
) -> tuple[list[PlaceFeature], str] | None:
    if db_pool is None:
        return None
    try:
        return await get_overpass_cache(db_pool, cache_key)
    except Exception as exc:
        logger.warning("Overpass cache read failed: %s", type(exc).__name__)
        return None


async def find_nearby_places_with_timestamp(
    lat: float,
    lon: float,
    radius_m: int,
    category: PlaceCategory,
    db_pool: AsyncConnectionPool | None = None,
) -> tuple[PlaceFeatureCollection, str]:
    """Query Overpass API sequentially with >= 6h caching and return (collection, timestamp)."""
    cache_key = build_overpass_cache_key(lat, lon, radius_m, category)
    settings = get_settings()

    cached_entry = _overpass_cache.get(cache_key)
    if cached_entry is not None:
        cached_features, cached_ts = cached_entry
        return (
            PlaceFeatureCollection(
                features=cached_features,
                metadata=PlaceCollectionMetadata(
                    lat=lat,
                    lon=lon,
                    radius_m=radius_m,
                    category=category,
                    count=len(cached_features),
                    cached=True,
                ),
            ),
            cached_ts,
        )

    db_cached = await _read_overpass_db_cache(db_pool, cache_key)
    if db_cached is not None:
        cached_features, cached_ts = db_cached
        _overpass_cache.set(
            cache_key,
            (cached_features, cached_ts),
            settings.overpass_cache_ttl_seconds,
        )
        return (
            PlaceFeatureCollection(
                features=cached_features,
                metadata=PlaceCollectionMetadata(
                    lat=lat,
                    lon=lon,
                    radius_m=radius_m,
                    category=category,
                    count=len(cached_features),
                    cached=True,
                ),
            ),
            cached_ts,
        )

    overpass_ql = _build_overpass_query(lat, lon, radius_m, category)
    headers = {
        "User-Agent": settings.osm_user_agent,
        "Accept": "application/json",
    }

    # Serialize Overpass queries across the application (no parallel queries).
    async with _overpass_lock:
        cached_after_wait = _overpass_cache.get(cache_key)
        if cached_after_wait is not None:
            cached_features, cached_ts = cached_after_wait
            return (
                PlaceFeatureCollection(
                    features=cached_features,
                    metadata=PlaceCollectionMetadata(
                        lat=lat,
                        lon=lon,
                        radius_m=radius_m,
                        category=category,
                        count=len(cached_features),
                        cached=True,
                    ),
                ),
                cached_ts,
            )

        db_cached_after_wait = await _read_overpass_db_cache(db_pool, cache_key)
        if db_cached_after_wait is not None:
            cached_features, cached_ts = db_cached_after_wait
            _overpass_cache.set(
                cache_key,
                (cached_features, cached_ts),
                settings.overpass_cache_ttl_seconds,
            )
            return (
                PlaceFeatureCollection(
                    features=cached_features,
                    metadata=PlaceCollectionMetadata(
                        lat=lat,
                        lon=lon,
                        radius_m=radius_m,
                        category=category,
                        count=len(cached_features),
                        cached=True,
                    ),
                ),
                cached_ts,
            )

        try:
            async with httpx.AsyncClient(
                timeout=settings.http_timeout_seconds,
                headers=headers,
            ) as client:
                response = await client.post(
                    settings.overpass_base_url,
                    data={"data": overpass_ql},
                )
        except httpx.TimeoutException as exc:
            logger.warning("upstream_error provider=overpass error_class=timeout")
            raise UpstreamServiceError(
                status_code=504,
                message="Nearby business query timed out at Overpass API.",
                provider="overpass",
            ) from exc
        except httpx.RequestError as exc:
            logger.warning("upstream_error provider=overpass error_class=connection_error")
            raise UpstreamServiceError(
                status_code=503,
                message="Overpass API is currently unavailable.",
                provider="overpass",
            ) from exc

    # Respect HTTP 429 and avoid automatic retry loops.
    if response.status_code == 429:
        logger.warning("upstream_error provider=overpass error_class=rate_limited")
        raise UpstreamServiceError(
            status_code=429,
            message="OpenStreetMap Overpass API rate limit reached. Please retry later.",
            provider="overpass",
        )
    if response.status_code >= 400:
        logger.warning(
            "upstream_error provider=overpass error_class=http_status status=%s",
            response.status_code,
        )
        raise UpstreamServiceError(
            status_code=502,
            message=f"Overpass API returned HTTP {response.status_code}.",
            provider="overpass",
        )

    try:
        payload = response.json()
    except ValueError as exc:
        logger.warning("upstream_error provider=overpass error_class=invalid_json")
        raise UpstreamServiceError(
            status_code=502,
            message="Invalid JSON response from Overpass API.",
            provider="overpass",
        ) from exc
    elements = payload.get("elements") if isinstance(payload, dict) else None
    if not isinstance(elements, list):
        logger.warning("upstream_error provider=overpass error_class=invalid_schema")
        raise UpstreamServiceError(
            status_code=502,
            message="Unexpected response format from Overpass API.",
            provider="overpass",
        )

    features = _normalize_elements(elements)
    fetched_dt = datetime.now(timezone.utc)
    fetched_ts = fetched_dt.isoformat()
    _overpass_cache.set(
        cache_key,
        (features, fetched_ts),
        settings.overpass_cache_ttl_seconds,
    )

    if db_pool is not None:
        records, skipped_unnamed, skipped_invalid = extract_eligible_place_records(
            elements=elements,
            category_classifier=_classify_place,
            coord_extractor=_extract_coordinates,
            fetched_at=fetched_dt,
        )
        if skipped_unnamed or skipped_invalid:
            logger.info(
                "OSM POI persistence filter: eligible=%d, skipped_unnamed=%d, skipped_invalid=%d",
                len(records),
                skipped_unnamed,
                skipped_invalid,
            )
        try:
            if records:
                await upsert_places(db_pool, records)
            await upsert_overpass_cache(
                pool=db_pool,
                cache_key=cache_key,
                center_lat=lat,
                center_lon=lon,
                radius_m=radius_m,
                category=category,
                features=features,
                fetched_at=fetched_dt,
                ttl_seconds=settings.overpass_cache_ttl_seconds,
            )
        except Exception as exc:
            logger.warning("Overpass/places persistence failed: %s", type(exc).__name__)

    return (
        PlaceFeatureCollection(
            features=features,
            metadata=PlaceCollectionMetadata(
                lat=lat,
                lon=lon,
                radius_m=radius_m,
                category=category,
                count=len(features),
                cached=False,
            ),
        ),
        fetched_ts,
    )


async def find_nearby_places(
    lat: float,
    lon: float,
    radius_m: int,
    category: PlaceCategory,
    db_pool: AsyncConnectionPool | None = None,
) -> PlaceFeatureCollection:
    """Query Overpass API sequentially with >= 6h caching and normalize to GeoJSON."""
    collection, _ = await find_nearby_places_with_timestamp(
        lat=lat,
        lon=lon,
        radius_m=radius_m,
        category=category,
        db_pool=db_pool,
    )
    return collection
