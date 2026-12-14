"""Nearby OpenStreetMap POI discovery endpoints backed by Overpass."""

from fastapi import APIRouter, Depends, Query, Request

from app.core.rate_limit import rate_limit_by_ip
from app.schemas.discovery import PlaceCategory, PlaceFeatureCollection
from app.services.overpass import find_nearby_places

router = APIRouter(prefix="/places", tags=["Places"])


@router.get(
    "/nearby",
    response_model=PlaceFeatureCollection,
    dependencies=[
        Depends(
            rate_limit_by_ip("places_nearby", lambda s: s.rate_limit_places_per_window)
        )
    ],
)
async def get_nearby_places(
    request: Request,
    lat: float = Query(..., ge=-90.0, le=90.0, allow_inf_nan=False, description="Latitude in decimal degrees."),
    lon: float = Query(..., ge=-180.0, le=180.0, allow_inf_nan=False, description="Longitude in decimal degrees."),
    radius_m: int = Query(
        default=1000,
        ge=100,
        le=2000,
        description="Search radius in metres (max 2000).",
    ),
    category: PlaceCategory = Query(
        default=PlaceCategory.ALL,
        description="POI category filter.",
    ),
) -> PlaceFeatureCollection:
    """Return nearby OpenStreetMap POIs normalized as a GeoJSON FeatureCollection."""
    db_pool = getattr(request.app.state, "db_pool", None)
    return await find_nearby_places(
        lat=lat,
        lon=lon,
        radius_m=radius_m,
        category=category,
        db_pool=db_pool,
    )
