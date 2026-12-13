import Link from "next/link";

import { ApiStatusBadge } from "@/components/api-status-badge";
import { AuthStatusNav } from "@/components/auth/auth-status-nav";

interface AppHeaderProps {
  activeSection?: "dashboard" | "reports";
}

export function AppHeader({ activeSection = "dashboard" }: AppHeaderProps) {
  const apiUrl = process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";

  return (
    <header className="sticky top-0 z-20 border-b border-slate-200 bg-white/90 backdrop-blur dark:border-slate-800 dark:bg-slate-900/90">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6 lg:px-8">
        <div className="flex items-center gap-6">
          <Link href="/" className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-emerald-600 text-sm font-bold text-white shadow-sm">
              GB
            </div>
            <div>
              <span className="text-base font-semibold tracking-tight">
                GramBiz AI
              </span>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Rural &amp; Small-Town Business Intelligence
              </p>
            </div>
          </Link>

          <nav aria-label="Primary navigation" className="hidden items-center gap-1 sm:flex">
            <Link
              href="/"
              className={`rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                activeSection === "dashboard"
                  ? "bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300"
                  : "text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
              }`}
            >
              Discovery
            </Link>
            <Link
              href="/reports"
              className={`rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                activeSection === "reports"
                  ? "bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300"
                  : "text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
              }`}
            >
              Saved Reports
            </Link>
          </nav>
        </div>

        <div className="flex items-center gap-2.5 sm:gap-3">
          <ApiStatusBadge />
          <a
            href={`${apiUrl}/docs`}
            target="_blank"
            rel="noopener noreferrer"
            className="hidden rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 transition hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700 md:inline-flex"
          >
            API Docs
          </a>
          <AuthStatusNav />
        </div>
      </div>
    </header>
  );
}
