"""Location search endpoints backed by Nominatim."""

from fastapi import APIRouter, HTTPException, Query

from app.schemas.discovery import LocationSearchResponse
from app.services.nominatim import search_locations

router = APIRouter(prefix="/locations", tags=["Locations"])


@router.get("/search", response_model=LocationSearchResponse)
async def search_location_candidates(
    q: str = Query(
        ...,
        min_length=2,
        max_length=200,
        description="Explicitly submitted town, village, or district name.",
    ),
) -> LocationSearchResponse:
    """Search for matching locations using Nominatim after explicit submission."""
    cleaned = q.strip()
    if len(cleaned) < 2:
        raise HTTPException(
            status_code=422,
            detail="Search query must contain at least 2 non-whitespace characters.",
        )
    return await search_locations(cleaned)
