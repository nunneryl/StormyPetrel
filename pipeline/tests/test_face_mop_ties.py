"""The weekly MOP check's pairing among tied MOP points (scripts/mop_face_validation.py
match_nearest_by_facing).

CDIP's MOP list puts several points at one coordinate, each with its own shore normal. The check
took the first of them in file order, so Cronkhite (facing 231) was paired with MA045 (271) beside
MA048 (224). Among points within MATCH_TIE_M of the nearest distance it now takes the one whose
shore normal is closest to the spot's facing. The adoption path (mop_ca_rollout._match) is unchanged.

Hand-worked: on a synthetic cache, distances are along one meridian (1 deg of latitude = 111.195 km
on the 6371 km sphere haversine_m uses), so two points at the same coordinate are tied exactly and a
point 0.0001 deg further (11.1 m) is not.
"""
from __future__ import annotations

import json
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import mop_face_validation as MFV  # noqa: E402
import mop_ca_rollout as ROLL  # noqa: E402


def _cache(*pts):
    return {pid: {"lat": lat, "lon": -122.0, "shore_normal": sn, "url": f"u/{pid}_hindcast.nc"}
            for pid, lat, sn in pts}


SPOT = (37.0, -122.0)


def test_among_tied_points_the_one_facing_like_the_spot():
    c = _cache(("A", 37.01, 271.0), ("B", 37.01, 256.0), ("C", 37.01, 240.0), ("D", 37.01, 224.0))
    pid, meta, dist = MFV.match_nearest_by_facing(c, *SPOT, 231.0)
    assert pid == "D" and meta["shore_normal"] == 224.0          # 7 off, against C's 9
    assert dist == pytest.approx(1111.95, abs=0.05)
    assert ROLL._match(c, *SPOT)[0] == "A"                      # the adoption path: file order


def test_a_point_further_away_is_never_taken_for_its_facing():
    # E faces exactly like the spot but is 11.1 m further than the tied A and B: not tied.
    c = _cache(("A", 37.01, 271.0), ("B", 37.01, 256.0), ("E", 37.0101, 231.0))
    assert MFV.match_nearest_by_facing(c, *SPOT, 231.0)[0] == "B"


def test_within_the_tie_tolerance_counts_as_tied():
    # 0.000005 deg = 0.56 m further: within MATCH_TIE_M (1 m), so its facing wins.
    assert MFV.MATCH_TIE_M == 1.0
    c = _cache(("A", 37.01, 271.0), ("E", 37.010005, 231.0))
    assert MFV.match_nearest_by_facing(c, *SPOT, 231.0)[0] == "E"


def test_no_facing_keeps_the_nearest_in_file_order():
    c = _cache(("A", 37.01, 271.0), ("D", 37.01, 224.0))
    assert MFV.match_nearest_by_facing(c, *SPOT, None)[0] == "A"


def test_a_tied_point_with_no_shore_normal_comes_last():
    c = _cache(("A", 37.01, None), ("B", 37.01, 300.0))
    assert MFV.match_nearest_by_facing(c, *SPOT, 231.0)[0] == "B"   # 69 off still beats none
    c = _cache(("A", 37.01, None), ("B", 37.01, None))
    assert MFV.match_nearest_by_facing(c, *SPOT, 231.0)[0] == "A"


def test_points_with_no_coordinates_are_skipped():
    c = {"X": {"lat": None, "lon": None, "shore_normal": 231.0}, **_cache(("A", 37.01, 271.0))}
    assert MFV.match_nearest_by_facing(c, *SPOT, 231.0)[0] == "A"


def test_match_population_pairs_through_the_tie_break():
    c = _cache(("A", 37.01, 271.0), ("D", 37.01, 224.0))
    spot = {"name": "Test Spot", "lat": 37.0, "lng": -122.0, "orientation_deg": 231.0,
            "nwps_wfo": "mtr"}
    matched, rejected = MFV.match_population([spot], c)
    assert not rejected and matched[0][1]["mop_point"] == "D"
    assert matched[0][1]["shore_normal_delta"] == 7.0


# --------------------------------------------------------------------------- #
# On the committed MOP point list                                              #
# --------------------------------------------------------------------------- #

@pytest.mark.skipif(not os.path.exists(MFV.MOP_CACHE_PATH), reason="no MOP point list")
def test_cronkhite_and_seal_beach_jetty_on_the_committed_list():
    cache = MFV.load_cache()
    roster = {s["name"]: s for s in json.load(open(MFV.ROSTER))}
    for name, before, after in (("Cronkhite", "MA045", "MA048"),
                                ("Seal Beach Jetty", "OC645", "OC663")):
        s = roster[name]
        assert ROLL._match(cache, s["lat"], s["lng"])[0] == before, name
        pid, meta, _d = MFV.match_nearest_by_facing(cache, s["lat"], s["lng"], s["orientation_deg"])
        assert pid == after, name
    # the four Rodeo Cove points share one coordinate
    assert len({(cache[p]["lat"], cache[p]["lon"]) for p in ("MA045", "MA046", "MA047", "MA048")}) == 1
