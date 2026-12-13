"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { AlertTriangleIcon } from "@/components/ui/icons";
import { Badge, Skeleton } from "@/components/ui/primitives";
import { BUSINESS_TYPE_OPTIONS, type BusinessType } from "@/lib/market-types";
import { ReportsApiError, fetchSavedReportDetail } from "@/lib/reports-api";
import type { MarketReportDetail } from "@/lib/reports-types";

const UUID_REGEX =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

const BUSINESS_LABEL_MAP: Record<BusinessType, string> = Object.fromEntries(
  BUSINESS_TYPE_OPTIONS.map((opt) => [opt.value, opt.label]),
) as Record<BusinessType, string>;

function formatDistance(meters: number | null | undefined): string {
  if (meters === null || meters === undefined) {
    return "—";
  }
  return meters >= 1000
    ? `${(meters / 1000).toFixed(2)} km`
    : `${Math.round(meters)} m`;
}

export function ReportDetailView({ reportId }: { reportId: string }) {
  const isValidUuid = UUID_REGEX.test(reportId);
  const [report, setReport] = useState<MarketReportDetail | null>(null);
  const [loading, setLoading] = useState(isValidUuid);
  const [error, setError] = useState<{
    status: number;
    message: string;
  } | null>(
    isValidUuid
      ? null
      : { status: 404, message: "Invalid market report identifier." },
  );
  const [refreshTick, setRefreshTick] = useState(0);

  useEffect(() => {
    if (!isValidUuid) {
      return;
    }
    const controller = new AbortController();

    async function run() {
      try {
        const res = await fetchSavedReportDetail(reportId, {
          signal: controller.signal,
        });
        if (!controller.signal.aborted) {
          setReport(res);
          setError(null);
          setLoading(false);
        }
      } catch (err) {
        if (err instanceof Error && err.name === "AbortError") {
          return;
        }
        if (!controller.signal.aborted) {
          if (err instanceof ReportsApiError) {
            setError({ status: err.status, message: err.message });
          } else {
            setError({
              status: 0,
              message: "Unable to load saved market report.",
            });
          }
          setLoading(false);
        }
      }
    }

    void run();
    return () => controller.abort();
  }, [isValidUuid, reportId, refreshTick]);

  function handleRetry() {
    setLoading(true);
    setError(null);
    setRefreshTick((t) => t + 1);
  }

  if (loading) {
    return (
      <div className="space-y-4" aria-label="Loading saved report">
        <div className="rounded-2xl border border-slate-200 bg-white p-6 dark:border-slate-800 dark:bg-slate-900">
          <Skeleton className="h-4 w-36" />
          <Skeleton className="mt-4 h-7 w-72 max-w-full" />
          <Skeleton className="mt-2 h-3.5 w-96 max-w-full" />
        </div>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[1, 2, 3, 4].map((i) => (
            <Skeleton key={i} className="h-24 w-full rounded-xl" />
          ))}
        </div>
        <Skeleton className="h-64 w-full rounded-2xl" />
      </div>
    );
  }

  if (error || !report) {
    const isNotFound = error?.status === 404;
    return (
      <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <h1 className="text-lg font-semibold">
          {isNotFound ? "Market Report Not Found" : "Unable to Load Report"}
        </h1>
        <p className="mt-1 text-xs text-slate-600 dark:text-slate-400">
          {error?.message ??
            "This report does not exist or belongs to another account."}
        </p>
        <div className="mt-4 flex flex-wrap gap-2.5">
          <Link
            href="/reports"
            className="rounded-lg border border-slate-200 bg-white px-4 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
          >
            ← Back to Saved Reports
          </Link>
          {error?.status === 401 ? (
            <Link
              href={`/auth?next=${encodeURIComponent(`/reports/${reportId}`)}`}
              className="rounded-lg bg-emerald-600 px-4 py-1.5 text-xs font-medium text-white hover:bg-emerald-700"
            >
              Sign In
            </Link>
          ) : !isNotFound ? (
            <button
              type="button"
              onClick={handleRetry}
              className="rounded-lg bg-emerald-600 px-4 py-1.5 text-xs font-medium text-white hover:bg-emerald-700"
            >
              Retry
            </button>
          ) : null}
        </div>
      </div>
    );
  }

  const metrics = report.metrics ?? {};
  const categoryDist = metrics.category_distribution ?? [];
  const distanceStats = metrics.competitor_distance_stats;
  const nearestCompetitors = metrics.nearest_competitors ?? [];
  const facilities = metrics.nearby_facilities;
  const clustering = metrics.clustering;
  const explanations = metrics.explanations ?? [];

  const maxCategoryCount = Math.max(
    1,
    ...categoryDist.map((item) => item.count),
  );
  const businessLabel =
    metrics.business_label ??
    BUSINESS_LABEL_MAP[report.business_type] ??
    report.business_type;

  const barColors = [
    "bg-emerald-600",
    "bg-teal-600",
    "bg-sky-600",
    "bg-indigo-500",
    "bg-amber-500",
  ];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900 sm:p-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <Link
            href="/reports"
            className="text-xs font-medium text-emerald-700 hover:underline dark:text-emerald-400"
          >
            ← Back to Saved Reports
          </Link>
          <span className="rounded bg-slate-100 px-2 py-0.5 font-mono text-[11px] text-slate-600 dark:bg-slate-800 dark:text-slate-300">
            ID: {report.id}
          </span>
        </div>

        <h1 className="mt-3 text-xl font-bold tracking-tight sm:text-2xl">
          {report.searched_location || "Saved Location Analysis"}
        </h1>
        <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
          {businessLabel} · {report.radius_meters / 1000} km radius · Coords (
          {report.latitude.toFixed(5)}, {report.longitude.toFixed(5)}) · Saved{" "}
          {new Date(report.created_at).toLocaleString()}
        </p>
        <p className="mt-1 text-[11px] text-slate-500 dark:text-slate-400">
          {metrics.data_source ?? "OpenStreetMap community data"} · Data
          timestamp {new Date(report.source_timestamp).toLocaleString()}
        </p>
      </div>

      {/* Coverage Warnings */}
      {report.coverage_warnings.length > 0 && (
        <div className="rounded-xl border border-amber-200/90 bg-amber-50/80 p-4 text-xs text-amber-900 dark:border-amber-900/60 dark:bg-amber-950/40 dark:text-amber-200">
          <p className="flex items-center gap-1.5 font-semibold">
            <AlertTriangleIcon className="h-3.5 w-3.5 shrink-0 text-amber-600 dark:text-amber-400" />
            Data Coverage &amp; Interpretation Notice
          </p>
          <ul className="mt-1.5 list-disc space-y-1 pl-5">
            {report.coverage_warnings.map((warning) => (
              <li key={warning}>{warning}</li>
            ))}
          </ul>
        </div>
      )}

      {/* KPI Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-xl border border-slate-200/90 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <p className="text-xs font-medium text-slate-500 dark:text-slate-400">
            Total Mapped POIs
          </p>
          <p className="mt-1.5 text-2xl font-bold tabular-nums">
            {metrics.total_pois ?? "—"}
          </p>
          <p className="mt-1 text-[11px] tabular-nums text-slate-500 dark:text-slate-400">
            {metrics.poi_density_per_sq_km !== undefined
              ? `${metrics.poi_density_per_sq_km} POIs / km²`
              : "—"}
          </p>
        </div>

        <div className="rounded-xl border border-slate-200/90 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <p className="text-xs font-medium text-slate-500 dark:text-slate-400">
            Matching Competitors
          </p>
          <p className="mt-1.5 text-2xl font-bold tabular-nums text-emerald-700 dark:text-emerald-400">
            {metrics.matching_competitor_count ?? "—"}
          </p>
          <p className="mt-1 text-[11px] tabular-nums text-slate-500 dark:text-slate-400">
            {metrics.competitor_density_per_sq_km !== undefined
              ? `${metrics.competitor_density_per_sq_km} / km²`
              : "—"}
          </p>
        </div>

        <div className="rounded-xl border border-slate-200/90 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <p className="text-xs font-medium text-slate-500 dark:text-slate-400">
            Nearest Competitor
          </p>
          <p className="mt-1.5 text-2xl font-bold tabular-nums">
            {formatDistance(distanceStats?.min_m)}
          </p>
          <p className="mt-1 text-[11px] tabular-nums text-slate-500 dark:text-slate-400">
            Median: {formatDistance(distanceStats?.median_m)}
          </p>
        </div>

        <div className="rounded-xl border border-slate-200/90 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <p className="text-xs font-medium text-slate-500 dark:text-slate-400">
            DBSCAN Clusters
          </p>
          <p className="mt-1.5 text-2xl font-bold tabular-nums text-teal-700 dark:text-teal-400">
            {clustering?.cluster_count ?? "—"}
          </p>
          <p className="mt-1 text-[11px] tabular-nums text-slate-500 dark:text-slate-400">
            {clustering
              ? `${clustering.clustered_poi_count} clustered · ${clustering.noise_poi_count} isolated`
              : "—"}
          </p>
        </div>
      </div>

      {/* Category Distribution & Facilities */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900 lg:col-span-7">
          <h2 className="text-sm font-semibold">Category Distribution</h2>
          {categoryDist.length === 0 ? (
            <p className="mt-3 text-xs text-slate-500 dark:text-slate-400">
              No mapped POIs in this saved snapshot.
            </p>
          ) : (
            <div className="mt-3 space-y-2.5">
              {categoryDist.map((item, idx) => (
                <div key={item.category} className="space-y-1">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-medium capitalize">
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

        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900 lg:col-span-5">
          <h2 className="text-sm font-semibold">Nearby Supporting Facilities</h2>
          {facilities ? (
            <div className="mt-3 grid grid-cols-2 gap-3">
              <div className="rounded-lg bg-slate-50 p-3 dark:bg-slate-950/60">
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  Schools
                </p>
                <p className="mt-0.5 text-lg font-semibold">
                  {facilities.schools}
                </p>
              </div>
              <div className="rounded-lg bg-slate-50 p-3 dark:bg-slate-950/60">
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  Hospitals / Clinics
                </p>
                <p className="mt-0.5 text-lg font-semibold">
                  {facilities.hospitals}
                </p>
              </div>
              <div className="rounded-lg bg-slate-50 p-3 dark:bg-slate-950/60">
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  Banks / ATMs
                </p>
                <p className="mt-0.5 text-lg font-semibold">
                  {facilities.banks}
                </p>
              </div>
              <div className="rounded-lg bg-slate-50 p-3 dark:bg-slate-950/60">
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  Mapped Shops
                </p>
                <p className="mt-0.5 text-lg font-semibold">
                  {facilities.shops}
                </p>
              </div>
            </div>
          ) : (
            <p className="mt-3 text-xs text-slate-500 dark:text-slate-400">
              Facility counts unavailable in this snapshot.
            </p>
          )}
        </div>
      </div>

      {/* Nearest Matching Competitors */}
      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-sm font-semibold">
            Nearest Matching Competitors (Saved Snapshot)
          </h2>
          {distanceStats && distanceStats.count > 0 && (
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Min {formatDistance(distanceStats.min_m)} · Median{" "}
              {formatDistance(distanceStats.median_m)} · Mean{" "}
              {formatDistance(distanceStats.mean_m)} · Max{" "}
              {formatDistance(distanceStats.max_m)}
            </p>
          )}
        </div>

        {nearestCompetitors.length === 0 ? (
          <p className="mt-3 text-xs text-slate-500 dark:text-slate-400">
            No matching competitors were recorded in this snapshot.
          </p>
        ) : (
          <div className="mt-3 divide-y divide-slate-200 dark:divide-slate-800">
            {nearestCompetitors.map((item) => (
              <div
                key={item.id}
                className="flex items-center justify-between gap-3 py-2.5"
              >
                <div>
                  <p className="text-sm font-medium">{item.name}</p>
                  <p className="text-xs text-slate-500 dark:text-slate-400">
                    Rule: {item.matched_rule}
                    {item.address ? ` · ${item.address}` : ""}
                  </p>
                </div>
                <span className="shrink-0 rounded-md bg-slate-100 px-2.5 py-1 text-xs font-semibold text-slate-700 dark:bg-slate-800 dark:text-slate-200">
                  {formatDistance(item.distance_m)}
                </span>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Linked Database Places */}
      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <h2 className="text-sm font-semibold">
          Linked OpenStreetMap Places ({report.linked_places.length})
        </h2>
        {report.linked_places.length === 0 ? (
          <p className="mt-2 text-xs text-slate-500 dark:text-slate-400">
            No named OpenStreetMap places were linked in the database for this
            report.
          </p>
        ) : (
          <div className="mt-3 grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
            {report.linked_places.map((place) => (
              <div
                key={`${place.place_id}-${place.relationship_type}`}
                className="rounded-lg border border-slate-200 bg-slate-50/70 p-3 text-xs dark:border-slate-800 dark:bg-slate-950/50"
              >
                <div className="flex items-start justify-between gap-2">
                  <p className="font-medium text-slate-900 dark:text-slate-100">
                    {place.name}
                  </p>
                  <Badge tone="neutral">{place.relationship_type}</Badge>
                </div>
                <p className="mt-1 text-slate-500 dark:text-slate-400">
                  {place.category} · {place.osm_type}/{place.osm_id}
                </p>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Explainability */}
      {explanations.length > 0 && (
        <div className="space-y-3 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <h2 className="text-sm font-semibold">
            Metric Explainability &amp; Limitations
          </h2>
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
            {explanations.map((exp) => (
              <div
                key={exp.metric}
                className="rounded-xl border border-slate-200 bg-slate-50/70 p-3.5 text-xs dark:border-slate-800 dark:bg-slate-950/50"
              >
                <p className="font-semibold">{exp.metric}</p>
                <p className="mt-1.5 text-slate-600 dark:text-slate-300">
                  <span className="font-medium">Calculation:</span>{" "}
                  {exp.calculation}
                </p>
                <p className="mt-1 text-slate-600 dark:text-slate-300">
                  <span className="font-medium">Data used:</span>{" "}
                  {exp.data_used}
                </p>
                <p className="mt-1 text-amber-800 dark:text-amber-300">
                  <span className="font-medium">Limitation:</span>{" "}
                  {exp.limitation}
                </p>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
