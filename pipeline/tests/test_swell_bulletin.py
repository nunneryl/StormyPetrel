"""pipeline/swell_bulletin.py: the facts behind the swell bulletins, and migration 036.

Every expected value is written out by hand from the fixture rows below; none is produced by
calling the code under test. The fixture is one spot in Hawaii time (UTC-10) and one in New York
time (UTC-5 in December), with hours placed on either side of each rule's edge.
"""
from __future__ import annotations

import json
import os
import re
import uuid
from datetime import datetime, timezone

import pytest

from pipeline import swell_bulletin as B

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
MIGRATION = os.path.join(ROOT, "pipeline", "migrations", "036_swell_bulletins.sql")
DB_URL = os.environ.get("TEST_DATABASE_URL")
ON_CI = os.environ.get("GITHUB_ACTIONS") == "true"
needs_db = pytest.mark.skipif(not DB_URL and not ON_CI,
                              reason="TEST_DATABASE_URL is not set — migration 036 needs a Postgres")

HI = {"name": "Test Point", "region_hint": "Hawaii", "lat": 21.6, "time_zone": "Pacific/Honolulu",
      "swell_window_arcs": [{"min": 270, "max": 30, "span": 120}], "orientation_deg": 330.0}
NJ = {"name": "Test Inlet", "region_hint": "New Jersey", "lat": 40.1, "time_zone": "America/New_York",
      "swell_window_arcs": [{"min": 45, "max": 200, "span": 155}], "orientation_deg": 120.0}
NOW = datetime(2026, 12, 2, 20, 0, tzinfo=timezone.utc)   # 10:00 in Honolulu, 15:00 in New York


def row(utc: str, stars, face, **kw):
    r = {"valid_time": utc, "stars": stars, "face_ft": face, "face_ft_raw": face,
         "swell_source": "nwps", "swell_tp": 14.0, "swell_dp": 320.0, "tp": 14.0, "dp": 320.0}
    r.update(kw)
    return r


# ----------------------------------------------------------------------------------------------- #
# spot_days                                                                                       #
# ----------------------------------------------------------------------------------------------- #

def test_daylight_is_six_to_eighteen_local_both_included():
    # Honolulu = UTC-10. 2026-12-03 05:00 local is 15:00Z, 06:00 is 16:00Z, 18:00 is 04:00Z next
    # day, 19:00 is 05:00Z.
    rows = [row("2026-12-03T15:00:00+00:00", 5, 20.0),     # 05:00, dark: ignored
            row("2026-12-03T16:00:00+00:00", 2, 3.0),      # 06:00
            row("2026-12-04T04:00:00+00:00", 3, 4.0),      # 18:00
            row("2026-12-04T05:00:00+00:00", 5, 20.0)]     # 19:00, dark: ignored
    days = B.spot_days(rows, HI, NOW)
    assert list(days) == ["2026-12-03"]
    assert (days["2026-12-03"]["stars"], days["2026-12-03"]["face_ft"]) == (3, 4.0)


def test_an_hour_already_past_is_not_upcoming():
    rows = [row("2026-12-02T19:00:00+00:00", 5, 9.0),      # 09:00 Honolulu, an hour ago
            row("2026-12-02T20:00:00+00:00", 2, 3.0)]      # this hour
    assert B.spot_days(rows, HI, NOW)["2026-12-02"]["stars"] == 2


