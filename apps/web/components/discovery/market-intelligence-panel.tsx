"use client";

import Link from "next/link";
import { useState } from "react";

import {
  AlertTriangleIcon,
  BookmarkIcon,
  FileSpreadsheetIcon,
  TrendingUpIcon,
} from "@/components/ui/icons";
import { Badge } from "@/components/ui/primitives";
import { downloadMarketAnalysisCsv } from "@/lib/market-csv";
import type { MarketAnalysisResponse } from "@/lib/market-types";
import { ReportsApiError, createSavedReport } from "@/lib/reports-api";

interface MarketIntelligencePanelProps {
  analysis: MarketAnalysisResponse | null;
  locationName?: string | null;
  loading: boolean;
  error: string | null;
  hasSearched: boolean;
  onSelectPlaceId: (id: string) => void;
}

function formatDistance(meters: number | null): string {
  if (meters === null) {
    return "—";
  }
  return meters >= 1000
    ? `${(meters / 1000).toFixed(2)} km`
    : `${Math.round(meters)} m`;
}

export function MarketIntelligencePanel({
  analysis,
  locationName,
  loading,
  error,
  hasSearched,
  onSelectPlaceId,
}: MarketIntelligencePanelProps) {
  const [lastExport, setLastExport] = useState<{
    analysisRef: MarketAnalysisResponse;
    filename: string;
  } | null>(null);
  const [saving, setSaving] = useState(false);
  const [lastSaved, setLastSaved] = useState<{
    analysisRef: MarketAnalysisResponse;
    reportId: string;
  } | null>(null);
  const [saveErrorState, setSaveErrorState] = useState<{
    analysisRef: MarketAnalysisResponse;
    status: number;
    message: string;
  } | null>(null);

  const exportFeedback =
    analysis && lastExport?.analysisRef === analysis
      ? `Downloaded ${lastExport.filename}`
      : null;

  const savedReportId =
    analysis && lastSaved?.analysisRef === analysis ? lastSaved.reportId : null;

  const saveError =
    analysis && saveErrorState?.analysisRef === analysis
      ? saveErrorState
      : null;

  function handleExportCsv() {
    if (!analysis) {
      return;
    }
    const filename = downloadMarketAnalysisCsv(analysis, locationName);
    setLastExport({ analysisRef: analysis, filename });
  }

  async function handleSaveReport() {
    if (!analysis || saving) {
      return;
    }
    setSaving(true);
    setSaveErrorState(null);

    try {
      const created = await createSavedReport({
        lat: analysis.lat,
        lon: analysis.lon,
        radius_m: analysis.radius_m,
        business_type: analysis.business_type,
        searched_location: locationName ?? null,
      });
      setLastSaved({ analysisRef: analysis, reportId: created.report_id });
    } catch (err) {
      if (err instanceof ReportsApiError) {
        setSaveErrorState({
          analysisRef: analysis,
          status: err.status,
          message: err.message,
        });
      } else {
        setSaveErrorState({
          analysisRef: analysis,
          status: 0,
          message: "Unable to save market report.",
        });
      }
    } finally {
      setSaving(false);
    }
  }
  if (loading) {
    return (
      <section
        aria-label="Market Intelligence"
        className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900"
      >
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Computing spatial density, competitor distances, and DBSCAN clusters...
        </p>
      </section>
    );
  }

  if (error) {
    return (
      <section
        aria-label="Market Intelligence"
        className="rounded-2xl border border-rose-200 bg-rose-50 p-5 text-xs font-medium text-rose-700 dark:border-rose-900/60 dark:bg-rose-950/50 dark:text-rose-300"
      >
        {error}
      </section>
    );
  }

  if (!hasSearched || !analysis) {
    return (
      <section
        aria-label="Market Intelligence"
        className="rounded-2xl border border-slate-200/90 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900"
      >
        <div className="flex items-start gap-3">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300">
            <TrendingUpIcon className="h-5 w-5" />
          </div>
          <div>
            <h2 className="text-base font-semibold tracking-tight text-slate-900 dark:text-slate-100">
              Market Intelligence Engine
            </h2>
            <p className="mt-1 text-xs leading-relaxed text-slate-500 dark:text-slate-400">
              Select a business profile and search a location above to view
              explainable POI density, competitor distances, supporting
              facilities, and DBSCAN spatial clusters.
            </p>
          </div>
        </div>
      </section>
    );
  }

  const maxCategoryCount = Math.max(
    1,
    ...analysis.category_distribution.map((item) => item.count),
  );

  const barColors = [
    "bg-emerald-600",
    "bg-teal-600",
    "bg-sky-600",
    "bg-indigo-500",
    "bg-amber-500",
  ];

  return (
    <section
      aria-labelledby="market-intel-heading"
      className="space-y-6 rounded-2xl border border-slate-200/90 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900 sm:p-6"
    >
      {/* Header */}
      <div className="flex flex-col gap-3 border-b border-slate-200 pb-4 dark:border-slate-800 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-start gap-3">
          <div className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300">
            <TrendingUpIcon className="h-4 w-4" />
          </div>
          <div>
            <h2
              id="market-intel-heading"
              className="text-lg font-semibold tracking-tight text-slate-900 dark:text-slate-100"
            >
              Market Intelligence: {analysis.business_label}
            </h2>
            <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
              {analysis.data_source} · Area{" "}
              <span className="tabular-nums font-medium">
                {analysis.area_sq_km} km²
              </span>{" "}
              · Updated {new Date(analysis.data_timestamp).toLocaleString()}
              {analysis.cached ? " (cached)" : ""}
            </p>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Badge tone="teal">
            {analysis.clustering.cluster_count} spatial cluster
            {analysis.clustering.cluster_count === 1 ? "" : "s"} (DBSCAN{" "}
            {analysis.clustering.eps_meters} m)
          </Badge>
          <button
            type="button"
            onClick={handleSaveReport}
            disabled={!analysis || loading || saving}
            aria-label="Save market report"
            className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3.5 py-1.5 text-xs font-semibold text-white shadow-sm transition hover:bg-emerald-700 disabled:cursor-not-allowed disabled:opacity-50"
          >
            <BookmarkIcon className="h-3.5 w-3.5" />
            {saving ? "Saving..." : savedReportId ? "Saved" : "Save Report"}
          </button>
          <button
            type="button"
            onClick={handleExportCsv}
            disabled={!analysis || loading}
            aria-label="Export market analysis as CSV"
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3.5 py-1.5 text-xs font-semibold text-slate-700 shadow-sm transition hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700"
          >
            <FileSpreadsheetIcon className="h-3.5 w-3.5" />
            Export CSV
          </button>
        </div>
      </div>

      {savedReportId && (
        <div
          role="status"
          className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs font-medium text-emerald-700 dark:border-emerald-900/60 dark:bg-emerald-950/50 dark:text-emerald-300"
        >
          <span>Market report saved to your account.</span>
          <Link
            href={`/reports/${savedReportId}`}
            className="font-semibold underline hover:no-underline"
          >
            View Saved Report →
          </Link>
        </div>
      )}

      {saveError && (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs font-medium text-rose-700 dark:border-rose-900/60 dark:bg-rose-950/50 dark:text-rose-300"
        >
          <span>{saveError.message}</span>
          {saveError.status === 401 && (
            <Link
              href="/auth?next=/"
              className="font-semibold underline hover:no-underline"
            >
              Sign In →
            </Link>
          )}
        </div>
      )}

      {exportFeedback && (
        <div
          role="status"
          className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs font-medium text-emerald-700 dark:border-emerald-900/60 dark:bg-emerald-950/50 dark:text-emerald-300"
        >
          {exportFeedback}
        </div>
      )}

      {/* Coverage Warnings */}
      <div className="rounded-xl border border-amber-200/90 bg-amber-50/80 p-3.5 text-xs text-amber-900 dark:border-amber-900/60 dark:bg-amber-950/40 dark:text-amber-200">
        <p className="flex items-center gap-1.5 font-semibold">
          <AlertTriangleIcon className="h-3.5 w-3.5 shrink-0 text-amber-600 dark:text-amber-400" />
          Data Coverage &amp; Interpretation Notice
        </p>
        <ul className="mt-1.5 list-disc space-y-1 pl-5">
          {analysis.coverage_warnings.map((warning) => (
            <li key={warning}>{warning}</li>
          ))}
        </ul>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-xl border border-slate-200/90 bg-slate-50/70 p-4 dark:border-slate-800 dark:bg-slate-950/60">
          <p className="text-xs font-medium text-slate-500 dark:text-slate-400">
            Total Mapped POIs
          </p>
          <p className="mt-1.5 text-2xl font-bold tracking-tight tabular-nums text-slate-900 dark:text-slate-100">
            {analysis.total_pois}
          </p>
          <p className="mt-1 text-[11px] tabular-nums text-slate-500 dark:text-slate-400">
            {analysis.poi_density_per_sq_km} POIs / km²
          </p>
        </div>

        <div className="rounded-xl border border-slate-200/90 bg-slate-50/70 p-4 dark:border-slate-800 dark:bg-slate-950/60">
          <p className="text-xs font-medium text-slate-500 dark:text-slate-400">
            Matching Competitors
          </p>
          <p className="mt-1.5 text-2xl font-bold tracking-tight tabular-nums text-emerald-700 dark:text-emerald-400">
            {analysis.matching_competitor_count}
          </p>
          <p className="mt-1 text-[11px] tabular-nums text-slate-500 dark:text-slate-400">
            {analysis.competitor_density_per_sq_km} / km²
          </p>
        </div>

        <div className="rounded-xl border border-slate-200/90 bg-slate-50/70 p-4 dark:border-slate-800 dark:bg-slate-950/60">
          <p className="text-xs font-medium text-slate-500 dark:text-slate-400">
            Nearest Competitor
          </p>
          <p className="mt-1.5 text-2xl font-bold tracking-tight tabular-nums text-slate-900 dark:text-slate-100">
            {formatDistance(analysis.competitor_distance_stats.min_m)}
          </p>
          <p className="mt-1 text-[11px] tabular-nums text-slate-500 dark:text-slate-400">
            Median:{" "}
            {formatDistance(analysis.competitor_distance_stats.median_m)}
          </p>
        </div>

        <div className="rounded-xl border border-slate-200/90 bg-slate-50/70 p-4 dark:border-slate-800 dark:bg-slate-950/60">
          <p className="text-xs font-medium text-slate-500 dark:text-slate-400">
            DBSCAN Clusters
          </p>
          <p className="mt-1.5 text-2xl font-bold tracking-tight tabular-nums text-teal-700 dark:text-teal-400">
            {analysis.clustering.cluster_count}
          </p>
          <p className="mt-1 text-[11px] tabular-nums text-slate-500 dark:text-slate-400">
            {analysis.clustering.clustered_poi_count} clustered ·{" "}
            {analysis.clustering.noise_poi_count} isolated
          </p>
        </div>
      </div>

      {/* Category Distribution + Nearby Facilities */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="rounded-xl border border-slate-200/90 p-4 dark:border-slate-800 lg:col-span-7">
          <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
            Category Distribution
          </h3>
          {analysis.category_distribution.length === 0 ? (
            <p className="mt-3 text-xs text-slate-500 dark:text-slate-400">
              No mapped POIs in this radius to chart.
            </p>
          ) : (
            <div className="mt-3.5 space-y-3">
              {analysis.category_distribution.map((item, idx) => (
                <div key={item.category} className="space-y-1">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-medium capitalize text-slate-700 dark:text-slate-200">
                      {item.category}
                    </span>
                    <span className="tabular-nums text-slate-500 dark:text-slate-400">
                      {item.count} ({item.share_pct}%)
                    </span>
                  </div>
                  <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
                    <div
                      className={`h-full rounded-full ${barColors[idx % barColors.length]}`}
                      style={{
                        width: `${Math.max(4, (item.count / maxCategoryCount) * 100)}%`,
                      }}
                    />
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="rounded-xl border border-slate-200/90 p-4 dark:border-slate-800 lg:col-span-5">
          <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
            Nearby Supporting Facilities
          </h3>
          <div className="mt-3.5 grid grid-cols-2 gap-3">
            <div className="rounded-xl border border-slate-200/70 bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-950/60">
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Schools
              </p>
              <p className="mt-1 text-lg font-bold tabular-nums text-slate-900 dark:text-slate-100">
                {analysis.nearby_facilities.schools}
              </p>
            </div>
            <div className="rounded-xl border border-slate-200/70 bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-950/60">
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Hospitals / Clinics
              </p>
              <p className="mt-1 text-lg font-bold tabular-nums text-slate-900 dark:text-slate-100">
                {analysis.nearby_facilities.hospitals}
              </p>
            </div>
            <div className="rounded-xl border border-slate-200/70 bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-950/60">
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Banks / ATMs
              </p>
              <p className="mt-1 text-lg font-bold tabular-nums text-slate-900 dark:text-slate-100">
                {analysis.nearby_facilities.banks}
              </p>
            </div>
            <div className="rounded-xl border border-slate-200/70 bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-950/60">
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Mapped Shops
              </p>
              <p className="mt-1 text-lg font-bold tabular-nums text-slate-900 dark:text-slate-100">
                {analysis.nearby_facilities.shops}
              </p>
            </div>
          </div>
        </div>
      </div>

      {/* Distance Stats + 5 Nearest Matching Businesses */}
      <div className="rounded-xl border border-slate-200 p-4 dark:border-slate-800">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-sm font-semibold">
            Nearest Matching Competitors (Top 5)
          </h3>
          {analysis.competitor_distance_stats.count > 0 && (
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Min {formatDistance(analysis.competitor_distance_stats.min_m)} ·
              Median{" "}
              {formatDistance(analysis.competitor_distance_stats.median_m)} ·
              Mean {formatDistance(analysis.competitor_distance_stats.mean_m)} ·
              Max {formatDistance(analysis.competitor_distance_stats.max_m)}
            </p>
          )}
        </div>

        {analysis.nearest_competitors.length === 0 ? (
          <p className="mt-3 text-xs text-slate-500 dark:text-slate-400">
            No matching OpenStreetMap businesses found for{" "}
            {analysis.business_label} within {analysis.radius_m / 1000} km.
          </p>
        ) : (
          <div className="mt-3 divide-y divide-slate-200 dark:divide-slate-800">
            {analysis.nearest_competitors.map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => onSelectPlaceId(item.id)}
                className="flex w-full items-center justify-between gap-3 py-2.5 text-left transition hover:bg-slate-50 dark:hover:bg-slate-800/40"
              >
                <div>
                  <p className="text-sm font-medium text-slate-900 dark:text-slate-100">
                    {item.name}
                  </p>
                  <p className="text-xs text-slate-500 dark:text-slate-400">
                    Rule: {item.matched_rule}
                    {item.address ? ` · ${item.address}` : ""}
                  </p>
                </div>
                <span className="shrink-0 rounded-md bg-slate-100 px-2.5 py-1 text-xs font-semibold text-slate-700 dark:bg-slate-800 dark:text-slate-200">
                  {formatDistance(item.distance_m)}
                </span>
              </button>
            ))}
          </div>
        )}
      </div>

      {/* Explainability Section */}
      <div className="space-y-3">
        <h3 className="text-sm font-semibold">
          Metric Explainability &amp; Limitations
        </h3>
        <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
          {analysis.explanations.map((exp) => (
            <div
              key={exp.metric}
              className="rounded-xl border border-slate-200 bg-slate-50/70 p-3.5 text-xs dark:border-slate-800 dark:bg-slate-950/50"
            >
              <p className="font-semibold text-slate-900 dark:text-slate-100">
                {exp.metric}
              </p>
              <p className="mt-1.5 text-slate-600 dark:text-slate-300">
                <span className="font-medium">Calculation:</span>{" "}
                {exp.calculation}
              </p>
              <p className="mt-1 text-slate-600 dark:text-slate-300">
                <span className="font-medium">Data used:</span> {exp.data_used}
              </p>
              <p className="mt-1 text-amber-800 dark:text-amber-300">
                <span className="font-medium">Limitation:</span>{" "}
                {exp.limitation}
              </p>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
