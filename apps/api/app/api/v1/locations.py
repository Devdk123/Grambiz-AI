"""Location search endpoints backed by Nominatim."""

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from app.core.rate_limit import rate_limit_by_ip
from app.schemas.discovery import LocationSearchResponse
from app.services.nominatim import search_locations

router = APIRouter(prefix="/locations", tags=["Locations"])


@router.get(
    "/search",
    response_model=LocationSearchResponse,
    dependencies=[
        Depends(
            rate_limit_by_ip(
                "locations_search", lambda s: s.rate_limit_locations_per_window
            )
        )
    ],
)
async def search_location_candidates(
    request: Request,
    q: str = Query(
        ...,
        min_length=2,
        max_length=200,
        description="Explicitly submitted town, village, or district name.",
    ),
) -> LocationSearchResponse:
    """Search for matching locations using Nominatim after explicit submission."""
    cleaned = q.strip()
    if len(cleaned) < 2 or any(ord(ch) < 32 for ch in cleaned):
        raise HTTPException(
            status_code=422,
            detail="Search query must contain at least 2 valid characters.",
        )
    db_pool = getattr(request.app.state, "db_pool", None)
    return await search_locations(cleaned, db_pool=db_pool)