def test_five_days_from_today_and_from_tomorrow_after_eighteen_hundred():
    hours = [f"2026-12-{d:02d}T22:00:00+00:00" for d in range(2, 10)]   # 12:00 Honolulu each day
    rows = [row(h, 2, 3.0) for h in hours]
    assert list(B.spot_days(rows, HI, NOW)) == ["2026-12-02", "2026-12-03", "2026-12-04",
                                                "2026-12-05", "2026-12-06"]
    evening = datetime(2026, 12, 3, 4, 0, tzinfo=timezone.utc)        # 18:00 Honolulu on the 2nd
    assert list(B.spot_days(rows, HI, evening)) == ["2026-12-03", "2026-12-04", "2026-12-05",
                                                    "2026-12-06", "2026-12-07"]
    # At 17:59 today still counts: its 18:00 hour (04:00Z on the 3rd) is ahead and in daylight.
    before = datetime(2026, 12, 3, 3, 59, tzinfo=timezone.utc)        # 17:59 Honolulu on the 2nd
    dusk = rows + [row("2026-12-03T04:00:00+00:00", 2, 3.0)]
    assert list(B.spot_days(dusk, HI, before))[0] == "2026-12-02"
    assert list(B.spot_days(dusk, HI, evening))[0] == "2026-12-03"     # at 18:00 it does not


def test_the_best_hour_is_rating_then_height_and_unrated_hours_are_skipped():
    rows = [row("2026-12-03T18:00:00+00:00", 3, 5.0),
            row("2026-12-03T19:00:00+00:00", 3, 6.0),
            row("2026-12-03T20:00:00+00:00", None, 9.0),
            row("2026-12-03T21:00:00+00:00", 4.5, None)]
    d = B.spot_days(rows, HI, NOW)["2026-12-03"]
    assert (d["stars"], d["face_ft"]) == (3, 6.0)


@pytest.mark.parametrize("utc_hours, part", [
    (["2026-12-03T18:00:00+00:00"], "morning"),                                 # 08:00
    (["2026-12-03T22:00:00+00:00"], "afternoon"),                               # 12:00
    (["2026-12-03T18:00:00+00:00", "2026-12-04T00:00:00+00:00"], "all day"),    # 08:00 and 14:00
])
def test_part_of_day(utc_hours, part):
    rows = [row(h, 4, 6.0) for h in utc_hours] + [row("2026-12-03T23:00:00+00:00", 1, 2.0)]
    assert B.spot_days(rows, HI, NOW)["2026-12-03"]["part"] == part


def test_basis_and_train_come_from_the_site_rules():
    calibrated = row("2026-12-03T18:00:00+00:00", 4, 6.0, face_ft_raw=7.5)
    d = B.spot_days([calibrated], HI, NOW)["2026-12-03"]
    assert (d["basis"], d["tp"], d["dp"], d["train"]) == ("calibrated", 14.0, 320, "swell")
    mop = row("2026-12-04T18:00:00+00:00", 4, 6.0, swell_source="cdip_mop")
    assert B.spot_days([mop], HI, NOW)["2026-12-04"]["basis"] == "cdip"


# ----------------------------------------------------------------------------------------------- #
# scope_days and build                                                                            #
# ----------------------------------------------------------------------------------------------- #

def _spot(name, state, tz="America/New_York", lat=40.0):
    return {"name": name, "slug": name.lower().replace(" ", "-"), "region_hint": state,
            "time_zone": tz, "lat": lat}


def test_a_scope_day_names_the_two_biggest_spots_at_the_best_rating():
    day = {"stars": 4, "face_ft": 5.0, "basis": "model", "part": "morning", "tp": 12.0, "dp": 90,
           "train": "swell"}
    members = [(_spot("A", "New Jersey"), {"2026-12-03": dict(day, face_ft=5.0)}),
               (_spot("B", "New Jersey"), {"2026-12-03": dict(day, face_ft=6.0)}),
               (_spot("C", "New Jersey"), {"2026-12-03": dict(day, face_ft=7.0, stars=3)}),
               (_spot("D", "New Jersey"), {"2026-12-03": dict(day, face_ft=5.5)})]
    [d] = B.scope_days(members)
    assert [s["name"] for s in d["spots"]] == ["B", "D"]
    assert (d["stars"], d["face_ft"], d["rated_spots"]) == (4, 6.0, 4)
    assert d["mean_face_ft"] == 5.88          # (5 + 6 + 7 + 5.5) / 4 = 5.875


