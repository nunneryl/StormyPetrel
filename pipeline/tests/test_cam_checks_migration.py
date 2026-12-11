"""Migration 037 (the daily cam check's columns on cams) on a real Postgres: run twice, both check
queries in its header run exactly as the user will paste them, and the constraints and the
generated is_down column hold the rules it states.

WHERE IT RUNS. Like test_time_zone_migration.py: CI provides TEST_DATABASE_URL and the database
tests refuse to skip there; elsewhere they skip when it is unset.

THE FIXTURE is the cams table as migrations 007 and 008 left it (no spots foreign key, which the
migration does not touch), with 310 rows as cams-seed loaded them. Every expected value is
written out by hand.
"""
from __future__ import annotations

import os
import uuid

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
MIGRATION = os.path.join(ROOT, "pipeline", "migrations", "037_cam_checks.sql")

DB_URL = os.environ.get("TEST_DATABASE_URL")
ON_CI = os.environ.get("GITHUB_ACTIONS") == "true"

needs_db = pytest.mark.skipif(
    not DB_URL and not ON_CI,
    reason="TEST_DATABASE_URL is not set — migration 037 needs a Postgres "
           "(CI provides one; see test_nwps_cycle_trigger.py's docstring to run it locally)")

# cams as 007 created it and 008 added display_mode.
TABLE = """
CREATE TABLE cams (
  id SERIAL PRIMARY KEY,
  spot_slug TEXT,
  cam_name TEXT NOT NULL,
  provider TEXT NOT NULL,
  channel_id TEXT,
  iframe_url TEXT,
  resolved_video_id TEXT,
  embed_url TEXT,
  attribution TEXT,
  attribution_url TEXT,
  status TEXT DEFAULT 'active',
  last_resolved_at TIMESTAMPTZ,
  last_checked_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ DEFAULT now(),
  display_mode TEXT NOT NULL DEFAULT 'embed',
  UNIQUE (spot_slug, cam_name)
);
"""


def _sql():
    with open(MIGRATION, encoding="utf-8") as f:
        return f.read()


def check_query(starts: str) -> str:
    """A check query from the header, without its comment markers: the text the user pastes."""
    lines = _sql().splitlines()
    start = next(i for i, ln in enumerate(lines) if ln.startswith(f"--   {starts}"))
    end = next(i for i in range(start, len(lines)) if lines[i].rstrip().endswith(";"))
    return "\n".join(ln[5:] for ln in lines[start:end + 1])


@pytest.fixture
def db():
    psycopg2 = pytest.importorskip("psycopg2")
    conn = psycopg2.connect(DB_URL)
    conn.autocommit = True
    schema = f"t037_{uuid.uuid4().hex[:10]}"
    cur = conn.cursor()
    cur.execute(f"CREATE SCHEMA {schema}; SET search_path TO {schema};")
    cur.execute(TABLE)
    cur.execute("INSERT INTO cams (spot_slug, cam_name, provider, attribution_url, display_mode) "
                "SELECT 'spot-' || (g % 234), 'cam ' || g, 'webcam', 'https://x.example/' || g, 'link' "
                "FROM generate_series(1, 310) g")
    try:
        yield cur
    finally:
        cur.execute(f"DROP SCHEMA {schema} CASCADE")
        conn.close()


def _run(cur):
    cur.execute(_sql())


def _public(sql: str) -> str:
    """CHECK 1 reads information_schema for table_schema 'public'; the fixture is in its own."""
    return sql.replace("table_schema = 'public'", "table_schema = current_schema()")


@needs_db
def test_it_runs_twice_and_check_1_shows_the_six_columns(db):
    _run(db)
    _run(db)
    db.execute(_public(check_query("SELECT column_name, data_type")))
    assert db.fetchall() == [
        ("check_detail", "text", "YES", None),
        ("check_state", "text", "YES", None),
        ("fail_streak", "smallint", "NO", "0"),
        ("failing_since", "timestamp with time zone", "YES", None),
        ("is_down", "boolean", "YES", None),
        ("last_ok_at", "timestamp with time zone", "YES", None),
    ]


@needs_db
def test_check_2_shows_every_cam_unchecked_and_none_down(db):
    _run(db)
    db.execute(check_query("SELECT count(*) AS cams"))
    assert db.fetchall() == [(310, 310, 0)]


@needs_db
def test_is_down_is_two_hard_failures_in_a_row(db):
    _run(db)
    for streak, want in ((0, False), (1, False), (2, True), (5, True)):
        db.execute("UPDATE cams SET fail_streak = %s, check_state = %s, "
                   "failing_since = CASE WHEN %s > 0 THEN now() END WHERE id = 1 RETURNING is_down",
                   (streak, "failed" if streak else "ok", streak))
        assert db.fetchone() == (want,), streak


@needs_db
@pytest.mark.parametrize("sets", [
    "check_state = 'offline'",                         # not one of ok / unknown / failed
    "check_state = 'down'",
    "fail_streak = -1",
    "fail_streak = 2",                                 # a run of failures with no start
    "failing_since = now()",                           # a start with no run
    "is_down = true",                                  # generated, not written
])
def test_the_constraints_refuse_what_the_rules_rule_out(db, sets):
    psycopg2 = pytest.importorskip("psycopg2")
    _run(db)
    with pytest.raises(psycopg2.Error):
        db.execute(f"UPDATE cams SET {sets} WHERE id = 1")


@needs_db
def test_it_leaves_status_and_the_other_columns_alone(db):
    db.execute("UPDATE cams SET status = 'offline', last_checked_at = '2026-12-01T00:00:00Z' WHERE id = 7")
    _run(db)
    db.execute("SELECT status, last_checked_at::text, display_mode, check_state, fail_streak FROM cams WHERE id = 7")
    assert db.fetchone() == ("offline", "2026-12-01 00:00:00+00", "link", None, 0)
    db.execute("SELECT count(*) FROM cams WHERE status = 'active'")
    assert db.fetchone() == (309,)


@needs_db
def test_the_column_comments_state_that_unknown_leaves_the_run_alone(db):
    # Lukas, 2026-12-09: an unknown check neither adds to fail_streak nor resets it; only ok resets.
    _run(db)
    db.execute("SELECT col_description('cams'::regclass, attnum) FROM pg_attribute "
               "WHERE attrelid = 'cams'::regclass AND attname = %s", ("fail_streak",))
    text = db.fetchone()[0]
    assert "an ok check resets it to 0" in text and "an unknown check" in text and "leaves it unchanged" in text
    assert "resets it to 0." not in text.replace("an ok check resets it to 0,", "")


@needs_db
def test_the_comments_call_a_reset_connection_unknown_not_hard(db):
    # Lukas, 2026-12-09: sites often reset bots, so a reset connection is unknown.
    _run(db)
    db.execute("SELECT col_description('cams'::regclass, attnum) FROM pg_attribute "
               "WHERE attrelid = 'cams'::regclass AND attname = 'check_state'")
    text = db.fetchone()[0]
    unknown, failed = text.split("unknown (", 1)[1].split(")", 1)[0], text.split("failed (", 1)[1].split(")", 1)[0]
    assert "reset connection" in unknown and "reset" not in failed and "refused connection" in failed
