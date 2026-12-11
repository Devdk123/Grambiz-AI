"""Deterministic financial feasibility and scenario modeling service."""

from app.schemas.feasibility import (
    FeasibilityRequest,
    FeasibilityResponse,
    ScenarioProjection,
)
from app.services.spatial import BUSINESS_LABELS

SCENARIO_MULTIPLIERS: tuple[tuple[str, float], ...] = (
    ("conservative", 0.75),
    ("base", 1.0),
    ("optimistic", 1.25),
)


def _compute_scenario(
    scenario_name: str,
    multiplier: float,
    payload: FeasibilityRequest,
    total_investment: float,
) -> ScenarioProjection:
    """Calculate revenue, profit, break-even months, and annual ROI for one scenario."""
    daily_customers = round(payload.estimated_daily_customers * multiplier, 1)
    monthly_revenue = (
        daily_customers * payload.avg_ticket_size_inr * payload.operating_days_per_month
    )
    margin_ratio = payload.gross_margin_pct / 100.0
    monthly_gross_profit = monthly_revenue * margin_ratio
    monthly_net_profit = monthly_gross_profit - payload.monthly_fixed_cost_inr

    break_even_months: float | None = None
    if monthly_net_profit > 0:
        break_even_months = round(total_investment / monthly_net_profit, 1)

    annual_roi_pct = round(
        ((monthly_net_profit * 12.0) / total_investment) * 100.0, 1
    )

    gross_profit_per_customer = payload.avg_ticket_size_inr * margin_ratio
    break_even_daily_customers = round(
        payload.monthly_fixed_cost_inr
        / (gross_profit_per_customer * payload.operating_days_per_month),
        1,
    )

    return ScenarioProjection(
        scenario=scenario_name,  # type: ignore[arg-type]
        demand_multiplier=multiplier,
        daily_customers=daily_customers,
        monthly_revenue_inr=round(monthly_revenue, 2),
        monthly_gross_profit_inr=round(monthly_gross_profit, 2),
        monthly_net_profit_inr=round(monthly_net_profit, 2),
        break_even_months=break_even_months,
        annual_roi_pct=annual_roi_pct,
        break_even_daily_customers=break_even_daily_customers,
    )


def calculate_feasibility(payload: FeasibilityRequest) -> FeasibilityResponse:
    """Compute Conservative (75%), Base (100%), and Optimistic (125%) financial scenarios."""
    total_investment = round(
        payload.startup_capex_inr + payload.working_capital_inr, 2
    )
    scenarios = [
        _compute_scenario(name, mult, payload, total_investment)
        for name, mult in SCENARIO_MULTIPLIERS
    ]

    return FeasibilityResponse(
        business_type=payload.business_type,
        business_label=BUSINESS_LABELS[payload.business_type],
        total_initial_investment_inr=total_investment,
        scenarios=scenarios,
        methodology_note=(
            "Monthly revenue = daily customers × average ticket size × operating days. "
            "Net profit = (revenue × gross margin %) − monthly fixed cost. "
            "Break-even months = total initial investment / monthly net profit (when profitable)."
        ),
        disclaimer=(
            "Deterministic arithmetic model based solely on your entered assumptions. "
            "Verify local rent, licensing, and supplier margins before investing."
        ),
    )