def _at(name, state, lat, lng):
    return {"name": name, "slug": name.lower().replace(" ", "-"), "region_hint": state, "lat": lat, "lng": lng}


@pytest.mark.parametrize("a, b, same", [
    # one name inside the other, the state suffix dropped first (the roster's pins, 0.7 km apart)
    (_at("Imperial Beach, California", "California", 32.585621, -117.13387),
     _at("Imperial Beach Pier", "California", 32.5795694, -117.1348223), True),
    # different names, 0.08 km apart (the roster's Backdoor and Banzai Pipeline pins)
    (_at("Backdoor Pipeline", "Hawaii", 21.663331, -158.054423),
     _at("Banzai Pipeline", "Hawaii", 21.664, -158.054), True),
    # different names, 1.99 km apart along a meridian (0.0179 degrees of latitude): the same place
    (_at("North Jetty", "Oregon", 45.000, -124.0), _at("South Cove", "Oregon", 45.0179, -124.0), True),
    # different names, 3.3 km apart (0.03 degrees): two places
    (_at("North Jetty", "Oregon", 45.000, -124.0), _at("South Cove", "Oregon", 45.030, -124.0), False),
    # a shared word is not a contained name
    (_at("Sunset Beach", "Hawaii", 21.68, -158.04), _at("Sunset Point", "Hawaii", 21.40, -157.70), False),
])
def test_same_place(a, b, same):
    assert B.same_place(a, b) is same


def test_a_scope_day_never_names_one_place_twice():
    day = {"stars": 5, "face_ft": 6.0, "basis": "calibrated", "part": "all day", "tp": 11.7,
           "dp": 217, "train": "swell"}
    ib = _at("Imperial Beach, California", "California", 32.585621, -117.13387)
    pier = _at("Imperial Beach Pier", "California", 32.5795694, -117.1348223)
    blacks = _at("San Diego Blacks Beach", "California", 32.8800, -117.2530)
    swamis = _at("Swamis", "California", 33.0340, -117.2930)
    d = "2026-12-03"
    two = B.scope_days([(ib, {d: dict(day, face_ft=6.9)}), (pier, {d: dict(day, face_ft=6.8)}),
                        (blacks, {d: dict(day, face_ft=6.0)}), (swamis, {d: dict(day, face_ft=5.0)})])
    assert [s["name"] for s in two[0]["spots"]] == ["Imperial Beach, California", "San Diego Blacks Beach"]
    one = B.scope_days([(ib, {d: dict(day, face_ft=6.9)}), (pier, {d: dict(day, face_ft=6.8)}),
                        (blacks, {d: dict(day, face_ft=6.0, stars=4)})])
    assert [s["name"] for s in one[0]["spots"]] == ["Imperial Beach, California"]


def test_build_writes_ten_zones_and_one_row_per_state():
    roster = [dict(HI), dict(NJ), dict(NJ, name="Test Georgia", region_hint="Georgia"),
              dict(NJ, name="Gone", is_valid_surf_spot=False)]
    ratings = {"Test Point": [row("2026-12-03T22:00:00+00:00", 4, 6.0)],
               "Test Inlet": [row("2026-12-03T17:00:00+00:00", 2, 2.5, swell_dp=100.0)],
               "Test Georgia": [row("2026-12-03T17:00:00+00:00", 2, 2.0, swell_dp=100.0)]}
    out = B.build(ratings, roster, NOW)
    assert sorted(k for k in out if k.startswith("zone:")) == [
        "zone:florida", "zone:gulf", "zone:hawaii", "zone:mid_atlantic", "zone:norcal",
        "zone:northeast", "zone:pacific_northwest", "zone:puerto_rico", "zone:socal",
        "zone:southeast"]
    assert sorted(k for k in out if k.startswith("state:")) == [
        "state:Georgia", "state:Hawaii", "state:New Jersey"]
    assert out["zone:southeast"]["spots"] == 1               # Georgia counts in the Southeast
    assert out["zone:norcal"]["label"] == "Northern California and Oregon"
    assert out["zone:pacific_northwest"]["label"] == "Washington"
    hi = out["zone:hawaii"]
    assert (hi["time_zone"], hi["spots"], hi["rated_spots"], hi["schema"], hi["horizon_days"]) == \
        ("Pacific/Honolulu", 1, 1, 1, 5)
    assert hi["days"][0]["spots"] == [{"slug": "test-point", "name": "Test Point", "state": "Hawaii"}]
    assert out["zone:florida"]["days"] == [] and out["zone:florida"]["rated_spots"] == 0
    assert all("Gone" not in json.dumps(v) for v in out.values())


