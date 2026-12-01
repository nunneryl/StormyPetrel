"""MOP hours are rated against mop_optimal_swell_dir where a spot has one.

WHY. MOP's direction is nearshore (10-15 m contour), bent toward the shore normal; the forecast
days (WW3, NWPS) carry the open-ocean direction the surf guides' best is written in. At
Mavericks last winter's WNW-NW groundswell reached the MOP point 40 degrees nearer the shore
normal (2026-12-01 analysis, NDBC 46214 paired with MOP SM305). So a spot may store the guides'
open-ocean best in optimal_swell_dir and MOP's own in mop_optimal_swell_dir. Every MOP rating
path reads it through forecast.mop.mop_optimal; every other path, and every spot without the
field, is unchanged.

The expected gains are worked by hand from the shared rule (directional_gain: inside a window
the gain is cos^2 of half the offset from the optimal, floored at 0.25).
"""
from __future__ import annotations

import datetime
import json

import pipeline.enrich as E
import pipeline.forecast.mop as mop
from pipeline import star_preview as SP
from pipeline.forecast.mop import mop_optimal

ARCS = [{"min": 173, "max": 315, "span": 146}]   # Mavericks' committed window
SN = 221.0                                       # its MOP shore normal
_BASE = 1_780_000_000 - (1_780_000_000 % 3600)


def _iso(t):
    return datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _spot(**kw):
    s = {"name": "T", "swell_window_source": "cdip_mop", "mop_shore_normal": SN,
         "orientation_deg": SN, "swell_window_arcs": ARCS, "optimal_swell_dir": 300.0}
    s.update(kw)
    return s


def test_mop_optimal_prefers_the_new_field_and_falls_back():
    assert mop_optimal({"optimal_swell_dir": 300.0, "mop_optimal_swell_dir": 254.0}) == 254.0
    assert mop_optimal({"optimal_swell_dir": 300.0}) == 300.0
    assert mop_optimal({"optimal_swell_dir": 300.0, "mop_optimal_swell_dir": None}) == 300.0
    assert mop_optimal({"optimal_swell_dir": 300.0, "mop_optimal_swell_dir": 0.0}) == 0.0  # 0 is N, not "unset"
    assert mop_optimal({}) is None


