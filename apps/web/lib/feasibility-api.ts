import type {
  FeasibilityRequest,
  FeasibilityResponse,
} from "./feasibility-types";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";

export async function calculateFeasibility(
  payload: FeasibilityRequest,
  signal?: AbortSignal,
): Promise<FeasibilityResponse> {
  const response = await fetch(`${API_BASE_URL}/api/v1/feasibility/calculate`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(payload),
    signal,
    cache: "no-store",
  });

  if (!response.ok) {
    let message = `Feasibility calculation failed (HTTP ${response.status}).`;
    try {
      const data = (await response.json()) as { detail?: string };
      if (typeof data.detail === "string" && data.detail.trim()) {
        message = data.detail;
      }
    } catch {
      // Ignore JSON parse errors on non-JSON responses.
    }
    throw new Error(message);
  }

  return (await response.json()) as FeasibilityResponse;
}
