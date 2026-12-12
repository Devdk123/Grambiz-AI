"""Market intelligence API endpoints."""

from fastapi import APIRouter, Query, Request

from app.schemas.market import BusinessType, MarketAnalysisResponse
from app.services.market import analyze_market

router = APIRouter(prefix="/market", tags=["Market Intelligence"])


@router.get("/analyze", response_model=MarketAnalysisResponse)
async def analyze_market_endpoint(
    request: Request,
    lat: float = Query(..., ge=-90.0, le=90.0, description="Latitude in decimal degrees."),
    lon: float = Query(..., ge=-180.0, le=180.0, description="Longitude in decimal degrees."),
    radius_m: int = Query(
        default=1000,
        ge=100,
        le=2000,
        description="Analysis radius in metres (max 2000).",
    ),
    business_type: BusinessType = Query(
        ...,
        description="Target business profile to evaluate.",
    ),
) -> MarketAnalysisResponse:
    """Return explainable hyperlocal market analytics derived from OpenStreetMap POIs."""
    db_pool = getattr(request.app.state, "db_pool", None)
    return await analyze_market(
        lat=lat,
        lon=lon,
        radius_m=radius_m,
        business_type=business_type,
        db_pool=db_pool,
    )
