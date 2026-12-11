"""Unit and endpoint tests for /api/v1/feasibility/calculate."""

import unittest
from fastapi.testclient import TestClient

from app.main import app


class FeasibilityApiTests(unittest.TestCase):
    """Tests for deterministic financial scenario modeling."""

    def setUp(self) -> None:
        self.client = TestClient(app)

    def test_feasibility_calculate_three_scenarios(self) -> None:
        payload = {
            "business_type": "pharmacy",
            "startup_capex_inr": 350000,
            "working_capital_inr": 150000,
            "monthly_fixed_cost_inr": 45000,
            "avg_ticket_size_inr": 300,
            "gross_margin_pct": 22,
            "estimated_daily_customers": 40,
            "operating_days_per_month": 26,
        }

        res = self.client.post("/api/v1/feasibility/calculate", json=payload)
        self.assertEqual(res.status_code, 200)
        body = res.json()

        self.assertEqual(body["business_type"], "pharmacy")
        self.assertEqual(body["business_label"], "Pharmacy")
        self.assertEqual(body["total_initial_investment_inr"], 500000.0)
        self.assertEqual(len(body["scenarios"]), 3)

        base = next(s for s in body["scenarios"] if s["scenario"] == "base")
        # 40 * 300 * 26 = 312,000; gross = 68,640; net = 23,640
        self.assertEqual(base["monthly_revenue_inr"], 312000.0)
        self.assertEqual(base["monthly_gross_profit_inr"], 68640.0)
        self.assertEqual(base["monthly_net_profit_inr"], 23640.0)
        self.assertIsNotNone(base["break_even_months"])
        self.assertGreater(base["annual_roi_pct"], 0)

    def test_feasibility_loss_making_has_null_breakeven(self) -> None:
        payload = {
            "business_type": "grocery_store",
            "startup_capex_inr": 200000,
            "working_capital_inr": 50000,
            "monthly_fixed_cost_inr": 60000,
            "avg_ticket_size_inr": 150,
            "gross_margin_pct": 15,
            "estimated_daily_customers": 10,
            "operating_days_per_month": 26,
        }

        res = self.client.post("/api/v1/feasibility/calculate", json=payload)
        self.assertEqual(res.status_code, 200)
        body = res.json()
        for scenario in body["scenarios"]:
            self.assertLess(scenario["monthly_net_profit_inr"], 0)
            self.assertIsNone(scenario["break_even_months"])

    def test_feasibility_validation_rejects_invalid_inputs(self) -> None:
        res = self.client.post(
            "/api/v1/feasibility/calculate",
            json={
                "business_type": "pharmacy",
                "startup_capex_inr": -100,
                "working_capital_inr": 0,
                "monthly_fixed_cost_inr": 25000,
                "avg_ticket_size_inr": 200,
                "gross_margin_pct": 20,
                "estimated_daily_customers": 20,
            },
        )
        self.assertEqual(res.status_code, 422)


if __name__ == "__main__":
    unittest.main()
