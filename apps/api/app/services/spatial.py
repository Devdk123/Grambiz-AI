"""Spatial calculations, business matching, and DBSCAN clustering."""

import math
from statistics import median
import numpy as np
from sklearn.cluster import DBSCAN

from app.schemas.discovery import PlaceFeature
from app.schemas.market import (
    BusinessType,
    CategoryCount,
    ClusterInfo,
    ClusteringSummary,
    DistanceStats,
    FacilityCounts,
    NearestBusinessItem,
)

EARTH_RADIUS_METERS = 6_371_000.0

BUSINESS_LABELS: dict[BusinessType, str] = {
    BusinessType.COMPUTER_CENTRE: "Computer Centre",
    BusinessType.PHARMACY: "Pharmacy",
    BusinessType.GROCERY_STORE: "Grocery Store",
    BusinessType.STATIONERY_SHOP: "Stationery Shop",
    BusinessType.RESTAURANT: "Restaurant",
    BusinessType.CLOTHING_STORE: "Clothing Store",
    BusinessType.COACHING_CENTRE: "Coaching Centre",
}

BUSINESS_COVERAGE_NOTES: dict[BusinessType, str] = {
    BusinessType.COMPUTER_CENTRE: (
        "Computer centres and cyber cafes are often mapped inconsistently in rural/small-town "
        "OpenStreetMap data (sometimes tagged as training, electronics, or unmapped)."
    ),
    BusinessType.PHARMACY: (
        "Independent pharmacies and medical stores in smaller towns may be missing from "
        "OpenStreetMap or tagged only as generic shops."
    ),
    BusinessType.GROCERY_STORE: (
        "Small kirana/grocery shops frequently lack complete OpenStreetMap coverage outside "
        "major commercial streets."
    ),
    BusinessType.STATIONERY_SHOP: (
        "Stationery and bookshops are often combined with general stores and may be "
        "under-represented in OpenStreetMap."
    ),
    BusinessType.RESTAURANT: (
        "Local dhabas, tea stalls, and small eateries may not be tagged as formal restaurants "
        "in OpenStreetMap."
    ),
    BusinessType.CLOTHING_STORE: (
        "Regional garment shops and tailoring outlets may be tagged generically as shop=yes or "
        "omitted from OpenStreetMap."
    ),
    BusinessType.COACHING_CENTRE: (
        "Tuition and coaching centres are frequently located inside residential/mixed buildings "
        "and have sparse OpenStreetMap coverage."
    ),
}


def haversine_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate great-circle distance in metres between two WGS84 coordinates."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return EARTH_RADIUS_METERS * c


def circle_area_sq_km(radius_m: int) -> float:
    """Return circular search area in square kilometres."""
    radius_km = radius_m / 1000.0
    return math.pi * (radius_km ** 2)


def match_business_type(
    feature: PlaceFeature, business_type: BusinessType
) -> str | None:
    """Return the matching OSM tag/keyword rule if the POI matches the business type."""
    tags = {k.lower(): v.lower() for k, v in feature.properties.tags.items()}
    name = feature.properties.name.lower()
    shop = tags.get("shop", "")
    amenity = tags.get("amenity", "")

    if business_type == BusinessType.COMPUTER_CENTRE:
        if shop in ("computer", "electronics", "it"):
            return f"shop={shop}"
        if amenity in ("internet_cafe", "training"):
            return f"amenity={amenity}"
        if any(kw in name for kw in ("computer", "cyber", "csc", "digital seva", "it centre")):
            return "name keyword match"
        return None

    if business_type == BusinessType.PHARMACY:
        if amenity == "pharmacy":
            return "amenity=pharmacy"
        if shop in ("chemist", "medical_supply"):
            return f"shop={shop}"
        if any(kw in name for kw in ("pharmacy", "medical", "chemist", "medicos", "dawa")):
            return "name keyword match"
        return None

    if business_type == BusinessType.GROCERY_STORE:
        if shop in ("supermarket", "convenience", "grocery", "greengrocer", "general"):
            return f"shop={shop}"
        if any(kw in name for kw in ("kirana", "grocery", "provision", "mart", "supermarket")):
            return "name keyword match"
        return None

    if business_type == BusinessType.STATIONERY_SHOP:
        if shop in ("stationery", "books", "copyshop"):
            return f"shop={shop}"
        if any(kw in name for kw in ("stationery", "book", "pustak", "xerox")):
            return "name keyword match"
        return None

    if business_type == BusinessType.RESTAURANT:
        if amenity in ("restaurant", "fast_food", "cafe", "food_court"):
            return f"amenity={amenity}"
        if any(kw in name for kw in ("restaurant", "dhaba", "bhojanalaya", "cafe", "kitchen")):
            return "name keyword match"
        return None

    if business_type == BusinessType.CLOTHING_STORE:
        if shop in ("clothes", "fashion", "boutique", "tailor", "fabric"):
            return f"shop={shop}"
        if any(kw in name for kw in ("cloth", "garment", "vastra", "saree", "fashion", "tailor")):
            return "name keyword match"
        return None

    if business_type == BusinessType.COACHING_CENTRE:
        if amenity in ("training", "college", "prep_school"):
            return f"amenity={amenity}"
        if any(kw in name for kw in ("coaching", "tuition", "classes", "academy", "institute")):
            return "name keyword match"
        return None

    return None


