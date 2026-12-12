import { ApiStatusBadge } from "@/components/api-status-badge";
import { AuthStatusNav } from "@/components/auth/auth-status-nav";
import { DiscoveryWorkspace } from "@/components/discovery/discovery-workspace";
import { FeasibilityCalculator } from "@/components/feasibility/feasibility-calculator";

interface CapabilityCard {
  title: string;
  phase: string;
  description: string;
  highlights: string[];
}

const CAPABILITIES: CapabilityCard[] = [
  {
    title: "Hyperlocal Market Intelligence",
    phase: "Planned · Data Layer",
    description:
      "Evaluate local purchasing power, seasonal demand patterns, and underserved product categories across Tier-3/4 towns and rural blocks.",
    highlights: ["Pin-code & block profiling", "Category gap scoring"],
  },
  {
    title: "Nearby Business & Geospatial Analysis",
    phase: "Planned · PostGIS + MapLibre",
    description:
      "Discover nearby competitors, supply hubs, and foot-traffic corridors using OpenStreetMap and spatial clustering.",
    highlights: ["Competitor density maps", "Catchment radius insights"],
  },
  {
    title: "Feasibility & Financial Scenarios",
    phase: "Planned · Core Engine",
    description:
      "Model startup CapEx, working capital, break-even timelines, and sensitivity scenarios tailored to local operating costs.",
    highlights: ["Break-even & ROI calculator", "Best / base / conservative cases"],
  },
  {
    title: "ML Demand Forecasting",
    phase: "Planned · ML Pipeline",
    description:
      "Forecast monthly revenue and inventory demand using tabular gradient-boosted models trained on regional economic indicators.",
    highlights: ["Seasonal demand curves", "Confidence intervals"],
  },
  {
    title: "Government Scheme Intelligence (RAG)",
    phase: "Planned · pgvector + LLM",
    description:
      "Match entrepreneurs to eligible central and state subsidies, MUDRA loans, and PMEGP grants with cited policy criteria.",
    highlights: ["Eligibility matching", "Document checklists"],
  },
  {
    title: "Indian-Language AI & Voice",
    phase: "Planned · Multilingual AI",
    description:
      "Deliver guided opportunity evaluation in regional Indian languages with voice-first interaction for low-friction accessibility.",
    highlights: ["Regional language support", "Voice-assisted workflows"],
  },
];

const NAV_ITEMS = [
  { label: "Dashboard", active: true },
  { label: "Market Intel", active: false },
  { label: "Geospatial", active: false },
  { label: "Feasibility", active: false },
  { label: "Demand ML", active: false },
  { label: "Schemes RAG", active: false },
];

