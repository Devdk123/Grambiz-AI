"use client";

import { useEffect, useRef } from "react";
import {
  AttributionControl,
  Map as MapLibreMap,
  Marker,
  NavigationControl,
  Popup,
} from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";

import type { LocationCandidate, PlaceFeature } from "@/lib/discovery-types";
import { ensureMapLibreWorker } from "@/lib/maplibre-worker";
import type { ClusterInfo } from "@/lib/market-types";

const INDIA_CENTER: [number, number] = [78.9629, 20.5937];
const INDIA_ZOOM = 4.3;
const MAP_STYLE_URL = "https://tiles.openfreemap.org/styles/liberty";

const CATEGORY_COLORS: Record<string, string> = {
  shops: "#059669",
  schools: "#2563eb",
  hospitals: "#dc2626",
  banks: "#d97706",
  other: "#475569",
};

interface DiscoveryMapProps {
  selectedLocation: LocationCandidate | null;
  radiusM: 1000 | 2000;
  places: PlaceFeature[];
  clusters?: ClusterInfo[];
  selectedPlaceId: string | null;
  onSelectPlace: (place: PlaceFeature) => void;
}

export function DiscoveryMap({
  selectedLocation,
  radiusM,
  places,
  clusters = [],
  selectedPlaceId,
  onSelectPlace,
}: DiscoveryMapProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<MapLibreMap | null>(null);
  const centerMarkerRef = useRef<Marker | null>(null);
  const placeMarkersRef = useRef<Map<string, Marker>>(new Map());
  const clusterMarkersRef = useRef<Marker[]>([]);
  const onSelectPlaceRef = useRef(onSelectPlace);

  useEffect(() => {
    onSelectPlaceRef.current = onSelectPlace;
  }, [onSelectPlace]);

  // Initialize MapLibre once on mount.
  useEffect(() => {
    if (!containerRef.current || mapRef.current) {
      return;
    }

    ensureMapLibreWorker();

    const map = new MapLibreMap({
      container: containerRef.current,
      style: MAP_STYLE_URL,
      center: INDIA_CENTER,
      zoom: INDIA_ZOOM,
      attributionControl: false,
    });

    map.addControl(
      new AttributionControl({
        compact: false,
        customAttribution: "© OpenStreetMap contributors",
      }),
      "bottom-right",
    );
    map.addControl(new NavigationControl(), "top-right");

    mapRef.current = map;

    const markersMap = placeMarkersRef.current;

    return () => {
      centerMarkerRef.current?.remove();
      centerMarkerRef.current = null;
      markersMap.forEach((marker) => marker.remove());
      markersMap.clear();
      clusterMarkersRef.current.forEach((marker) => marker.remove());
      clusterMarkersRef.current = [];
      map.remove();
      mapRef.current = null;
    };
  }, []);

  // Move map to selected location and update search-center marker.
  useEffect(() => {
    const map = mapRef.current;
    if (!map) {
      return;
    }

    centerMarkerRef.current?.remove();
    centerMarkerRef.current = null;

    if (!selectedLocation) {
      return;
    }

    const el = document.createElement("div");
    el.className =
      "h-4 w-4 rounded-full border-2 border-white bg-slate-900 shadow-md ring-4 ring-emerald-500/40";
    el.title = selectedLocation.display_name;

    centerMarkerRef.current = new Marker({ element: el })
      .setLngLat([selectedLocation.lon, selectedLocation.lat])
      .addTo(map);

    map.flyTo({
      center: [selectedLocation.lon, selectedLocation.lat],
      zoom: radiusM >= 2000 ? 13.5 : 14.5,
      essential: true,
    });
  }, [selectedLocation, radiusM]);

  // Render business markers whenever discovered places or selection changes.
  useEffect(() => {
    const map = mapRef.current;
    if (!map) {
      return;
    }

    placeMarkersRef.current.forEach((marker) => marker.remove());
    placeMarkersRef.current.clear();

    for (const place of places) {
      const [lon, lat] = place.geometry.coordinates;
      const isSelected = place.properties.id === selectedPlaceId;
      const color = CATEGORY_COLORS[place.properties.category] ?? "#475569";

      const el = document.createElement("button");
      el.type = "button";
      el.setAttribute("aria-label", place.properties.name);
      el.style.backgroundColor = color;
      el.className = isSelected
        ? "h-5 w-5 cursor-pointer rounded-full border-2 border-white shadow-lg ring-4 ring-slate-900/35 transition-transform scale-125"
        : "h-3.5 w-3.5 cursor-pointer rounded-full border-2 border-white shadow transition-transform hover:scale-125";

      el.addEventListener("click", () => {
        onSelectPlaceRef.current(place);
      });

      const popup = new Popup({ offset: 14, closeButton: false }).setText(
        `${place.properties.name} (${place.properties.category})`,
      );

      const marker = new Marker({ element: el })
        .setLngLat([lon, lat])
        .setPopup(popup)
        .addTo(map);

      if (isSelected) {
        marker.togglePopup();
      }

      placeMarkersRef.current.set(place.properties.id, marker);
    }
  }, [places, selectedPlaceId]);

  // Render DBSCAN cluster centroids when available.
  useEffect(() => {
    const map = mapRef.current;
    if (!map) {
      return;
    }

    clusterMarkersRef.current.forEach((marker) => marker.remove());
    clusterMarkersRef.current = [];

    for (const cluster of clusters) {
      const el = document.createElement("div");
      el.className =
        "flex h-7 w-7 items-center justify-center rounded-full border-2 border-white bg-indigo-600 text-[11px] font-bold text-white shadow-md ring-4 ring-indigo-500/25";
      el.textContent = String(cluster.member_count);
      el.title = `Cluster #${cluster.cluster_id + 1}: ${cluster.member_count} POIs`;

      const summary = Object.entries(cluster.categories)
        .map(([cat, count]) => `${cat}: ${count}`)
        .join(", ");
      const popup = new Popup({ offset: 14, closeButton: false }).setText(
        `Cluster #${cluster.cluster_id + 1} (${cluster.member_count} POIs) — ${summary}`,
      );

      const marker = new Marker({ element: el })
        .setLngLat([cluster.centroid_lon, cluster.centroid_lat])
        .setPopup(popup)
        .addTo(map);

      clusterMarkersRef.current.push(marker);
    }
  }, [clusters]);

  // Focus map on the selected business when clicked from the list or marker.
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !selectedPlaceId) {
      return;
    }

    const match = places.find((item) => item.properties.id === selectedPlaceId);
    if (!match) {
      return;
    }

    map.flyTo({
      center: match.geometry.coordinates,
      zoom: 16,
      essential: true,
    });
  }, [places, selectedPlaceId]);

  return (
    <div className="relative h-[420px] w-full overflow-hidden rounded-xl border border-slate-200 bg-slate-100 shadow-xs dark:border-slate-800 dark:bg-slate-900 lg:h-[540px]">
      <div ref={containerRef} className="h-full w-full" />
      <div className="pointer-events-none absolute left-3 top-3 rounded-lg border border-slate-200/80 bg-white/95 px-2.5 py-1 text-[11px] font-medium text-slate-700 shadow-xs backdrop-blur dark:border-slate-700 dark:bg-slate-900/95 dark:text-slate-200">
        OpenStreetMap community data · © OpenStreetMap contributors
      </div>
      <div
        aria-label="Map marker legend"
        className="pointer-events-none absolute bottom-3 left-3 flex flex-wrap items-center gap-2.5 rounded-lg border border-slate-200/80 bg-white/95 px-2.5 py-1.5 text-[11px] font-medium text-slate-700 shadow-xs backdrop-blur dark:border-slate-700 dark:bg-slate-900/95 dark:text-slate-200"
      >
        <span className="inline-flex items-center gap-1">
          <span className="h-2.5 w-2.5 rounded-full bg-emerald-600" />
          Shops
        </span>
        <span className="inline-flex items-center gap-1">
          <span className="h-2.5 w-2.5 rounded-full bg-blue-600" />
          Schools
        </span>
        <span className="inline-flex items-center gap-1">
          <span className="h-2.5 w-2.5 rounded-full bg-red-600" />
          Hospitals
        </span>
        <span className="inline-flex items-center gap-1">
          <span className="h-2.5 w-2.5 rounded-full bg-amber-600" />
          Banks
        </span>
        <span className="inline-flex items-center gap-1">
          <span className="h-2.5 w-2.5 rounded-full bg-indigo-600" />
          Cluster
        </span>
      </div>
    </div>
  );
}
