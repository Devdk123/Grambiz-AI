import assert from "node:assert/strict";
import test from "node:test";

import {
  buildMarketAnalysisCsv,
  buildMarketReportFilename,
  escapeCsvCell,
} from "./market-csv.ts";
import type { MarketAnalysisResponse } from "./market-types.ts";

function createSampleAnalysis(
  overrides: Partial<MarketAnalysisResponse> = {},
): MarketAnalysisResponse {
  return {
    lat: 26.9261,
    lon: 81.1862,
    radius_m: 1000,
    area_sq_km: 3.14,
    business_type: "pharmacy",
    business_label: "Pharmacy",
    total_pois: 5,
    matching_competitor_count: 1,
    poi_density_per_sq_km: 1.59,
    competitor_density_per_sq_km: 0.32,
    category_distribution: [
      { category: "shops", count: 3, share_pct: 60 },
      { category: "hospitals", count: 2, share_pct: 40 },
    ],
    competitor_distance_stats: {
      count: 1,
      min_m: 145.5,
      median_m: 145.5,
      mean_m: 145.5,
      max_m: 145.5,
    },
    nearest_competitors: [
      {
        id: "node/101",
        name: 'Janata "Care", Medical\nStore',
        category: "hospitals",
        lat: 26.927,
        lon: 81.187,
        distance_m: 145.5,
        address: "Main Road, Barabanki",
        matched_rule: "amenity=pharmacy",
      },
    ],
    nearby_facilities: {
      schools: 2,
      hospitals: 1,
      banks: 1,
      shops: 3,
    },
    clustering: {
      algorithm: "DBSCAN (Haversine, radians)",
      eps_meters: 250,
      min_samples: 3,
      cluster_count: 1,
      clustered_poi_count: 4,
      noise_poi_count: 1,
      clusters: [
        {
          cluster_id: 0,
          centroid_lat: 26.9262,
          centroid_lon: 81.1863,
          member_count: 4,
          categories: { shops: 3, hospitals: 1 },
        },
      ],
    },
    data_source: "OpenStreetMap community data via Overpass API",
    data_timestamp: "2026-12-10T15:30:00+00:00",
    cached: false,
    coverage_warnings: [
      "OpenStreetMap is community-contributed data; coverage varies.",
    ],
    explanations: [],
    ...overrides,
  };
}

test("escapeCsvCell handles commas, quotes, newlines, and nullish values", () => {
  assert.equal(escapeCsvCell(null), "");
  assert.equal(escapeCsvCell(undefined), "");
  assert.equal(escapeCsvCell("plain"), "plain");
  assert.equal(escapeCsvCell("a,b"), '"a,b"');
  assert.equal(escapeCsvCell('say "hi"'), '"say ""hi"""');
  assert.equal(escapeCsvCell("line1\nline2"), '"line1\nline2"');
});

test("buildMarketReportFilename generates safe date-stamped filenames", () => {
  const analysis = createSampleAnalysis();
  assert.equal(
    buildMarketReportFilename(analysis, "Barabanki, Uttar Pradesh, India"),
    "grambiz-market-report-pharmacy-barabanki-2026-12-10.csv",
  );
  assert.equal(
    buildMarketReportFilename(analysis),
    "grambiz-market-report-pharmacy-2026-12-10.csv",
  );
});

test("buildMarketAnalysisCsv outputs UTF-8 BOM, CRLF, and escaped sections", () => {
  const csv = buildMarketAnalysisCsv(
    createSampleAnalysis(),
    "Barabanki, Uttar Pradesh",
  );

  assert.ok(csv.startsWith("\uFEFF"));
  assert.ok(csv.includes("\r\n"));
  assert.ok(csv.includes("Market Summary,Business Profile,Pharmacy"));
  assert.ok(csv.includes('Market Summary,Searched Location,"Barabanki, Uttar Pradesh"'));
  assert.ok(csv.includes("Nearby Facilities,Schools,2"));
  assert.ok(
    csv.includes('"Janata ""Care"", Medical\nStore"'),
  );
  assert.ok(csv.includes('"Main Road, Barabanki"'));
});

test("buildMarketAnalysisCsv handles missing distance stats and empty lists", () => {
  const emptyAnalysis = createSampleAnalysis({
    total_pois: 0,
    matching_competitor_count: 0,
    category_distribution: [],
    competitor_distance_stats: {
      count: 0,
      min_m: null,
      median_m: null,
      mean_m: null,
      max_m: null,
    },
    nearest_competitors: [],
    coverage_warnings: [],
  });

  const csv = buildMarketAnalysisCsv(emptyAnalysis, null);
  assert.ok(csv.includes("Market Summary,Searched Location,Coordinates only"));
  assert.ok(csv.includes("Market Summary,Competitor Distance Min (m),\r\n"));
  assert.ok(csv.includes("Nearest Competitors,None found"));
});
