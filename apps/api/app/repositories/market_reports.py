"""Repository for atomic persistence and retrieval of grambiz.market_reports."""

from datetime import datetime, timezone
import math
from typing import Any
from uuid import UUID

from psycopg.types.json import Jsonb
from psycopg_pool import AsyncConnectionPool

from app.repositories.places import ALLOWED_OSM_TYPES
from app.schemas.discovery import PlaceFeature
from app.schemas.market import BusinessType, MarketAnalysisResponse
from app.schemas.market_reports import (
    LinkedReportPlace,
    MarketReportDetail,
    MarketReportSaveResult,
    MarketReportSummary,
    PaginatedMarketReports,
)

MAX_PAGE_SIZE = 100

SET_USER_CONTEXT_SQL = "SELECT set_config('grambiz.user_id', %s, true);"


async def _set_tx_user_context(cur: Any, user_id: UUID) -> None:
    """Bind verified user_id to the current PostgreSQL transaction for RLS defense in depth."""
    if not isinstance(user_id, UUID):
        raise ValueError("Authenticated user_id UUID is required.")
    await cur.execute(SET_USER_CONTEXT_SQL, (str(user_id),))

INSERT_MARKET_REPORT_SQL = """
INSERT INTO grambiz.market_reports (
    user_id,
    searched_location,
    latitude,
    longitude,
    business_type,
    radius_meters,
    metrics,
    coverage_warnings,
    source_timestamp
)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
RETURNING id, created_at;
"""

LOOKUP_PLACE_IDS_SQL = """
SELECT id, osm_type, osm_id
FROM grambiz.places
WHERE source = 'osm'
  AND (osm_type || '/' || osm_id::text) = ANY(%s);
"""

INSERT_REPORT_PLACE_LINK_SQL = """
INSERT INTO grambiz.market_report_places (
    report_id,
    place_id,
    relationship_type
)
VALUES (%s, %s, %s)
ON CONFLICT (report_id, place_id, relationship_type) DO NOTHING;
"""


def parse_osm_feature_id(feature_id: str) -> tuple[str, int] | None:
    """Parse a stable '<osm_type>/<osm_id>' identifier without guessing missing values."""
    if not isinstance(feature_id, str) or "/" not in feature_id:
        return None
    osm_type, raw_id = feature_id.split("/", 1)
    osm_type = osm_type.strip().lower()
    if osm_type not in ALLOWED_OSM_TYPES:
        return None
    try:
        osm_id = int(raw_id)
    except ValueError:
        return None
    if osm_id <= 0:
        return None
    return osm_type, osm_id


def build_metrics_snapshot(analysis: MarketAnalysisResponse) -> dict[str, Any]:
    """Extract structured JSONB metrics snapshot from a server-generated analysis."""
    return {
        "business_label": analysis.business_label,
        "area_sq_km": analysis.area_sq_km,
        "total_pois": analysis.total_pois,
        "matching_competitor_count": analysis.matching_competitor_count,
        "poi_density_per_sq_km": analysis.poi_density_per_sq_km,
        "competitor_density_per_sq_km": analysis.competitor_density_per_sq_km,
        "category_distribution": [
            item.model_dump(mode="json") for item in analysis.category_distribution
        ],
        "competitor_distance_stats": analysis.competitor_distance_stats.model_dump(
            mode="json"
        ),
        "nearest_competitors": [
            item.model_dump(mode="json") for item in analysis.nearest_competitors
        ],
        "nearby_facilities": analysis.nearby_facilities.model_dump(mode="json"),
        "clustering": analysis.clustering.model_dump(mode="json"),
        "data_source": analysis.data_source,
        "cached": analysis.cached,
        "explanations": [
            item.model_dump(mode="json") for item in analysis.explanations
        ],
    }


