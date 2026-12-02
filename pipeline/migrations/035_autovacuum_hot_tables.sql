-- 035_autovacuum_hot_tables.sql
-- Vacuum and analyze the tables the pipeline rewrites on every run after 2% / 1% of their rows
-- change, instead of Postgres's default 20% / 10%.
--
-- WHY. On 2026-12-01 forecasts held 4,206,235 live rows and 804,620 dead (19%). Its last
-- autovacuum was on 28 November and its last autoanalyze 1 December 08:37. The default
-- autovacuum_vacuum_scale_factor waits for 20% of the table to be dead (here about 840,000 rows),
-- so the table sat just under the trigger with a fifth of it dead. That evening four Vercel builds
-- failed when the homepage's read of the next six hours of forecasts hit the API's statement
-- timeout (57014). The bigger the table grows, the longer the default waits: the threshold is a
-- share of the table, not a number of rows.
--
-- WHICH TABLES. Those the pipeline UPSERTS OVER EXISTING ROWS on every run. An upsert that hits
-- a row is an UPDATE, and each UPDATE leaves one dead row behind:
--   forecasts           every full run re-upserts every spot's forward hours (UNIQUE spot_id,
--                       valid_time, source): most of the table's recent rows, about four times a day.
--   buoy_observations   every hourly run re-upserts the last 24 hours of every buoy's readings
--                       (pipeline/forecast/buoys.py): about 23 rewrites for each new reading.
--   tide_predictions    re-upserted with each station's 7-day prediction window when written. NOTE
--                       (corrected 2026-12-02): no scheduled run writes it any more: db_import --all
--                       leaves it out and only a manual --tides-only does, so today it makes no
--                       dead rows and the setting costs nothing. It stays set for when it is written.
--   forecast_leads      the scoreboard capture (migration 030). Each full run's newer issue
--   model_at_buoys      overwrites the same (point, hour, lead day): up to three rewrites a day.
-- Left at the defaults, with the reason:
--   spots                 647 rows, all rewritten each run. The default trigger (50 rows + 20%,
--                         about 180) is crossed by every run already, and the table is tiny.
--   buoys                 about 150 rows, a snapshot: tiny.
--   nwps_cycle_reads,     insert-only (keyed on the time of the fetch): no run rewrites a row,
--   nwps_office_freshness so they make no dead rows.
--   daily_reports, accuracy_daily, cams, surf_reports, site_errors: small, or written once.
--
-- WHAT. A storage parameter on each table (no lock beyond a brief SHARE UPDATE EXCLUSIVE, no data
-- change, no rewrite): vacuum after 2% dead, analyze after 1% changed. With forecasts at about
-- 4.2 million rows that is about 84,000 dead rows, roughly a day of full runs. The thresholds
-- (autovacuum_vacuum_threshold 50, analyze 50) stay at their defaults.
--
-- Run in the Supabase SQL editor. Idempotent: running it again sets the same values. No code
-- depends on it, so its order against any merge does not matter. A manual VACUUM (ANALYZE)
-- forecasts clears today's backlog; this keeps it from building up again.
--
-- CHECK 1, right after running (five rows, each with the two settings):
--   SELECT relname, reloptions FROM pg_class
--   WHERE relname IN ('forecasts', 'buoy_observations', 'tide_predictions', 'forecast_leads',
--                     'model_at_buoys')
--     AND relkind = 'r'
--   ORDER BY relname;
--
-- CHECK 2, a day later and after a week (dead_pct should stay in single digits, last_autovacuum
-- within about the last day):
--   SELECT relname, n_live_tup, n_dead_tup,
--          round(100.0 * n_dead_tup / nullif(n_live_tup + n_dead_tup, 0), 1) AS dead_pct,
--          last_autovacuum, last_autoanalyze, autovacuum_count
--   FROM pg_stat_user_tables
--   WHERE relname IN ('forecasts', 'buoy_observations', 'tide_predictions', 'forecast_leads',
--                     'model_at_buoys')
--   ORDER BY relname;
--
-- TO UNDO (back to the defaults), for each table:
--   ALTER TABLE forecasts RESET (autovacuum_vacuum_scale_factor, autovacuum_analyze_scale_factor);

ALTER TABLE forecasts
  SET (autovacuum_vacuum_scale_factor = 0.02, autovacuum_analyze_scale_factor = 0.01);
ALTER TABLE buoy_observations
  SET (autovacuum_vacuum_scale_factor = 0.02, autovacuum_analyze_scale_factor = 0.01);
ALTER TABLE tide_predictions
  SET (autovacuum_vacuum_scale_factor = 0.02, autovacuum_analyze_scale_factor = 0.01);
ALTER TABLE forecast_leads
  SET (autovacuum_vacuum_scale_factor = 0.02, autovacuum_analyze_scale_factor = 0.01);
ALTER TABLE model_at_buoys
  SET (autovacuum_vacuum_scale_factor = 0.02, autovacuum_analyze_scale_factor = 0.01);
