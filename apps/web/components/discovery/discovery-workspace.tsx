"use client";

import { FormEvent, useState } from "react";

import { DiscoveryMap } from "@/components/discovery/discovery-map";
import { MarketIntelligencePanel } from "@/components/discovery/market-intelligence-panel";
import { fetchNearbyPlaces, searchLocations } from "@/lib/discovery-api";
import type {
  LocationCandidate,
  PlaceCategory,
  PlaceFeature,
} from "@/lib/discovery-types";
import { analyzeMarket } from "@/lib/market-api";
import {
  BUSINESS_TYPE_OPTIONS,
  type BusinessType,
  type MarketAnalysisResponse,
} from "@/lib/market-types";

const CATEGORY_OPTIONS: { value: PlaceCategory; label: string }[] = [
  { value: "all", label: "All" },
  { value: "shops", label: "Shops" },
  { value: "schools", label: "Schools" },
  { value: "hospitals", label: "Hospitals" },
  { value: "banks", label: "Banks" },
];

const RADIUS_OPTIONS: { value: 1000 | 2000; label: string }[] = [
  { value: 1000, label: "1 km" },
  { value: 2000, label: "2 km" },
];

const QUICK_TOWNS = ["Barabanki", "Nashik", "Madurai"];

export function DiscoveryWorkspace() {
  const [query, setQuery] = useState("");
  const [businessType, setBusinessType] =
    useState<BusinessType>("computer_centre");
  const [candidates, setCandidates] = useState<LocationCandidate[]>([]);
  const [selectedLocation, setSelectedLocation] =
    useState<LocationCandidate | null>(null);
  const [radiusM, setRadiusM] = useState<1000 | 2000>(1000);
  const [category, setCategory] = useState<PlaceCategory>("all");

  const [places, setPlaces] = useState<PlaceFeature[]>([]);
  const [selectedPlaceId, setSelectedPlaceId] = useState<string | null>(null);
  const [cachedResponse, setCachedResponse] = useState(false);

  const [marketAnalysis, setMarketAnalysis] =
    useState<MarketAnalysisResponse | null>(null);
  const [loadingMarket, setLoadingMarket] = useState(false);
  const [marketError, setMarketError] = useState<string | null>(null);

  const [searchingLocation, setSearchingLocation] = useState(false);
  const [loadingPlaces, setLoadingPlaces] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [hasSearched, setHasSearched] = useState(false);

  async function runMarketAnalysis(
    location: LocationCandidate,
    nextRadius: 1000 | 2000,
    nextBusinessType: BusinessType,
  ) {
    setLoadingMarket(true);
    setMarketError(null);

    try {
      const analysis = await analyzeMarket({
        lat: location.lat,
        lon: location.lon,
        radiusM: nextRadius,
        businessType: nextBusinessType,
      });
      setMarketAnalysis(analysis);
    } catch (err) {
      setMarketAnalysis(null);
      setMarketError(
        err instanceof Error ? err.message : "Unable to analyze market.",
      );
    } finally {
      setLoadingMarket(false);
    }
  }

  async function loadPlacesAndMarket(
    location: LocationCandidate,
    nextRadius: 1000 | 2000,
    nextCategory: PlaceCategory,
    nextBusinessType: BusinessType,
  ) {
    setLoadingPlaces(true);
    setErrorMessage(null);
    setSelectedPlaceId(null);

    try {
      const collection = await fetchNearbyPlaces({
        lat: location.lat,
        lon: location.lon,
        radiusM: nextRadius,
        category: nextCategory,
      });
      setPlaces(collection.features);
      setCachedResponse(collection.metadata.cached);
      setLoadingPlaces(false);

      // Run market analysis sequentially so Overpass cache is reused without parallel queries.
      await runMarketAnalysis(location, nextRadius, nextBusinessType);
    } catch (err) {
      setPlaces([]);
      setMarketAnalysis(null);
      setErrorMessage(
        err instanceof Error
          ? err.message
          : "Unable to load nearby businesses.",
      );
      setLoadingPlaces(false);
    }
  }

  async function executeLocationSearch(searchText: string) {
    const trimmed = searchText.trim();
    if (trimmed.length < 2) {
      setErrorMessage("Please enter at least 2 characters for a town or area.");
      return;
    }

    setSearchingLocation(true);
    setErrorMessage(null);
    setMarketError(null);
    setHasSearched(true);
    setSelectedPlaceId(null);

    try {
      const response = await searchLocations(trimmed);
      setCandidates(response.results);

      if (response.results.length === 0) {
        setSelectedLocation(null);
        setPlaces([]);
        setMarketAnalysis(null);
        return;
      }

      const primary = response.results[0];
      setSelectedLocation(primary);
      setSearchingLocation(false);
      await loadPlacesAndMarket(primary, radiusM, category, businessType);
    } catch (err) {
      setCandidates([]);
      setSelectedLocation(null);
      setPlaces([]);
      setMarketAnalysis(null);
      setErrorMessage(
        err instanceof Error ? err.message : "Location search failed.",
      );
    } finally {
      setSearchingLocation(false);
    }
  }

  async function handleSearchSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    await executeLocationSearch(query);
  }

  function handleQuickTown(town: string) {
    setQuery(town);
    void executeLocationSearch(town);
  }

  function handleClearSearch() {
    setQuery("");
    setCandidates([]);
    setSelectedLocation(null);
    setPlaces([]);
    setMarketAnalysis(null);
    setSelectedPlaceId(null);
    setErrorMessage(null);
    setMarketError(null);
    setHasSearched(false);
  }

  function handleSelectCandidate(candidate: LocationCandidate) {
    setSelectedLocation(candidate);
    void loadPlacesAndMarket(candidate, radiusM, category, businessType);
  }

  function handleRadiusChange(nextRadius: 1000 | 2000) {
    setRadiusM(nextRadius);
    if (selectedLocation) {
      void loadPlacesAndMarket(
        selectedLocation,
        nextRadius,
        category,
        businessType,
      );
    }
  }

  function handleCategoryChange(nextCategory: PlaceCategory) {
    setCategory(nextCategory);
    if (selectedLocation) {
      void loadPlacesAndMarket(
        selectedLocation,
        radiusM,
        nextCategory,
        businessType,
      );
    }
  }

  function handleBusinessTypeChange(nextType: BusinessType) {
    setBusinessType(nextType);
    if (selectedLocation) {
      void runMarketAnalysis(selectedLocation, radiusM, nextType);
    }
  }

  const isBusy = searchingLocation || loadingPlaces || loadingMarket;

  return (
    <div className="space-y-6">
      <section
        aria-labelledby="discovery-heading"
        className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900 sm:p-6"
      >
        <div className="flex flex-col gap-2 border-b border-slate-200 pb-4 dark:border-slate-800 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h2
              id="discovery-heading"
              className="text-lg font-semibold tracking-tight"
            >
              Hyperlocal Business Discovery
            </h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Search any Indian town, block, or pin code to inspect nearby
              OpenStreetMap businesses and run market intelligence.
            </p>
          </div>
          {selectedLocation && (
            <span className="inline-flex items-center rounded-full bg-emerald-50 px-2.5 py-1 text-xs font-medium text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300">
              {places.length} places · {radiusM / 1000} km
              {cachedResponse ? " (cached)" : ""}
            </span>
          )}
        </div>

        {/* Explicit Search Form & Business Profile */}
        <div className="mt-4 space-y-3">
          <form
            onSubmit={handleSearchSubmit}
            className="flex flex-col gap-2 sm:flex-row"
          >
            <label htmlFor="location-search-input" className="sr-only">
              Search town, village, or district
            </label>
            <div className="relative flex-1">
              <input
                id="location-search-input"
                type="text"
                autoComplete="off"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Enter town, block, or district (e.g. Barabanki, Nashik, Madurai)"
                className="w-full rounded-xl border border-slate-300 bg-white py-2.5 pl-3.5 pr-16 text-sm text-slate-900 placeholder:text-slate-400 focus:border-emerald-600 focus:outline-none focus:ring-2 focus:ring-emerald-600/20 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
              />
              {query && (
                <button
                  type="button"
                  onClick={handleClearSearch}
                  disabled={isBusy}
                  className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded-md px-2 py-0.5 text-xs font-medium text-slate-500 hover:bg-slate-100 hover:text-slate-800 dark:text-slate-400 dark:hover:bg-slate-800"
                >
                  Clear
                </button>
              )}
            </div>
            <label htmlFor="business-type-select" className="sr-only">
              Business type to evaluate
            </label>
            <select
              id="business-type-select"
              value={businessType}
              onChange={(e) =>
                handleBusinessTypeChange(e.target.value as BusinessType)
              }
              disabled={isBusy}
              className="rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm text-slate-900 focus:border-emerald-600 focus:outline-none focus:ring-2 focus:ring-emerald-600/20 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
            >
              {BUSINESS_TYPE_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
            <button
              type="submit"
              disabled={isBusy}
              className="inline-flex items-center justify-center rounded-xl bg-emerald-600 px-5 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-emerald-700 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {searchingLocation ? "Searching..." : "Search"}
            </button>
          </form>

          <div className="flex flex-wrap items-center gap-2 text-xs">
            <span className="font-medium text-slate-500 dark:text-slate-400">
              Quick search:
            </span>
            {QUICK_TOWNS.map((town) => (
              <button
                key={town}
                type="button"
                disabled={isBusy}
                onClick={() => handleQuickTown(town)}
                className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-0.5 font-medium text-slate-700 transition hover:border-emerald-300 hover:bg-emerald-50 hover:text-emerald-800 disabled:opacity-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300"
              >
                {town}
              </button>
            ))}
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3">
            {/* Category Filters */}
            <div
              role="group"
              aria-label="Business category filters"
              className="flex flex-wrap gap-1.5"
            >
              {CATEGORY_OPTIONS.map((option) => (
                <button
                  key={option.value}
                  type="button"
                  onClick={() => handleCategoryChange(option.value)}
                  disabled={isBusy}
                  className={`rounded-full px-3 py-1 text-xs font-medium transition ${
                    category === option.value
                      ? "bg-slate-900 text-white dark:bg-slate-100 dark:text-slate-900"
                      : "border border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300 dark:hover:bg-slate-700"
                  }`}
                >
                  {option.label}
                </button>
              ))}
            </div>

            {/* Radius Options */}
            <div
              role="group"
              aria-label="Search radius"
              className="flex items-center gap-1.5"
            >
              <span className="text-xs font-medium text-slate-500 dark:text-slate-400">
                Radius:
              </span>
              {RADIUS_OPTIONS.map((option) => (
                <button
                  key={option.value}
                  type="button"
                  onClick={() => handleRadiusChange(option.value)}
                  disabled={isBusy}
                  className={`rounded-lg px-2.5 py-1 text-xs font-medium transition ${
                    radiusM === option.value
                      ? "bg-emerald-600 text-white"
                      : "border border-slate-200 bg-white text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300"
                  }`}
                >
                  {option.label}
                </button>
              ))}
            </div>
          </div>

          {/* Multiple Location Matches Selector */}
          {candidates.length > 1 && (
            <div className="flex flex-wrap items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 p-2.5 text-xs dark:border-slate-800 dark:bg-slate-950/60">
              <span className="font-medium text-slate-600 dark:text-slate-400">
                Matches:
              </span>
              {candidates.map((candidate) => {
                const isCurrent =
                  selectedLocation?.lat === candidate.lat &&
                  selectedLocation?.lon === candidate.lon;
                return (
                  <button
                    key={`${candidate.lat}-${candidate.lon}-${candidate.display_name}`}
                    type="button"
                    onClick={() => handleSelectCandidate(candidate)}
                    className={`max-w-xs truncate rounded-md px-2.5 py-1 text-left transition ${
                      isCurrent
                        ? "bg-emerald-600 text-white"
                        : "bg-white text-slate-700 hover:bg-slate-100 dark:bg-slate-800 dark:text-slate-200"
                    }`}
                    title={candidate.display_name}
                  >
                    {candidate.display_name}
                  </button>
                );
              })}
            </div>
          )}

          {/* Error Banner */}
          {errorMessage && (
            <div
              role="alert"
              className="rounded-lg border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs font-medium text-rose-700 dark:border-rose-900/60 dark:bg-rose-950/50 dark:text-rose-300"
            >
              {errorMessage}
            </div>
          )}
        </div>

        {/* Results Sidebar + Interactive Map */}
        <div className="mt-5 grid grid-cols-1 gap-4 lg:grid-cols-12">
          {/* Discovered Businesses List */}
          <div className="flex h-[420px] flex-col rounded-xl border border-slate-200 bg-slate-50/70 dark:border-slate-800 dark:bg-slate-950/40 lg:col-span-4 lg:h-[540px]">
            <div className="border-b border-slate-200 px-3.5 py-2.5 dark:border-slate-800">
              <p className="text-xs font-semibold uppercase tracking-wide text-slate-600 dark:text-slate-300">
                Discovered Places
              </p>
            </div>

            <div className="flex-1 overflow-y-auto p-2.5">
              {searchingLocation || loadingPlaces ? (
                <div className="flex h-full items-center justify-center text-xs text-slate-500 dark:text-slate-400">
                  {searchingLocation
                    ? "Searching location..."
                    : "Loading nearby OpenStreetMap places..."}
                </div>
              ) : !hasSearched ? (
                <div className="flex h-full items-center justify-center px-4 text-center text-xs leading-5 text-slate-500 dark:text-slate-400">
                  Enter a town or district above and click Search to discover
                  nearby businesses.
                </div>
              ) : !selectedLocation ? (
                <div className="flex h-full items-center justify-center px-4 text-center text-xs leading-5 text-slate-500 dark:text-slate-400">
                  No matching locations found. Try a nearby town or district
                  name.
                </div>
              ) : places.length === 0 ? (
                <div className="flex h-full items-center justify-center px-4 text-center text-xs leading-5 text-slate-500 dark:text-slate-400">
                  No OpenStreetMap places found within {radiusM / 1000} km for
                  this filter. Try expanding to 2 km or selecting All.
                </div>
              ) : (
                <ul className="space-y-2">
                  {places.map((place) => {
                    const isSelected = place.properties.id === selectedPlaceId;
                    return (
                      <li key={place.properties.id}>
                        <button
                          type="button"
                          onClick={() => setSelectedPlaceId(place.properties.id)}
                          className={`w-full rounded-lg border p-3 text-left transition ${
                            isSelected
                              ? "border-emerald-600 bg-emerald-50/80 dark:border-emerald-500 dark:bg-emerald-950/40"
                              : "border-slate-200 bg-white hover:border-slate-300 dark:border-slate-800 dark:bg-slate-900 dark:hover:border-slate-700"
                          }`}
                        >
                          <div className="flex items-start justify-between gap-2">
                            <span className="text-sm font-medium text-slate-900 dark:text-slate-100">
                              {place.properties.name}
                            </span>
                            <span className="shrink-0 rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-semibold uppercase text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                              {place.properties.category}
                            </span>
                          </div>
                          {place.properties.address && (
                            <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
                              {place.properties.address}
                            </p>
                          )}
                        </button>
                      </li>
                    );
                  })}
                </ul>
              )}
            </div>

            <div className="border-t border-slate-200 px-3.5 py-2 text-[11px] text-slate-500 dark:border-slate-800 dark:text-slate-400">
              Source: OpenStreetMap community data
            </div>
          </div>

          {/* MapLibre Map */}
          <div className="lg:col-span-8">
            <DiscoveryMap
              selectedLocation={selectedLocation}
              radiusM={radiusM}
              places={places}
              clusters={marketAnalysis?.clustering.clusters ?? []}
              selectedPlaceId={selectedPlaceId}
              onSelectPlace={(place) => setSelectedPlaceId(place.properties.id)}
            />
          </div>
        </div>
      </section>

      <div id="market-intel" className="scroll-mt-20">
        <MarketIntelligencePanel
          analysis={marketAnalysis}
          locationName={selectedLocation?.display_name}
          loading={loadingMarket}
          error={marketError}
          hasSearched={hasSearched}
          onSelectPlaceId={(id) => setSelectedPlaceId(id)}
        />
      </div>
    </div>
  );
}
