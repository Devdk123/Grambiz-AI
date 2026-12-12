"""Repository for normalized OpenStreetMap POIs in grambiz.places."""

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from psycopg.types.json import Jsonb
from psycopg_pool import AsyncConnectionPool

ALLOWED_OSM_TYPES = frozenset({"node", "way", "relation"})

UPSERT_PLACE_SQL = """
INSERT INTO grambiz.places (
    source,
    osm_type,
    osm_id,
    name,
    category,
    latitude,
    longitude,
    location,
    tags,
    fetched_at
)
VALUES (
    %s,
    %s,
    %s,
    %s,
    %s,
    %s,
    %s,
    extensions.ST_SetSRID(extensions.ST_MakePoint(%s, %s), 4326)::extensions.geography,
    %s,
    %s
)
ON CONFLICT (source, osm_type, osm_id)
DO UPDATE SET
    name = EXCLUDED.name,
    category = EXCLUDED.category,
    latitude = EXCLUDED.latitude,
    longitude = EXCLUDED.longitude,
    location = EXCLUDED.location,
    tags = EXCLUDED.tags,
    last_seen_at = now(),
    fetched_at = EXCLUDED.fetched_at;
"""


@dataclass(frozen=True)
class PlaceRecord:
    """Validated OSM POI record eligible for persistence in grambiz.places."""

    source: str
    osm_type: str
    osm_id: int
    name: str
    category: str
    latitude: float
    longitude: float
    tags: dict[str, str]
    fetched_at: datetime


@dataclass(frozen=True)
class PlaceUpsertStats:
    """Summary of a batch POI persistence operation."""

    upserted_count: int
    skipped_unnamed_count: int
    skipped_invalid_count: int


def is_valid_coordinates(lat: float, lon: float) -> bool:
    """Return True if latitude and longitude fall within WGS84 bounds."""
    return -90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0


def extract_eligible_place_records(
    elements: list[object],
    category_classifier: Any,
    coord_extractor: Any,
    fetched_at: datetime | None = None,
) -> tuple[list[PlaceRecord], int, int]:
    """Filter raw Overpass elements into validated, named PlaceRecord objects.

    Unnamed OSM elements are skipped without inventing synthetic names.
    Returns (eligible_records, skipped_unnamed_count, skipped_invalid_count).
    """
    ts = fetched_at or datetime.now(timezone.utc)
    records: list[PlaceRecord] = []
    seen_keys: set[tuple[str, int]] = set()
    skipped_unnamed = 0
    skipped_invalid = 0

    for element in elements:
        if not isinstance(element, dict):
            skipped_invalid += 1
            continue

        osm_type = str(element.get("type", "")).strip().lower()
        raw_id = element.get("id")
        if osm_type not in ALLOWED_OSM_TYPES or not isinstance(raw_id, int) or raw_id <= 0:
            skipped_invalid += 1
            continue

        coords = coord_extractor(element)
        if coords is None:
            skipped_invalid += 1
            continue

        lon, lat = float(coords[0]), float(coords[1])
        if not is_valid_coordinates(lat, lon):
            skipped_invalid += 1
            continue

        dedup_key = (osm_type, raw_id)
        if dedup_key in seen_keys:
            continue
        seen_keys.add(dedup_key)

        raw_tags = element.get("tags")
        tags: dict[str, str] = {}
        if isinstance(raw_tags, dict):
            tags = {str(k): str(v) for k, v in raw_tags.items() if v is not None}

        explicit_name = (tags.get("name") or tags.get("brand") or "").strip()
        if not explicit_name:
            skipped_unnamed += 1
            continue

        category = str(category_classifier(tags))
        records.append(
            PlaceRecord(
                source="osm",
                osm_type=osm_type,
                osm_id=raw_id,
                name=explicit_name,
                category=category,
                latitude=lat,
                longitude=lon,
                tags=tags,
                fetched_at=ts,
            )
        )

    return records, skipped_unnamed, skipped_invalid


async def upsert_places(
    pool: AsyncConnectionPool,
    records: list[PlaceRecord],
) -> int:
    """Batch-upsert eligible PlaceRecord items into grambiz.places.

    Uses longitude-first PostGIS point construction: ST_MakePoint(longitude, latitude).
    """
    if not records:
        return 0

    params_batch = [
        (
            rec.source,
            rec.osm_type,
            rec.osm_id,
            rec.name,
            rec.category,
            rec.latitude,
            rec.longitude,
            rec.longitude,
            rec.latitude,
            Jsonb(rec.tags),
            rec.fetched_at,
        )
        for rec in records
    ]

    async with pool.connection() as conn:
        async with conn.transaction():
            async with conn.cursor() as cur:
                await cur.executemany(UPSERT_PLACE_SQL, params_batch)

    return len(records)