def _rate(spot, dp):
    row = {"valid_time": _iso(_BASE), "stars": 1.0, "wind_mult": 1.0, "tide_mult": 1.0}
    series = {_BASE // 3600: (2.5, 15.0, dp, 2.4)}
    stats = mop.apply_mop_overrides({"T": [row]}, [spot], _fetch=lambda _s: series)
    assert stats["fed"] == 1, stats
    return row


def test_apply_mop_overrides_rates_against_the_mop_frame_best():
    """dp 254, MOP's own reading of a WNW groundswell at Mavericks.
    With mop_optimal_swell_dir 254: offset 0 -> gain 1.0.
    Without it (open-ocean 300): offset 46 -> cos^2(23 deg) = 0.847329... -> 0.847."""
    with_field = _rate(_spot(mop_optimal_swell_dir=254.0), 254.0)
    without = _rate(_spot(), 254.0)
    assert with_field["dir_gain"] == 1.0, with_field["dir_gain"]
    assert without["dir_gain"] == 0.847, without["dir_gain"]


def test_a_spot_without_the_field_rates_exactly_as_before():
    """The fallback is optimal_swell_dir itself, so the same spot rates identically whether or
    not mop_optimal is in the path: compare against mop_stars called with optimal_swell_dir."""
    s = _spot(optimal_swell_dir=244.0)
    row = _rate(s, 270.0)
    st, face, dg, *_ = mop.mop_stars(2.5, 15.0, 270.0, 2.4, SN, arcs=ARCS, optimal=244.0,
                                     chop=mop.chop_factors(2.5, 2.4), spot=s)
    assert row["dir_gain"] == round(dg, 3) and row["stars"] == st


def _mop_row(dp):
    return {"swell_source": "cdip_mop", "swell_dp": dp, "face_ft": 6.0, "period_quality": 1.0,
            "wind_mult": 1.0, "tide_mult": 1.0, "chop_mult": 1.0}


def test_star_preview_mop_path_reads_the_new_field():
    r = SP.rescore(_mop_row(254.0), _spot(mop_optimal_swell_dir=254.0))
    assert r["path"] == "cdip_mop" and r["gain"] == 1.0, r
    r0 = SP.rescore(_mop_row(254.0), _spot())
    assert round(r0["gain"], 3) == 0.847, r0


def test_star_preview_non_mop_paths_ignore_the_new_field():
    """A WW3 row is rated against optimal_swell_dir whatever mop_optimal_swell_dir says."""
    row = {"swell_source": "ww3", "face_ft": 6.0, "wind_mult": 1.0, "tide_mult": 1.0,
           "chop_mult": 1.0, "swell_1_hs": 2.4, "swell_1_tp": 15.0, "swell_1_dp": 300.0}
    a = SP.rescore(dict(row), _spot())
    b = SP.rescore(dict(row), _spot(mop_optimal_swell_dir=200.0))
    assert a["path"] == "ww3" and a["stars"] is not None, a
    assert a["gain"] == 1.0, a      # dp 300 on the open-ocean best, not 200
    assert a == b, (a, b)


def test_enrich_carries_the_field_for_exactly_these_spots():
    # 2026-12-01: the first three measured from MOP history; the second batch keeps each old
    # value, so their MOP-fed hours rate exactly as before.
    assert E._SPOT_MOP_OPTIMALS == {"mavericks-california": 254.0, "ocean-beach-sf": 264.0,
                                    "lunada-bay": 245.0,
                                    "swamis": 248.0, "torrey-pines-state-beach": 256.0,
                                    "leucadia": 244.0, "del-mar-beach": 252.0,
                                    "cardiff-reef": 248.0, "montara-state-beach": 256.0,
                                    "south-ocean-beach": 240.0}
    roster = {E._slug_for(s["name"]): s for s in json.loads(E.DEFAULT_ENRICHED_OUTPUT.read_text())}
    have = {k: s["mop_optimal_swell_dir"] for k, s in roster.items()
            if s.get("mop_optimal_swell_dir") is not None}
    assert have == E._SPOT_MOP_OPTIMALS, have
    for k in have:
        assert roster[k]["swell_window_source"] == "cdip_mop", k


def test_enrich_algo_2d_writes_the_field():
    s = {"name": "Mavericks, California", "lat": 37.4919, "lng": -122.5014,
         "swell_window_arcs": ARCS, "optimal_swell_dir": 244.0, "orientation_deg": 221.0,
         "swell_window_source": "cdip_mop"}
    out = E._enrich_one(s, skip_raycast=True, prior_arcs=None)
    assert out["optimal_swell_dir"] == 300.0, out.get("optimal_swell_dir")
    assert out["mop_optimal_swell_dir"] == 254.0, out.get("mop_optimal_swell_dir")


def test_second_batch_mop_hours_are_unchanged():
    """The second batch keeps the old stored best as mop_optimal_swell_dir, so on the MOP path
    the gain is what it was: mop_optimal returns exactly the pre-change optimal_swell_dir."""
    before = {"swamis": 248.0, "torrey-pines-state-beach": 256.0, "leucadia": 244.0,
              "del-mar-beach": 252.0, "cardiff-reef": 248.0, "montara-state-beach": 256.0,
              "south-ocean-beach": 240.0}
    roster = {E._slug_for(s["name"]): s for s in json.loads(E.DEFAULT_ENRICHED_OUTPUT.read_text())}
    for slug, old in before.items():
        assert mop_optimal(roster[slug]) == old, slug
        assert roster[slug]["optimal_swell_dir"] != old, slug
