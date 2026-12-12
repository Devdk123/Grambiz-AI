-- Migration 004: Add nullable user_id ownership column and indexes to grambiz.market_reports.

BEGIN;

ALTER TABLE grambiz.market_reports
    ADD COLUMN IF NOT EXISTS user_id UUID REFERENCES auth.users(id) ON DELETE CASCADE;

CREATE INDEX IF NOT EXISTS idx_market_reports_user_created_id_desc
    ON grambiz.market_reports (user_id, created_at DESC, id DESC);

CREATE INDEX IF NOT EXISTS idx_market_reports_user_type_created_desc
    ON grambiz.market_reports (user_id, business_type, created_at DESC);

COMMIT;
