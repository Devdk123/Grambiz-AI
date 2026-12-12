"""Market intelligence orchestration service reusing Overpass cache."""

from psycopg_pool import AsyncConnectionPool

from app.core.config import Settings, get_settings
from app.schemas.discovery import PlaceCategory, PlaceFeatureCollection
from app.schemas.market import (
    BusinessType,
    MarketAnalysisResponse,
    MetricExplanation,
)
from app.services.overpass import find_nearby_places_with_timestamp
from app.services.spatial import (
    BUSINESS_COVERAGE_NOTES,
    BUSINESS_LABELS,
    circle_area_sq_km,
    cluster_pois_dbscan,
    compute_category_distribution,
    compute_competitor_distances,
    compute_facility_counts,
)


def _build_explanations(
    radius_m: int,
    area_sq_km: float,
    eps_meters: float,
    min_samples: int,
    business_label: str,
) -> list[MetricExplanation]:
    """Return transparent calculation, data-source, and limitation notes."""
    return [
        MetricExplanation(
            metric="POI & Competitor Density (per km²)",
            calculation=(
                f"Count of mapped POIs divided by circular area π × ({radius_m / 1000:.1f} km)² "
                f"= {area_sq_km:.2f} km²."
            ),
            data_used="Normalized OpenStreetMap nodes, ways, and relations within the search radius.",
            limitation=(
                "Measures mapped OpenStreetMap density only; unmapped informal businesses are not "
                "reflected, and density alone does not indicate profitability."
            ),
        ),
        MetricExplanation(
            metric="Matching Competitor Count & Distance Stats",
            calculation=(
                f"Matches POIs for '{business_label}' using explicit OSM shop/amenity tags and "
                "name keywords, then computes Haversine great-circle distances (min, median, mean, max)."
            ),
            data_used="OSM tags (shop, amenity, name) and coordinates from Overpass API.",
            limitation=(
                "Does not verify whether a business is currently open, its revenue, or unmapped "
                "competitors. Straight-line Haversine distance may be shorter than road travel distance."
            ),
        ),
        MetricExplanation(
            metric="Geographic Clusters (DBSCAN)",
            calculation=(
                f"DBSCAN on radian coordinates using Haversine distance with radius {int(eps_meters)} m "
                f"and minimum {min_samples} POIs per cluster; noise points (-1) are excluded."
            ),
            data_used="All discovered OpenStreetMap POI coordinates inside the search radius.",
            limitation=(
                "Identifies spatial concentration of mapped POIs (e.g., main market roads), not "
                "customer footfall or commercial demand."
            ),
        ),
        MetricExplanation(
            metric="Nearby Supporting Facilities",
            calculation="Counts mapped schools, hospitals/clinics, banks/ATMs, and shops in the radius.",
            data_used="OpenStreetMap amenity and shop tags within the selected radius.",
            limitation="Facility presence is descriptive context, not a guarantee of target-customer demand.",
        ),
    ]


def build_market_analysis_from_collection(
    lat: float,
    lon: float,
    radius_m: int,
    business_type: BusinessType,
    collection: PlaceFeatureCollection,
    data_timestamp: str,
    settings: Settings | None = None,
) -> MarketAnalysisResponse:
    """Compute explainable market intelligence from an existing PlaceFeatureCollection."""
    cfg = settings or get_settings()
    features = collection.features
    total_pois = len(features)
    area_sq_km = round(circle_area_sq_km(radius_m), 2)

    category_distribution = compute_category_distribution(features)
    nearby_facilities = compute_facility_counts(features)
    distance_stats, nearest_competitors = compute_competitor_distances(
        center_lat=lat,
        center_lon=lon,
        features=features,
        business_type=business_type,
    )
    clustering = cluster_pois_dbscan(
        features=features,
        eps_meters=cfg.cluster_radius_meters,
        min_samples=cfg.cluster_min_samples,
    )

    poi_density = round(total_pois / area_sq_km, 2) if area_sq_km > 0 else 0.0
    competitor_density = (
        round(distance_stats.count / area_sq_km, 2) if area_sq_km > 0 else 0.0
    )
    business_label = BUSINESS_LABELS[business_type]

    coverage_warnings = [
        "OpenStreetMap is community-contributed data; coverage varies significantly across Indian towns and rural blocks.",
        BUSINESS_COVERAGE_NOTES[business_type],
    ]
    if total_pois == 0:
        coverage_warnings.append(
            "Zero POIs were returned in OpenStreetMap for this radius; this may reflect sparse mapping rather than zero real-world activity."
        )

    return MarketAnalysisResponse(
        lat=lat,
        lon=lon,
        radius_m=radius_m,
        area_sq_km=area_sq_km,
        business_type=business_type,
        business_label=business_label,
        total_pois=total_pois,
        matching_competitor_count=distance_stats.count,
        poi_density_per_sq_km=poi_density,
        competitor_density_per_sq_km=competitor_density,
        category_distribution=category_distribution,
        competitor_distance_stats=distance_stats,
        nearest_competitors=nearest_competitors,
        nearby_facilities=nearby_facilities,
        clustering=clustering,
        data_timestamp=data_timestamp,
        cached=collection.metadata.cached,
        coverage_warnings=coverage_warnings,
        explanations=_build_explanations(
            radius_m=radius_m,
            area_sq_km=area_sq_km,
            eps_meters=cfg.cluster_radius_meters,
            min_samples=cfg.cluster_min_samples,
            business_label=business_label,
        ),
    )


async def analyze_market(
    lat: float,
    lon: float,
    radius_m: int,
    business_type: BusinessType,
    db_pool: AsyncConnectionPool | None = None,
) -> MarketAnalysisResponse:
    """Compute explainable market intelligence from cached or fresh Overpass POIs."""
    settings = get_settings()
    collection, data_timestamp = await find_nearby_places_with_timestamp(
        lat=lat,
        lon=lon,
        radius_m=radius_m,
        category=PlaceCategory.ALL,
        db_pool=db_pool,
    )
    return build_market_analysis_from_collection(
        lat=lat,
        lon=lon,
        radius_m=radius_m,
        business_type=business_type,
        collection=collection,
        data_timestamp=data_timestamp,
        settings=settings,
    )
