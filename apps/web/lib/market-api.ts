import type { BusinessType, MarketAnalysisResponse } from "./market-types";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";

export async function analyzeMarket(
  args: {
    lat: number;
    lon: number;
    radiusM: 1000 | 2000;
    businessType: BusinessType;
  },
  signal?: AbortSignal,
): Promise<MarketAnalysisResponse> {
  const params = new URLSearchParams({
    lat: String(args.lat),
    lon: String(args.lon),
    radius_m: String(args.radiusM),
    business_type: args.businessType,
  });

  const response = await fetch(
    `${API_BASE_URL}/api/v1/market/analyze?${params.toString()}`,
    {
      method: "GET",
      signal,
      cache: "no-store",
    },
  );

  if (!response.ok) {
    let message = `Market analysis failed (HTTP ${response.status}).`;
    try {
      const data = (await response.json()) as { detail?: string };
      if (typeof data.detail === "string" && data.detail.trim()) {
        message = data.detail;
      }
    } catch {
      // Ignore parse errors on non-JSON responses.
    }
    throw new Error(message);
  }

  return (await response.json()) as MarketAnalysisResponse;
}
