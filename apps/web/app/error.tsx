"use client";

import Link from "next/link";
import { useEffect } from "react";

import { AlertTriangleIcon, RefreshIcon } from "@/components/ui/icons";

export default function GlobalError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  useEffect(() => {
    console.error("Application error boundary caught:", error.digest ?? "error");
  }, [error]);

  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-[var(--background)] px-4 py-12 text-center">
      <div className="w-full max-w-md rounded-2xl border border-rose-200/90 bg-white p-8 shadow-sm dark:border-rose-900/60 dark:bg-slate-900">
        <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-xl bg-rose-50 text-rose-600 dark:bg-rose-950/60 dark:text-rose-400">
          <AlertTriangleIcon className="h-5 w-5" />
        </div>
        <h1 className="mt-4 text-lg font-bold tracking-tight text-slate-900 dark:text-slate-100">
          Something went wrong
        </h1>
        <p className="mt-1.5 text-xs leading-relaxed text-slate-500 dark:text-slate-400">
          An unexpected client error interrupted this view. You can safely retry
          or return to the main dashboard.
        </p>
        <div className="mt-6 flex flex-wrap items-center justify-center gap-3">
          <button
            type="button"
            onClick={() => reset()}
            className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-4 py-2 text-xs font-semibold text-white shadow-sm transition hover:bg-emerald-700"
          >
            <RefreshIcon className="h-3.5 w-3.5" />
            Try Again
          </button>
          <Link
            href="/"
            className="inline-flex items-center rounded-lg border border-slate-200 bg-white px-4 py-2 text-xs font-semibold text-slate-700 transition hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700"
          >
            Back to Home
          </Link>
        </div>
      </div>
    </div>
  );
}
