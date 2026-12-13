import { io } from "next/cache";
import { redirect } from "next/navigation";
import { Suspense } from "react";

import { AppHeader } from "@/components/layout/app-header";
import { ReportsHistoryView } from "@/components/reports/reports-history-view";
import { getVerifiedUserClaims } from "@/lib/supabase/server";

async function ProtectedReportsContent() {
  await io();
  const claims = await getVerifiedUserClaims();
  if (!claims) {
    redirect("/auth?next=/reports");
  }

  return <ReportsHistoryView />;
}

export default function ReportsPage() {
  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 dark:bg-slate-950 dark:text-slate-100">
      <AppHeader activeSection="reports" />
      <main className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8">
        <Suspense
          fallback={
            <div className="h-40 animate-pulse rounded-2xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900" />
          }
        >
          <ProtectedReportsContent />
        </Suspense>
      </main>
    </div>
  );
}
