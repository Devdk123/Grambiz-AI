"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { CompassIcon, RefreshIcon } from "@/components/ui/icons";
import { Badge, Skeleton } from "@/components/ui/primitives";
import { Hyperlocal3DEcosystem } from "@/components/visuals/hyperlocal-3d-ecosystem";
import {
  BUSINESS_TYPE_OPTIONS,
  type BusinessType,
} from "@/lib/market-types";
import { ReportsApiError, fetchSavedReports } from "@/lib/reports-api";
import type { PaginatedMarketReports } from "@/lib/reports-types";

const BUSINESS_LABEL_MAP: Record<BusinessType, string> = Object.fromEntries(
  BUSINESS_TYPE_OPTIONS.map((opt) => [opt.value, opt.label]),
) as Record<BusinessType, string>;

const PAGE_SIZE = 10;

export function ReportsHistoryView() {
  const [page, setPage] = useState(1);
  const [businessFilter, setBusinessFilter] = useState<BusinessType | "all">(
    "all",
  );
  const [data, setData] = useState<PaginatedMarketReports | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<{
    status: number;
    message: string;
  } | null>(null);
  const [refreshTick, setRefreshTick] = useState(0);

  useEffect(() => {
    const controller = new AbortController();

    async function run() {
      try {
        const res = await fetchSavedReports(
          {
            page,
            pageSize: PAGE_SIZE,
            businessType: businessFilter,
          },
          { signal: controller.signal },
        );
        if (!controller.signal.aborted) {
          setData(res);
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
              message: "Unable to load saved market reports.",
            });
          }
          setLoading(false);
        }
      }
    }

    void run();
    return () => controller.abort();
  }, [page, businessFilter, refreshTick]);

  function handleFilterChange(nextFilter: BusinessType | "all") {
    setLoading(true);
    setError(null);
    setBusinessFilter(nextFilter);
    setPage(1);
  }

  function handleRefresh() {
    setLoading(true);
    setError(null);
    setRefreshTick((t) => t + 1);
  }

  function handlePageChange(nextPage: number) {
    setLoading(true);
    setError(null);
    setPage(nextPage);
  }

  return (
    <div className="space-y-6">
      {/* Header & Controls */}
      <div className="flex flex-col gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900 sm:flex-row sm:items-center sm:justify-between sm:p-6">
        <div>
          <h1 className="text-xl font-bold tracking-tight sm:text-2xl">
            Saved Market Reports
          </h1>
          <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
            Your private, server-verified market intelligence snapshots stored
            in GramBiz AI.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <label htmlFor="reports-business-filter" className="sr-only">
            Filter by business category
          </label>
          <select
            id="reports-business-filter"
            value={businessFilter}
            onChange={(e) =>
              handleFilterChange(e.target.value as BusinessType | "all")
            }
            disabled={loading}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-800 focus:border-emerald-600 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
          >
            <option value="all">All Business Profiles</option>
            {BUSINESS_TYPE_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>

          <button
            type="button"
            onClick={handleRefresh}
            disabled={loading}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 transition hover:bg-slate-50 disabled:opacity-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700"
          >
            <RefreshIcon
              className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`}
            />
            {loading ? "Refreshing..." : "Refresh"}
          </button>

          <Link
            href="/"
            className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3.5 py-1.5 text-xs font-semibold text-white shadow-sm transition hover:bg-emerald-700"
          >
            <CompassIcon className="h-3.5 w-3.5" />
            New Analysis
          </Link>
        </div>
      </div>

      {/* Loading Skeletons */}
      {loading && (
        <div className="space-y-3" aria-label="Loading saved reports">
          {[1, 2, 3].map((item) => (
            <div
              key={item}
              className="flex flex-col justify-between gap-4 rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900 sm:flex-row sm:items-center"
            >
              <div className="space-y-2.5">
                <div className="flex gap-2">
                  <Skeleton className="h-5 w-24 rounded-full" />
                  <Skeleton className="h-5 w-16" />
                </div>
                <Skeleton className="h-5 w-64" />
                <Skeleton className="h-3.5 w-80 max-w-full" />
              </div>
              <Skeleton className="h-9 w-28" />
            </div>
          ))}
        </div>
      )}

      {/* Error State */}
      {!loading && error && (
        <div
          role="alert"
          className="rounded-2xl border border-rose-200 bg-rose-50 p-5 dark:border-rose-900/60 dark:bg-rose-950/50"
        >
          <p className="text-sm font-semibold text-rose-800 dark:text-rose-200">
            Could not load saved reports
          </p>
          <p className="mt-1 text-xs text-rose-700 dark:text-rose-300">
            {error.message}
          </p>
          <div className="mt-4 flex flex-wrap gap-2.5">
            {error.status === 401 ? (
              <Link
                href="/auth?next=/reports"
                className="rounded-lg bg-emerald-600 px-4 py-1.5 text-xs font-medium text-white hover:bg-emerald-700"
              >
                Sign In
              </Link>
            ) : (
              <button
                type="button"
                onClick={handleRefresh}
                className="rounded-lg bg-rose-700 px-4 py-1.5 text-xs font-medium text-white hover:bg-rose-800"
              >
                Retry
              </button>
            )}
          </div>
        </div>
      )}

      {/* Empty State */}
      {!loading && !error && data && data.items.length === 0 && (
        <div className="rounded-2xl border border-slate-200/90 bg-white p-8 text-center shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <div className="mx-auto max-w-[260px]">
            <Hyperlocal3DEcosystem variant="empty" />
          </div>
          <h2 className="mt-4 text-base font-semibold text-slate-900 dark:text-slate-100">
            No saved reports yet
          </h2>
          <p className="mx-auto mt-1.5 max-w-md text-xs leading-relaxed text-slate-500 dark:text-slate-400">
            {businessFilter === "all"
              ? "Run a hyperlocal market analysis on the Business Discovery dashboard and click Save Report to keep a permanent snapshot."
              : `No saved reports found for ${BUSINESS_LABEL_MAP[businessFilter]}. Try another filter or run a new analysis.`}
          </p>
          <Link
            href="/"
            className="mt-5 inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-4 py-2 text-xs font-semibold text-white shadow-sm transition hover:bg-emerald-700"
          >
            <CompassIcon className="h-3.5 w-3.5" />
            Go to Business Discovery
          </Link>
        </div>
      )}

      {/* Report List */}
      {!loading && !error && data && data.items.length > 0 && (
        <div className="space-y-4">
          <div className="space-y-3">
            {data.items.map((report) => {
              const label =
                BUSINESS_LABEL_MAP[report.business_type] ??
                report.business_type;
              const shortId = report.id.slice(0, 8);
              const locationTitle =
                report.searched_location ||
                `${report.latitude.toFixed(4)}, ${report.longitude.toFixed(4)}`;

              return (
                <article
                  key={report.id}
                  className="flex flex-col justify-between gap-4 rounded-xl border border-slate-200 bg-white p-4 shadow-sm transition hover:border-emerald-300 dark:border-slate-800 dark:bg-slate-900 dark:hover:border-emerald-800 sm:flex-row sm:items-center sm:p-5"
                >
                  <div className="min-w-0 space-y-1.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge tone="emerald">{label}</Badge>
                      <span className="rounded bg-slate-100 px-2 py-0.5 font-mono text-[11px] text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                        #{shortId}
                      </span>
                      <span className="tabular-nums text-xs text-slate-500 dark:text-slate-400">
                        {report.radius_meters / 1000} km radius
                      </span>
                    </div>

                    <h2
                      className="truncate text-base font-semibold text-slate-900 dark:text-slate-100"
                      title={locationTitle}
                    >
                      {locationTitle}
                    </h2>

                    <p className="tabular-nums text-xs text-slate-500 dark:text-slate-400">
                      Saved {new Date(report.created_at).toLocaleString()} ·{" "}
                      {report.total_pois} POIs ·{" "}
                      {report.matching_competitor_count} competitors ·{" "}
                      {report.cluster_count} cluster
                      {report.cluster_count === 1 ? "" : "s"}
                    </p>
                  </div>

                  <div className="flex shrink-0 items-center gap-3">
                    <Link
                      href={`/reports/${report.id}`}
                      className="inline-flex items-center rounded-lg border border-slate-200 bg-slate-50 px-3.5 py-2 text-xs font-medium text-slate-800 transition hover:bg-emerald-600 hover:text-white dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100 dark:hover:bg-emerald-600"
                    >
                      View Report →
                    </Link>
                  </div>
                </article>
              );
            })}
          </div>

          {/* Pagination Controls */}
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white px-4 py-3 text-xs dark:border-slate-800 dark:bg-slate-900">
            <span className="text-slate-500 dark:text-slate-400">
              Showing page <span className="font-semibold">{data.page}</span> of{" "}
              <span className="font-semibold">{Math.max(1, data.total_pages)}</span>{" "}
              ({data.total_count} total report
              {data.total_count === 1 ? "" : "s"})
            </span>
            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={data.page <= 1}
                onClick={() => handlePageChange(Math.max(1, data.page - 1))}
                className="rounded-lg border border-slate-200 px-3 py-1.5 font-medium text-slate-700 transition hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-40 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
              >
                Previous
              </button>
              <button
                type="button"
                disabled={data.page >= data.total_pages}
                onClick={() => handlePageChange(data.page + 1)}
                className="rounded-lg border border-slate-200 px-3 py-1.5 font-medium text-slate-700 transition hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-40 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
              >
                Next
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