export default function Home() {
  const apiUrl = process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 dark:bg-slate-950 dark:text-slate-100">
      {/* Top Navigation */}
      <header className="sticky top-0 z-20 border-b border-slate-200 bg-white/90 backdrop-blur dark:border-slate-800 dark:bg-slate-900/90">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3 sm:px-6 lg:px-8">
          <div className="flex items-center gap-3">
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
          </div>

          <div className="flex items-center gap-3">
            <ApiStatusBadge />
            <a
              href={`${apiUrl}/docs`}
              target="_blank"
              rel="noopener noreferrer"
              className="hidden rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 transition hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700 sm:inline-flex"
            >
              API Docs
            </a>
            <AuthStatusNav />
          </div>
        </div>
      </header>

      <div className="mx-auto flex max-w-7xl flex-col gap-8 px-4 py-8 sm:px-6 lg:flex-row lg:px-8">
        {/* Sidebar Shell */}
        <aside className="w-full shrink-0 lg:w-56">
          <nav
            aria-label="Workspace sections"
            className="flex flex-wrap gap-1.5 lg:flex-col"
          >
            {NAV_ITEMS.map((item) => (
              <div
                key={item.label}
                className={`flex items-center justify-between rounded-lg px-3 py-2 text-sm font-medium ${
                  item.active
                    ? "bg-emerald-600 text-white shadow-sm"
                    : "text-slate-600 hover:bg-slate-200/60 dark:text-slate-400 dark:hover:bg-slate-800/60"
                }`}
              >
                <span>{item.label}</span>
                {!item.active && (
                  <span className="rounded bg-slate-200 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-slate-600 dark:bg-slate-800 dark:text-slate-400">
                    Soon
                  </span>
                )}
              </div>
            ))}
          </nav>

          <div className="mt-6 rounded-xl border border-slate-200 bg-white p-4 text-xs dark:border-slate-800 dark:bg-slate-900">
            <p className="font-semibold text-slate-800 dark:text-slate-200">
              Milestone 1: Foundation
            </p>
            <p className="mt-1 text-slate-500 dark:text-slate-400">
              Next.js App Router frontend &amp; FastAPI REST service wired for
              local development.
            </p>
          </div>
        </aside>

        {/* Main Content */}
        <main className="flex-1 space-y-8">
          <DiscoveryWorkspace />

          <FeasibilityCalculator />

          {/* Hero / Workspace Summary */}
          <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900 sm:p-8">
            <div className="inline-flex items-center gap-2 rounded-full bg-emerald-50 px-3 py-1 text-xs font-medium text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300">
              Platform Foundation Active
            </div>
            <h1 className="mt-4 text-2xl font-bold tracking-tight sm:text-3xl">
              Evaluate Rural &amp; Small-Town Business Opportunities with Data
            </h1>
            <p className="mt-2 max-w-2xl text-sm leading-6 text-slate-600 dark:text-slate-400">
              GramBiz AI combines hyperlocal market intelligence, geospatial
              competitor mapping, financial feasibility modeling, ML demand
              forecasting, and government scheme RAG to help entrepreneurs make
              confident, evidence-backed decisions.
            </p>

            {/* Quick Status Strip */}
            <div className="mt-6 grid grid-cols-1 gap-4 sm:grid-cols-3">
              <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 dark:border-slate-800 dark:bg-slate-950/60">
                <p className="text-xs font-medium text-slate-500 dark:text-slate-400">
                  Frontend Shell
                </p>
                <p className="mt-1 text-sm font-semibold">
                  Next.js + TypeScript + Tailwind
                </p>
              </div>
              <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 dark:border-slate-800 dark:bg-slate-950/60">
                <p className="text-xs font-medium text-slate-500 dark:text-slate-400">
                  Backend Service
                </p>
                <p className="mt-1 text-sm font-semibold">
                  FastAPI + Pydantic (/health)
                </p>
              </div>
              <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 dark:border-slate-800 dark:bg-slate-950/60">
                <p className="text-xs font-medium text-slate-500 dark:text-slate-400">
                  Target Region
                </p>
                <p className="mt-1 text-sm font-semibold">
                  India · Tier-3/4 &amp; Rural Blocks
                </p>
              </div>
            </div>
          </section>

          {/* Platform Modules Grid */}
          <section aria-labelledby="modules-heading">
            <div className="mb-4 flex items-center justify-between">
              <h2
                id="modules-heading"
                className="text-lg font-semibold tracking-tight"
              >
                Core Intelligence Modules
              </h2>
              <span className="text-xs text-slate-500 dark:text-slate-400">
                6-module roadmap
              </span>
            </div>

            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              {CAPABILITIES.map((cap) => (
                <article
                  key={cap.title}
                  className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-5 shadow-sm transition hover:border-emerald-300 dark:border-slate-800 dark:bg-slate-900 dark:hover:border-emerald-800"
                >
                  <div>
                    <div className="flex items-center justify-between gap-2">
                      <h3 className="text-base font-semibold">{cap.title}</h3>
                    </div>
                    <span className="mt-1 inline-block text-xs font-medium text-emerald-700 dark:text-emerald-400">
                      {cap.phase}
                    </span>
                    <p className="mt-2 text-sm leading-6 text-slate-600 dark:text-slate-400">
                      {cap.description}
                    </p>
                  </div>

                  <ul className="mt-4 flex flex-wrap gap-2">
                    {cap.highlights.map((item) => (
                      <li
                        key={item}
                        className="rounded-md bg-slate-100 px-2.5 py-1 text-xs font-medium text-slate-700 dark:bg-slate-800 dark:text-slate-300"
                      >
                        {item}
                      </li>
                    ))}
                  </ul>
                </article>
              ))}
            </div>
          </section>
        </main>
      </div>
    </div>
  );
}
