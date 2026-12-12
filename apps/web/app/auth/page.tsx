import { Suspense } from "react";

import { AuthForm } from "@/components/auth/auth-form";

interface AuthPageProps {
  searchParams: Promise<{ error?: string }>;
}

async function AuthPageContent({ searchParams }: AuthPageProps) {
  const params = await searchParams;
  const errorMessage =
    params.error === "auth_callback_failed"
      ? "Email confirmation or authentication callback failed. Please try signing in again."
      : params.error === "supabase_not_configured"
        ? "Supabase public configuration is missing."
        : null;

  return <AuthForm initialError={errorMessage} />;
}

export default function AuthPage({ searchParams }: AuthPageProps) {
  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-50 px-4 py-12 dark:bg-slate-950">
      <Suspense fallback={<AuthForm />}>
        <AuthPageContent searchParams={searchParams} />
      </Suspense>
    </div>
  );
}
