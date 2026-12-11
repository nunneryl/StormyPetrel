-- 037_cam_checks.sql
-- What the daily cam check saw: per cam, the last check's result, the run of hard failures, and
-- when the cam was last seen working.
--
-- WHY. Every cam is a link to its owner's page (since 2026-12-08). A page that has gone away
-- should say so on the spot page ("Offline right now", "last seen working <date>") rather than
-- the cam vanish, and /cams should say how many are live. The daily check
-- (pipeline/check_cam_links.py, .github/workflows/cams-check.yml) loads each cam's page once a
-- day at 18:00 UTC (daylight on every US coast, Hawaii included) and writes these columns.
-- Nothing else writes them.
--
-- THE RULES (Lukas, 2026-12-09, with a reset connection moved from failed to unknown the same
-- day), which the check applies and these columns record:
--   ok       a clean answer: the page loaded (2xx after redirects); for a YouTube cam, oEmbed
--            says the video exists and its watch page says it is live now.
--   failed   a HARD failure only: 404 or 410, a DNS failure, a refused connection; or a
--            YouTube stream that has ended (oEmbed says the video exists, the watch page reads
--            cleanly as not live, no rate limit), check_detail 'youtube not live'.
--   unknown  anything that says nothing about the cam: a bot block or rate limit (403 from
--            Cloudflare, 429, 511, a "Verifying…" or "Attention Required" page), a reset
--            connection (sites often reset bots), a timeout, a 5xx, or a YouTube watch page the
--            runner was rate-limited on.
--   A cam is DOWN (cams.is_down) after 2 hard failures with no ok between: fail_streak >= 2.
--   Only a hard failure adds to fail_streak, and only an "ok" check resets it to 0 (and
--   failing_since to NULL). An "unknown" check leaves fail_streak and failing_since as they
--   were: it neither adds to the run nor breaks it, so fail, unknown, fail is down. Bot blocks,
--   rate limits and reset connections alone can never make a cam show "Offline right now".
--
-- COLUMNS (all on cams; every existing row starts unchecked: check_state NULL, fail_streak 0):
--   check_state    'ok' | 'unknown' | 'failed', the last check's result; NULL until checked.
--   check_detail   what the last check saw, for people: '200', '404', 'dns', '403 cloudflare',
--                  'youtube 429', 'youtube not live', ...
--   fail_streak    hard failures since the last ok check ("unknown" checks neither add nor reset).
--   failing_since  when the first of those hard failures was; NULL when fail_streak = 0.
--   last_ok_at     the last check that came back ok; NULL if none has.
--   is_down        generated: fail_streak >= 2. The spot page's offline state, the weekly
--                  report's "cams down 14+ days" (is_down and failing_since 14 days back or more)
--                  and /cams's count all read it, so the rule lives in one place.
-- cams.last_checked_at (migration 007) is when the last check ran; the check writes it too.
-- cams.status is left alone: a down cam stays 'active' and stays on its spot page.
--
-- Run in the Supabase SQL editor BEFORE merging the code that reads and writes these columns.
-- Idempotent: safe to run again.
--
-- CHECK 1, after running (six rows):
--   check_detail text YES, check_state text YES, fail_streak smallint NO 0,
--   failing_since timestamp with time zone YES, is_down boolean YES,
--   last_ok_at timestamp with time zone YES
--   SELECT column_name, data_type, is_nullable, column_default FROM information_schema.columns
--   WHERE table_schema = 'public' AND table_name = 'cams'
--   AND column_name IN ('check_state', 'check_detail', 'fail_streak', 'failing_since', 'last_ok_at', 'is_down')
--   ORDER BY column_name;
-- CHECK 2, after running and before the first check (one row: 310 cams, 310 unchecked, 0 down):
--   SELECT count(*) AS cams, count(*) FILTER (WHERE check_state IS NULL AND fail_streak = 0) AS unchecked,
--   count(*) FILTER (WHERE is_down) AS down FROM cams;

ALTER TABLE cams
  ADD COLUMN IF NOT EXISTS check_state TEXT,
  ADD COLUMN IF NOT EXISTS check_detail TEXT,
  ADD COLUMN IF NOT EXISTS fail_streak SMALLINT NOT NULL DEFAULT 0,
  ADD COLUMN IF NOT EXISTS failing_since TIMESTAMPTZ,
  ADD COLUMN IF NOT EXISTS last_ok_at TIMESTAMPTZ,
  ADD COLUMN IF NOT EXISTS is_down BOOLEAN GENERATED ALWAYS AS (fail_streak >= 2) STORED;

ALTER TABLE cams DROP CONSTRAINT IF EXISTS cams_check_state_valid;
ALTER TABLE cams ADD CONSTRAINT cams_check_state_valid
  CHECK (check_state IS NULL OR check_state IN ('ok', 'unknown', 'failed'));

ALTER TABLE cams DROP CONSTRAINT IF EXISTS cams_fail_streak_valid;
ALTER TABLE cams ADD CONSTRAINT cams_fail_streak_valid
  CHECK (fail_streak >= 0 AND (fail_streak = 0) = (failing_since IS NULL));

COMMENT ON COLUMN cams.check_state IS
  'The daily cam check''s last result: ok (clean), unknown (bot block, rate limit, reset connection, timeout, 5xx), failed (hard: 404/410, DNS, refused connection, or a YouTube stream that has ended). NULL until checked. Written by pipeline/check_cam_links.py.';
COMMENT ON COLUMN cams.check_detail IS
  'What the last check saw, for people: 200, 404, dns, 403 cloudflare, youtube 429, youtube not live, ...';
COMMENT ON COLUMN cams.fail_streak IS
  'Hard failures since the last ok check: a hard failure adds 1, an ok check resets it to 0, an unknown check (bot block, rate limit, reset connection, timeout, 5xx) leaves it unchanged.';
COMMENT ON COLUMN cams.failing_since IS
  'When the first hard failure since the last ok check was (an unknown check leaves it unchanged); NULL when fail_streak = 0.';
COMMENT ON COLUMN cams.last_ok_at IS
  'The last check that came back ok; NULL if none has.';
COMMENT ON COLUMN cams.is_down IS
  '2 or more hard failures with no ok check between (fail_streak >= 2): the spot page shows Offline right now. Never true from bot blocks, rate limits or reset connections alone.';
