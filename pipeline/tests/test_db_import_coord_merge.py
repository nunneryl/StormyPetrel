"""Synthetic tests for db_import's coord-change preserve-merge exclusion (mode-(b) fix).

The SELECT-then-merge fills any column absent from the freshly-enriched record with the current DB
value. That is right for most columns, but for coordinate-DERIVED fields (buoy, tide, nwps_wfo) it
resurrected a value computed for the OLD location onto a spot that had MOVED — how a Newport-Beach
buoy stayed on 56th Street after it moved to New Jersey. When coordinates change, those fields must be
left absent (→ NULLed) so the next enrich recomputes them.

Run: python -m pipeline.tests.test_db_import_coord_merge   (or pytest)
"""
from __future__ import annotations

import pytest

import json
import tempfile
from pathlib import Path

from pipeline import db_import


def test_coords_changed_unit():
    same = {"lat": 33.6239, "lng": -117.9459}
    assert db_import._coords_changed(same, dict(same)) is False
    assert db_import._coords_changed(same, {"lat": 33.62391, "lng": -117.94591}) is False  # sub-epsilon
    assert db_import._coords_changed(same, {"lat": 39.14, "lng": -74.70}) is True           # moved states
    assert db_import._coords_changed({"lat": None, "lng": None}, same) is False             # missing -> preserve


class _Result:
    def __init__(self, data): self.data = data


class _Query:
    def __init__(self, client): self.c = client; self._sel = None; self._rng = None; self._in = None
    def select(self, cols): self._sel = cols; return self
    def range(self, a, b): self._rng = (a, b); return self
    def in_(self, col, vals): self._in = (col, vals); return self
    def eq(self, *a): return self
    def upsert(self, chunk, on_conflict=None): self.c.upserted.extend(chunk); return self
    def delete(self): self._del = True; return self
    def execute(self):
        if self._sel and "*" in self._sel and self._in is None:
            a, b = self._rng or (0, 10**9)
            return _Result([dict(r) for r in self.c.rows[a:b + 1]])
        return _Result([])          # excluded-lookup / delete


class _Client:
    def __init__(self, rows): self.rows = rows; self.upserted = []
    def table(self, _name): return _Query(self)


def _run_import(existing_rows, enriched_spots):
    saved = db_import._excluded_slugs
    db_import._excluded_slugs = lambda: set()          # no exclusion-file dependency
    try:
        tmp = Path(tempfile.mkdtemp()) / "spots.json"
        tmp.write_text(json.dumps(enriched_spots))
        client = _Client(existing_rows)
        db_import.import_spots(client, spots_path=tmp)
        return {r["slug"]: r for r in client.upserted}
    finally:
        db_import._excluded_slugs = saved


def test_moved_spot_does_not_inherit_stale_buoy_tide_wfo():
    # DB row: a California spot with CA buoy/tide/wfo. Enriched: same spot MOVED to New Jersey with its
    # coord-derived fields cleared (as cleanup_spots leaves them). They must NOT be resurrected.
    existing = [{
        "slug": "56th-street", "name": "56th Street", "lat": 33.6239, "lng": -117.9459,
        "nearest_buoy_id": "46253", "nearest_buoy_dist_km": 22.26, "nwps_wfo": "lox",
        "nearest_tide_station_id": "9410660", "state": "California",
    }]
    enriched = [{"name": "56th Street", "lat": 39.1416, "lng": -74.6968, "region_hint": "New Jersey",
                 "is_valid_surf_spot": True}]
    up = _run_import(existing, enriched)["56th-street"]
    assert up["lat"] == 39.1416
    for f in ("nearest_buoy_id", "nearest_buoy_dist_km", "nwps_wfo", "nearest_tide_station_id"):
        assert f not in up or up[f] is None, f"{f} must NOT be preserved onto moved coords (got {up.get(f)!r})"


def test_unmoved_spot_still_preserves_absent_fields():
    # Same coords -> the preserve safety net still fills an absent buoy from the DB (unchanged behavior).
    existing = [{
        "slug": "steamer-lane", "name": "Steamer Lane", "lat": 36.9513, "lng": -122.0266,
        "nearest_buoy_id": "46042", "nearest_buoy_dist_km": 40.0, "nwps_wfo": "mtr",
        "state": "California",
    }]
    enriched = [{"name": "Steamer Lane", "lat": 36.9513, "lng": -122.0266, "region_hint": "California",
                 "is_valid_surf_spot": True}]
    up = _run_import(existing, enriched)["steamer-lane"]
    assert up.get("nearest_buoy_id") == "46042", "unmoved spot must still inherit its buoy from the DB"
    assert up.get("nwps_wfo") == "mtr"


