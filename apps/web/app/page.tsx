import Link from "next/link";

import { DiscoveryWorkspace } from "@/components/discovery/discovery-workspace";
import { FeasibilityCalculator } from "@/components/feasibility/feasibility-calculator";
import { AppHeader } from "@/components/layout/app-header";
import {
  BookmarkIcon,
  CalculatorIcon,
  CompassIcon,
  LayersIcon,
  TrendingUpIcon,
} from "@/components/ui/icons";
import { Badge, Card } from "@/components/ui/primitives";
import { Hyperlocal3DEcosystem } from "@/components/visuals/hyperlocal-3d-ecosystem";

interface CapabilityCard {
  title: string;
  phase: string;
  description: string;
  highlights: string[];
}

const CAPABILITIES: CapabilityCard[] = [
  {
    title: "Hyperlocal Market Intelligence",
    phase: "Active · OSM + Overpass",
    description:
      "Evaluate local business density, category shares, and underserved segments across Tier-3/4 towns and rural blocks.",
    highlights: ["1–2 km radius profiling", "CSV report export"],
  },
  {
    title: "Geospatial Discovery & Clustering",
    phase: "Active · MapLibre + DBSCAN",
    description:
      "Visualize nearby shops, schools, hospitals, and banks alongside Haversine DBSCAN commercial clusters.",
    highlights: ["Interactive MapLibre pins", "250 m DBSCAN clusters"],
  },
  {
    title: "Feasibility & Financial Scenarios",
    phase: "Active · Scenario Engine",
    description:
      "Model startup CapEx, working capital, break-even timelines, and Conservative / Base / Optimistic cashflow.",
    highlights: ["Break-even & ROI", "Daily customer threshold"],
  },
  {
    title: "Saved User Reports",
    phase: "Active · Supabase + PostGIS",
    description:
      "Persist server-verified market snapshots to your private workspace with history filtering and detail views.",
    highlights: ["ES256 JWT protected", "Linked OSM places"],
  },
  {
    title: "ML Demand Forecasting",
    phase: "Planned · ML Pipeline",
    description:
      "Forecast monthly demand using gradient-boosted tabular models trained on regional economic indicators.",
    highlights: ["Seasonal curves", "Confidence bands"],
  },
  {
    title: "Government Scheme RAG & Voice",
    phase: "Planned · pgvector + LLM",
    description:
      "Match entrepreneurs to MUDRA, PMEGP, and state subsidies with cited policy criteria and Indian-language support.",
    highlights: ["Eligibility matching", "Regional languages"],
  },
];

