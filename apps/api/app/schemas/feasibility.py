"""Pydantic schemas for deterministic business feasibility and financial scenarios."""

from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

from app.schemas.market import BusinessType


class FeasibilityRequest(BaseModel):
    """User-supplied financial assumptions for evaluating a small-town business."""

    model_config = ConfigDict(allow_inf_nan=False)

    business_type: BusinessType
    startup_capex_inr: float = Field(..., gt=0, le=100_000_000)
    working_capital_inr: float = Field(default=0.0, ge=0, le=100_000_000)
    monthly_fixed_cost_inr: float = Field(..., gt=0, le=50_000_000)
    avg_ticket_size_inr: float = Field(..., gt=0, le=1_000_000)
    gross_margin_pct: float = Field(..., gt=0, le=95)
    estimated_daily_customers: int = Field(..., ge=1, le=10_000)
    operating_days_per_month: int = Field(default=26, ge=1, le=31)


class ScenarioProjection(BaseModel):
    """Financial projection for a single demand sensitivity scenario."""

    scenario: Literal["conservative", "base", "optimistic"]
    demand_multiplier: float
    daily_customers: float
    monthly_revenue_inr: float
    monthly_gross_profit_inr: float
    monthly_net_profit_inr: float
    break_even_months: float | None = None
    annual_roi_pct: float
    break_even_daily_customers: float


class FeasibilityResponse(BaseModel):
    """Complete deterministic feasibility analysis across three scenarios."""

    business_type: BusinessType
    business_label: str
    total_initial_investment_inr: float
    scenarios: list[ScenarioProjection]
    methodology_note: str
    disclaimer: str
