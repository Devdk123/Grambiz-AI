-- Migration 006: Enable defense-in-depth Row-Level Security (RLS) on user-owned market report tables.

BEGIN;

ALTER TABLE grambiz.market_reports ENABLE ROW LEVEL SECURITY;
ALTER TABLE grambiz.market_report_places ENABLE ROW LEVEL SECURITY;

-- grambiz.market_reports policies for grambiz_runtime (SELECT and INSERT only)
CREATE POLICY market_reports_select_own
    ON grambiz.market_reports
    FOR SELECT
    TO grambiz_runtime
    USING (
        user_id = NULLIF(current_setting('grambiz.user_id', true), '')::uuid
    );

CREATE POLICY market_reports_insert_own
    ON grambiz.market_reports
    FOR INSERT
    TO grambiz_runtime
    WITH CHECK (
        user_id = NULLIF(current_setting('grambiz.user_id', true), '')::uuid
    );

-- grambiz.market_report_places policies for grambiz_runtime (SELECT and INSERT only)
CREATE POLICY market_report_places_select_own
    ON grambiz.market_report_places
    FOR SELECT
    TO grambiz_runtime
    USING (
        EXISTS (
            SELECT 1
            FROM grambiz.market_reports mr
            WHERE mr.id = market_report_places.report_id
              AND mr.user_id = NULLIF(current_setting('grambiz.user_id', true), '')::uuid
        )
    );

CREATE POLICY market_report_places_insert_own
    ON grambiz.market_report_places
    FOR INSERT
    TO grambiz_runtime
    WITH CHECK (
        EXISTS (
            SELECT 1
            FROM grambiz.market_reports mr
            WHERE mr.id = market_report_places.report_id
              AND mr.user_id = NULLIF(current_setting('grambiz.user_id', true), '')::uuid
        )
    );

INSERT INTO grambiz.schema_migrations (version, description)
VALUES (
    '006',
    'Enable RLS and grambiz_runtime policies on market_reports and market_report_places'
)
ON CONFLICT (version) DO NOTHING;

COMMIT;
