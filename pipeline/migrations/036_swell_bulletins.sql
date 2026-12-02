-- 036_swell_bulletins.sql
-- swell_bulletins: the facts behind the homepage's "This week's swell" box and the outlook at the
-- top of each region page, one row per scope, rewritten by every full pipeline run.
--
-- WHY A TABLE. The bulletins summarise five days of every spot's hourly forecast. Working that
-- out on the site would mean reading about 77,000 forecast rows on every homepage and region
-- page render; the pipeline already holds them all in memory after rating them. So
-- pipeline/swell_bulletin.py works out the facts once per run and the pages read one small row.
--
-- WHAT A ROW HOLDS. scope: 'zone:<key>' for the ten daily-report zones (pipeline/daily_report.py
-- REGIONS: 'zone:hawaii', 'zone:socal', ...) or 'state:<State>' for each state's region page
-- ('state:New Jersey'). payload: FACTS ONLY, never sentences: for each of the next five local
-- days, the best daylight hour across the scope's spots (stars, surf height, its basis, morning
-- or afternoon, the shown swell train), the spots reaching it, and how many spots were rated.
-- The site words it with fixed templates (frontend/lib/swellBulletin.ts). Spot descriptions do
-- not read this table.
--
-- WRITTEN BY pipeline/swell_bulletin.py, after db_import in every full run (upsert on scope).
-- Until this is applied that step logs a warning and writes nothing, and the pages show no
-- bulletin. Read by the site with the service key; row level security is on with no policy, so
-- the public (anon) key reads nothing.
--
-- Run in the Supabase SQL editor before merging the code. Idempotent.
--
-- CHECK 1, right after running (one row: 3 columns, RLS on):
--   SELECT c.relname, count(a.attname) AS columns, c.relrowsecurity AS rls
--   FROM pg_class c JOIN pg_attribute a ON a.attrelid = c.oid AND a.attnum > 0 AND NOT a.attisdropped
--   WHERE c.relname = 'swell_bulletins' AND c.relkind = 'r'
--   GROUP BY c.relname, c.relrowsecurity;
--
-- CHECK 2, after the first full run that follows the merge (10 zone rows and one per state, all
-- written by that run):
--   SELECT split_part(scope, ':', 1) AS kind, count(*) AS rows, min(generated_at) AS oldest,
--          max(generated_at) AS newest
--   FROM swell_bulletins GROUP BY 1 ORDER BY 1;

CREATE TABLE IF NOT EXISTS swell_bulletins (
  scope        TEXT        PRIMARY KEY CHECK (scope ~ '^(zone|state):.+$'),
  generated_at TIMESTAMPTZ NOT NULL,
  payload      JSONB       NOT NULL CHECK (jsonb_typeof(payload) = 'object')
);

ALTER TABLE swell_bulletins ENABLE ROW LEVEL SECURITY;

COMMENT ON TABLE swell_bulletins IS
  'Facts behind the homepage swell box and region outlooks (pipeline/swell_bulletin.py); worded on the site by frontend/lib/swellBulletin.ts. One row per zone or state, rewritten each full run.';