# --------------------------------------------------------------------------- #
# Descriptions under signature v2 (pipeline/descriptions.py)                   #
# --------------------------------------------------------------------------- #
# Steamer Lane as the roster gives it. Its payload under template t4, with no facts from beyond its
# own row (the fixture below empties the Context; tide stated because its source is researched):
#   {"bottom":"rock","break_type":"point","name":"Steamer Lane","state":"California",
#    "tide_preference":"all"}
# and its signature, 'v2:' + sha1("t4\n" + that)[:16], computed with hashlib directly:
STEAMER = {"name": "Steamer Lane", "lat": 36.9513, "lng": -122.0266, "region_hint": "California",
           "orientation_deg": 128, "offshore_wind_deg": 308, "optimal_swell_dir": 225,
           "swell_window_arcs": [{"min": 180, "max": 315}], "tide_preference": "all",
           "tide_preference_source": "researched",
           "break_type": "point", "break_type_source": "researched",
           "bottom": "rock", "bottom_source": "researched", "is_valid_surf_spot": True}
STEAMER_V2 = "v2:e3cfaeb7005c1559"
STEAMER_ROW = {"slug": "steamer-lane", "name": "Steamer Lane", "lat": 36.9513, "lng": -122.0266,
               "state": "California", "orientation_deg": 128,
               "description": "Steamer Lane is a point break over rock.",
               "description_signature": STEAMER_V2}


@pytest.fixture(autouse=True)
def _no_outside_facts(monkeypatch):
    """The description payload from the spot's own row only (tests/test_descriptions_v2.py covers
    the Context of other spots, best months, cams and station names)."""
    from pipeline import descriptions
    monkeypatch.setattr(descriptions, "default_context", lambda: descriptions.Context([]))


STEAMER_TEXT = ("Steamer Lane is a point break in California over a rock bottom. It works at all "
                "stages of the tide.")


def test_the_import_writes_the_template_text_and_its_signature():
    """The pipeline writes the descriptions itself (db_import.description_columns): template text
    from the roster's facts, with the signature of exactly that payload."""
    up = _run_import([dict(STEAMER_ROW)], [dict(STEAMER)])["steamer-lane"]
    assert up["description"] == STEAMER_TEXT
    assert up["description_signature"] == STEAMER_V2


def test_a_changed_fact_rewrites_the_text_on_the_same_run():
    """The research import corrects a break type: the next run states the new one. Nothing is left
    blank waiting for a manual step."""
    up = _run_import([dict(STEAMER_ROW)], [dict(STEAMER, break_type="reef")])["steamer-lane"]
    assert up["description"] == ("Steamer Lane is a reef break in California over a rock bottom. "
                                 "It works at all stages of the tide.")
    assert up["description_signature"] == "v2:4308cdd30847fe59"   # the reef payload, by hashlib


def test_a_source_crossing_the_stated_line_drops_the_facts_it_no_longer_states():
    recalled = dict(STEAMER, break_type_source="model_recall", bottom_source="model_recall")
    up = _run_import([dict(STEAMER_ROW)], [recalled])["steamer-lane"]
    assert up["description"] == ("Steamer Lane is a surf spot in California. It works at all stages "
                                 "of the tide.")


def test_the_text_is_rendered_from_the_roster_before_the_database_fills_it():
    """A roster spot without tide_preference or its source: the database's researched 'low' is merged
    into the row, but the description says what the roster says, as generate_descriptions does."""
    no_tide = {k: v for k, v in STEAMER.items()
               if k not in ("tide_preference", "tide_preference_source")}
    row = dict(STEAMER_ROW, tide_preference="low", tide_preference_source="researched")
    up = _run_import([row], [no_tide])["steamer-lane"]
    assert up["description"] == "Steamer Lane is a point break in California over a rock bottom."
    assert up["description_signature"] == "v2:70a54ab2e6a87ed3"   # that payload, by hashlib
    assert up["tide_preference"] == "low"


@pytest.mark.parametrize("stored", ["a1b2c3d4e5f60718", None, "absent"])
def test_a_version_1_or_missing_signature_is_replaced_too(stored):
    row = dict(STEAMER_ROW, description_signature=stored)
    if stored == "absent":
        del row["description_signature"]
    up = _run_import([row], [dict(STEAMER)])["steamer-lane"]
    assert up["description"] == STEAMER_TEXT and up["description_signature"] == STEAMER_V2


def test_a_new_spot_gets_its_description_on_its_first_run():
    up = _run_import([], [dict(STEAMER)])["steamer-lane"]
    assert up["description"] == STEAMER_TEXT and up["description_signature"] == STEAMER_V2


