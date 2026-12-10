import type { MarketAnalysisResponse } from "./market-types";

type CsvCell = string | number | boolean | null | undefined;

/**
 * Escape a single CSV cell per RFC 4180 (handles commas, double quotes, and newlines).
 */
export function escapeCsvCell(value: CsvCell): string {
  if (value === null || value === undefined) {
    return "";
  }
  const text = String(value);
  if (/[",\r\n]/.test(text)) {
    return `"${text.replace(/"/g, '""')}"`;
  }
  return text;
}

function formatCsvRow(cells: CsvCell[]): string {
  return cells.map(escapeCsvCell).join(",");
}

function formatReportDate(timestamp: string): string {
  const parsed = new Date(timestamp);
  if (Number.isNaN(parsed.getTime())) {
    return new Date().toISOString().slice(0, 10);
  }
  return parsed.toISOString().slice(0, 10);
}

function slugifySegment(value: string): string {
  return value
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 32);
}

/**
 * Build a deterministic, filesystem-safe filename with business type, optional location, and date.
 */
export function buildMarketReportFilename(
  analysis: MarketAnalysisResponse,
  locationName?: string | null,
): string {
  const datePart = formatReportDate(analysis.data_timestamp);
  const businessPart = slugifySegment(analysis.business_type) || "report";
  const locationPart = locationName
    ? slugifySegment(locationName.split(",")[0] ?? locationName)
    : "";

  const parts = ["grambiz-market-report", businessPart];
  if (locationPart) {
    parts.push(locationPart);
  }
  parts.push(datePart);

  return `${parts.join("-")}.csv`;
}

/**
 * Serialize a MarketAnalysisResponse into an Excel-compatible UTF-8 BOM CSV string.
 */
export function buildMarketAnalysisCsv(
  analysis: MarketAnalysisResponse,
  locationName?: string | null,
): string {
  const rows: string[] = [];

  // Section 1: Market Summary
  rows.push(formatCsvRow(["Section", "Metric", "Value"]));
  const summaryRows: [string, CsvCell][] = [
    ["Business Profile", analysis.business_label],
    ["Business Type Key", analysis.business_type],
    ["Searched Location", locationName?.trim() || "Coordinates only"],
    ["Latitude", analysis.lat],
    ["Longitude", analysis.lon],
    ["Radius (m)", analysis.radius_m],
    ["Search Area (sq km)", analysis.area_sq_km],
    ["Total Mapped POIs", analysis.total_pois],
    ["POI Density (per sq km)", analysis.poi_density_per_sq_km],
    ["Matching Competitors", analysis.matching_competitor_count],
    ["Competitor Density (per sq km)", analysis.competitor_density_per_sq_km],
    ["Competitor Distance Min (m)", analysis.competitor_distance_stats.min_m],
    [
      "Competitor Distance Median (m)",
      analysis.competitor_distance_stats.median_m,
    ],
    ["Competitor Distance Mean (m)", analysis.competitor_distance_stats.mean_m],
    ["Competitor Distance Max (m)", analysis.competitor_distance_stats.max_m],
    ["DBSCAN Clusters", analysis.clustering.cluster_count],
    ["Clustered POIs", analysis.clustering.clustered_poi_count],
    ["Isolated / Noise POIs", analysis.clustering.noise_poi_count],
    ["DBSCAN Radius (m)", analysis.clustering.eps_meters],
    ["DBSCAN Min Samples", analysis.clustering.min_samples],
    ["Data Source", analysis.data_source],
    ["Data Timestamp", analysis.data_timestamp],
    ["Served From Cache", analysis.cached ? "Yes" : "No"],
  ];

  for (const [metric, value] of summaryRows) {
    rows.push(formatCsvRow(["Market Summary", metric, value]));
  }

  // Section 2: Category Distribution
  rows.push("");
  rows.push(formatCsvRow(["Category Distribution", "Category", "Count", "Share (%)"]));
  if (analysis.category_distribution.length === 0) {
    rows.push(formatCsvRow(["Category Distribution", "None", 0, 0]));
  } else {
    for (const item of analysis.category_distribution) {
      rows.push(
        formatCsvRow([
          "Category Distribution",
          item.category,
          item.count,
          item.share_pct,
        ]),
      );
    }
  }

  // Section 3: Nearby Supporting Facilities
  rows.push("");
  rows.push(formatCsvRow(["Nearby Facilities", "Facility Type", "Count"]));
  const facilityRows: [string, number][] = [
    ["Schools", analysis.nearby_facilities.schools],
    ["Hospitals / Clinics", analysis.nearby_facilities.hospitals],
    ["Banks / ATMs", analysis.nearby_facilities.banks],
    ["Mapped Shops", analysis.nearby_facilities.shops],
  ];
  for (const [facility, count] of facilityRows) {
    rows.push(formatCsvRow(["Nearby Facilities", facility, count]));
  }

  // Section 4: Nearest Matching Competitors
  rows.push("");
  rows.push(
    formatCsvRow([
      "Nearest Competitors",
      "Rank",
      "Name",
      "Category",
      "Distance (m)",
      "Latitude",
      "Longitude",
      "Matched Rule",
      "Address",
    ]),
  );
  if (analysis.nearest_competitors.length === 0) {
    rows.push(formatCsvRow(["Nearest Competitors", "None found"]));
  } else {
    analysis.nearest_competitors.forEach((competitor, index) => {
      rows.push(
        formatCsvRow([
          "Nearest Competitors",
          index + 1,
          competitor.name,
          competitor.category,
          competitor.distance_m,
          competitor.lat,
          competitor.lon,
          competitor.matched_rule,
          competitor.address ?? "",
        ]),
      );
    });
  }

  // Section 5: Coverage Warnings
  if (analysis.coverage_warnings.length > 0) {
    rows.push("");
    rows.push(formatCsvRow(["Coverage Warnings", "Notice"]));
    for (const warning of analysis.coverage_warnings) {
      rows.push(formatCsvRow(["Coverage Warnings", warning]));
    }
  }

  // UTF-8 BOM + CRLF for reliable Microsoft Excel import on Windows.
  return `\uFEFF${rows.join("\r\n")}\r\n`;
}

/**
 * Trigger a browser download of the generated CSV report.
 */
export function downloadMarketAnalysisCsv(
  analysis: MarketAnalysisResponse,
  locationName?: string | null,
): string {
  const csvContent = buildMarketAnalysisCsv(analysis, locationName);
  const filename = buildMarketReportFilename(analysis, locationName);
  const blob = new Blob([csvContent], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);

  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.style.display = "none";
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);

  return filename;
}
