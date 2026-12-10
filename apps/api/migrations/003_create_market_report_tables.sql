-- Migration 003: Create market analysis reports and report-to-place junction tables.

BEGIN;

CREATE TABLE IF NOT EXISTS grambiz.market_reports (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    searched_location TEXT,
    latitude DOUBLE PRECISION NOT NULL CHECK (latitude >= -90.0 AND latitude <= 90.0),
    longitude DOUBLE PRECISION NOT NULL CHECK (longitude >= -180.0 AND longitude <= 180.0),
    business_type TEXT NOT NULL,
    radius_meters INTEGER NOT NULL CHECK (radius_meters > 0 AND radius_meters <= 2000),
    metrics JSONB NOT NULL,
    coverage_warnings JSONB NOT NULL,
    source_timestamp TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_market_reports_created_at_desc
    ON grambiz.market_reports (created_at DESC);

CREATE INDEX IF NOT EXISTS idx_market_reports_business_type_created_at_desc
    ON grambiz.market_reports (business_type, created_at DESC);

CREATE TABLE IF NOT EXISTS grambiz.market_report_places (
    report_id UUID NOT NULL REFERENCES grambiz.market_reports(id) ON DELETE CASCADE,
    place_id UUID NOT NULL REFERENCES grambiz.places(id) ON DELETE CASCADE,
    relationship_type TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT pk_market_report_places PRIMARY KEY (report_id, place_id, relationship_type)
);

CREATE INDEX IF NOT EXISTS idx_market_report_places_place_id
    ON grambiz.market_report_places (place_id);

COMMIT;
