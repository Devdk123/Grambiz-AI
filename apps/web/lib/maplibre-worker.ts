import { getWorkerUrl, setWorkerUrl } from "maplibre-gl";

export const MAPLIBRE_WORKER_URL = "/maplibre/maplibre-gl-worker.mjs";

let workerConfigured = false;

/**
 * Configure MapLibre GL JS v6 to load its module Web Worker from the same origin.
 * Safe to call multiple times; runs only in the browser.
 */
export function ensureMapLibreWorker(): void {
  if (typeof window === "undefined" || workerConfigured) {
    return;
  }

  if (getWorkerUrl() !== MAPLIBRE_WORKER_URL) {
    setWorkerUrl(MAPLIBRE_WORKER_URL);
  }
  workerConfigured = true;
}