def test_each_state_row_carries_its_spots_six_day_strips():
    hours = [f"2026-12-{d:02d}T22:00:00+00:00" for d in range(2, 10)]   # 12:00 Honolulu each day
    ratings = {"Test Point": [row(h, 2 + (i % 3), 3.0 + i, swell_source="cdip") for i, h in enumerate(hours)],
               "Test Inlet": [row("2026-12-03T17:00:00+00:00", 2, 2.5)]}
    out = B.build(ratings, [dict(HI), dict(NJ), dict(NJ, name="No Rows")], NOW)
    hi = out["state:Hawaii"]
    assert hi["strip_days"] == 6 and list(hi["spot_days"]) == ["test-point"]
    # Six days from today, each [date, stars, face_ft, basis], the best daylight hour by the
    # bulletin's own rule: one spare day beyond the five the homepage shows.
    assert hi["spot_days"]["test-point"] == [
        ["2026-12-02", 2, 3.0, B.height_basis(ratings["Test Point"][0])],
        ["2026-12-03", 3, 4.0, B.height_basis(ratings["Test Point"][1])],
        ["2026-12-04", 4, 5.0, B.height_basis(ratings["Test Point"][2])],
        ["2026-12-05", 2, 6.0, B.height_basis(ratings["Test Point"][3])],
        ["2026-12-06", 3, 7.0, B.height_basis(ratings["Test Point"][4])],
        ["2026-12-07", 4, 8.0, B.height_basis(ratings["Test Point"][5])]]
    nj = out["state:New Jersey"]["spot_days"]
    assert nj == {"test-inlet": [["2026-12-03", 2, 2.5, B.height_basis(ratings["Test Inlet"][0])]],
                  "no-rows": []}                     # a spot with no rated hour: an empty strip
    # The bulletins themselves are unchanged: five days, and no strips on a zone row.
    assert len(hi["days"]) == 5 and hi["horizon_days"] == 5
    assert all("spot_days" not in v for k, v in out.items() if k.startswith("zone:"))


def test_a_missing_table_is_a_warning_not_a_failure(tmp_path, monkeypatch):
    ratings = tmp_path / "ratings.json"
    ratings.write_text(json.dumps({"Test Point": [row("2026-12-03T22:00:00+00:00", 4, 6.0)]}))
    roster = tmp_path / "roster.json"
    roster.write_text(json.dumps([HI]))

    class Missing:
        def table(self, name):
            assert name == "swell_bulletins"
            return self

        def upsert(self, rows, on_conflict):
            assert on_conflict == "scope"
            return self

        def execute(self):
            raise RuntimeError("{'code': 'PGRST205', 'message': \"Could not find the table "
                               "'public.swell_bulletins' in the schema cache\"}")

    import pipeline.db_import as D
    monkeypatch.setattr(D, "get_client", lambda: Missing())
    assert B.main(["--ratings", str(ratings), "--roster", str(roster)]) == 0


def test_it_writes_only_its_own_table_and_the_descriptions_never_read_it():
    src = open(os.path.join(ROOT, "pipeline", "swell_bulletin.py"), encoding="utf-8").read()
    assert re.findall(r"\.table\((\w+)\)", src) == ["TABLE"] and 'TABLE = "swell_bulletins"' in src
    for rel in ("pipeline/descriptions.py", "pipeline/generate_descriptions.py", "pipeline/db_import.py"):
        path = os.path.join(ROOT, rel)
        if os.path.exists(path):
            assert "swell_bulletin" not in open(path, encoding="utf-8").read(), rel


