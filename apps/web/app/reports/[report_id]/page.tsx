import { io } from "next/cache";
import { redirect } from "next/navigation";
import { Suspense } from "react";

import { AppHeader } from "@/components/layout/app-header";
import { ReportDetailView } from "@/components/reports/report-detail-view";
import { getVerifiedUserClaims } from "@/lib/supabase/server";

interface ReportDetailPageProps {
  params: Promise<{ report_id: string }>;
}

async function ProtectedReportDetailContent({ params }: ReportDetailPageProps) {
  await io();
  const { report_id } = await params;
  const claims = await getVerifiedUserClaims();
  if (!claims) {
    redirect(`/auth?next=${encodeURIComponent(`/reports/${report_id}`)}`);
  }

  return <ReportDetailView reportId={report_id} />;
}

export default function ReportDetailPage({ params }: ReportDetailPageProps) {
  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 dark:bg-slate-950 dark:text-slate-100">
      <AppHeader activeSection="reports" />
      <main className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8">
        <Suspense
          fallback={
            <div className="h-48 animate-pulse rounded-2xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900" />
          }
        >
          <ProtectedReportDetailContent params={params} />
        </Suspense>
      </main>
    </div>
  );
}
