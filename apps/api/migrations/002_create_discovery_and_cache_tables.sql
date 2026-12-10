-- Migration 002: Create normalized places and geospatial/geocoding cache tables.

BEGIN;

CREATE TABLE IF NOT EXISTS grambiz.places (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source TEXT NOT NULL DEFAULT 'osm',
    osm_type TEXT NOT NULL,
    osm_id BIGINT NOT NULL,
    name TEXT NOT NULL,
    category TEXT NOT NULL,
    latitude DOUBLE PRECISION NOT NULL CHECK (latitude >= -90.0 AND latitude <= 90.0),
    longitude DOUBLE PRECISION NOT NULL CHECK (longitude >= -180.0 AND longitude <= 180.0),
    location extensions.geography(Point, 4326) NOT NULL,
    tags JSONB NOT NULL DEFAULT '{}'::jsonb,
    first_seen_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_seen_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    fetched_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_places_source_osm UNIQUE (source, osm_type, osm_id)
);

CREATE INDEX IF NOT EXISTS idx_places_location_gist
    ON grambiz.places
    USING GIST (location);

CREATE INDEX IF NOT EXISTS idx_places_category
    ON grambiz.places (category);

CREATE TABLE IF NOT EXISTS grambiz.location_search_cache (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    normalized_query TEXT NOT NULL,
    result_payload JSONB NOT NULL,
    fetched_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at TIMESTAMPTZ NOT NULL,
    CONSTRAINT uq_location_search_cache_query UNIQUE (normalized_query)
);

CREATE INDEX IF NOT EXISTS idx_location_search_cache_expires_at
    ON grambiz.location_search_cache (expires_at);

CREATE TABLE IF NOT EXISTS grambiz.overpass_cache (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    cache_key TEXT NOT NULL,
    center_lat DOUBLE PRECISION NOT NULL CHECK (center_lat >= -90.0 AND center_lat <= 90.0),
    center_lon DOUBLE PRECISION NOT NULL CHECK (center_lon >= -180.0 AND center_lon <= 180.0),
    radius_m INTEGER NOT NULL CHECK (radius_m > 0 AND radius_m <= 2000),
    category TEXT NOT NULL,
    result_payload JSONB NOT NULL,
    fetched_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at TIMESTAMPTZ NOT NULL,
    CONSTRAINT uq_overpass_cache_key UNIQUE (cache_key)
);

CREATE INDEX IF NOT EXISTS idx_overpass_cache_expires_at
    ON grambiz.overpass_cache (expires_at);

COMMIT;
