import type {
  BusinessType,
  CategoryCount,
  ClusteringSummary,
  DistanceStats,
  FacilityCounts,
  MarketAnalysisResponse,
  MetricExplanation,
  NearestBusinessItem,
} from "./market-types";

export interface CreateMarketReportRequest {
  lat: number;
  lon: number;
  radius_m: 1000 | 2000 | number;
  business_type: BusinessType;
  searched_location?: string | null;
}

export interface MarketReportSaveResult {
  report_id: string;
  created_at: string;
  linked_competitor_count: number;
  linked_nearby_poi_count: number;
  unlinked_place_ids: string[];
}

export interface MarketReportCreateResponse {
  report_id: string;
  created_at: string;
  analysis: MarketAnalysisResponse;
  save_summary: MarketReportSaveResult;
}

export interface MarketReportSummary {
  id: string;
  searched_location: string | null;
  latitude: number;
  longitude: number;
  business_type: BusinessType;
  radius_meters: number;
  total_pois: number;
  matching_competitor_count: number;
  cluster_count: number;
  source_timestamp: string;
  created_at: string;
}

export interface PaginatedMarketReports {
  items: MarketReportSummary[];
  page: number;
  page_size: number;
  total_count: number;
  total_pages: number;
}

export interface LinkedReportPlace {
  place_id: string;
  source: string;
  osm_type: string;
  osm_id: number;
  name: string;
  category: string;
  latitude: number;
  longitude: number;
  relationship_type: string;
}

export interface SavedReportMetricsSnapshot {
  business_label?: string;
  area_sq_km?: number;
  total_pois?: number;
  matching_competitor_count?: number;
  poi_density_per_sq_km?: number;
  competitor_density_per_sq_km?: number;
  category_distribution?: CategoryCount[];
  competitor_distance_stats?: DistanceStats;
  nearest_competitors?: NearestBusinessItem[];
  nearby_facilities?: FacilityCounts;
  clustering?: ClusteringSummary;
  data_source?: string;
  cached?: boolean;
  explanations?: MetricExplanation[];
}

export interface MarketReportDetail {
  id: string;
  searched_location: string | null;
  latitude: number;
  longitude: number;
  business_type: BusinessType;
  radius_meters: number;
  metrics: SavedReportMetricsSnapshot;
  coverage_warnings: string[];
  source_timestamp: string;
  created_at: string;
  linked_places: LinkedReportPlace[];
}
