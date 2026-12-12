"""Service layer for persisting and retrieving user-owned market reports."""

from uuid import UUID
from psycopg_pool import AsyncConnectionPool

from app.core.config import get_settings
from app.repositories.market_reports import (
    create_market_report,
    get_market_report,
    list_market_reports,
)
from app.schemas.discovery import PlaceCategory
from app.schemas.market import BusinessType, MarketAnalysisResponse
from app.schemas.market_reports import (
    MarketReportDetail,
    MarketReportSaveResult,
    PaginatedMarketReports,
)
from app.services.market import build_market_analysis_from_collection
from app.services.overpass import find_nearby_places_with_timestamp


async def generate_and_save_market_report(
    db_pool: AsyncConnectionPool,
    user_id: UUID,
    lat: float,
    lon: float,
    radius_m: int,
    business_type: BusinessType,
    searched_location: str | None = None,
) -> tuple[MarketAnalysisResponse, MarketReportSaveResult]:
    """Run market analysis once (reusing cache) and atomically persist user-owned snapshot."""
    settings = get_settings()
    collection, data_timestamp = await find_nearby_places_with_timestamp(
        lat=lat,
        lon=lon,
        radius_m=radius_m,
        category=PlaceCategory.ALL,
        db_pool=db_pool,
    )

    analysis = build_market_analysis_from_collection(
        lat=lat,
        lon=lon,
        radius_m=radius_m,
        business_type=business_type,
        collection=collection,
        data_timestamp=data_timestamp,
        settings=settings,
    )

    save_result = await create_market_report(
        pool=db_pool,
        user_id=user_id,
        analysis=analysis,
        searched_location=searched_location,
        nearby_features=collection.features,
    )
    return analysis, save_result


async def fetch_market_report_history(
    db_pool: AsyncConnectionPool,
    user_id: UUID,
    page: int = 1,
    page_size: int = 20,
    business_type: BusinessType | None = None,
) -> PaginatedMarketReports:
    """Return paginated market report summaries owned by user_id."""
    return await list_market_reports(
        pool=db_pool,
        user_id=user_id,
        page=page,
        page_size=page_size,
        business_type=business_type,
    )


async def fetch_market_report_detail(
    db_pool: AsyncConnectionPool,
    report_id: str | UUID,
    user_id: UUID,
) -> MarketReportDetail | None:
    """Return full saved market report detail and linked places owned by user_id."""
    return await get_market_report(pool=db_pool, report_id=report_id, user_id=user_id)
