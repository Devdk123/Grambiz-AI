import assert from "node:assert/strict";
import test from "node:test";

import {
  ReportsApiError,
  createSavedReportWithOptions,
  fetchSavedReportDetailWithOptions,
  fetchSavedReportsWithOptions,
} from "./reports-api-core.ts";

test("rejects with 401 when no access token is present", async () => {
  await assert.rejects(
    () =>
      fetchSavedReportsWithOptions(
        { page: 1, pageSize: 10 },
        { getAccessToken: async () => null },
      ),
    (err: unknown) => err instanceof ReportsApiError && err.status === 401,
  );
});

test("attaches Bearer token and sends only input params on createSavedReport", async () => {
  let capturedUrl = "";
  let capturedHeaders: Record<string, string> = {};
  let capturedBody = "";

  const mockFetch: typeof fetch = async (input, init) => {
    capturedUrl = String(input);
    capturedHeaders = (init?.headers ?? {}) as Record<string, string>;
    capturedBody = String(init?.body ?? "");
    return new Response(
      JSON.stringify({
        report_id: "11111111-1111-1111-1111-111111111111",
        created_at: "2026-12-13T10:00:00Z",
        analysis: {},
        save_summary: {
          report_id: "11111111-1111-1111-1111-111111111111",
          created_at: "2026-12-13T10:00:00Z",
          linked_competitor_count: 1,
          linked_nearby_poi_count: 2,
          unlinked_place_ids: [],
        },
      }),
      { status: 201, headers: { "Content-Type": "application/json" } },
    );
  };

  const result = await createSavedReportWithOptions(
    {
      lat: 26.9261,
      lon: 81.1862,
      radius_m: 1000,
      business_type: "pharmacy",
      searched_location: "Barabanki",
    },
    {
      apiBaseUrl: "http://127.0.0.1:8000",
      getAccessToken: async () => "test-jwt-token-xyz",
      fetchImpl: mockFetch,
    },
  );

  assert.equal(capturedUrl, "http://127.0.0.1:8000/api/v1/market/reports");
  assert.equal(capturedHeaders.Authorization, "Bearer test-jwt-token-xyz");
  assert.equal(
    capturedBody,
    JSON.stringify({
      lat: 26.9261,
      lon: 81.1862,
      radius_m: 1000,
      business_type: "pharmacy",
      searched_location: "Barabanki",
    }),
  );
  assert.equal(result.report_id, "11111111-1111-1111-1111-111111111111");
});

test("fetchSavedReports encodes pagination and businessType filter", async () => {
  let capturedUrl = "";
  const mockFetch: typeof fetch = async (input) => {
    capturedUrl = String(input);
    return new Response(
      JSON.stringify({
        items: [],
        page: 2,
        page_size: 10,
        total_count: 0,
        total_pages: 0,
      }),
      { status: 200, headers: { "Content-Type": "application/json" } },
    );
  };

  await fetchSavedReportsWithOptions(
    { page: 2, pageSize: 10, businessType: "coaching_centre" },
    {
      apiBaseUrl: "http://127.0.0.1:8000",
      getAccessToken: async () => "token-abc",
      fetchImpl: mockFetch,
    },
  );

  assert.equal(
    capturedUrl,
    "http://127.0.0.1:8000/api/v1/market/reports?page=2&page_size=10&business_type=coaching_centre",
  );
});

test("handles 404 and 503 errors safely on detail lookup", async () => {
  const mockFetch404: typeof fetch = async () =>
    new Response(JSON.stringify({ detail: "Market report not found." }), {
      status: 404,
      headers: { "Content-Type": "application/json" },
    });

  await assert.rejects(
    () =>
      fetchSavedReportDetailWithOptions(
        "22222222-2222-2222-2222-222222222222",
        {
          apiBaseUrl: "http://127.0.0.1:8000",
          getAccessToken: async () => "token-abc",
          fetchImpl: mockFetch404,
        },
      ),
    (err: unknown) =>
      err instanceof ReportsApiError &&
      err.status === 404 &&
      err.message === "Market report not found.",
  );

  const mockFetch503: typeof fetch = async () =>
    new Response(JSON.stringify({ detail: "Database unavailable." }), {
      status: 503,
      headers: { "Content-Type": "application/json" },
    });

  await assert.rejects(
    () =>
      fetchSavedReportDetailWithOptions(
        "22222222-2222-2222-2222-222222222222",
        {
          apiBaseUrl: "http://127.0.0.1:8000",
          getAccessToken: async () => "token-abc",
          fetchImpl: mockFetch503,
        },
      ),
    (err: unknown) => err instanceof ReportsApiError && err.status === 503,
  );
});
