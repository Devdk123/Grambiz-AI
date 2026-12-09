export type BusinessType =
  | "computer_centre"
  | "pharmacy"
  | "grocery_store"
  | "stationery_shop"
  | "restaurant"
  | "clothing_store"
  | "coaching_centre";

export const BUSINESS_TYPE_OPTIONS: { value: BusinessType; label: string }[] = [
  { value: "computer_centre", label: "Computer Centre" },
  { value: "pharmacy", label: "Pharmacy" },
  { value: "grocery_store", label: "Grocery Store" },
  { value: "stationery_shop", label: "Stationery Shop" },
  { value: "restaurant", label: "Restaurant" },
  { value: "clothing_store", label: "Clothing Store" },
  { value: "coaching_centre", label: "Coaching Centre" },
];

export interface CategoryCount {
  category: string;
  count: number;
  share_pct: number;
}

export interface DistanceStats {
  count: number;
  min_m: number | null;
  median_m: number | null;
  mean_m: number | null;
  max_m: number | null;
}

export interface NearestBusinessItem {
  id: string;
  name: string;
  category: string;
  lat: number;
  lon: number;
  distance_m: number;
  address: string | null;
  matched_rule: string;
}

export interface FacilityCounts {
  schools: number;
  hospitals: number;
  banks: number;
  shops: number;
}

export interface ClusterInfo {
  cluster_id: number;
  centroid_lat: number;
  centroid_lon: number;
  member_count: number;
  categories: Record<string, number>;
}

export interface ClusteringSummary {
  algorithm: string;
  eps_meters: number;
  min_samples: number;
  cluster_count: number;
  clustered_poi_count: number;
  noise_poi_count: number;
  clusters: ClusterInfo[];
}

export interface MetricExplanation {
  metric: string;
  calculation: string;
  data_used: string;
  limitation: string;
}

export interface MarketAnalysisResponse {
  lat: number;
  lon: number;
  radius_m: number;
  area_sq_km: number;
  business_type: BusinessType;
  business_label: string;
  total_pois: number;
  matching_competitor_count: number;
  poi_density_per_sq_km: number;
  competitor_density_per_sq_km: number;
  category_distribution: CategoryCount[];
  competitor_distance_stats: DistanceStats;
  nearest_competitors: NearestBusinessItem[];
  nearby_facilities: FacilityCounts;
  clustering: ClusteringSummary;
  data_source: string;
  data_timestamp: string;
  cached: boolean;
  coverage_warnings: string[];
  explanations: MetricExplanation[];
}
