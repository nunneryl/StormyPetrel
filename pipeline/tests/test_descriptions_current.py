"""The CI check: every roster spot's stored description was written from the facts it has now.

A description is written once from its facts and stored with them (pipeline/descriptions.py). Any
change to a fact it was written from (a break type, a buoy, a spot's position, which moves its
neighbours' lists too, a new cam) makes the stored text stale, and this test fails until the PR that
made the change rewrites it with

    python -m pipeline.generate_descriptions

Expected slugs are written by hand.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

from pipeline import generate_descriptions as G

ROOT = Path(__file__).resolve().parents[2]
ROSTER = json.loads((ROOT / "pipeline" / "spots_enriched.json").read_text(encoding="utf-8"))
STORE = json.loads((ROOT / "pipeline" / "data" / "spot_descriptions.json").read_text(encoding="utf-8"))


def test_every_stored_description_is_current_with_the_committed_roster():
    stale = G.stale(ROSTER, STORE)
    assert stale == [], (
        f"{len(stale)} description(s) were written from facts that have since changed: {stale}. "
        f"Rewrite them in this PR with `python -m pipeline.generate_descriptions` and commit "
        f"pipeline/data/spot_descriptions.json.")
    assert G.failing(ROSTER, STORE) == []


def _with(name, **changes):
    roster = copy.deepcopy(ROSTER)
    spot = next(s for s in roster if s.get("name") == name)
    spot.update(changes)
    return roster


def test_a_changed_break_type_is_caught():
    spot = next(s for s in ROSTER if s.get("name") == "Hillsboro Inlet")
    new = "reef" if spot.get("break_type") != "reef" else "beach"
    roster = _with("Hillsboro Inlet", break_type=new, break_type_source="researched")
    assert G.stale(roster, STORE) == [("hillsboro-inlet", "a fact it was written from has changed")]


def test_a_changed_offshore_wind_is_caught():
    # 45 degrees is 'northeast'; La Push First Beach's is not
    roster = _with("La Push First Beach", offshore_wind_deg=45)
    assert G.stale(roster, STORE) == [("la-push-first-beach", "a fact it was written from has changed")]


def test_a_change_too_small_to_change_a_word_is_not_caught():
    # the facts hold compass words, so a degree that rounds to the same point changes nothing
    spot = next(s for s in ROSTER if s.get("name") == "La Push First Beach")
    roster = _with("La Push First Beach", orientation_deg=spot["orientation_deg"] + 0.01)
    assert G.stale(roster, STORE) == []


def test_a_moved_spot_changes_its_neighbours_descriptions_too():
    spot = next(s for s in ROSTER if s.get("name") == "Topanga Beach")
    roster = _with("Topanga Beach", lat=spot["lat"] - 0.3)
    stale = dict(G.stale(roster, STORE))
    assert stale.get("topanga-beach") == "a fact it was written from has changed"
    assert len(stale) > 1, stale


def test_a_spot_with_no_description_is_caught():
    store = {k: v for k, v in STORE.items() if k != "la-push-first-beach"}
    assert G.stale(ROSTER, store) == [("la-push-first-beach", "no description yet")]
