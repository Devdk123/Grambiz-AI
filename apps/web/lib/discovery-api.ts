import type {
  LocationSearchResponse,
  PlaceCategory,
  PlaceFeatureCollection,
} from "./discovery-types";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";

async function extractErrorMessage(
  response: Response,
  fallback: string,
): Promise<string> {
  try {
    const data = (await response.json()) as { detail?: string };
    if (typeof data.detail === "string" && data.detail.trim()) {
      return data.detail;
    }
  } catch {
    // Ignore JSON parse errors on non-JSON error responses.
  }
  return fallback;
}

export async function searchLocations(
  query: string,
  signal?: AbortSignal,
): Promise<LocationSearchResponse> {
  const params = new URLSearchParams({ q: query });
  const response = await fetch(
    `${API_BASE_URL}/api/v1/locations/search?${params.toString()}`,
    {
      method: "GET",
      signal,
      cache: "no-store",
    },
  );

  if (!response.ok) {
    throw new Error(
      await extractErrorMessage(
        response,
        `Location search failed (HTTP ${response.status}).`,
      ),
    );
  }

  return (await response.json()) as LocationSearchResponse;
}

export async function fetchNearbyPlaces(
  args: {
    lat: number;
    lon: number;
    radiusM: 1000 | 2000;
    category: PlaceCategory;
  },
  signal?: AbortSignal,
): Promise<PlaceFeatureCollection> {
  const params = new URLSearchParams({
    lat: String(args.lat),
    lon: String(args.lon),
    radius_m: String(args.radiusM),
    category: args.category,
  });

  const response = await fetch(
    `${API_BASE_URL}/api/v1/places/nearby?${params.toString()}`,
    {
      method: "GET",
      signal,
      cache: "no-store",
    },
  );

  if (!response.ok) {
    throw new Error(
      await extractErrorMessage(
        response,
        `Nearby business lookup failed (HTTP ${response.status}).`,
      ),
    );
  }

  return (await response.json()) as PlaceFeatureCollection;
}
