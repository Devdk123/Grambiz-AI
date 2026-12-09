export type PlaceCategory = "all" | "shops" | "schools" | "hospitals" | "banks";

export interface LocationCandidate {
  display_name: string;
  lat: number;
  lon: number;
  place_type: string | null;
  osm_type: string | null;
  osm_id: number | null;
  boundingbox: number[] | null;
}

export interface LocationSearchResponse {
  query: string;
  results: LocationCandidate[];
  cached: boolean;
  attribution: string;
}

export interface PlaceProperties {
  id: string;
  name: string;
  category: string;
  osm_type: string;
  osm_id: number;
  address: string | null;
  tags: Record<string, string>;
}

export interface PlaceFeature {
  type: "Feature";
  geometry: {
    type: "Point";
    coordinates: [number, number]; // [lon, lat]
  };
  properties: PlaceProperties;
}

export interface PlaceCollectionMetadata {
  lat: number;
  lon: number;
  radius_m: number;
  category: PlaceCategory;
  count: number;
  cached: boolean;
  attribution: string;
}

export interface PlaceFeatureCollection {
  type: "FeatureCollection";
  features: PlaceFeature[];
  metadata: PlaceCollectionMetadata;
}
