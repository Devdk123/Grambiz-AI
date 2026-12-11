"use client";

import { FormEvent, useState } from "react";

import { calculateFeasibility } from "@/lib/feasibility-api";
import type {
  FeasibilityRequest,
  FeasibilityResponse,
} from "@/lib/feasibility-types";
import {
  BUSINESS_TYPE_OPTIONS,
  type BusinessType,
} from "@/lib/market-types";

const DEFAULT_INPUTS: FeasibilityRequest = {
  business_type: "pharmacy",
  startup_capex_inr: 350000,
  working_capital_inr: 150000,
  monthly_fixed_cost_inr: 45000,
  avg_ticket_size_inr: 300,
  gross_margin_pct: 22,
  estimated_daily_customers: 40,
  operating_days_per_month: 26,
};

function formatInr(value: number): string {
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 0,
  }).format(value);
}

const SCENARIO_STYLES: Record<
  "conservative" | "base" | "optimistic",
  { title: string; badge: string }
> = {
  conservative: {
    title: "Conservative (75% demand)",
    badge:
      "bg-amber-50 text-amber-800 dark:bg-amber-950/60 dark:text-amber-300",
  },
  base: {
    title: "Base Case (100% demand)",
    badge:
      "bg-emerald-50 text-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-300",
  },
  optimistic: {
    title: "Optimistic (125% demand)",
    badge:
      "bg-indigo-50 text-indigo-800 dark:bg-indigo-950/60 dark:text-indigo-300",
  },
};