def test_the_full_pipeline_writes_bulletins_after_the_push_and_before_revalidating():
    wf = open(os.path.join(ROOT, ".github", "workflows", "forecast-pipeline.yml"), encoding="utf-8").read()
    push = wf.index("run: python -m pipeline.db_import --all")
    step = wf.index("run: python -m pipeline.swell_bulletin")
    revalidate = wf.index("run: python -m pipeline.revalidate --scope full")
    assert push < step < revalidate
    block = wf[wf.rindex("- name:", 0, step):step]
    assert "continue-on-error: true" in block and "steps.push.outcome == 'success'" in block


# ----------------------------------------------------------------------------------------------- #
# migration 036                                                                                   #
# ----------------------------------------------------------------------------------------------- #

def _sql():
    return open(MIGRATION, encoding="utf-8").read()


def check_query(starts: str) -> str:
    lines = _sql().splitlines()
    start = next(i for i, ln in enumerate(lines) if ln.startswith(f"--   {starts}"))
    end = next(i for i in range(start, len(lines)) if lines[i].rstrip().endswith(";"))
    return "\n".join(ln[5:] for ln in lines[start:end + 1])


@pytest.fixture()
def db():
    if not DB_URL:
        pytest.fail("on CI, TEST_DATABASE_URL must be set by tests.yml — refusing to skip the "
                    "only test of migration 036")
    import psycopg2
    from psycopg2.extensions import make_dsn
    admin = psycopg2.connect(DB_URL)
    admin.autocommit = True
    name = f"bulletins_migration_{uuid.uuid4().hex[:12]}"
    with admin.cursor() as c:
        c.execute(f'CREATE DATABASE "{name}"')
    conn = psycopg2.connect(make_dsn(DB_URL, dbname=name))
    conn.autocommit = True
    try:
        with conn.cursor() as c:
            c.execute(_sql())
            c.execute(_sql())
        yield conn
    finally:
        conn.close()
        with admin.cursor() as c:
            c.execute(f'DROP DATABASE IF EXISTS "{name}"')
        admin.close()


def _rows(conn, sql, args=None):
    with conn.cursor() as c:
        c.execute(sql, args)
        return c.fetchall()


@needs_db
def test_check_1_three_columns_and_rls_on(db):
    assert _rows(db, check_query("SELECT c.relname")) == [("swell_bulletins", 3, True)]


@needs_db
def test_check_2_counts_rows_by_kind_and_the_upsert_replaces(db):
    ins = ("INSERT INTO swell_bulletins (scope, generated_at, payload) VALUES (%s, %s, %s::jsonb) "
           "ON CONFLICT (scope) DO UPDATE SET generated_at = excluded.generated_at, payload = excluded.payload")
    with db.cursor() as c:
        for scope in ("zone:hawaii", "zone:socal", "state:Hawaii"):
            c.execute(ins, (scope, "2026-12-02T20:00:00Z", '{"days": []}'))
        c.execute(ins, ("zone:hawaii", "2026-12-03T02:00:00Z", '{"days": [1]}'))
    got = [(k, n) for k, n, *_ in _rows(db, check_query("SELECT split_part"))]
    assert got == [("state", 1), ("zone", 2)]
    assert _rows(db, "SELECT payload FROM swell_bulletins WHERE scope = 'zone:hawaii'") == [({"days": [1]},)]


@needs_db
def test_the_checks_refuse_a_bad_scope_or_a_non_object_payload(db):
    import psycopg2
    for scope, payload in (("hawaii", "{}"), ("zone:", "{}"), ("zone:hawaii", "[]")):
        with pytest.raises(psycopg2.errors.CheckViolation), db.cursor() as c:
            c.execute("INSERT INTO swell_bulletins VALUES (%s, now(), %s::jsonb)", (scope, payload))
