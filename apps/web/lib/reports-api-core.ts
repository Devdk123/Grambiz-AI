import type { BusinessType } from "./market-types";
import type {
  CreateMarketReportRequest,
  MarketReportCreateResponse,
  MarketReportDetail,
  PaginatedMarketReports,
} from "./reports-types";

const DEFAULT_API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";

export class ReportsApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ReportsApiError";
    this.status = status;
  }
}

export interface ReportsRequestOptions {
  signal?: AbortSignal;
  getAccessToken?: () => Promise<string | null>;
  apiBaseUrl?: string;
  fetchImpl?: typeof fetch;
}

async function parseErrorDetail(
  response: Response,
  fallback: string,
): Promise<string> {
  try {
    const data = (await response.json()) as { detail?: string };
    if (typeof data.detail === "string" && data.detail.trim()) {
      return data.detail;
    }
  } catch {
    // Ignore non-JSON error responses.
  }
  return fallback;
}

export async function authorizedReportsFetch<T>(
  path: string,
  init: RequestInit,
  options: ReportsRequestOptions = {},
): Promise<T> {
  const accessToken = options.getAccessToken
    ? await options.getAccessToken()
    : null;

  if (!accessToken) {
    throw new ReportsApiError(
      401,
      "Please sign in to access your saved market reports.",
    );
  }

  const baseUrl = options.apiBaseUrl ?? DEFAULT_API_BASE_URL;
  const fetchFn = options.fetchImpl ?? fetch;

  let response: Response;
  try {
    response = await fetchFn(`${baseUrl}${path}`, {
      ...init,
      signal: options.signal,
      cache: "no-store",
      headers: {
        ...(init.headers ?? {}),
        Authorization: `Bearer ${accessToken}`,
      },
    });
  } catch (err) {
    if (err instanceof Error && err.name === "AbortError") {
      throw err;
    }
    throw new ReportsApiError(
      0,
      "Unable to reach the GramBiz AI backend. Please check that the API server is running.",
    );
  }

  if (!response.ok) {
    const fallbackMap: Record<number, string> = {
      401: "Your session has expired or is invalid. Please sign in again.",
      403: "You do not have permission to access this report.",
      404: "Market report not found.",
      503: "Database or authentication service is temporarily unavailable.",
    };
    const fallback =
      fallbackMap[response.status] ??
      `Request failed (HTTP ${response.status}).`;
    const detail = await parseErrorDetail(response, fallback);
    throw new ReportsApiError(response.status, detail);
  }

  return (await response.json()) as T;
}

export async function createSavedReportWithOptions(
  payload: CreateMarketReportRequest,
  options: ReportsRequestOptions = {},
): Promise<MarketReportCreateResponse> {
  return authorizedReportsFetch<MarketReportCreateResponse>(
    "/api/v1/market/reports",
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        lat: payload.lat,
        lon: payload.lon,
        radius_m: payload.radius_m,
        business_type: payload.business_type,
        searched_location: payload.searched_location ?? null,
      }),
    },
    options,
  );
}

export async function fetchSavedReportsWithOptions(
  args: {
    page?: number;
    pageSize?: number;
    businessType?: BusinessType | "all";
  } = {},
  options: ReportsRequestOptions = {},
): Promise<PaginatedMarketReports> {
  const params = new URLSearchParams({
    page: String(args.page ?? 1),
    page_size: String(args.pageSize ?? 10),
  });
  if (args.businessType && args.businessType !== "all") {
    params.set("business_type", args.businessType);
  }

  return authorizedReportsFetch<PaginatedMarketReports>(
    `/api/v1/market/reports?${params.toString()}`,
    { method: "GET" },
    options,
  );
}

export async function fetchSavedReportDetailWithOptions(
  reportId: string,
  options: ReportsRequestOptions = {},
): Promise<MarketReportDetail> {
  return authorizedReportsFetch<MarketReportDetail>(
    `/api/v1/market/reports/${encodeURIComponent(reportId)}`,
    { method: "GET" },
    options,
  );
}