export function FeasibilityCalculator() {
  const [form, setForm] = useState<FeasibilityRequest>(DEFAULT_INPUTS);
  const [result, setResult] = useState<FeasibilityResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  function updateNumberField(key: keyof FeasibilityRequest, raw: string) {
    const parsed = Number(raw);
    setForm((prev) => ({
      ...prev,
      [key]: Number.isFinite(parsed) ? parsed : 0,
    }));
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setLoading(true);
    setError(null);

    try {
      const response = await calculateFeasibility(form);
      setResult(response);
    } catch (err) {
      setResult(null);
      setError(
        err instanceof Error
          ? err.message
          : "Unable to compute feasibility scenarios.",
      );
    } finally {
      setLoading(false);
    }
  }

  return (
    <section
      aria-labelledby="feasibility-heading"
      className="space-y-5 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900 sm:p-6"
    >
      <div className="flex flex-col gap-1 border-b border-slate-200 pb-4 dark:border-slate-800 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2
            id="feasibility-heading"
            className="text-lg font-semibold tracking-tight"
          >
            Business Feasibility &amp; Financial Scenarios
          </h2>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Model startup investment, break-even timeline, and monthly cashflow
            across conservative, base, and optimistic demand assumptions.
          </p>
        </div>
        {result && (
          <span className="inline-flex items-center rounded-full bg-slate-100 px-3 py-1 text-xs font-medium text-slate-700 dark:bg-slate-800 dark:text-slate-200">
            Initial Capital: {formatInr(result.total_initial_investment_inr)}
          </span>
        )}
      </div>

      <form onSubmit={handleSubmit} className="space-y-4">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <label className="space-y-1 text-xs font-medium text-slate-700 dark:text-slate-300">
            <span>Business Profile</span>
            <select
              value={form.business_type}
              onChange={(e) =>
                setForm((prev) => ({
                  ...prev,
                  business_type: e.target.value as BusinessType,
                }))
              }
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-emerald-600 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
            >
              {BUSINESS_TYPE_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
          </label>

          <label className="space-y-1 text-xs font-medium text-slate-700 dark:text-slate-300">
            <span>Startup CapEx (INR)</span>
            <input
              type="number"
              min={1000}
              step={1000}
              value={form.startup_capex_inr}
              onChange={(e) =>
                updateNumberField("startup_capex_inr", e.target.value)
              }
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-emerald-600 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
            />
          </label>

          <label className="space-y-1 text-xs font-medium text-slate-700 dark:text-slate-300">
            <span>Working Capital (INR)</span>
            <input
              type="number"
              min={0}
              step={1000}
              value={form.working_capital_inr}
              onChange={(e) =>
                updateNumberField("working_capital_inr", e.target.value)
              }
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-emerald-600 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
            />
          </label>

          <label className="space-y-1 text-xs font-medium text-slate-700 dark:text-slate-300">
            <span>Monthly Fixed Cost (INR)</span>
            <input
              type="number"
              min={500}
              step={500}
              value={form.monthly_fixed_cost_inr}
              onChange={(e) =>
                updateNumberField("monthly_fixed_cost_inr", e.target.value)
              }
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-emerald-600 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
            />
          </label>

          <label className="space-y-1 text-xs font-medium text-slate-700 dark:text-slate-300">
            <span>Avg. Ticket Size (INR)</span>
            <input
              type="number"
              min={10}
              step={10}
              value={form.avg_ticket_size_inr}
              onChange={(e) =>
                updateNumberField("avg_ticket_size_inr", e.target.value)
              }
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-emerald-600 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
            />
          </label>

          <label className="space-y-1 text-xs font-medium text-slate-700 dark:text-slate-300">
            <span>Gross Margin (%)</span>
            <input
              type="number"
              min={1}
              max={95}
              step={1}
              value={form.gross_margin_pct}
              onChange={(e) =>
                updateNumberField("gross_margin_pct", e.target.value)
              }
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-emerald-600 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
            />
          </label>

          <label className="space-y-1 text-xs font-medium text-slate-700 dark:text-slate-300">
            <span>Est. Daily Customers</span>
            <input
              type="number"
              min={1}
              max={10000}
              step={1}
              value={form.estimated_daily_customers}
              onChange={(e) =>
                updateNumberField("estimated_daily_customers", e.target.value)
              }
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-emerald-600 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
            />
          </label>

          <label className="space-y-1 text-xs font-medium text-slate-700 dark:text-slate-300">
            <span>Operating Days / Month</span>
            <input
              type="number"
              min={1}
              max={31}
              step={1}
              value={form.operating_days_per_month}
              onChange={(e) =>
                updateNumberField("operating_days_per_month", e.target.value)
              }
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-emerald-600 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
            />
          </label>
        </div>

        <div className="flex items-center justify-end">
          <button
            type="submit"
            disabled={loading}
            className="inline-flex items-center justify-center rounded-lg bg-emerald-600 px-5 py-2 text-sm font-medium text-white shadow-sm transition hover:bg-emerald-700 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {loading ? "Calculating..." : "Calculate Scenarios"}
          </button>
        </div>
      </form>

      {error && (
        <div
          role="alert"
          className="rounded-lg border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs font-medium text-rose-700 dark:border-rose-900/60 dark:bg-rose-950/50 dark:text-rose-300"
        >
          {error}
        </div>
      )}

      {result && (
        <div className="space-y-4">
          <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
            {result.scenarios.map((item) => {
              const style = SCENARIO_STYLES[item.scenario];
              const isProfitable = item.monthly_net_profit_inr > 0;
              return (
                <article
                  key={item.scenario}
                  className="rounded-xl border border-slate-200 bg-slate-50/70 p-4 dark:border-slate-800 dark:bg-slate-950/50"
                >
                  <span
                    className={`inline-block rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${style.badge}`}
                  >
                    {style.title}
                  </span>

                  <dl className="mt-3 space-y-2 text-xs">
                    <div className="flex justify-between">
                      <dt className="text-slate-500 dark:text-slate-400">
                        Daily Customers
                      </dt>
                      <dd className="font-semibold">{item.daily_customers}</dd>
                    </div>
                    <div className="flex justify-between">
                      <dt className="text-slate-500 dark:text-slate-400">
                        Monthly Revenue
                      </dt>
                      <dd className="font-semibold">
                        {formatInr(item.monthly_revenue_inr)}
                      </dd>
                    </div>
                    <div className="flex justify-between">
                      <dt className="text-slate-500 dark:text-slate-400">
                        Monthly Net Profit
                      </dt>
                      <dd
                        className={`font-semibold ${
                          isProfitable
                            ? "text-emerald-700 dark:text-emerald-400"
                            : "text-rose-700 dark:text-rose-400"
                        }`}
                      >
                        {formatInr(item.monthly_net_profit_inr)}
                      </dd>
                    </div>
                    <div className="flex justify-between">
                      <dt className="text-slate-500 dark:text-slate-400">
                        Break-Even Timeline
                      </dt>
                      <dd className="font-semibold">
                        {item.break_even_months !== null
                          ? `${item.break_even_months} months`
                          : "Not profitable"}
                      </dd>
                    </div>
                    <div className="flex justify-between">
                      <dt className="text-slate-500 dark:text-slate-400">
                        Annual ROI
                      </dt>
                      <dd className="font-semibold">{item.annual_roi_pct}%</dd>
                    </div>
                    <div className="flex justify-between border-t border-slate-200 pt-2 dark:border-slate-800">
                      <dt className="text-slate-500 dark:text-slate-400">
                        Break-Even Daily Customers
                      </dt>
                      <dd className="font-semibold">
                        {item.break_even_daily_customers} / day
                      </dd>
                    </div>
                  </dl>
                </article>
              );
            })}
          </div>

          <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5 text-xs text-slate-600 dark:border-slate-800 dark:bg-slate-950/60 dark:text-slate-400">
            <p>
              <span className="font-semibold text-slate-800 dark:text-slate-200">
                Formula:
              </span>{" "}
              {result.methodology_note}
            </p>
            <p className="mt-1 text-amber-800 dark:text-amber-300">
              {result.disclaimer}
            </p>
          </div>
        </div>
      )}
    </section>
  );
}
