"""pipeline/import_web_research.py and its committed record. Expected values written by hand."""
from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from pipeline import import_web_research as W

ROOT = Path(__file__).resolve().parents[2]
RECORD = json.loads(W.RECORD.read_text(encoding="utf-8"))
ROSTER = json.loads((ROOT / "pipeline" / "spots_enriched.json").read_text(encoding="utf-8"))

TINY = {"spots": {
    "alpha": {"break_type": {"value": "point", "url": "https://www.surfnerd.com/a", "quote": "Alpha is a right point break over sand."},
              "bottom": {"value": "sand", "url": "https://www.surfnerd.com/a", "quote": "Alpha is a right point break over sand."}},
    "beta": {"break_type": {"value": "beach", "url": "https://www.surfnerd.com/b", "quote": "Beta is a beach break."}}}}


def _roster():
    return [{"name": "Alpha", "break_type": "beach", "break_type_source": "model_recall", "bottom": None},
            {"name": "Beta", "break_type": "reef", "break_type_source": "reviewed"}]


def test_a_value_goes_in_with_its_source_page_and_quote_over_memory_not_over_a_review():
    roster = _roster()
    assert W.apply(roster, TINY) == 2
    a, b = roster
    assert (a["break_type"], a["break_type_source"], a["break_type_confidence"],
            a["break_type_source_url"], a["break_type_evidence"]) == (
        "point", "researched", "medium", "https://www.surfnerd.com/a", "Alpha is a right point break over sand.")
    assert (a["bottom"], a["bottom_source"], a["bottom_source_url"]) == ("sand", "researched", "https://www.surfnerd.com/a")
    assert (b["break_type"], b["break_type_source"]) == ("reef", "reviewed")     # a review stays
    assert W.apply(roster, TINY) == 0                                              # once only


def test_a_spot_not_exactly_once_in_the_roster_stops_the_import():
    with pytest.raises(SystemExit, match="gamma: 0 roster spots"):
        W.plan(_roster(), {"spots": {"gamma": TINY["spots"]["beta"]}})
    twice = _roster() + [{"name": "Alpha"}]
    with pytest.raises(SystemExit, match="alpha: 2 roster spots"):
        W.plan(twice, TINY)


def test_the_committed_roster_holds_every_recorded_value():
    """The import has run: nothing in the record is left to write, and each value is in the
    roster as 'researched' with its page."""
    assert [p for p in W.plan(ROSTER, RECORD) if p[4]] == []
    by = {W._slugify(s["name"]): s for s in ROSTER if s.get("is_valid_surf_spot") is not False}
    for slug, e in RECORD["spots"].items():
        for field in ("break_type", "bottom"):
            if field in e:
                s = by[slug]
                if s[f"{field}_source"] == "reviewed":         # a person's review outranks it
                    assert s[field] == e[field]["value"], (slug, field)   # (Destin Jetty: jetty)
                    continue
                assert (s[field], s[f"{field}_source"], s[f"{field}_source_url"]) == (
                    e[field]["value"], "researched", e[field]["url"]), (slug, field)


def test_the_record_holds_the_reviewed_pass():
    spots = RECORD["spots"]
    one = [e for e in spots.values() if e["pass"] == 1]
    two = [e for e in spots.values() if e["pass"] == 2]
    assert (len(one), sum("break_type" in e for e in one), sum("bottom" in e for e in one)) == (41, 28, 37)
    assert (len(two), sum("break_type" in e for e in two), sum("bottom" in e for e in two)) == (65, 50, 58)
    assert len(spots) == 106
    # the three calls Lukas approved
    assert spots["georgica-beach"]["break_type"]["url"].endswith("/georgia-east-hampton")
    assert spots["captiva"]["break_type"]["url"].endswith("/tween-waters")
    assert spots["sandy-hook"]["break_type"]["value"] == "point"
    # held back: farther than 5 km, about another place, or pages that disagree
    for slug in ("fire-island", "island-beach-state-park", "ocracoke-beach", "panama-city-beach-pier",
                 "port-aransas-jetty",
                 # pass 2: pinned over 5 km, about another place, pages that disagree or contradict
                 # themselves, and pages under another name pinned over 1 km away (Lukas)
                 "cocoa-beach-pier", "topsail-beach", "black-rock-point", "east-matunuck-state-beach",
                 "la-push-first-beach", "la-push-second-beach", "la-push-third-beach", "rialto-beach",
                 "fiji", "bruce-s-beach", "carolina-beach"):
        assert slug not in spots, slug
    for slug, field in (("monster-hole", "break_type"), ("upper-trestles", "bottom"),
                        ("boca-raton-inlet", "bottom"),
                        # a person's review says jetty; the page's "beach" is not kept against it
                        ("boca-raton-inlet", "break_type"), ("new-smyrna-beach-inlet", "break_type"),
                        ("surfside-jetty", "break_type"), ("pawleys-island", "bottom"),
                        ("monterey-beach", "bottom"), ("myrtle-beach-state-park", "break_type")):
        assert field not in spots.get(slug, {}), (slug, field)
    # the bottom mappings: a stated mix is mixed, boulders alone are rock
    assert spots["sharp-park"]["bottom"]["value"] == "mixed" and "boulders and sand" in spots["sharp-park"]["bottom"]["quote"]
    assert spots["chart-house"]["bottom"]["value"] == "rock" and "boulders" in spots["chart-house"]["bottom"]["quote"]
    assert "break_type" not in spots["matagorda-beach"] and "bottom" not in spots["ponquogue-beach"]
    # surf sites only, never wannasurf (its pages could not be loaded to confirm the quotes)
    for e in spots.values():
        for field in ("break_type", "bottom"):
            if field in e:
                assert e[field]["url"].startswith(("https://www.surfnerd.com/", "https://www.surf-forecast.com/")), e
                assert e[field]["quote"] and len(e[field]["quote"]) <= 300
