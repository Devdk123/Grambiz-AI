-- Migration 005: Create least-privilege NOLOGIN group role and minimum runtime privileges.
-- Note: Login role grambiz_runtime and its credential are provisioned out-of-band (never in SQL).

BEGIN;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'grambiz_app_access') THEN
        CREATE ROLE grambiz_app_access
            NOLOGIN
            NOSUPERUSER
            NOCREATEDB
            NOCREATEROLE
            NOREPLICATION
            NOBYPASSRLS;
    END IF;
END
$$;

-- Minimum schema usage (no CREATE privileges)
GRANT USAGE ON SCHEMA grambiz TO grambiz_app_access;
GRANT USAGE ON SCHEMA extensions TO grambiz_app_access;

-- Minimum table privileges matching exact repository SQL queries
GRANT SELECT, INSERT, UPDATE ON TABLE grambiz.places TO grambiz_app_access;
GRANT SELECT, INSERT, UPDATE ON TABLE grambiz.location_search_cache TO grambiz_app_access;
GRANT SELECT, INSERT, UPDATE ON TABLE grambiz.overpass_cache TO grambiz_app_access;
GRANT SELECT, INSERT ON TABLE grambiz.market_reports TO grambiz_app_access;
GRANT SELECT, INSERT ON TABLE grambiz.market_report_places TO grambiz_app_access;

-- Minimum PostGIS function execution permissions used by grambiz.places upserts
GRANT EXECUTE ON FUNCTION extensions.st_makepoint(double precision, double precision) TO grambiz_app_access;
GRANT EXECUTE ON FUNCTION extensions.st_setsrid(extensions.geometry, integer) TO grambiz_app_access;

INSERT INTO grambiz.schema_migrations (version, description)
VALUES (
    '005',
    'Create least-privilege grambiz_app_access role and minimum runtime grants'
)
ON CONFLICT (version) DO NOTHING;

COMMIT;
