import { Suspense } from "react";

import { AuthForm } from "@/components/auth/auth-form";
import { Hyperlocal3DEcosystem } from "@/components/visuals/hyperlocal-3d-ecosystem";

interface AuthPageProps {
  searchParams: Promise<{ error?: string; next?: string }>;
}

async function AuthPageContent({ searchParams }: AuthPageProps) {
  const params = await searchParams;
  const errorMessage =
    params.error === "auth_callback_failed"
      ? "Email confirmation or authentication callback failed. Please try signing in again."
      : params.error === "supabase_not_configured"
        ? "Supabase public configuration is missing."
        : null;

  const rawNext = params.next ?? "/";
  const nextPath =
    rawNext.startsWith("/") && !rawNext.startsWith("//") ? rawNext : "/";

  return <AuthForm initialError={errorMessage} nextPath={nextPath} />;
}

export default function AuthPage({ searchParams }: AuthPageProps) {
  return (
    <div className="min-h-screen bg-slate-50 dark:bg-slate-950 lg:grid lg:grid-cols-12">
      {/* Left 3D Visual & Brand Narrative (Desktop Split-Screen) */}
      <div className="relative hidden flex-col justify-between overflow-hidden bg-gradient-to-br from-[#070d19] via-[#0b1324] to-[#132038] p-10 text-white lg:col-span-6 lg:flex xl:col-span-7 xl:p-14">
        <div className="space-y-4">
          <span className="inline-flex items-center gap-2 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-3 py-1 text-xs font-semibold text-emerald-300">
            Hyperlocal Business Intelligence for India
          </span>
          <h1 className="max-w-xl text-3xl font-bold tracking-tight text-white xl:text-4xl">
            Understand Your Market. Build Smarter Businesses.
          </h1>
          <p className="max-w-lg text-sm leading-6 text-slate-300">
            Discover local opportunities, analyze OpenStreetMap competitors and
            DBSCAN spatial clusters, and model financial scenarios before
            investing.
          </p>
        </div>

        <div className="my-6">
          <Hyperlocal3DEcosystem variant="hero" />
        </div>

        <div className="grid grid-cols-3 gap-4 border-t border-slate-800/80 pt-6 text-xs">
          <div>
            <p className="font-semibold text-emerald-400">1–2 km Radius</p>
            <p className="mt-0.5 text-slate-400">
              Pin-point OSM POI discovery
            </p>
          </div>
          <div>
            <p className="font-semibold text-teal-400">DBSCAN Spatial</p>
            <p className="mt-0.5 text-slate-400">
              Haversine cluster detection
            </p>
          </div>
          <div>
            <p className="font-semibold text-amber-400">Saved Snapshots</p>
            <p className="mt-0.5 text-slate-400">
              Private user-owned reports
            </p>
          </div>
        </div>
      </div>

      {/* Right Authentication Card */}
      <div className="flex min-h-screen flex-col items-center justify-center px-4 py-10 sm:px-6 lg:col-span-6 xl:col-span-5">
        <div className="mb-6 w-full max-w-md lg:hidden">
          <Hyperlocal3DEcosystem variant="empty" />
        </div>
        <Suspense fallback={<AuthForm />}>
          <AuthPageContent searchParams={searchParams} />
        </Suspense>
      </div>
    </div>
  );
}
