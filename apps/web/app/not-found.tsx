import Link from "next/link";

import { CompassIcon } from "@/components/ui/icons";
import { Hyperlocal3DEcosystem } from "@/components/visuals/hyperlocal-3d-ecosystem";

export default function NotFound() {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-[var(--background)] px-4 py-12 text-center">
      <div className="w-full max-w-md rounded-2xl border border-slate-200/90 bg-white p-8 shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <div className="mx-auto max-w-[240px]">
          <Hyperlocal3DEcosystem variant="empty" />
        </div>
        <p className="mt-4 text-xs font-semibold uppercase tracking-widest text-emerald-700 dark:text-emerald-400">
          404 · Route Not Found
        </p>
        <h1 className="mt-1.5 text-xl font-bold tracking-tight text-slate-900 dark:text-slate-100">
          This GramBiz AI page does not exist
        </h1>
        <p className="mt-2 text-xs leading-relaxed text-slate-500 dark:text-slate-400">
          The link may have moved or the report identifier may be invalid.
          Return to the Business Discovery workspace or your Saved Reports.
        </p>
        <div className="mt-6 flex flex-wrap items-center justify-center gap-3">
          <Link
            href="/"
            className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-4 py-2 text-xs font-semibold text-white shadow-sm transition hover:bg-emerald-700"
          >
            <CompassIcon className="h-3.5 w-3.5" />
            Business Discovery
          </Link>
          <Link
            href="/reports"
            className="inline-flex items-center rounded-lg border border-slate-200 bg-white px-4 py-2 text-xs font-semibold text-slate-700 transition hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700"
          >
            Saved Reports
          </Link>
        </div>
      </div>
    </div>
  );
}
