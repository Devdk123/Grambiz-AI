"""Pydantic schemas for persisted market analysis reports and history."""

from datetime import datetime
from typing import Any
from uuid import UUID
from pydantic import BaseModel, Field

from app.schemas.market import BusinessType, MarketAnalysisResponse


class CreateMarketReportRequest(BaseModel):
    """Server-evaluated input parameters for creating a saved market report."""

    lat: float = Field(..., ge=-90.0, le=90.0)
    lon: float = Field(..., ge=-180.0, le=180.0)
    radius_m: int = Field(default=1000, ge=100, le=2000)
    business_type: BusinessType
    searched_location: str | None = Field(default=None, max_length=250)


class MarketReportSaveResult(BaseModel):
    """Metadata returned after atomically persisting a market report."""

    report_id: UUID
    created_at: datetime
    linked_competitor_count: int
    linked_nearby_poi_count: int
    unlinked_place_ids: list[str] = Field(default_factory=list)


class LinkedReportPlace(BaseModel):
    """A persisted place linked to a market report via market_report_places."""

    place_id: UUID
    source: str
    osm_type: str
    osm_id: int
    name: str
    category: str
    latitude: float
    longitude: float
    relationship_type: str


class MarketReportSummary(BaseModel):
    """Summary row for paginated market report history."""

    id: UUID
    searched_location: str | None = None
    latitude: float
    longitude: float
    business_type: BusinessType
    radius_meters: int
    total_pois: int
    matching_competitor_count: int
    cluster_count: int
    source_timestamp: datetime
    created_at: datetime


class PaginatedMarketReports(BaseModel):
    """Paginated list of saved market reports."""

    items: list[MarketReportSummary]
    page: int
    page_size: int
    total_count: int
    total_pages: int


class MarketReportDetail(BaseModel):
    """Complete saved market report snapshot with linked places."""

    id: UUID
    searched_location: str | None = None
    latitude: float
    longitude: float
    business_type: BusinessType
    radius_meters: int
    metrics: dict[str, Any]
    coverage_warnings: list[str]
    source_timestamp: datetime
    created_at: datetime
    linked_places: list[LinkedReportPlace] = Field(default_factory=list)


class MarketReportCreateResponse(BaseModel):
    """Response payload returned after creating a user-owned market report."""

    report_id: UUID
    created_at: datetime
    analysis: MarketAnalysisResponse
    save_summary: MarketReportSaveResult
