-- Migration 001: Enable PostGIS in extensions schema and create private grambiz schema.

BEGIN;

CREATE EXTENSION IF NOT EXISTS postgis WITH SCHEMA extensions;

CREATE SCHEMA IF NOT EXISTS grambiz;

CREATE TABLE IF NOT EXISTS grambiz.schema_migrations (
    version TEXT PRIMARY KEY,
    description TEXT NOT NULL,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

COMMIT;
