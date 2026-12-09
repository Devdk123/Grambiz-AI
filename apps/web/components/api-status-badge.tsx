"use client";

import { useEffect, useState } from "react";

type HealthState =
  | { status: "checking" }
  | { status: "online"; version: string; environment: string }
  | { status: "offline" };

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";

export function ApiStatusBadge() {
  const [health, setHealth] = useState<HealthState>({ status: "checking" });

  useEffect(() => {
    const controller = new AbortController();

    async function checkHealth() {
      try {
        const res = await fetch(`${API_BASE_URL}/health`, {
          signal: controller.signal,
          cache: "no-store",
        });
        if (!res.ok) {
          setHealth({ status: "offline" });
          return;
        }
        const data = (await res.json()) as {
          status?: string;
          version?: string;
          environment?: string;
        };
        if (data.status === "ok") {
          setHealth({
            status: "online",
            version: data.version ?? "0.1.0",
            environment: data.environment ?? "development",
          });
        } else {
          setHealth({ status: "offline" });
        }
      } catch {
        if (!controller.signal.aborted) {
          setHealth({ status: "offline" });
        }
      }
    }

    checkHealth();
    return () => controller.abort();
  }, []);

  if (health.status === "checking") {
    return (
      <span className="inline-flex items-center gap-2 rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs font-medium text-slate-600 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300">
        <span className="h-2 w-2 rounded-full bg-amber-400 animate-pulse" />
        API: Checking
      </span>
    );
  }

  if (health.status === "offline") {
    return (
      <span
        className="inline-flex items-center gap-2 rounded-full border border-rose-200 bg-rose-50 px-3 py-1 text-xs font-medium text-rose-700 dark:border-rose-900/60 dark:bg-rose-950/50 dark:text-rose-300"
        title={`Backend unreachable at ${API_BASE_URL}/health`}
      >
        <span className="h-2 w-2 rounded-full bg-rose-500" />
        API: Offline
      </span>
    );
  }

  return (
    <span
      className="inline-flex items-center gap-2 rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-xs font-medium text-emerald-700 dark:border-emerald-900/60 dark:bg-emerald-950/50 dark:text-emerald-300"
      title={`Connected to ${API_BASE_URL} (${health.environment})`}
    >
      <span className="h-2 w-2 rounded-full bg-emerald-500" />
      API: Online (v{health.version})
    </span>
  );
}