def _parse_source_timestamp(raw_ts: str) -> datetime:
    parsed = datetime.fromisoformat(raw_ts.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


async def create_market_report(
    pool: AsyncConnectionPool,
    user_id: UUID,
    analysis: MarketAnalysisResponse,
    searched_location: str | None = None,
    nearby_features: list[PlaceFeature] | None = None,
) -> MarketReportSaveResult:
    """Persist a user-owned market report and link grambiz.places in one atomic transaction."""
    if not isinstance(user_id, UUID):
        raise ValueError("Authenticated user_id UUID is required.")
    metrics_snapshot = build_metrics_snapshot(analysis)
    source_ts = _parse_source_timestamp(analysis.data_timestamp)
    cleaned_location = (
        searched_location.strip()
        if isinstance(searched_location, str) and searched_location.strip()
        else None
    )

    competitor_ids = [item.id for item in analysis.nearest_competitors]
    nearby_ids = [feat.properties.id for feat in (nearby_features or [])]

    valid_keys: list[str] = []
    unlinked_ids: list[str] = []
    seen_lookup: set[str] = set()

    for raw_id in [*competitor_ids, *nearby_ids]:
        if raw_id in seen_lookup:
            continue
        seen_lookup.add(raw_id)
        parsed = parse_osm_feature_id(raw_id)
        if parsed is None:
            unlinked_ids.append(raw_id)
        else:
            valid_keys.append(f"{parsed[0]}/{parsed[1]}")

    async with pool.connection() as conn:
        async with conn.transaction():
            async with conn.cursor() as cur:
                await _set_tx_user_context(cur, user_id)
                await cur.execute(
                    INSERT_MARKET_REPORT_SQL,
                    (
                        user_id,
                        cleaned_location,
                        analysis.lat,
                        analysis.lon,
                        analysis.business_type.value,
                        analysis.radius_m,
                        Jsonb(metrics_snapshot),
                        Jsonb(analysis.coverage_warnings),
                        source_ts,
                    ),
                )
                created_row = await cur.fetchone()
                if created_row is None:
                    raise RuntimeError("Failed to insert market report row.")
                report_id: UUID = created_row[0]
                created_at: datetime = created_row[1]

                key_to_place_uuid: dict[str, UUID] = {}
                if valid_keys:
                    await cur.execute(LOOKUP_PLACE_IDS_SQL, (valid_keys,))
                    rows = await cur.fetchall()
                    for place_uuid, osm_type, osm_id in rows:
                        key_to_place_uuid[f"{osm_type}/{osm_id}"] = place_uuid

                links_to_insert: list[tuple[UUID, UUID, str]] = []
                linked_competitor_count = 0
                linked_nearby_count = 0
                seen_links: set[tuple[UUID, str]] = set()

                for raw_id in competitor_ids:
                    parsed = parse_osm_feature_id(raw_id)
                    canonical = f"{parsed[0]}/{parsed[1]}" if parsed else None
                    place_uuid = key_to_place_uuid.get(canonical) if canonical else None
                    if place_uuid is None:
                        if raw_id not in unlinked_ids:
                            unlinked_ids.append(raw_id)
                        continue
                    if (place_uuid, "competitor") not in seen_links:
                        seen_links.add((place_uuid, "competitor"))
                        links_to_insert.append((report_id, place_uuid, "competitor"))
                        linked_competitor_count += 1

                for raw_id in nearby_ids:
                    parsed = parse_osm_feature_id(raw_id)
                    canonical = f"{parsed[0]}/{parsed[1]}" if parsed else None
                    place_uuid = key_to_place_uuid.get(canonical) if canonical else None
                    if place_uuid is None:
                        if raw_id not in unlinked_ids:
                            unlinked_ids.append(raw_id)
                        continue
                    if (place_uuid, "nearby_poi") not in seen_links:
                        seen_links.add((place_uuid, "nearby_poi"))
                        links_to_insert.append((report_id, place_uuid, "nearby_poi"))
                        linked_nearby_count += 1

                if links_to_insert:
                    await cur.executemany(INSERT_REPORT_PLACE_LINK_SQL, links_to_insert)

    return MarketReportSaveResult(
        report_id=report_id,
        created_at=created_at,
        linked_competitor_count=linked_competitor_count,
        linked_nearby_poi_count=linked_nearby_count,
        unlinked_place_ids=unlinked_ids,
    )


async def list_market_reports(
    pool: AsyncConnectionPool,
    user_id: UUID,
    page: int = 1,
    page_size: int = 20,
    business_type: BusinessType | None = None,
) -> PaginatedMarketReports:
    """Return deterministically ordered, paginated market report summaries for a user."""
    if not isinstance(user_id, UUID):
        raise ValueError("Authenticated user_id UUID is required.")
    if page < 1:
        raise ValueError("page must be >= 1.")
    if page_size < 1 or page_size > MAX_PAGE_SIZE:
        raise ValueError(f"page_size must be between 1 and {MAX_PAGE_SIZE}.")

    offset = (page - 1) * page_size
    if business_type is not None:
        where_clause = "WHERE user_id = %s AND business_type = %s"
        filter_params: tuple[Any, ...] = (user_id, business_type.value)
    else:
        where_clause = "WHERE user_id = %s"
        filter_params = (user_id,)

    count_sql = f"SELECT count(*) FROM grambiz.market_reports {where_clause};"
    list_sql = f"""
    SELECT
        id,
        searched_location,
        latitude,
        longitude,
        business_type,
        radius_meters,
        metrics,
        source_timestamp,
        created_at
    FROM grambiz.market_reports
    {where_clause}
    ORDER BY created_at DESC, id DESC
    LIMIT %s OFFSET %s;
    """

    async with pool.connection() as conn:
        async with conn.transaction():
            async with conn.cursor() as cur:
                await _set_tx_user_context(cur, user_id)
                await cur.execute(count_sql, filter_params)
                count_row = await cur.fetchone()
                total_count = int(count_row[0]) if count_row else 0

                await cur.execute(list_sql, (*filter_params, page_size, offset))
                rows = await cur.fetchall()

    items: list[MarketReportSummary] = []
    for row in rows:
        metrics = row[6] if isinstance(row[6], dict) else {}
        clustering = metrics.get("clustering")
        cluster_count = (
            int(clustering.get("cluster_count", 0))
            if isinstance(clustering, dict)
            else 0
        )
        items.append(
            MarketReportSummary(
                id=row[0],
                searched_location=row[1],
                latitude=row[2],
                longitude=row[3],
                business_type=BusinessType(row[4]),
                radius_meters=row[5],
                total_pois=int(metrics.get("total_pois", 0)),
                matching_competitor_count=int(
                    metrics.get("matching_competitor_count", 0)
                ),
                cluster_count=cluster_count,
                source_timestamp=row[7],
                created_at=row[8],
            )
        )

    total_pages = math.ceil(total_count / page_size) if total_count > 0 else 0
    return PaginatedMarketReports(
        items=items,
        page=page,
        page_size=page_size,
        total_count=total_count,
        total_pages=total_pages,
    )


async def get_market_report(
    pool: AsyncConnectionPool,
    report_id: str | UUID,
    user_id: UUID,
) -> MarketReportDetail | None:
    """Fetch a single saved market report and linked places owned by user_id."""
    if not isinstance(user_id, UUID):
        raise ValueError("Authenticated user_id UUID is required.")
    parsed_uuid = report_id if isinstance(report_id, UUID) else UUID(str(report_id))

    report_sql = """
    SELECT
        id,
        searched_location,
        latitude,
        longitude,
        business_type,
        radius_meters,
        metrics,
        coverage_warnings,
        source_timestamp,
        created_at
    FROM grambiz.market_reports
    WHERE id = %s AND user_id = %s
    LIMIT 1;
    """

    links_sql = """
    SELECT
        p.id,
        p.source,
        p.osm_type,
        p.osm_id,
        p.name,
        p.category,
        p.latitude,
        p.longitude,
        mrp.relationship_type
    FROM grambiz.market_report_places mrp
    JOIN grambiz.market_reports mr ON mr.id = mrp.report_id
    JOIN grambiz.places p ON p.id = mrp.place_id
    WHERE mrp.report_id = %s AND mr.user_id = %s
    ORDER BY mrp.relationship_type ASC, p.name ASC, p.id ASC;
    """

    async with pool.connection() as conn:
        async with conn.transaction():
            async with conn.cursor() as cur:
                await _set_tx_user_context(cur, user_id)
                await cur.execute(report_sql, (parsed_uuid, user_id))
                row = await cur.fetchone()
                if row is None:
                    return None

                await cur.execute(links_sql, (parsed_uuid, user_id))
                link_rows = await cur.fetchall()

    linked_places = [
        LinkedReportPlace(
            place_id=lr[0],
            source=lr[1],
            osm_type=lr[2],
            osm_id=lr[3],
            name=lr[4],
            category=lr[5],
            latitude=lr[6],
            longitude=lr[7],
            relationship_type=lr[8],
        )
        for lr in link_rows
    ]

    metrics = row[6] if isinstance(row[6], dict) else {}
    warnings = row[7] if isinstance(row[7], list) else []

    return MarketReportDetail(
        id=row[0],
        searched_location=row[1],
        latitude=row[2],
        longitude=row[3],
        business_type=BusinessType(row[4]),
        radius_meters=row[5],
        metrics=metrics,
        coverage_warnings=[str(w) for w in warnings],
        source_timestamp=row[8],
        created_at=row[9],
        linked_places=linked_places,
    )
