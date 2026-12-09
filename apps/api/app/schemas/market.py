"""Pydantic schemas for the Market Intelligence Engine."""

from enum import Enum
from pydantic import BaseModel, Field


class BusinessType(str, Enum):
    """Supported business profiles for hyperlocal market evaluation."""

    COMPUTER_CENTRE = "computer_centre"
    PHARMACY = "pharmacy"
    GROCERY_STORE = "grocery_store"
    STATIONERY_SHOP = "stationery_shop"
    RESTAURANT = "restaurant"
    CLOTHING_STORE = "clothing_store"
    COACHING_CENTRE = "coaching_centre"


class CategoryCount(BaseModel):
    """POI count for a single category."""

    category: str
    count: int
    share_pct: float


class DistanceStats(BaseModel):
    """Distance summary statistics in metres for matching competitors."""

    count: int
    min_m: float | None = None
    median_m: float | None = None
    mean_m: float | None = None
    max_m: float | None = None


class NearestBusinessItem(BaseModel):
    """A matching business ordered by Haversine distance from the target point."""

    id: str
    name: str
    category: str
    lat: float
    lon: float
    distance_m: float
    address: str | None = None
    matched_rule: str


class FacilityCounts(BaseModel):
    """Nearby supporting community and commercial facility counts."""

    schools: int
    hospitals: int
    banks: int
    shops: int


class ClusterInfo(BaseModel):
    """Geographic POI cluster detected via DBSCAN with Haversine metric."""

    cluster_id: int
    centroid_lat: float
    centroid_lon: float
    member_count: int
    categories: dict[str, int] = Field(default_factory=dict)


class ClusteringSummary(BaseModel):
    """Summary of DBSCAN spatial clustering configuration and results."""

    algorithm: str = "DBSCAN (Haversine, radians)"
    eps_meters: float
    min_samples: int
    cluster_count: int
    clustered_poi_count: int
    noise_poi_count: int
    clusters: list[ClusterInfo] = Field(default_factory=list)


class MetricExplanation(BaseModel):
    """Explainability metadata for a computed market intelligence metric."""

    metric: str
    calculation: str
    data_used: str
    limitation: str


class MarketAnalysisResponse(BaseModel):
    """Explainable market intelligence summary derived from OpenStreetMap POIs."""

    lat: float
    lon: float
    radius_m: int
    area_sq_km: float
    business_type: BusinessType
    business_label: str
    total_pois: int
    matching_competitor_count: int
    poi_density_per_sq_km: float
    competitor_density_per_sq_km: float
    category_distribution: list[CategoryCount]
    competitor_distance_stats: DistanceStats
    nearest_competitors: list[NearestBusinessItem]
    nearby_facilities: FacilityCounts
    clustering: ClusteringSummary
    data_source: str = "OpenStreetMap community data via Overpass API"
    data_timestamp: str
    cached: bool = False
    coverage_warnings: list[str]
    explanations: list[MetricExplanation]
