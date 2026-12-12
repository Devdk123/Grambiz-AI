"""Aggregate v1 API router."""

from fastapi import APIRouter

from app.api.v1.feasibility import router as feasibility_router
from app.api.v1.locations import router as locations_router
from app.api.v1.market import router as market_router
from app.api.v1.market_reports import router as market_reports_router
from app.api.v1.places import router as places_router

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(locations_router)
api_v1_router.include_router(places_router)
api_v1_router.include_router(market_router)
api_v1_router.include_router(market_reports_router)
api_v1_router.include_router(feasibility_router)
