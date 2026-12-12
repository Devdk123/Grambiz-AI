"""PostgreSQL cache repositories for Nominatim and Overpass responses."""

from datetime import datetime, timezone
from typing import Any

from psycopg.types.json import Jsonb
from psycopg_pool import AsyncConnectionPool

from app.schemas.discovery import LocationCandidate, PlaceCategory, PlaceFeature


def normalize_location_query(query: str, limit: int = 5) -> str:
    """Return a deterministic normalized cache key for location searches."""
    collapsed = " ".join(query.strip().lower().split())
    return f"{collapsed}|limit={limit}"


def build_overpass_cache_key(
    lat: float, lon: float, radius_m: int, category: PlaceCategory
) -> str:
    """Return a deterministic cache key matching the Overpass query parameters."""
    return f"overpass:{round(lat, 5)}:{round(lon, 5)}:{radius_m}:{category.value}"


async def get_location_search_cache(
    pool: AsyncConnectionPool,
    normalized_query: str,
) -> list[LocationCandidate] | None:
    """Return valid (unexpired) cached location candidates or None."""
    sql = """
    SELECT result_payload
    FROM grambiz.location_search_cache
    WHERE normalized_query = %s
      AND expires_at > now()
    LIMIT 1;
    """
    async with pool.connection() as conn:
        async with conn.cursor() as cur:
            await cur.execute(sql, (normalized_query,))
            row = await cur.fetchone()

    if row is None:
        return None

    raw_payload: Any = row[0]
    if not isinstance(raw_payload, list):
        return None
    return [LocationCandidate.model_validate(item) for item in raw_payload]


async def upsert_location_search_cache(
    pool: AsyncConnectionPool,
    normalized_query: str,
    candidates: list[LocationCandidate],
    ttl_seconds: int,
) -> None:
    """Persist or refresh location search results in grambiz.location_search_cache."""
    sql = """
    INSERT INTO grambiz.location_search_cache (
        normalized_query,
        result_payload,
        fetched_at,
        expires_at
    )
    VALUES (
        %s,
        %s,
        now(),
        now() + make_interval(secs => %s)
    )
    ON CONFLICT (normalized_query)
    DO UPDATE SET
        result_payload = EXCLUDED.result_payload,
        fetched_at = EXCLUDED.fetched_at,
        expires_at = EXCLUDED.expires_at;
    """
    payload = [item.model_dump(mode="json") for item in candidates]
    async with pool.connection() as conn:
        async with conn.transaction():
            async with conn.cursor() as cur:
                await cur.execute(sql, (normalized_query, Jsonb(payload), float(ttl_seconds)))


async def get_overpass_cache(
    pool: AsyncConnectionPool,
    cache_key: str,
) -> tuple[list[PlaceFeature], str] | None:
    """Return valid (unexpired) cached Overpass features and ISO timestamp, or None."""
    sql = """
    SELECT result_payload, fetched_at
    FROM grambiz.overpass_cache
    WHERE cache_key = %s
      AND expires_at > now()
    LIMIT 1;
    """
    async with pool.connection() as conn:
        async with conn.cursor() as cur:
            await cur.execute(sql, (cache_key,))
            row = await cur.fetchone()

    if row is None:
        return None

    raw_payload, fetched_at = row[0], row[1]
    if not isinstance(raw_payload, list):
        return None

    features = [PlaceFeature.model_validate(item) for item in raw_payload]
    if isinstance(fetched_at, datetime):
        ts_iso = fetched_at.astimezone(timezone.utc).isoformat()
    else:
        ts_iso = str(fetched_at)
    return features, ts_iso


async def upsert_overpass_cache(
    pool: AsyncConnectionPool,
    cache_key: str,
    center_lat: float,
    center_lon: float,
    radius_m: int,
    category: PlaceCategory,
    features: list[PlaceFeature],
    fetched_at: datetime,
    ttl_seconds: int,
) -> None:
    """Persist or refresh Overpass GeoJSON features in grambiz.overpass_cache."""
    sql = """
    INSERT INTO grambiz.overpass_cache (
        cache_key,
        center_lat,
        center_lon,
        radius_m,
        category,
        result_payload,
        fetched_at,
        expires_at
    )
    VALUES (
        %s,
        %s,
        %s,
        %s,
        %s,
        %s,
        %s,
        %s + make_interval(secs => %s)
    )
    ON CONFLICT (cache_key)
    DO UPDATE SET
        center_lat = EXCLUDED.center_lat,
        center_lon = EXCLUDED.center_lon,
        radius_m = EXCLUDED.radius_m,
        category = EXCLUDED.category,
        result_payload = EXCLUDED.result_payload,
        fetched_at = EXCLUDED.fetched_at,
        expires_at = EXCLUDED.expires_at;
    """
    payload = [feat.model_dump(mode="json") for feat in features]
    async with pool.connection() as conn:
        async with conn.transaction():
            async with conn.cursor() as cur:
                await cur.execute(
                    sql,
                    (
                        cache_key,
                        center_lat,
                        center_lon,
                        radius_m,
                        category.value,
                        Jsonb(payload),
                        fetched_at,
                        fetched_at,
                        float(ttl_seconds),
                    ),
                )
