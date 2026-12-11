import type { BusinessType } from "./market-types";

export interface FeasibilityRequest {
  business_type: BusinessType;
  startup_capex_inr: number;
  working_capital_inr: number;
  monthly_fixed_cost_inr: number;
  avg_ticket_size_inr: number;
  gross_margin_pct: number;
  estimated_daily_customers: number;
  operating_days_per_month: number;
}

export interface ScenarioProjection {
  scenario: "conservative" | "base" | "optimistic";
  demand_multiplier: number;
  daily_customers: number;
  monthly_revenue_inr: number;
  monthly_gross_profit_inr: number;
  monthly_net_profit_inr: number;
  break_even_months: number | null;
  annual_roi_pct: number;
  break_even_daily_customers: number;
}

export interface FeasibilityResponse {
  business_type: BusinessType;
  business_label: string;
  total_initial_investment_inr: number;
  scenarios: ScenarioProjection[];
  methodology_note: string;
  disclaimer: string;
}