export default function Home() {
  return (
    <div className="min-h-screen bg-[var(--background)] text-[var(--foreground)]">
      <AppHeader activeSection="dashboard" />

      <div className="mx-auto flex max-w-7xl flex-col gap-6 px-4 py-6 sm:px-6 lg:flex-row lg:gap-8 lg:px-8 lg:py-8">
        {/* Functional Sidebar Navigation */}
        <aside className="w-full shrink-0 lg:w-56">
          <nav
            aria-label="Workspace sections"
            className="flex flex-wrap gap-1.5 lg:sticky lg:top-20 lg:flex-col"
          >
            <a
              href="#discovery"
              className="inline-flex items-center gap-2.5 rounded-xl bg-emerald-600 px-3.5 py-2.5 text-xs font-semibold text-white shadow-sm transition hover:bg-emerald-700"
            >
              <CompassIcon className="h-4 w-4 shrink-0" />
              <span>Business Discovery</span>
            </a>
            <a
              href="#market-intel"
              className="inline-flex items-center gap-2.5 rounded-xl px-3.5 py-2.5 text-xs font-semibold text-slate-700 transition hover:bg-slate-200/70 dark:text-slate-300 dark:hover:bg-slate-800"
            >
              <TrendingUpIcon className="h-4 w-4 shrink-0 text-teal-600" />
              <span>Market Intelligence</span>
            </a>
            <a
              href="#feasibility"
              className="inline-flex items-center gap-2.5 rounded-xl px-3.5 py-2.5 text-xs font-semibold text-slate-700 transition hover:bg-slate-200/70 dark:text-slate-300 dark:hover:bg-slate-800"
            >
              <CalculatorIcon className="h-4 w-4 shrink-0 text-emerald-600" />
              <span>Feasibility Model</span>
            </a>
            <Link
              href="/reports"
              className="inline-flex items-center justify-between rounded-xl px-3.5 py-2.5 text-xs font-semibold text-slate-700 transition hover:bg-slate-200/70 dark:text-slate-300 dark:hover:bg-slate-800"
            >
              <span className="inline-flex items-center gap-2.5">
                <BookmarkIcon className="h-4 w-4 shrink-0 text-indigo-600 dark:text-indigo-400" />
                <span>Saved Reports</span>
              </span>
              <Badge tone="emerald">Auth</Badge>
            </Link>
            <a
              href="#modules-heading"
              className="inline-flex items-center gap-2.5 rounded-xl px-3.5 py-2.5 text-xs font-semibold text-slate-700 transition hover:bg-slate-200/70 dark:text-slate-300 dark:hover:bg-slate-800"
            >
              <LayersIcon className="h-4 w-4 shrink-0 text-slate-500" />
              <span>Platform Roadmap</span>
            </a>
          </nav>
        </aside>

        {/* Main Workspace */}
        <main className="min-w-0 flex-1 space-y-8">
          {/* Welcome Hero with 3D Ecosystem */}
          <section className="animate-gb-fade-up overflow-hidden rounded-2xl border border-slate-800/80 bg-gradient-to-br from-[#070d19] via-[#0b1324] to-[#132038] p-6 text-white shadow-[var(--shadow-elevated)] sm:p-8">
            <div className="grid grid-cols-1 items-center gap-6 lg:grid-cols-12">
              <div className="space-y-4 lg:col-span-7">
                <span className="inline-flex items-center gap-2 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-3 py-1 text-[11px] font-semibold text-emerald-300">
                  Hyperlocal Business Intelligence · India
                </span>
                <h1 className="text-2xl font-bold tracking-tight text-white sm:text-3xl">
                  Understand Your Local Market Before You Invest
                </h1>
                <p className="max-w-xl text-sm leading-6 text-slate-300">
                  Search any Indian town, block, or district to map nearby
                  competitors, inspect DBSCAN spatial clusters, and test
                  financial break-even scenarios with transparent data.
                </p>
                <div className="flex flex-wrap gap-3 pt-1">
                  <a
                    href="#discovery"
                    className="inline-flex items-center rounded-xl bg-emerald-600 px-4 py-2 text-xs font-semibold text-white shadow-sm transition hover:bg-emerald-500"
                  >
                    Explore a Location ↓
                  </a>
                  <a
                    href="#feasibility"
                    className="inline-flex items-center rounded-xl border border-slate-700 bg-slate-900/70 px-4 py-2 text-xs font-semibold text-slate-200 transition hover:bg-slate-800"
                  >
                    Model Feasibility
                  </a>
                  <Link
                    href="/reports"
                    className="inline-flex items-center rounded-xl border border-slate-700 bg-slate-900/70 px-4 py-2 text-xs font-semibold text-slate-200 transition hover:bg-slate-800"
                  >
                    Saved Reports →
                  </Link>
                </div>
              </div>

              <div className="lg:col-span-5">
                <Hyperlocal3DEcosystem variant="compact" />
              </div>
            </div>
          </section>

          <div id="discovery" className="scroll-mt-20">
            <DiscoveryWorkspace />
          </div>

          <div id="feasibility" className="scroll-mt-20">
            <FeasibilityCalculator />
          </div>

          {/* Platform Modules Overview */}
          <section aria-labelledby="modules-heading" className="scroll-mt-20">
            <div className="mb-4 flex items-center justify-between">
              <h2
                id="modules-heading"
                className="text-lg font-bold tracking-tight"
              >
                Platform Capabilities &amp; Roadmap
              </h2>
              <span className="text-xs font-medium text-slate-500 dark:text-slate-400">
                4 active · 2 planned
              </span>
            </div>

            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              {CAPABILITIES.map((cap) => {
                const isActive = cap.phase.startsWith("Active");
                return (
                  <Card
                    key={cap.title}
                    className="flex flex-col justify-between p-5 transition hover:border-emerald-300 dark:hover:border-emerald-800"
                  >
                    <div>
                      <div className="flex items-center justify-between gap-2">
                        <h3 className="text-sm font-bold">{cap.title}</h3>
                        <Badge tone={isActive ? "emerald" : "neutral"}>
                          {isActive ? "Live" : "Planned"}
                        </Badge>
                      </div>
                      <p className="mt-1 text-[11px] font-medium text-teal-700 dark:text-teal-400">
                        {cap.phase}
                      </p>
                      <p className="mt-2 text-xs leading-5 text-slate-600 dark:text-slate-400">
                        {cap.description}
                      </p>
                    </div>

                    <ul className="mt-4 flex flex-wrap gap-1.5">
                      {cap.highlights.map((item) => (
                        <li
                          key={item}
                          className="rounded-md bg-slate-100 px-2.5 py-1 text-[11px] font-medium text-slate-700 dark:bg-slate-800 dark:text-slate-300"
                        >
                          {item}
                        </li>
                      ))}
                    </ul>
                  </Card>
                );
              })}
            </div>
          </section>
        </main>
      </div>
    </div>
  );
}