def compute_category_distribution(features: list[PlaceFeature]) -> list[CategoryCount]:
    """Compute category counts and percentage shares across all discovered POIs."""
    total = len(features)
    counts: dict[str, int] = {}
    for feature in features:
        cat = feature.properties.category
        counts[cat] = counts.get(cat, 0) + 1

    sorted_items = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    return [
        CategoryCount(
            category=cat,
            count=count,
            share_pct=round((count / total) * 100.0, 1) if total > 0 else 0.0,
        )
        for cat, count in sorted_items
    ]


def compute_facility_counts(features: list[PlaceFeature]) -> FacilityCounts:
    """Count nearby schools, hospitals, banks, and shops."""
    counts = {"schools": 0, "hospitals": 0, "banks": 0, "shops": 0}
    for feature in features:
        cat = feature.properties.category
        if cat in counts:
            counts[cat] += 1
    return FacilityCounts(**counts)


def compute_competitor_distances(
    center_lat: float,
    center_lon: float,
    features: list[PlaceFeature],
    business_type: BusinessType,
) -> tuple[DistanceStats, list[NearestBusinessItem]]:
    """Compute Haversine distance stats and top 5 nearest matching competitors."""
    matched: list[NearestBusinessItem] = []

    for feature in features:
        rule = match_business_type(feature, business_type)
        if rule is None:
            continue
        lon, lat = feature.geometry.coordinates
        dist_m = round(haversine_meters(center_lat, center_lon, lat, lon), 1)
        matched.append(
            NearestBusinessItem(
                id=feature.properties.id,
                name=feature.properties.name,
                category=feature.properties.category,
                lat=lat,
                lon=lon,
                distance_m=dist_m,
                address=feature.properties.address,
                matched_rule=rule,
            )
        )

    matched.sort(key=lambda item: item.distance_m)
    if not matched:
        return DistanceStats(count=0), []

    distances = [item.distance_m for item in matched]
    stats = DistanceStats(
        count=len(matched),
        min_m=round(min(distances), 1),
        median_m=round(float(median(distances)), 1),
        mean_m=round(sum(distances) / len(distances), 1),
        max_m=round(max(distances), 1),
    )
    return stats, matched[:5]


def cluster_pois_dbscan(
    features: list[PlaceFeature],
    eps_meters: float = 250.0,
    min_samples: int = 3,
) -> ClusteringSummary:
    """Cluster POIs geographically using DBSCAN with Haversine distance on radians."""
    total = len(features)
    if total < min_samples:
        return ClusteringSummary(
            eps_meters=eps_meters,
            min_samples=min_samples,
            cluster_count=0,
            clustered_poi_count=0,
            noise_poi_count=total,
            clusters=[],
        )

    # Convert [lat, lon] degrees to radians for sklearn's haversine metric.
    coords_deg = np.array(
        [[f.geometry.coordinates[1], f.geometry.coordinates[0]] for f in features],
        dtype=float,
    )
    coords_rad = np.radians(coords_deg)
    eps_rad = eps_meters / EARTH_RADIUS_METERS

    model = DBSCAN(eps=eps_rad, min_samples=min_samples, metric="haversine")
    labels = model.fit_predict(coords_rad)

    unique_clusters = sorted(int(label) for label in set(labels) if label != -1)
    clusters: list[ClusterInfo] = []
    clustered_count = 0

    for cluster_id in unique_clusters:
        member_indices = [idx for idx, lbl in enumerate(labels) if int(lbl) == cluster_id]
        member_count = len(member_indices)
        clustered_count += member_count

        lat_sum = sum(float(coords_deg[idx][0]) for idx in member_indices)
        lon_sum = sum(float(coords_deg[idx][1]) for idx in member_indices)
        cat_counts: dict[str, int] = {}
        for idx in member_indices:
            cat = features[idx].properties.category
            cat_counts[cat] = cat_counts.get(cat, 0) + 1

        clusters.append(
            ClusterInfo(
                cluster_id=cluster_id,
                centroid_lat=round(lat_sum / member_count, 6),
                centroid_lon=round(lon_sum / member_count, 6),
                member_count=member_count,
                categories=cat_counts,
            )
        )

    clusters.sort(key=lambda c: (-c.member_count, c.cluster_id))
    noise_count = total - clustered_count

    return ClusteringSummary(
        eps_meters=eps_meters,
        min_samples=min_samples,
        cluster_count=len(clusters),
        clustered_poi_count=clustered_count,
        noise_poi_count=noise_count,
        clusters=clusters,
    )
