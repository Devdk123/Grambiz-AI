"""Authenticated user-owned market report endpoints."""

from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from psycopg_pool import AsyncConnectionPool

from app.core.auth import AuthenticatedUser, get_current_user
from app.core.rate_limit import rate_limit_by_user
from app.repositories.market_reports import MAX_PAGE_SIZE
from app.schemas.market import BusinessType
from app.schemas.market_reports import (
    CreateMarketReportRequest,
    MarketReportCreateResponse,
    MarketReportDetail,
    PaginatedMarketReports,
)
from app.services.market_reports import (
    fetch_market_report_detail,
    fetch_market_report_history,
    generate_and_save_market_report,
)

router = APIRouter(prefix="/market/reports", tags=["Market Reports"])


def _require_db_pool(request: Request) -> AsyncConnectionPool:
    pool: AsyncConnectionPool | None = getattr(request.app.state, "db_pool", None)
    if pool is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database connection pool is unavailable.",
        )
    return pool


def _set_private_cache_headers(response: Response) -> None:
    response.headers["Cache-Control"] = "private, no-store"


@router.post(
    "",
    response_model=MarketReportCreateResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[
        Depends(
            rate_limit_by_user(
                "reports_write", lambda s: s.rate_limit_reports_write_per_window
            )
        )
    ],
)
async def create_market_report_endpoint(
    request: Request,
    response: Response,
    payload: CreateMarketReportRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> MarketReportCreateResponse:
    """Evaluate market analytics server-side and save a user-owned report."""
    _set_private_cache_headers(response)
    db_pool = _require_db_pool(request)
    analysis, save_summary = await generate_and_save_market_report(
        db_pool=db_pool,
        user_id=current_user.user_id,
        lat=payload.lat,
        lon=payload.lon,
        radius_m=payload.radius_m,
        business_type=payload.business_type,
        searched_location=payload.searched_location,
    )
    return MarketReportCreateResponse(
        report_id=save_summary.report_id,
        created_at=save_summary.created_at,
        analysis=analysis,
        save_summary=save_summary,
    )


@router.get(
    "",
    response_model=PaginatedMarketReports,
    dependencies=[
        Depends(
            rate_limit_by_user(
                "reports_read", lambda s: s.rate_limit_reports_read_per_window
            )
        )
    ],
)
async def list_market_reports_endpoint(
    request: Request,
    response: Response,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=MAX_PAGE_SIZE),
    business_type: BusinessType | None = Query(default=None),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> PaginatedMarketReports:
    """List paginated saved market reports owned by the authenticated user."""
    _set_private_cache_headers(response)
    db_pool = _require_db_pool(request)
    return await fetch_market_report_history(
        db_pool=db_pool,
        user_id=current_user.user_id,
        page=page,
        page_size=page_size,
        business_type=business_type,
    )


@router.get(
    "/{report_id}",
    response_model=MarketReportDetail,
    dependencies=[
        Depends(
            rate_limit_by_user(
                "reports_read", lambda s: s.rate_limit_reports_read_per_window
            )
        )
    ],
)
async def get_market_report_endpoint(
    report_id: UUID,
    request: Request,
    response: Response,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> MarketReportDetail:
    """Fetch a saved market report owned by the authenticated user."""
    _set_private_cache_headers(response)
    db_pool = _require_db_pool(request)
    detail = await fetch_market_report_detail(
        db_pool=db_pool,
        report_id=report_id,
        user_id=current_user.user_id,
    )
    if detail is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Market report not found.",
        )
    return detail