def _failing_check(monkeypatch):
    from pipeline import generate_descriptions
    monkeypatch.setattr(generate_descriptions, "check_description", lambda text, payload: ["too long"])


def test_a_text_failing_the_check_keeps_a_stored_one_that_still_matches(monkeypatch):
    _failing_check(monkeypatch)
    up = _run_import([dict(STEAMER_ROW)], [dict(STEAMER)])["steamer-lane"]
    assert up["description"] == "Steamer Lane is a point break over rock."
    assert up["description_signature"] == STEAMER_V2


def test_a_text_failing_the_check_blanks_a_stored_one_that_no_longer_matches(monkeypatch):
    _failing_check(monkeypatch)
    up = _run_import([dict(STEAMER_ROW)], [dict(STEAMER, break_type="reef")])["steamer-lane"]
    assert up["description"] is None and up["description_signature"] == STEAMER_V2


def test_a_new_spot_whose_text_fails_the_check_gets_none_not_a_missing_key(monkeypatch):
    _failing_check(monkeypatch)
    up = _run_import([], [dict(STEAMER)])["steamer-lane"]
    assert "description" in up and up["description"] is None
    assert "description_signature" in up and up["description_signature"] is None


def test_the_committed_roster_imports_with_no_description_rejected(monkeypatch, caplog):
    """Every committed spot's description passes the check inside the import, so a run writes all
    of them (the empty Context here; tests/test_descriptions.py checks the full one)."""
    roster = json.loads((Path(__file__).resolve().parents[2] / "pipeline" / "spots_enriched.json")
                        .read_text())
    ups = _run_import([], roster)
    assert len(ups) >= 600
    assert all(u["description"] and u["description_signature"].startswith("v2:") for u in ups.values())
    assert "failed the output check" not in caplog.text


def test_an_already_blank_description_is_not_counted_again():
    row = dict(STEAMER_ROW, description=None)
    assert db_import.description_blank_reason(
        db_import._spot_record(dict(STEAMER, break_type="reef")), row) is None
    # the reef payload, signed with hashlib: break_type "reef" in place of "point"
    assert db_import.description_blank_reason(
        db_import._spot_record(dict(STEAMER, break_type="reef")), STEAMER_ROW) == (
        "signature v2:e3cfaeb7005c1559 != v2:4308cdd30847fe59")


def test_fallback_buoy_ids_maps_from_source_defaulting_to_empty():
    # Migration 013 adds the column; db_import must now write the REAL fallback list from source (not
    # only [] from validation / preserved-from-DB), and [] — never null — when there is none, matching
    # the migration's DEFAULT '{}'. Same coords => no move, no validation snapshot => the mapped value
    # survives untouched to the upsert.
    for label, val, want in (("real list", ["46012", "46026"], ["46012", "46026"]),
                             ("empty", [], []),
                             ("null coerced", None, [])):
        existing = [{"slug": "x", "name": "X", "lat": 1.0, "lng": 2.0}]
        enriched = [{"name": "X", "lat": 1.0, "lng": 2.0, "region_hint": "California",
                     "fallback_buoy_ids": val, "is_valid_surf_spot": True}]
        up = _run_import(existing, enriched)["x"]
        assert up.get("fallback_buoy_ids") == want, f"{label}: got {up.get('fallback_buoy_ids')!r}"
        assert up["fallback_buoy_ids"] is not None, f"{label}: must be [] not null (matches DEFAULT '{{}}')"


def _run_all():
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn()
        print(f"  PASS  {fn.__name__}")
    print(f"{len(fns)} db_import coord-merge checks passed")


if __name__ == "__main__":
    _run_all()


def test_a_stored_time_zone_is_sent_back_when_the_roster_record_has_none():
    """Migration 026 fills spots.time_zone before the code that uploads it is merged: main's
    roster records carry no time_zone, and the preserve merge must send the stored one back
    (moved or not: a zone is not a coordinate-derived field the merge clears). A record that
    carries a zone sends its own."""
    row = {"slug": "mexico-beach", "name": "Mexico Beach", "lat": 29.930837, "lng": -85.402222,
           "state": "Florida", "time_zone": "America/Chicago"}
    spot = {"name": "Mexico Beach", "lat": 29.930837, "lng": -85.402222, "region_hint": "Florida",
            "is_valid_surf_spot": True}
    assert _run_import([row], [spot])["mexico-beach"]["time_zone"] == "America/Chicago"
    moved = dict(spot, lat=29.5)
    assert _run_import([row], [moved])["mexico-beach"]["time_zone"] == "America/Chicago"
    own = dict(spot, time_zone="America/New_York")
    assert _run_import([row], [own])["mexico-beach"]["time_zone"] == "America/New_York"
