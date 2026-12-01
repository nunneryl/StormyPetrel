"""Migration 035 (autovacuum on the tables the pipeline rewrites) on a real Postgres: it applies
twice, both check queries in its header run exactly as the user will paste them, and each table
carries the two settings and nothing else changed. Then, without a database, the list of tables
is held to the pipeline's writers.

WHERE IT RUNS. Like test_nwps_office_freshness_migration.py: CI provides TEST_DATABASE_URL and the
database tests refuse to skip there; elsewhere they skip when it is unset. Every expected value
is written out by hand.
"""
from __future__ import annotations

import os
import re
import uuid

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
MIGRATION = os.path.join(ROOT, "pipeline", "migrations", "035_autovacuum_hot_tables.sql")
DB_URL = os.environ.get("TEST_DATABASE_URL")
ON_CI = os.environ.get("GITHUB_ACTIONS") == "true"

needs_db = pytest.mark.skipif(
    not DB_URL and not ON_CI,
    reason="TEST_DATABASE_URL is not set — migration 035 needs a Postgres")

TABLES = ["buoy_observations", "forecast_leads", "forecasts", "model_at_buoys", "tide_predictions"]
SETTINGS = ["autovacuum_analyze_scale_factor=0.01", "autovacuum_vacuum_scale_factor=0.02"]


def _sql():
    with open(MIGRATION, encoding="utf-8") as f:
        return f.read()


def check_query(starts: str) -> str:
    """A check query from the header, without its comment markers: the text the user pastes."""
    lines = _sql().splitlines()
    start = next(i for i, ln in enumerate(lines) if ln.startswith(f"--   {starts}"))
    end = next(i for i in range(start, len(lines)) if lines[i].rstrip().endswith(";"))
    return "\n".join(ln[5:] for ln in lines[start:end + 1])


@pytest.fixture()
def db():
    if not DB_URL:
        pytest.fail("on CI, TEST_DATABASE_URL must be set by tests.yml — refusing to skip the "
                    "only test of migration 035")
    import psycopg2
    from psycopg2.extensions import make_dsn
    admin = psycopg2.connect(DB_URL)
    admin.autocommit = True
    name = f"autovacuum_migration_{uuid.uuid4().hex[:12]}"
    with admin.cursor() as c:
        c.execute(f'CREATE DATABASE "{name}"')
    conn = psycopg2.connect(make_dsn(DB_URL, dbname=name))
    conn.autocommit = True
    try:
        with conn.cursor() as c:
            # The five tables, with one column each: the migration touches only their storage
            # parameters. spots stands in for a table it must leave alone.
            for t in TABLES + ["spots"]:
                c.execute(f"CREATE TABLE {t} (id BIGSERIAL PRIMARY KEY)")
            c.execute(_sql())
            c.execute(_sql())            # idempotent: a second run sets the same values
        yield conn
    finally:
        conn.close()
        with admin.cursor() as c:
            c.execute(f'DROP DATABASE IF EXISTS "{name}"')
        admin.close()


def _rows(conn, sql):
    with conn.cursor() as c:
        c.execute(sql)
        return c.fetchall()


@needs_db
def test_check_1_lists_the_five_tables_with_both_settings(db):
    rows = _rows(db, check_query("SELECT relname, reloptions"))
    assert [r[0] for r in rows] == TABLES
    for name, opts in rows:
        assert sorted(opts) == SETTINGS, name


@needs_db
def test_check_2_runs_and_names_the_five_tables(db):
    rows = _rows(db, check_query("SELECT relname, n_live_tup"))
    assert [r[0] for r in rows] == TABLES
    assert all(len(r) == 7 for r in rows)


@needs_db
def test_a_table_it_does_not_name_is_left_at_the_defaults(db):
    assert _rows(db, "SELECT reloptions FROM pg_class WHERE relname = 'spots' AND relkind = 'r'") == [(None,)]


@needs_db
def test_the_undo_in_the_header_resets_a_table(db):
    undo = next(ln[5:] for ln in _sql().splitlines() if ln.startswith("--   ALTER TABLE forecasts RESET"))
    with db.cursor() as c:
        c.execute(undo)
    assert _rows(db, "SELECT reloptions FROM pg_class WHERE relname = 'forecasts' AND relkind = 'r'") == [(None,)]


def test_the_statements_set_exactly_the_five_tables():
    body = "\n".join(ln for ln in _sql().splitlines() if not ln.startswith("--"))
    named = sorted(re.findall(r"ALTER TABLE (\w+)\s+SET \(autovacuum_vacuum_scale_factor = 0\.02, "
                              r"autovacuum_analyze_scale_factor = 0\.01\);", body))
    assert named == TABLES
    assert body.count("ALTER TABLE") == 5


def test_every_table_the_pipeline_upserts_is_covered_or_left_out_with_a_reason():
    """db_import.py and accuracy_capture.py upsert these; each is either in the migration or named
    in its header's "Left at the defaults" list. A new upserted table fails here until it is one
    or the other."""
    sources = ""
    for rel in ("pipeline/db_import.py", "pipeline/accuracy_capture.py"):
        with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
            sources += f.read()
    upserted = set(re.findall(r'table\("(\w+)"\)\s*\.upsert', sources))
    upserted |= set(re.findall(r'upsert\(client, "(\w+)"', sources))
    upserted |= set(re.findall(r'"(\w+)", rows, "', sources))
    header = _sql().split("ALTER TABLE forecasts\n", 1)[0]
    left_out = header.split("Left at the defaults", 1)[1]
    missing = sorted(t for t in upserted if t not in TABLES and not re.search(rf"\b{t}\b", left_out))
    assert missing == [], missing
    # The writers found: the test is reading what it means to read.
    assert {"forecasts", "spots", "buoy_observations", "tide_predictions", "forecast_leads",
            "model_at_buoys"} <= upserted, sorted(upserted)
