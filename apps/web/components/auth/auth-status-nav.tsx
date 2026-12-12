"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import {
  createClient,
  isSupabaseBrowserConfigured,
} from "@/lib/supabase/client";

export function AuthStatusNav() {
  const router = useRouter();
  const configured = isSupabaseBrowserConfigured();
  const [userEmail, setUserEmail] = useState<string | null>(null);
  const [loading, setLoading] = useState(configured);

  useEffect(() => {
    if (!configured) {
      return;
    }

    const supabase = createClient();
    let mounted = true;

    supabase.auth.getUser().then(({ data }) => {
      if (mounted) {
        setUserEmail(data.user?.email ?? null);
        setLoading(false);
      }
    });

    const {
      data: { subscription },
    } = supabase.auth.onAuthStateChange((_event, session) => {
      if (mounted) {
        setUserEmail(session?.user?.email ?? null);
        setLoading(false);
      }
    });

    return () => {
      mounted = false;
      subscription.unsubscribe();
    };
  }, [configured]);

  async function handleSignOut() {
    if (!configured) {
      return;
    }
    const supabase = createClient();
    await supabase.auth.signOut();
    setUserEmail(null);
    router.refresh();
  }

  if (!configured) {
    return (
      <Link
        href="/auth"
        className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 transition hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700"
      >
        Sign In
      </Link>
    );
  }

  if (loading) {
    return (
      <span className="text-xs text-slate-500 dark:text-slate-400">
        Auth...
      </span>
    );
  }

  if (userEmail) {
    return (
      <div className="flex items-center gap-2">
        <span
          className="hidden max-w-[180px] truncate rounded-md bg-slate-100 px-2.5 py-1 text-xs font-medium text-slate-700 dark:bg-slate-800 dark:text-slate-200 sm:inline-block"
          title={userEmail}
        >
          {userEmail}
        </span>
        <button
          type="button"
          onClick={handleSignOut}
          className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 transition hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700"
        >
          Sign Out
        </button>
      </div>
    );
  }

  return (
    <Link
      href="/auth"
      className="rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-medium text-white shadow-sm transition hover:bg-emerald-700"
    >
      Sign In
    </Link>
  );
}
