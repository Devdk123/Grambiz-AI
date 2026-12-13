import type { BusinessType } from "./market-types";
import {
  ReportsApiError,
  createSavedReportWithOptions,
  fetchSavedReportDetailWithOptions,
  fetchSavedReportsWithOptions,
  type ReportsRequestOptions,
} from "./reports-api-core";
import type {
  CreateMarketReportRequest,
  MarketReportCreateResponse,
  MarketReportDetail,
  PaginatedMarketReports,
} from "./reports-types";
import {
  createClient,
  isSupabaseBrowserConfigured,
} from "./supabase/client";

export { ReportsApiError };
export type { ReportsRequestOptions };

async function defaultGetAccessToken(): Promise<string | null> {
  if (!isSupabaseBrowserConfigured()) {
    return null;
  }
  const supabase = createClient();
  const { data, error } = await supabase.auth.getSession();
  if (error) {
    return null;
  }
  return data.session?.access_token ?? null;
}

function withDefaultToken(
  options: ReportsRequestOptions = {},
): ReportsRequestOptions {
  return {
    ...options,
    getAccessToken: options.getAccessToken ?? defaultGetAccessToken,
  };
}

export async function createSavedReport(
  payload: CreateMarketReportRequest,
  options: ReportsRequestOptions = {},
): Promise<MarketReportCreateResponse> {
  return createSavedReportWithOptions(payload, withDefaultToken(options));
}

export async function fetchSavedReports(
  args: {
    page?: number;
    pageSize?: number;
    businessType?: BusinessType | "all";
  } = {},
  options: ReportsRequestOptions = {},
): Promise<PaginatedMarketReports> {
  return fetchSavedReportsWithOptions(args, withDefaultToken(options));
}

export async function fetchSavedReportDetail(
  reportId: string,
  options: ReportsRequestOptions = {},
): Promise<MarketReportDetail> {
  return fetchSavedReportDetailWithOptions(reportId, withDefaultToken(options));
}
