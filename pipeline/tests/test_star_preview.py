"""pipeline/star_preview.py: re-scoring a published row against a different swell window.

Every expected star value is worked by hand from the published curves in pipeline/interpret.py,
never read back from rescore() or compare():

  size_score       0->0, 1->1, 2->2, 3->2.5, 4->3, 5->3.5, 6->4, 8->4.5, 10->5 (linear between)
  period_quality   12 s -> 0.95, 14 s -> 1.0 + 1/3 x 0.05 = 1.016667, 16 s -> 1.05
  period_factor    (WW3 table) 8 s -> 1.05, 12 s -> 1.15, 14 s -> 1.2, 16 s -> 1.25
  composite_stars  with wind, tide and chop at 1.0: round(2 x size x pq**0.25) / 2,
                   0 below 0.5 ft, clamped to 1..5 above it
  M_TO_FT          3.281
"""
from __future__ import annotations

from pipeline import star_preview as SP

# A window open 250-290 (pad 0: span == max - min), aimed at 270.
WEST = {"swell_window_arcs": [{"min": 250, "max": 290, "span": 40}],
        "optimal_swell_dir": 270, "orientation_deg": 270.0}
# Open 290-340 only, aimed at 315.
NW = {"swell_window_arcs": [{"min": 290, "max": 340, "span": 50}],
      "optimal_swell_dir": 315, "orientation_deg": 315.0}
# Open 0-60 only, aimed at 30: 270 is 90 degrees from its nearest edge (0).
NE = {"swell_window_arcs": [{"min": 0, "max": 60, "span": 60}],
      "optimal_swell_dir": 30, "orientation_deg": 30.0}

ONES = {"wind_mult": 1.0, "tide_mult": 1.0, "chop_mult": 1.0}


def _mop(**kw):
    row = {"swell_source": "cdip_mop", "swell_dp": 270.0, "swell_tp": 13.0, "face_ft": 4.0,
           "face_ft_raw": None, "period_quality": 1.0, **ONES}
    row.update(kw)
    return row


# --------------------------------------------------------------------------- #
# MOP: face x gain, the face fixed                                             #
# --------------------------------------------------------------------------- #

def test_mop_row_in_window_head_on():
    # gain 1 (270 is the optimal), eff 4.0 -> size 3.0, pq 1 -> 3.0 stars
    r = SP.rescore(_mop(), WEST)
    assert (r["stars"], r["gain"], r["dir"]) == (3.0, 1.0, 270.0)


def test_mop_row_inside_45_degrees_of_an_edge_is_on_the_040_rung():
    # 270 is 20 outside [290-340]: gain 0.40, eff 1.6 -> size 1.6 -> round(3.2)/2 = 1.5
    r = SP.rescore(_mop(), NW)
    assert (r["stars"], r["gain"]) == (1.5, 0.40)


def test_mop_row_90_degrees_outside_scores_nothing():
    # 270 is 90 from 0 and 150 from 60: not < 90, gain 0, eff 0 -> 0 stars
    r = SP.rescore(_mop(), NE)
    assert (r["stars"], r["gain"]) == (0.0, 0.0)


def test_mop_uses_the_raw_face_when_a_correction_divided_the_published_one():
    # face_ft 2.0 is the corrected display; the rater used face_ft_raw 4.0 -> 3.0 stars
    assert SP.rescore(_mop(face_ft=2.0, face_ft_raw=4.0), WEST)["stars"] == 3.0


def test_mop_aims_at_the_optimal_not_the_shore_normal():
    # Optimal 250, MOP shore normal 270, swell from 270 inside [250-290]: the in-window
    # gain is cos(20/2)**2 = cos(10)**2 = 0.969846, not the 1.0 aiming at the normal gives.
    spot = dict(WEST, optimal_swell_dir=250, mop_shore_normal=270.0)
    assert round(SP.rescore(_mop(), spot)["gain"], 6) == 0.969846


# --------------------------------------------------------------------------- #
# NWPS override: direction and period from the partitions, else dirpw/perpw   #
# --------------------------------------------------------------------------- #

def _nwps(**kw):
    row = {"swell_source": "nwps_height_ww3_dir", "face_ft": 8.0, "face_ft_raw": None,
           "swell_tp": 12.0, "dp": 300.0, "tp": 12.0,
           "swell_1_hs": 2.0, "swell_1_tp": 12.0, "swell_1_dp": 270.0, **ONES}
    row.update(kw)
    return row


def test_nwps_row_same_partition_same_window():
    # dir 270, per 12 (unchanged, so the face stays 8.0), gain 1: size(8) = 4.5,
    # pq 0.95**0.25 = 0.987258 -> 4.4427 -> round(8.885)/2 = 4.5
    r = SP.rescore(_nwps(), WEST)
    assert (r["stars"], r["gain"], r["dir"], r["path"]) == (4.5, 1.0, 270.0, "nwps_height_ww3_dir")


def test_nwps_row_partition_on_the_040_rung():
    # 270 is 20 outside [290-340]. Published under the window (legacy): gain 0.40, eff 3.2
    # -> size 2.6, x 0.987258 = 2.5669 -> round(5.134)/2 = 2.5. The rater now scores the
    # alignment only: cos²((270 - 315)/2) = cos²(22.5°) = 0.853553, eff 6.828427 -> size
    # 4.207107 x 0.987258 = 4.153500 -> round(8.307)/2 = 4.0.
    r = SP.legacy_rescore(_nwps(), NW)
    assert (r["stars"], r["gain"]) == (2.5, 0.40)
    r = SP.rescore(_nwps(), NW)
    assert (r["stars"], round(r["gain"], 6)) == (4.0, 0.853553)


def test_nwps_row_falls_back_to_dirpw_when_no_partition_keeps_gain():
    # The partition at 180 is 110 outside [290-340]: gain 0, so combine returns None and the
    # direction is the row's dirpw (dp 300) at perpw 12. 300 is inside, 15 off the optimal
    # 315: cos(7.5)**2 = 0.982963; eff 8 x 0.982963 = 7.8637 -> size 4.0 + 0.9319 x 0.5
    # = 4.4659, x 0.987258 = 4.4090 -> round(8.818)/2 = 4.5
    r = SP.rescore(_nwps(swell_1_dp=180.0), NW)
    assert (r["stars"], r["path"], r["dir"]) == (4.5, "nwps", 300.0)
    assert round(r["gain"], 6) == 0.982963


def test_nwps_row_face_follows_the_new_period():
    # Published at period 8 s (face 3.0); the window now picks a 16 s partition. The face
    # scales by period_factor 1.25 / 1.05: 3.0 x 1.190476 = 3.5714 -> size 2.7857;
    # pq 1.05**0.25 = 1.012272 -> 2.8199 -> round(5.640)/2 = 3.0. Unscaled it would be
    # size(3.0) = 2.5 x 1.012272 = 2.5307 -> 2.5.
    row = _nwps(face_ft=3.0, swell_tp=8.0, swell_1_hs=1.0, swell_1_tp=16.0, swell_1_dp=270.0)
    assert SP.rescore(row, WEST)["stars"] == 3.0


# --------------------------------------------------------------------------- #
# rate_spot rows                                                               #
# --------------------------------------------------------------------------- #

def _ww3(**kw):
    row = {"swell_source": "ww3", "face_ft": 99.0, "face_ft_raw": None, "period_quality": 0.5,
           "swell_1_hs": 1.0, "swell_1_tp": 14.0, "swell_1_dp": 270.0,
           "swell_2_hs": 1.0, "swell_2_tp": 8.0, "swell_2_dp": 180.0, **ONES}
    row.update(kw)
    return row


def test_ww3_row_recombines_the_partitions():
    # 270 in [250-290] on the optimal: gain 1. 180 is 70 outside: gain 0.15. Combined
    # hs = sqrt(1 + 0.15) = 1.072381; the 14 s partition dominates. face = 1.072381 x 1.2 x
    # 3.281 = 4.2222 -> size 3.1111, pq(14)**0.25 = 1.004141 -> 3.1240 -> round(6.248)/2
    # = 3.0. The stored face (99) and period quality (0.5) are NOT used on this path.
    r = SP.rescore(_ww3(), WEST)
    assert (r["stars"], r["gain"], r["dir"], r["path"]) == (3.0, 1.0, 270.0, "ww3")


def test_ww3_row_with_no_partition_left_is_not_replayable():
    r = SP.rescore(_ww3(swell_2_dp=270.0), NE)   # both at 270, 90 outside [0-60]
    assert r["stars"] is None and "not stored" in r["why"]


def test_nwps_path_row_uses_the_stored_direction_and_face():
    # No partitions: face 4.0 x gain on dp 270. Optimal None, so the target is the
    # orientation 270: gain 1 -> 3.0 stars.
    row = {"swell_source": "nwps_total", "face_ft": 4.0, "swell_dp": None, "dp": 270.0,
           "period_quality": 1.0, **ONES}
    spot = dict(WEST, optimal_swell_dir=None)
    r = SP.rescore(row, spot)
    assert (r["stars"], r["gain"], r["path"]) == (3.0, 1.0, "nwps_total")


# --------------------------------------------------------------------------- #
# compare(): only rows that reproduce are compared                             #
# --------------------------------------------------------------------------- #

def test_compare_counts_only_reproduced_rows():
    names = {1: ("A", "Hawaii"), 2: ("B", "California")}
    before = {"A": WEST, "B": WEST}
    after = {"A": NW, "B": WEST}
    rows = [
        dict(_mop(), spot_id=1, valid_time="2026-10-15T00:00:00+00:00", stars=3.0),  # 3.0 -> 1.5
        dict(_mop(), spot_id=1, valid_time="2026-10-15T01:00:00+00:00", stars=2.0),  # replays 3.0
        dict(_mop(), spot_id=2, valid_time="2026-10-15T00:00:00+00:00", stars=3.0),  # unchanged
    ]
    rep = SP.compare(rows, before, after, names)
    assert rep["replay"] == {"MOP NOT reproduced": 1, "MOP reproduced": 2}
    assert rep["compared"] == 2
    assert (rep["changed_spot_hours"], rep["changed_spots"]) == (1, 1)
    assert rep["delta_by_group"] == {"MOP": {-1.5: 1, 0.0: 1}}
    assert rep["delta_by_state"] == {"California": {0.0: 1}, "Hawaii": {-1.5: 1}}
    top = rep["top20"]
    assert [t["spot"] for t in top] == ["A"] and top[0]["changed_hours"] == 1
    ex = top[0]["example"]
    assert (ex["valid_time"], ex["gain_before"], ex["gain_after"],
            ex["stars_before"], ex["stars_after"]) == ("2026-10-15T00:00:00+00:00", 1.0, 0.4, 3.0, 1.5)


def test_compare_reports_rows_it_cannot_replay_by_reason():
    names = {1: ("A", "Hawaii")}
    rows = [dict(_ww3(swell_2_dp=270.0), spot_id=1, valid_time="t", stars=3.0)]
    rep = SP.compare(rows, {"A": NE}, {"A": NE}, names)
    assert rep["compared"] == 0
    assert list(rep["unreplayable"].values()) == [1]
    assert list(rep["unreplayable"])[0].startswith("WW3: ww3: no partition keeps any gain")


class _Recorder:
    """A stand-in Supabase client that records every method called on it."""

    def __init__(self, data):
        self.calls, self.args, self._data, self._table = [], [], data, None

    def __getattr__(self, name):
        def call(*args, **kw):
            self.calls.append(name)
            self.args.append((name, args))
            if name == "table":
                self._table = args[0]
            return self
        return call

    def execute(self):
        self.calls.append("execute")

        class R:
            data = self._data[self._table]
        return R()


def test_the_fetch_only_reads():
    """Read-only by construction: the fetch uses select/filter/order/range and nothing else."""
    client = _Recorder({"spots": [{"id": 1, "name": "A", "state": "Hawaii"}],
                        "forecasts": [{"spot_id": 1, "valid_time": "t"}]})
    names, rows = SP._fetch(client, "2026-10-15T00:00:00+00:00")
    assert names == {1: ("A", "Hawaii")} and rows == [{"spot_id": 1, "valid_time": "t"}]
    assert set(client.calls) == {"table", "select", "eq", "gte", "order", "range", "execute"}


def test_the_window_is_read_one_spot_at_a_time():
    """Run 11 timed out paging the whole window by OFFSET. Each forecasts read must now carry
    its spot's id, so it is a short range on the UNIQUE(spot_id, valid_time, source) key."""
    client = _Recorder({"spots": [{"id": 7, "name": "A", "state": "Hawaii"},
                                  {"id": 3, "name": "B", "state": "California"}],
                        "forecasts": []})
    SP._fetch(client, "2026-10-15T00:00:00+00:00")
    tables = [a[0] for n, a in client.args if n == "table"]
    assert tables == ["spots", "forecasts", "forecasts"]
    assert [a for n, a in client.args if n == "eq" and a[0] == "spot_id"] == [("spot_id", 3), ("spot_id", 7)]
    assert [a for n, a in client.args if n == "eq" and a[0] == "source"] == [("source", "nwps")] * 2


# --------------------------------------------------------------------------- #
# The tide preview: the stored tide_mult swapped on unverified preferences      #
# --------------------------------------------------------------------------- #
#
# Worked by hand. tide_mult enters composite_stars as tide_mult**0.15:
#   0.6**0.15 = exp(0.15 x ln 0.6) = exp(-0.076624) = 0.926238
#   0.8**0.15 = exp(0.15 x ln 0.8) = exp(-0.033472) = 0.967082
# A MOP row on WEST at 270 has gain 1.0; with wind, chop and period quality at 1.0,
# stars = round(2 x size x tide_mult**0.15) / 2, and size_score is 3 + 0.5 x (face - 4)
# between 4 and 5 ft:
#   face 4.9: size 3.45, 2 x size = 6.9
#       tide 0.6 -> 6.9 x 0.926238 = 6.391 -> 6 -> 3.0     (published)
#       tide 0.8 -> 6.9 x 0.967082 = 6.673 -> 7 -> 3.5     (damp:0.5 keeps 1 - 0.5 x 0.4 = 0.8)
#       tide 1.0 -> 6.9                    -> 7 -> 3.5     (neutral)
#   face 4.6: size 3.3, 2 x size = 6.6
#       tide 0.6 -> 6.6 x 0.926238 = 6.113 -> 6 -> 3.0     (published)
#       tide 0.8 -> 6.6 x 0.967082 = 6.383 -> 6 -> 3.0     (damp:0.5: no change)
#       tide 1.0 -> 6.6                    -> 7 -> 3.5     (neutral)

import pytest  # noqa: E402

TIDES = {1: {"tide_preference": "low", "tide_preference_source": "unattributed"},
         2: {"tide_preference": "low", "tide_preference_source": "scraped"},
         3: {"tide_preference": None, "tide_preference_source": None}}
TIDE_NAMES = {1: ("A", "Hawaii"), 2: ("B", "California"), 3: ("C", "Florida")}
TIDE_SPOTS = {"A": WEST, "B": WEST, "C": WEST}


def _tide_rows():
    return [
        dict(_mop(face_ft=4.9, tide_mult=0.6, tide_norm=0.9), spot_id=1, valid_time="t1", stars=3.0),
        dict(_mop(face_ft=4.6, tide_mult=0.6, tide_norm=0.9), spot_id=1, valid_time="t2", stars=3.0),
        dict(_mop(face_ft=4.9, tide_mult=0.6, tide_norm=0.9), spot_id=2, valid_time="t1", stars=3.0),
        dict(_mop(face_ft=4.9, tide_mult=1.0, tide_norm=0.1), spot_id=3, valid_time="t1", stars=3.5),
    ]


def _tide_compare(spec):
    _, f = SP.tide_mode(spec)
    return SP.compare(_tide_rows(), TIDE_SPOTS, TIDE_SPOTS, TIDE_NAMES,
                      row_after=SP.tide_row_after(TIDES, f))


@pytest.mark.parametrize("spec, tm, expected", [
    ("keep", 0.6, 0.6),
    ("neutral", 0.6, 1.0),
    ("neutral", 0.8, 1.0),
    ("damp:0.5", 0.6, 0.8),          # 1 - 0.5 x 0.4
    ("damp:0.25", 0.7, 0.925),       # 1 - 0.25 x 0.3
    ("damp:0.5", 1.0, 1.0),          # no penalty to keep
])
def test_tide_modes(spec, tm, expected):
    assert SP.tide_mode(spec)[1](tm) == pytest.approx(expected, abs=1e-12)


@pytest.mark.parametrize("spec", ["damp:0", "damp:1", "damp:1.5", "half", ""])
def test_a_tide_mode_outside_the_three_is_refused(spec):
    with pytest.raises(ValueError):
        SP.tide_mode(spec)


@pytest.mark.parametrize("source, expected", [
    ("reviewed", False), ("researched", False), ("scraped", False), ("model_recall", True),
    ("unattributed", True), ("derived_from_break_type", True), (None, True),
])
def test_unverified_means_no_cited_source(source, expected):
    assert SP.unverified({"tide_preference": "mid", "tide_preference_source": source}) is expected
    assert SP.unverified(None) is True


def test_neutral_lifts_both_unverified_off_tide_hours_and_leaves_the_scraped_spot():
    rep = _tide_compare("neutral")
    assert rep["replay"] == {"MOP reproduced": 4}
    assert (rep["changed_spot_hours"], rep["changed_spots"]) == (2, 1)
    assert rep["delta_by_state"] == {"California": {0.0: 1}, "Florida": {0.0: 1},
                                     "Hawaii": {0.5: 2}}
    top, = rep["top20"]
    assert (top["spot"], top["changed_hours"]) == ("A", 2)
    ex = top["example"]
    assert (ex["valid_time"], ex["tide_norm"], ex["tide_mult_before"], ex["tide_mult_after"],
            ex["stars_before"], ex["stars_after"]) == ("t1", 0.9, 0.6, 1.0, 3.0, 3.5)


def test_damping_by_half_moves_only_the_hour_near_the_boundary():
    rep = _tide_compare("damp:0.5")
    assert (rep["changed_spot_hours"], rep["changed_spots"]) == (1, 1)
    assert rep["delta_by_state"]["Hawaii"] == {0.0: 1, 0.5: 1}
    ex = rep["top20"][0]["example"]
    assert (ex["valid_time"], ex["stars_after"]) == ("t1", 3.5)
    assert ex["tide_mult_after"] == pytest.approx(0.8, abs=1e-12)


def test_keep_changes_nothing():
    rep = _tide_compare("keep")
    assert (rep["compared"], rep["changed_spot_hours"]) == (4, 0)


def test_the_swell_window_report_carries_no_tide_fields():
    rows = [dict(_mop(), spot_id=1, valid_time="t", stars=3.0)]
    rep = SP.compare(rows, {"A": WEST}, {"A": NW}, {1: ("A", "Hawaii")})
    assert "tide_mult_before" not in rep["top20"][0]["example"]


def test_the_tide_census():
    """The rater's rule: a researched preference is applied (mid is 1.0 inside [0.3, 0.7] and 0.7
    outside; low is 1.0 below 0.3, 0.8 below 0.7), an unattributed one rates 1.0 (since #251)."""
    tides = {1: {"tide_preference": "mid", "tide_preference_source": "researched"},
             2: {"tide_preference": "low", "tide_preference_source": "researched"},
             3: {"tide_preference": "mid", "tide_preference_source": "unattributed"}}
    rows = [{"spot_id": 1, "tide_norm": 0.5, "tide_mult": 1.0},     # mid in range: 1.0
            {"spot_id": 1, "tide_norm": 0.9, "tide_mult": 0.7},     # mid out of range: 0.7
            {"spot_id": 2, "tide_norm": 0.5, "tide_mult": 0.8},     # low, 0.3..0.7: 0.8
            {"spot_id": 2, "tide_norm": 0.1, "tide_mult": 0.6},     # low below 0.3 is 1.0, not 0.6
            {"spot_id": 1, "tide_norm": None, "tide_mult": None},
            {"spot_id": 3, "tide_norm": 0.9, "tide_mult": 1.0}]     # unattributed: 1.0, not 0.7
    c = SP.tide_census(rows, tides)
    assert c["spots"] == {"low / researched": 1, "mid / researched": 1, "mid / unattributed": 1}
    assert c["rows"] == 6
    assert c["tide_mult_by_preference"] == {"low": {"0.6": 1, "0.8": 1},
                                            "mid": {"0.7": 1, "1": 2, "None": 1}}
    assert c["hours_below_1_by_preference"] == {"low": 2, "mid": 1}
    # Ungated, spot 3's 1.0 at tide_norm 0.9 would be read as a wrong 0.7.
    assert c["tide_mult_from_tide_norm_and_preference"] == {"NOT reproduced": 1, "reproduced": 4}


def test_the_tide_fetch_only_reads():
    client = _Recorder({"spots": [{"id": 1, "tide_preference": "mid",
                                   "tide_preference_source": "unattributed"}]})
    assert SP._fetch_tides(client) == {1: {"tide_preference": "mid",
                                           "tide_preference_source": "unattributed"}}
    assert set(client.calls) == {"table", "select", "order", "range", "execute"}


def test_the_tide_fetch_without_the_source_column_reads_every_source_as_none():
    class NoSource(_Recorder):
        def execute(self):
            if any(n == "select" and "tide_preference_source" in a[0] for n, a in self.args):
                self.args.clear()
                raise RuntimeError("column spots.tide_preference_source does not exist")
            return super().execute()

    client = NoSource({"spots": [{"id": 1, "tide_preference": "mid"}]})
    assert SP._fetch_tides(client) == {1: {"tide_preference": "mid",
                                           "tide_preference_source": None}}


def test_the_cli_needs_arcs_or_tide():
    with pytest.raises(SystemExit):
        SP.main([])


# --------------------------------------------------------------------------- #
# 'rated': the rater's own rule, held to neutral                               #
# --------------------------------------------------------------------------- #
# The rows of _tide_rows, recomputed with interpret's rule from the row's tide_norm and the
# roster's source: low at tide_norm 0.9 is 0.6 when trusted, 1.0 when not (see the tide
# preview's hand arithmetic above for the stars).

def _rated(roster):
    return SP.compare(_tide_rows(), TIDE_SPOTS, TIDE_SPOTS, TIDE_NAMES,
                      row_after=SP.rated_row_after(roster, TIDE_NAMES))


ROSTER_AS_LIVE = {   # the sources TIDES holds, as a roster
    "A": dict(WEST, name="A", tide_preference="low", tide_preference_source="unattributed"),
    "B": dict(WEST, name="B", tide_preference="low", tide_preference_source="scraped"),
    "C": dict(WEST, name="C", tide_preference=None, tide_preference_source=None),
}


def test_rated_is_neutral_hour_for_hour_when_the_sources_agree():
    """The check that the rating publishes what the neutral preview showed: the same rows,
    the same changes, the same examples."""
    assert _rated(ROSTER_AS_LIVE) == _tide_compare("neutral")


def test_rated_keeps_a_trusted_penalty_and_lifts_an_untrusted_one():
    rep = _rated(ROSTER_AS_LIVE)
    assert (rep["changed_spot_hours"], rep["changed_spots"]) == (2, 1)
    assert rep["delta_by_state"]["California"] == {0.0: 1}     # B, scraped: 0.6 kept, 3.0
    assert rep["delta_by_state"]["Hawaii"] == {0.5: 2}         # A: 0.6 -> 1.0, 3.0 -> 3.5


def test_rated_reapplies_a_reviewed_preference_the_live_table_calls_unattributed():
    """'rated' reads the roster, as the rater does; a roster that trusts A's 'low' leaves its
    stored 0.6 in place, so nothing changes."""
    roster = dict(ROSTER_AS_LIVE, A=dict(ROSTER_AS_LIVE["A"], tide_preference_source="reviewed"))
    assert _rated(roster)["changed_spot_hours"] == 0



# --------------------------------------------------------------------------- #
# --nwps-shelter: the window's cut on NWPS rows                               #
# --------------------------------------------------------------------------- #
# Two spots, both WEST (open 250-290, pad 0, optimal 270): S in California with its node 1.5 km
# out, T in Hawaii with its node 0.6 km out. Each row has the dominant partition's hs = 2.0, so
# R = swell_hs / 2. Worked by hand:
#
#   S, 9-13 s inside:  r1 R 0.5, r2 R 0.7                 -> reference median 0.6
#   T, 9-13 s inside:  t1 R 0.5                           -> reference 0.5
#   r3  300 (10 out, 0.40)  R 0.30 -> R_rel 0.5   real (the boundary is inclusive)
#   r4  340 (50 out, 0.15)  R 0.06 -> R_rel 0.1
#   r5  300 + a 305 partition of hs 1.1: share 4 / 5.21 = 0.768 -> not attributable
#   r6  300 at 8 s (<=9 s band): R 0.4, no inside <=9 s reference at S -> no R_rel
#   r9  300 + a 305 partition of hs 1.0: share 4 / 5 = 0.8 -> attributable; R 0.18 -> R_rel 0.3
#       (its wind sea, hs 0.5, is not swell: counted, the share would be 4 / 5.25 = 0.762)
#   r12 300, no node swell height -> not attributable
#   r13 150 (100 out): no partition keeps gain
#   t2  300 (0.40)  R 0.45 -> R_rel 0.9   real
# Outside, attributable: r3 r4 r6 r9 t2; with a reference r3 r4 r9 t2, R_rel 0.5 0.1 0.3 0.9:
# median (0.3 + 0.5)/2 = 0.4, real 2 of 4.

SHELTER_NAMES = {1: ("S", "California"), 2: ("T", "Hawaii")}
SHELTER_SPOTS = {"S": dict(WEST, nwps_node_distance_m=1500.0),
                 "T": dict(WEST, nwps_node_distance_m=600.0)}


def _sh(sid, p1_dp, swell_hs, dirpw=None, tp=12.0, swell_dp=None, **kw):
    row = {"spot_id": sid, "swell_source": "nwps_height_ww3_dir", "swell_hs": swell_hs,
           "dp": dirpw, "swell_1_hs": 2.0, "swell_1_tp": tp, "swell_1_dp": p1_dp,
           "swell_dp": p1_dp if swell_dp is None else swell_dp}
    row.update(kw)
    return row


def _shelter_rows():
    return [
        _sh(1, 270.0, 1.0, dirpw=275.0),                        # r1
        _sh(1, 270.0, 1.4, swell_dp=999.0),                     # r2: published on another dir
        _sh(1, 300.0, 0.6, dirpw=280.0),                        # r3
        _sh(1, 340.0, 0.12, dirpw=330.0),                       # r4
        _sh(1, 300.0, 1.0, swell_2_hs=1.1, swell_2_tp=12.0, swell_2_dp=305.0),   # r5
        _sh(1, 300.0, 0.8, dirpw=300.0, tp=8.0),                # r6
        {"spot_id": 1, "swell_source": "nwps"},                 # r7: dirpw fallback
        {"spot_id": 1, "swell_source": "ww3"},                  # r8: not NWPS
        _sh(1, 300.0, 0.36, dirpw=299.0, swell_2_hs=1.0, swell_2_tp=12.0, swell_2_dp=305.0,
            wind_wave_hs=0.5, wind_wave_tp=4.0, wind_wave_dp=270.0),  # r9: wind sea not counted
        _sh(1, 300.0, None),                                    # r12
        _sh(1, 150.0, 1.0),                                     # r13
        _sh(2, 270.0, 1.0),                                     # t1
        _sh(2, 300.0, 0.9, dirpw=285.0),                        # t2
        {"spot_id": 9, "swell_source": "nwps"},                 # a spot the baseline lacks
    ]


def _shelter():
    return SP.shelter_report(_shelter_rows(), SHELTER_SPOTS, SHELTER_NAMES)


@pytest.mark.parametrize("tp, band", [(8.0, "<=9 s"), (9.0, "<=9 s"), (9.1, "9-13 s"),
                                      (13.0, "9-13 s"), (13.5, ">13 s")])
def test_period_band(tp, band):
    assert SP.period_band(tp) == band


@pytest.mark.parametrize("m, band", [(None, "unknown"), (999.0, "<1 km"), (1000.0, "1-2.5 km"),
                                     (2500.0, "1-2.5 km"), (2501.0, ">2.5 km")])
def test_node_band(m, band):
    assert SP.node_band(m) == band


@pytest.mark.parametrize("dp, rung", [(270.0, "inside"), (290.0, "inside"), (300.0, "0.40"),
                                      (334.9, "0.40"), (335.0, "0.15"), (150.0, "blocked")])
def test_window_rung(dp, rung):
    # 335 is 45 past 290: the 0.15 rung starts there, as in directional_gain. 150 is 100 out.
    assert SP.window_rung(dp, WEST["swell_window_arcs"]) == rung


def test_window_rung_with_no_window():
    assert SP.window_rung(10.0, []) == "no window"


def test_shelter_counts():
    rep = _shelter()
    assert rep["rows"] == 14
    assert rep["by_swell_source"] == {"nwps": 2, "nwps_height_ww3_dir": 11, "ww3": 1}
    assert rep["nwps_rows_without_a_spot"] == 1
    assert (rep["ww3_dir_rows"], rep["no_partition_keeps_gain"]) == (11, 1)
    assert rep["dominant_matches_published_direction"] == {False: 1, True: 9}
    assert rep["by_rung"] == {"0.15": 1, "0.40": 6, "inside": 3}
    assert rep["outside_not_attributable"] == {"share below 0.80": 1, "no node swell height": 1}


def test_shelter_inside_reference():
    # S: R 0.5 and 0.7; T: 0.5. Pairs (S, 9-13 s) and (T, 9-13 s); median of 0.5, 0.7, 0.5 = 0.5
    assert _shelter()["inside_reference"] == {"hours": 3, "spot_bands": 2, "median_R": 0.5}


def test_shelter_outside_overall_and_by_band():
    out = _shelter()["outside"]
    assert out["all"] == {"hours": 5, "with_reference": 4, "median_R_rel": 0.4,
                          "real_energy": 2, "real_share": 0.5}
    assert out["by_period_band"] == {
        "9-13 s": {"hours": 4, "with_reference": 4, "median_R_rel": 0.4, "real_energy": 2,
                   "real_share": 0.5},
        "<=9 s": {"hours": 1, "with_reference": 0, "median_R_rel": None, "real_energy": 0,
                  "real_share": None},
    }


def test_shelter_outside_by_state_rung_and_node():
    out = _shelter()["outside"]
    # California: r3 r4 r6 r9, R_rel 0.5 0.1 0.3 -> median 0.3, real 1 of 3.
    assert out["by_state"] == {
        "California": {"hours": 4, "with_reference": 3, "median_R_rel": 0.3, "real_energy": 1,
                       "real_share": 0.333},
        "Hawaii": {"hours": 1, "with_reference": 1, "median_R_rel": 0.9, "real_energy": 1,
                   "real_share": 1.0},
    }
    # 0.40: r3 r6 r9 t2, R_rel 0.5 0.3 0.9 -> median 0.5, real 2 of 3. 0.15: r4 alone.
    assert out["by_rung"] == {
        "0.15": {"hours": 1, "with_reference": 1, "median_R_rel": 0.1, "real_energy": 0,
                 "real_share": 0.0},
        "0.40": {"hours": 4, "with_reference": 3, "median_R_rel": 0.5, "real_energy": 2,
                 "real_share": 0.667},
    }
    assert out["by_node_distance"]["<1 km"] == out["by_state"]["Hawaii"]
    assert out["by_node_distance"]["1-2.5 km"] == out["by_state"]["California"]


def test_shelter_dirpw_on_outside_hours():
    # Outside: r3 280 in, r4 330 out, r5 none, r6 300 out, r9 299 out, r12 none, t2 285 in.
    assert _shelter()["dirpw_inside_window_on_outside_hours"] == {
        "False": 3, "None": 2, "True": 2}


def test_shelter_with_no_outside_hour():
    rep = SP.shelter_report([_sh(1, 270.0, 1.0)], SHELTER_SPOTS, SHELTER_NAMES)
    assert rep["outside"]["all"] == {"hours": 0, "with_reference": 0, "median_R_rel": None,
                                     "real_energy": 0, "real_share": None}


def test_no_gate_lifts_the_040_rung_to_the_alignment_term():
    # _nwps on NW was published at 2.5 on the 0.40 rung (test above). With no window the gain is
    # cos²((270 - 315)/2) = cos²(22.5°) = 0.853553: eff 8 x 0.853553 = 6.828427, size
    # 4 + 0.5 x 0.828427/2 = 4.207107, x 0.987258 = 4.153500 -> round(8.307)/2 = 4.0.
    names = {1: ("A", "Hawaii")}
    rows = [dict(_nwps(), spot_id=1, valid_time="t", stars=2.5),
            dict(_ww3(), spot_id=1, valid_time="t", stars=3.0)]    # not NWPS: not replayed
    rep = SP.no_gate_compare(rows, {"A": NW}, names)
    assert rep["replay"] == {"NWPS reproduced": 1}
    assert rep["delta_by_group"] == {"NWPS": {1.5: 1}}
    ex = rep["top20"][0]["example"]
    assert (ex["gain_before"], ex["gain_after"], ex["stars_after"]) == (0.4, 0.854, 4.0)


def test_ungated_removes_only_the_arcs():
    spots = {"A": dict(NW, name="A")}
    assert SP.ungated(spots) == {"A": dict(NW, name="A", swell_window_arcs=[])}
    assert spots["A"]["swell_window_arcs"] == NW["swell_window_arcs"]      # not mutated


def test_nwps_shelter_runs_on_its_own():
    with pytest.raises(SystemExit):
        SP.main(["--nwps-shelter", "--tide", "neutral"])
    with pytest.raises(SystemExit):
        SP.main(["--nwps-shelter", "--arcs", "x.json"])


# --------------------------------------------------------------------------- #
# The three NWPS replays: A (no window at all), B (the window picks the        #
# partition, no multiplier on the height), C (B on NWPS dirpw)                  #
# --------------------------------------------------------------------------- #
# On NW (open 290-340, optimal 315), face 8.0, every period 12 s (pq**0.25 = 0.987259), wind,
# tide and chop 1.0, so stars = round(2 x size(8 x gain) x 0.987259) / 2:
#   gain 1.0 -> size 4.5, 8.885 -> 4.5          gain 0.15 -> size 1.2, 2.369 -> 1.0
#   cos²(42.5°) = 0.543578 -> size 3.174312, 6.268 -> 3.0
#   cos²(22.5°) = 0.853553 -> 8.307 -> 4.0      cos²(7.5°) = 0.982963 -> 8.818 -> 4.5
# R1: one partition at 230, 60° outside the window: the 0.15 rung -> 1.0 published.
# R2: a 1.0 m partition at 315 (inside, gain 1, energy 1.0) and a 2.0 m one at 230 (energy
#     4 x 0.15 = 0.6): the window picks 315 -> 4.5 published. With no window the 230 one
#     weighs 4 x 0.543578 = 2.174 > 1.0 and wins: 3.0.

def _two(**kw):
    return _nwps(swell_1_hs=1.0, swell_1_dp=315.0, swell_2_hs=2.0, swell_2_tp=12.0,
                 swell_2_dp=230.0, **kw)


VARIANT_NAMES = {1: ("A", "Hawaii")}


def _variant_rows():
    return [dict(_nwps(swell_1_dp=230.0, dp=None), spot_id=1, valid_time="r1", stars=1.0),
            dict(_two(dp=330.0), spot_id=1, valid_time="r2", stars=4.5),
            dict(_ww3(), spot_id=1, valid_time="w", stars=3.0)]        # not NWPS: not replayed


def test_b_keeps_the_windows_partition_and_drops_only_the_multiplier():
    # R1: the same partition (230), gain 0.15 -> cos²(42.5°): 1.0 -> 3.0.
    r = SP._nwps_rescore(_nwps(swell_1_dp=230.0), NW, [])
    assert (r["stars"], r["dir"], r["path"]) == (3.0, 230.0, "nwps_height_ww3_dir")
    assert round(r["gain"], 6) == 0.543578
    # R2: the window still picks 315, so B is today's 4.5.
    assert SP._nwps_rescore(_two(), NW, [])["stars"] == 4.5


def test_a_lets_the_blocked_partition_win_and_its_direction_drive_the_gain():
    r = SP.rescore(_two(), SP.ungated({"A": NW})["A"])
    assert (r["stars"], r["dir"]) == (3.0, 230.0)


def test_c_reads_nwps_dirpw_when_the_row_has_one():
    # _nwps: the partition at 270 is published on the 0.40 rung (2.5); its dp 300 is dirpw.
    c = SP._nwps_rescore(_nwps(), NW, [], use_dirpw=True)
    assert (c["stars"], c["dir"], c["path"]) == (4.5, 300.0, "nwps_height_ww3_dir+dirpw")
    assert round(c["gain"], 6) == 0.982963
    b = SP._nwps_rescore(_nwps(), NW, [])
    assert (b["stars"], b["dir"]) == (4.0, 270.0)
    # No dirpw: C is B.
    assert SP._nwps_rescore(_nwps(dp=None), NW, [], use_dirpw=True) == SP._nwps_rescore(
        _nwps(dp=None), NW, [])


def test_c_on_a_dirpw_row_keeps_its_path():
    # No partition keeps gain on the window: the row already rates on dirpw (300).
    c = SP._nwps_rescore(_nwps(swell_1_dp=180.0), NW, [], use_dirpw=True)
    assert (c["dir"], c["path"]) == (300.0, "nwps")


def test_the_legacy_rule_reads_the_window_for_the_gain_and_the_rater_does_not():
    # Both pick 315 for R2 (the window chooses): 4.5 either way. At 230 alone (the 0.15
    # rung) the legacy gain is 0.15, the rater's cos²(42.5°) = 0.543578 -> 3.0 (see above).
    assert SP.legacy_rescore(_two(), NW)["stars"] == SP.rescore(_two(), NW)["stars"] == 4.5
    assert SP.legacy_rescore(_nwps(swell_1_dp=230.0), NW)["gain"] == 0.15
    r = SP.rescore(_nwps(swell_1_dp=230.0), NW)
    assert (r["stars"], round(r["gain"], 6), r["dir"]) == (3.0, 0.543578, 230.0)


def test_variant_a_report():
    rep = SP.no_gate_compare(_variant_rows(), {"A": NW}, VARIANT_NAMES)
    assert rep["replay"] == {"NWPS reproduced": 2}
    assert (rep["changed_spot_hours"], rep["ups"], rep["downs"]) == (2, 1, 1)
    assert rep["change_by_cause"] == {"down: another partition": 1, "up: same direction": 1}
    assert rep["delta_by_state"] == {"Hawaii": {-1.5: 1, 2.0: 1}}
    # R1 moves by 2.0 (> 1.5); R2's -1.5 is not more than 1.5.
    assert rep["spots_moving_over_1_5"] == [{"spot": "A", "state": "Hawaii", "hours_over": 1,
                                             "largest_up": 2.0, "largest_down": None}]


def test_variant_b_report():
    rep = SP.selected_alignment_compare(_variant_rows(), {"A": NW}, VARIANT_NAMES)
    assert (rep["changed_spot_hours"], rep["ups"], rep["downs"]) == (1, 1, 0)
    assert rep["change_by_cause"] == {"up: same direction": 1}
    ex = rep["top20"][0]["example"]
    assert (ex["valid_time"], ex["dir_before"], ex["dir_after"], ex["stars_after"]) == (
        "r1", 230.0, 230.0, 3.0)


def test_variant_c_report():
    # R1 has no dirpw: as B, 1.0 -> 3.0. R2's dirpw is 330: cos²(7.5°) -> 4.5, unchanged.
    rep = SP.selected_alignment_compare(_variant_rows(), {"A": NW}, VARIANT_NAMES, use_dirpw=True)
    assert (rep["changed_spot_hours"], rep["ups"], rep["downs"]) == (1, 1, 0)
    assert rep["delta_by_state"] == {"Hawaii": {0.0: 1, 2.0: 1}}


@pytest.mark.parametrize("before, after, cause", [
    ({"dir": 230.0, "path": "p"}, {"dir": 230.004, "path": "p"}, "same direction"),
    ({"dir": 359.999, "path": "p"}, {"dir": 0.0, "path": "p"}, "same direction"),
    ({"dir": 230.0, "path": "p"}, {"dir": 231.0, "path": "p"}, "another partition"),
    ({"dir": 300.0, "path": "nwps"}, {"dir": 230.0, "path": "nwps_height_ww3_dir"},
     "nwps -> nwps_height_ww3_dir"),
])
def test_change_cause(before, after, cause):
    assert SP.change_cause(before, after) == cause


def test_the_tide_preview_reports_no_direction_change():
    rep = _tide_compare("neutral")
    assert rep["change_by_cause"] == {"up: same direction": 2}
    assert (rep["ups"], rep["downs"], rep["spots_moving_over_1_5"]) == (2, 0, [])


def test_nwps_shelter_main_writes_the_measurement_and_all_three_replays(tmp_path, monkeypatch):
    import sys
    import types
    roster = tmp_path / "roster.json"
    roster.write_text('[{"name": "A", "swell_window_arcs": [{"min": 290, "max": 340, "span": 50}],'
                      ' "optimal_swell_dir": 315, "orientation_deg": 315.0}]')
    monkeypatch.setitem(sys.modules, "supabase", types.SimpleNamespace(create_client=lambda u, k: None))
    monkeypatch.setenv("SUPABASE_URL", "u")
    monkeypatch.setenv("SUPABASE_SERVICE_KEY", "k")
    # R4: _nwps on the 0.40 rung (2.5); its dirpw is 300. A and B: cos²(22.5°) -> 4.0 (+1.5);
    # C: cos²(7.5°) -> 4.5 (+2.0). So B and C differ here.
    rows = _variant_rows() + [dict(_nwps(), spot_id=1, valid_time="r4", stars=2.5)]
    monkeypatch.setattr(SP, "_fetch", lambda client, since: (VARIANT_NAMES, rows))
    out = tmp_path / "out.json"
    assert SP.main(["--nwps-shelter", "--baseline", str(roster), "--since", "S",
                    "--out", str(out)]) == 0
    import json
    got = json.loads(out.read_text())
    assert got["since"] == "S"
    assert got["no_gate"]["change_by_cause"] == {"down: another partition": 1,
                                                 "up: same direction": 2}
    assert got["variant_b"]["delta_by_state"] == {"Hawaii": {"0.0": 1, "1.5": 1, "2.0": 1}}
    assert got["variant_c"]["delta_by_state"] == {"Hawaii": {"0.0": 1, "2.0": 2}}
    assert got["variant_c"]["change_by_cause"] == {
        "up: nwps_height_ww3_dir -> nwps_height_ww3_dir+dirpw": 1, "up: same direction": 1}
    assert got["nwps_shelter"]["by_swell_source"] == {"nwps_height_ww3_dir": 3, "ww3": 1}
    assert got["rater"]["delta_by_state"] == got["variant_b"]["delta_by_state"]
    assert (got["rater_against_b"]["hours"], got["rater_against_b"]["equal"]) == (3, 3)


def test_the_big_movers_list_counts_hours_and_takes_the_largest():
    # R1 (+2.0) and R3: face 16 on the 0.15 rung, 16 x 0.15 = 2.4 -> size 2.2, 4.344 -> 2.0;
    # no window 16 x 0.543578 = 8.697 -> size 4.674311, 9.230 -> 4.5: +2.5.
    rows = [_variant_rows()[0],
            dict(_nwps(swell_1_dp=230.0, face_ft=16.0), spot_id=1, valid_time="r3", stars=2.0)]
    rep = SP.no_gate_compare(rows, {"A": NW}, VARIANT_NAMES)
    assert rep["spots_moving_over_1_5"] == [{"spot": "A", "state": "Hawaii", "hours_over": 2,
                                             "largest_up": 2.5, "largest_down": None}]


# --------------------------------------------------------------------------- #
# R: the rater replayed, against B                                             #
# --------------------------------------------------------------------------- #

def test_the_rater_replay_is_b_hour_for_hour():
    """R1 (0.15 rung, +2.0), R2 (the window picks 315, unchanged), R4 (0.40 rung, +1.5):
    the rater replayed through nwps_stars gives exactly B's stars, gains and directions."""
    rows = _variant_rows() + [dict(_nwps(), spot_id=1, valid_time="r4", stars=2.5)]
    m = SP.rater_against_b(rows, {"A": NW}, VARIANT_NAMES)
    assert (m["hours"], m["equal"], m["different"], m["not_replayable"]) == (3, 3, 0, 0)
    rep = SP.rater_compare(rows, {"A": NW}, VARIANT_NAMES)
    b = SP.selected_alignment_compare(rows, {"A": NW}, VARIANT_NAMES)
    assert rep["delta_by_state"] == b["delta_by_state"] == {"Hawaii": {0.0: 1, 1.5: 1, 2.0: 1}}
    assert rep["replay"] == {"NWPS reproduced": 3}


def test_the_rater_check_skips_rows_it_cannot_replay():
    """A spot the baseline lacks, and a row with no published swell period, are counted as
    not replayable and compared on neither side."""
    rows = [dict(_nwps(), spot_id=1, valid_time="r4", stars=2.5),
            dict(_nwps(), spot_id=9, valid_time="x", stars=2.5),
            dict(_nwps(swell_tp=None), spot_id=1, valid_time="y", stars=2.5)]
    m = SP.rater_against_b(rows, {"A": NW}, {**VARIANT_NAMES, 9: ("Z", "Hawaii")})
    assert (m["hours"], m["equal"], m["different"], m["not_replayable"]) == (1, 1, 0, 2)


def test_the_rater_check_lists_a_rater_that_disagrees_with_b(monkeypatch):
    """A stand-in rater that scores 1.0 everywhere disagrees with B on R4 (B: 4.0)."""
    monkeypatch.setattr(SP, "nwps_stars", lambda *a, **k: (1.0, 0.0, 0.853553, 1.0, 1.0))
    rows = [dict(_nwps(), spot_id=1, valid_time="r4", stars=2.5)]
    m = SP.rater_against_b(rows, {"A": NW}, VARIANT_NAMES)
    assert (m["hours"], m["equal"], m["different"]) == (1, 0, 1)
    ex, = m["examples"]
    assert (ex["spot"], ex["valid_time"], ex["rater"]["stars"], ex["b"]["stars"]) == (
        "A", "r4", 1.0, 4.0)


def test_the_rater_replay_calls_nwps_stars(monkeypatch):
    """Replaying the RATER means calling it: a stand-in nwps_stars is what rescore returns."""
    monkeypatch.setattr(SP, "nwps_stars", lambda *a, **k: (1.5, 0.0, 0.123, 1.0, 1.0))
    r = SP.rescore(_nwps(), NW)
    assert (r["stars"], r["gain"]) == (1.5, 0.123)


def test_the_rater_replay_aims_at_the_optimal_not_the_facing():
    """NW's window with the facing moved to 270 (optimal still 315). The partition at 270:
    about the optimal, cos²(22.5°) = 0.853553 -> 4.0 (see above); about the facing it would
    be cos²(0°) = 1.0."""
    spot = dict(NW, orientation_deg=270.0)
    r = SP.rescore(_nwps(), spot)
    assert (round(r["gain"], 6), r["stars"]) == (0.853553, 4.0)


# --------------------------------------------------------------------------- #
# The facing: the wind multiplier and the wind cap at another offshore bearing #
# --------------------------------------------------------------------------- #
# Worked by hand from interpret.wind_multiplier, wind_star_cap and composite_stars (exponent
# 0.35 on wind_mult, everything else 1.0, no MOP factors so no size scale):
#
#   wind from 90 at 8 m/s (15.5508 kt), offshore bearing 90: 0 deg off -> 1.2 (no blend at
#     5 m/s or more). Cap: offshore under 20 kt -> 5.0. Face 5.0 -> size 3.5;
#     1.2**0.35 = 1.065893 -> 3.730626 -> round(7.461)/2 = 3.5.
#   the same wind, offshore bearing 270: 180 deg off -> 0.55, onshore. Cap: 15.5508 kt less
#     the allowance 13 - 8 = 5 s is 10.55, under the 13 kt rung; but onshore at 8 m/s >= 6 m/s
#     -> 2.5 (the blown-out rung). 0.55**0.35 = 0.811177 -> 2.839120 -> 3.0, capped -> 2.5.
#   wind from 90 at 2 m/s (3.888 kt): blend 2/5 = 0.4. Bearing 90: 0.6 + 0.4 x 1.2 = 1.08,
#     1.08**0.35 = 1.027302 -> 3.595557 -> 3.5. Bearing 270: 0.6 + 0.4 x 0.55 = 0.82,
#     0.82**0.35 = 0.932899 -> 3.265147 -> 3.5; at 2 m/s neither cap applies.
#   no wind: wind_mult kept as stored (1.0) -> 3.5, cap 5.0.

FACE_BEFORE = dict(WEST, offshore_wind_deg=90.0)
FACE_AFTER = dict(WEST, orientation_deg=90.0, offshore_wind_deg=270.0)


def _windy(wind_dir=90.0, wind_speed=8.0, wind_mult=1.2, stars=3.5, **kw):
    row = _mop(face_ft=5.0, wind_dir=wind_dir, wind_speed=wind_speed, wind_mult=wind_mult,
               chop_ratio=None, stars=stars, valid_time="2026-11-17T00:00:00+00:00")
    row.update(kw)
    return row


def test_facing_changes_lists_only_spots_whose_facing_or_offshore_bearing_moved():
    before = {"A": FACE_BEFORE, "B": FACE_BEFORE, "C": dict(FACE_BEFORE), "D": FACE_BEFORE}
    after = {"A": FACE_AFTER, "B": FACE_BEFORE, "C": dict(FACE_BEFORE, offshore_wind_deg=91.0)}
    assert SP.facing_changes(before, after) == {
        "A": {"orientation_deg": [270.0, 90.0], "offshore_wind_deg": [90.0, 270.0]},
        "C": {"orientation_deg": [270.0, 270.0], "offshore_wind_deg": [90.0, 91.0]}}


def test_facing_rerate_recomputes_the_wind_multiplier_and_the_cap():
    assert SP.facing_rerate(_windy(), FACE_BEFORE, {}, None) == {"stars": 3.5, "wind_mult": 1.2}
    assert SP.facing_rerate(_windy(), FACE_AFTER, {}, None) == {"stars": 2.5, "wind_mult": 0.55}


def test_facing_rerate_blends_light_wind_toward_neutral():
    row = _windy(wind_speed=2.0, wind_mult=1.08)
    assert SP.facing_rerate(row, FACE_BEFORE, {}, None) == {"stars": 3.5, "wind_mult": 1.08}
    assert SP.facing_rerate(row, FACE_AFTER, {}, None) == {"stars": 3.5, "wind_mult": 0.82}


def test_facing_rerate_keeps_the_stored_multiplier_without_wind_or_bearing():
    row = _windy(wind_dir=None, wind_speed=None, wind_mult=1.0)
    assert SP.facing_rerate(row, FACE_AFTER, {}, None) == {"stars": 3.5, "wind_mult": 1.0}
    no_bearing = dict(FACE_AFTER, offshore_wind_deg=None)
    assert SP.facing_rerate(_windy(wind_mult=0.9), no_bearing, {}, None)["wind_mult"] == 0.9


def test_facing_rerate_reports_a_row_it_cannot_replay():
    r = SP.facing_rerate(_windy(swell_dp=None), FACE_BEFORE, {}, None)
    assert r["stars"] is None and r["why"].startswith("mop:")


def _facing_report():
    names = {1: ("A", "Florida"), 2: ("B", "California"), 3: ("C", "Hawaii")}
    before = {"A": FACE_BEFORE, "B": FACE_BEFORE}
    after = {"A": FACE_AFTER, "B": FACE_BEFORE}
    rows = [
        dict(_windy(), spot_id=1),                                        # 3.5 -> 2.5
        dict(_windy(wind_speed=2.0, wind_mult=1.08), spot_id=1),          # 3.5 -> 3.5
        dict(_windy(wind_mult=1.0), spot_id=1),                           # stale wind_mult
        dict(_windy(stars=3.0), spot_id=1),                               # stars differ
        dict(_windy(wind_dir=None, wind_speed=None, wind_mult=1.0), spot_id=1),
        dict(_windy(), spot_id=2),                                        # facing unchanged
        dict(_windy(), spot_id=3),                                        # in no spots file
    ]
    return SP.facing_compare(rows, before, after, names, {}, None)


def test_the_facing_gate_counts_rows_by_reason():
    rep = _facing_report()
    assert rep["spots_changed"] == 1
    assert rep["gate"] == {"MOP": {"not in both spots files or no published stars": 1,
                                   "reproduced": 4, "stars NOT reproduced": 1,
                                   "wind_mult NOT reproduced": 1}}
    assert rep["gate_not_reproduced"] == 2
    assert rep["gate_by_changed_spot"] == {"A": {"reproduced": 3, "stars NOT reproduced": 1,
                                                 "wind_mult NOT reproduced": 1}}
    assert [(e["why"], e["stored_wind_mult"], e["wind_mult"], e["published"], e["stars"])
            for e in rep["gate_examples"]] == [
        ("wind_mult NOT reproduced", 1.0, 1.2, 3.5, 3.5),
        ("stars NOT reproduced", 1.2, 1.2, 3.0, 3.5)]


def test_the_facing_change_by_source_state_and_spot():
    rep = _facing_report()
    assert rep["delta_by_group"] == {"MOP": {-1.0: 1, 0.0: 3}}
    assert rep["delta_by_state"] == {"California": {0.0: 1}, "Florida": {-1.0: 1, 0.0: 2}}
    assert rep["unchanged_spots_moved"] == []
    assert list(rep["per_spot"]) == ["A"]
    a = rep["per_spot"]["A"]
    assert (a["state"], a["hours"], a["ups"], a["downs"]) == ("Florida", 3, 0, 1)
    assert (a["orientation_deg"], a["offshore_wind_deg"]) == ([270.0, 90.0], [90.0, 270.0])
    assert a["by_source"] == {"MOP": {-1.0: 1, 0.0: 2}}
    assert a["by_wind_band"] == {"<=13 kt": {0.0: 1}, "<=20 kt": {-1.0: 1}, "no wind": {0.0: 1}}
    assert a["wind_class_moves"] == {"offshore -> onshore": 2}
    assert [(c["wind_kt"], c["wind_mult"], c["stars"], c["delta"]) for c in a["largest"]] == [
        (15.6, [1.2, 0.55], [3.5, 2.5], -1.0)]


def test_a_spot_whose_window_changes_but_not_its_facing_is_expected_to_move():
    # B keeps its facing but its window moves to NW: 270 is 20 deg outside [290-340], the 0.40
    # rung (see the MOP tests), eff 5.0 x 0.4 = 2.0 -> size 2.0 x 1.065893 = 2.131786 -> 2.0, a
    # drop of 1.5. Its window changed, so the row is counted apart, not as a self-check fault.
    names = {2: ("B", "California")}
    nw_same_facing = dict(NW, orientation_deg=270.0, offshore_wind_deg=90.0)
    rep = SP.facing_compare([dict(_windy(), spot_id=2)], {"B": FACE_BEFORE, "A": FACE_BEFORE},
                            {"B": nw_same_facing, "A": FACE_AFTER}, names, {}, None)
    assert rep["unchanged_spots_moved"] == []
    assert rep["window_changed_spots_moved"] == {"B": 1}


def test_a_spot_with_nothing_changed_that_moves_is_flagged_every_row(monkeypatch):
    # B: facing, window and optimal identical before and after. Its re-rate is made to move by
    # 0.5 on 25 hours (more than the 20 examples kept elsewhere): all 25 are listed and counted.
    names = {2: ("B", "California")}
    real = SP.facing_rerate

    def moved(row, spot, factors, m):
        out = dict(real(row, spot, factors, m))
        if spot is FACE_AFTER_B:
            out["stars"] = out["stars"] - 0.5
        return out
    FACE_AFTER_B = dict(FACE_BEFORE)
    monkeypatch.setattr(SP, "facing_rerate", moved)
    rows = [dict(_windy(), spot_id=2, valid_time=f"2026-11-{17 + h // 24:02d}T{h % 24:02d}:00:00+00:00")
            for h in range(25)]
    rep = SP.facing_compare(rows, {"B": FACE_BEFORE, "A": FACE_BEFORE},
                            {"B": FACE_AFTER_B, "A": FACE_AFTER}, names, {}, None)
    assert len(rep["unchanged_spots_moved"]) == 25
    assert {e["delta"] for e in rep["unchanged_spots_moved"]} == {-0.5}
    assert rep["window_changed_spots_moved"] == {}


def test_the_self_check_line_names_what_must_be_zero(capsys):
    rep = _facing_report()
    rep["unchanged_spots_moved"] = [{"spot": f"S{i}", "valid_time": "t", "delta": 0.5} for i in range(25)]
    rep["window_changed_spots_moved"] = {"Lovers Point": 8}
    SP._print_facing(rep, "now")
    out = capsys.readouterr().out
    assert ("SELF-CHECK: rows that moved at spots whose facing, window and optimal are all "
            "unchanged: 25 (must be 0)") in out
    assert out.count("  S") >= 25                              # all 25 listed, none cut at 20
    assert "rows that moved at spots whose window or optimal changed (expected; see " \
           "window_changed_spots): 8" in out and "  Lovers Point: 8 rows" in out


def test_star_preview_main_runs_the_gate_on_every_preview(tmp_path, monkeypatch):
    import json
    import sys
    import types
    monkeypatch.setitem(sys.modules, "supabase", types.SimpleNamespace(create_client=lambda u, k: None))
    monkeypatch.setenv("SUPABASE_URL", "u")
    monkeypatch.setenv("SUPABASE_SERVICE_KEY", "k")
    monkeypatch.setattr(SP, "load_face_factors", lambda: {})
    monkeypatch.setattr(SP, "_fetch", lambda client, since: ({1: ("A", "Florida")},
                                                             [dict(_windy(), spot_id=1)]))
    base, moved = tmp_path / "base.json", tmp_path / "moved.json"
    base.write_text(json.dumps([dict(FACE_BEFORE, name="A")]))
    moved.write_text(json.dumps([dict(FACE_AFTER, name="A")]))
    out = tmp_path / "out.json"
    assert SP.main(["--arcs", str(moved), "--baseline", str(base), "--since", "S",
                    "--out", str(out)]) == 0
    got = json.loads(out.read_text())
    assert got["facing"]["per_spot"]["A"]["by_source"] == {"MOP": {"-1.0": 1}}
    assert got["delta_by_group"] == {"MOP": {"0.0": 1}}       # the swell window: unchanged
    # Main against main: no facing moves, and the gate still runs.
    assert SP.main(["--arcs", str(base), "--baseline", str(base), "--since", "S",
                    "--out", str(out)]) == 0
    got = json.loads(out.read_text())["facing"]
    assert (got["spots_changed"], got["per_spot"]) == (0, {})
    assert got["gate"] == {"MOP": {"reproduced": 1}} and got["gate_not_reproduced"] == 0


def test_a_reproduced_row_the_new_geometry_cannot_replay_is_counted_apart_from_the_gate():
    # An MOP row needs a shore normal: with no mop_shore_normal and no facing there is none.
    names = {1: ("A", "Florida")}
    no_facing = dict(FACE_AFTER, orientation_deg=None)
    rep = SP.facing_compare([dict(_windy(), spot_id=1)], {"A": FACE_BEFORE}, {"A": no_facing},
                            names, {}, None)
    assert rep["gate_not_reproduced"] == 0
    assert rep["not_replayable_after"] == {
        "MOP: mop: direction, face, shore normal or period missing": 1}
    assert rep["delta_by_group"] == {} and rep["per_spot"]["A"]["hours"] == 0


# --------------------------------------------------------------------------- #
# Replay fidelity: the height round trip and the stored values' rounding       #
# --------------------------------------------------------------------------- #

def test_the_height_round_trip_no_longer_drops_a_half_foot_face_under_the_flat_line():
    from pipeline.interpret import M_TO_FT, face_ft, period_factor
    # The old recovery: 0.5 / (period_factor x M_TO_FT), then face_ft multiplies left to right
    # and gives 0.49999999999999994 at 4 s, under 0.5 (the flat line: 0 stars).
    naive = 0.5 / (period_factor(4.0, "ww3") * M_TO_FT)
    assert face_ft(naive, 4.0, "ww3") == 0.49999999999999994
    assert face_ft(SP._hs_for_face(0.5, 4.0), 4.0, "ww3") == 0.5


def test_the_recovered_face_is_never_below_the_stored_one():
    from pipeline.interpret import face_ft
    for face in (0.5, 0.51, 1.25, 2.37, 3.0, 7.83, 12.6):
        for tp in (4.0, 6.5, 9.0, 11.3, 14.0, 17.9):
            assert face_ft(SP._hs_for_face(face, tp), tp, "ww3") >= face


# A 1.25 ft MOP face with every multiplier 1.0 and no wind: size_score 1.25, raw 1.25,
# round(2.5) = 2 (Python rounds a half to even) -> 1.0 star. A rater that saw 1.2525 ft
# (stored as 1.25) got round(2.505) = 3 -> 1.5. Half a stored step up (0.0025) gives 1.5 back.
EDGE = _mop(face_ft=1.25, wind_dir=None, wind_speed=None, wind_mult=1.0, chop_ratio=None,
            stars=1.5, valid_time="2026-11-17T01:00:00+00:00")


def test_a_miss_on_a_half_star_edge_is_within_stored_precision():
    assert SP.facing_rerate(EDGE, FACE_BEFORE, {}, None)["stars"] == 1.0
    assert SP.within_stored_precision(EDGE, FACE_BEFORE, {}, None) is True


def test_a_miss_no_rounding_explains_is_not():
    # 3.5 stars at a 5.0 ft face with wind_mult 1.2 (see the facing tests): 2 x raw = 7.461, so
    # 3.0 needs 2 x raw under 6.5, far outside half a stored step.
    assert SP.within_stored_precision(_windy(stars=3.0), FACE_BEFORE, {}, None) is False


def test_the_gate_lists_misses_within_stored_precision_apart_and_does_not_fail_on_them():
    names = {1: ("A", "Florida")}
    rows = [dict(EDGE, spot_id=1), dict(_windy(stars=3.0), spot_id=1), dict(_windy(), spot_id=1)]
    rep = SP.facing_compare(rows, {"A": FACE_BEFORE}, {"A": FACE_BEFORE}, names, {}, None)
    assert rep["gate"] == {"MOP": {"reproduced": 1, "stars NOT reproduced": 1,
                                   "stars within stored precision": 1}}
    assert (rep["gate_not_reproduced"], rep["gate_within_stored_precision"]) == (1, 1)
    assert [(e["why"], e["published"], e["stars"]) for e in rep["gate_within_precision_examples"]] \
        == [("stars within stored precision", 1.5, 1.0)]
    assert [(e["why"], e["published"]) for e in rep["gate_examples"]] == [
        ("stars NOT reproduced", 3.0)]
    assert rep["delta_by_group"] == {"MOP": {0.0: 1}}         # only the reproduced row compared


def test_an_nwps_row_at_half_a_foot_replays_at_one_star_not_zero():
    # 0.50 ft at 4 s, the partition in the window on the optimal (gain 1): the face comes back
    # 0.50, not under the flat line, so composite_stars clamps to its 1.0 floor. The old
    # recovery gave 0.49999999999999994 -> 0.0 stars.
    row = _nwps(face_ft=0.5, swell_tp=4.0, tp=4.0, dp=270.0, swell_1_hs=0.2, swell_1_tp=4.0,
                swell_1_dp=270.0, wind_dir=None, wind_speed=None, chop_ratio=None, stars=1.0)
    assert SP.facing_rerate(row, FACE_BEFORE, {}, None)["stars"] == 1.0


def test_the_recovery_steps_down_to_an_exact_height_when_the_quotient_lands_above():
    from pipeline.interpret import M_TO_FT, face_ft, period_factor
    # 0.53 ft at 14 s: the plain quotient comes back 0.5300000000000001; one step down is exact.
    assert face_ft(0.53 / (period_factor(14.0, "ww3") * M_TO_FT), 14.0, "ww3") == 0.5300000000000001
    assert face_ft(SP._hs_for_face(0.53, 14.0), 14.0, "ww3") == 0.53


def test_only_the_face_half_step_explains_this_miss():
    # Stored 1.247 ft: 2 x raw = 2.494 -> 1.0 star; all four multipliers half a step up only
    # make it 2.494 x 1.0005 = 2.49525 -> still 1.0; 1.252 ft (half a 2-decimal step up) gives
    # 2.504 -> 1.5, the published stars.
    row = _mop(face_ft=1.247, wind_dir=None, wind_speed=None, wind_mult=1.0, chop_ratio=None,
               stars=1.5)
    assert SP.facing_rerate(row, FACE_BEFORE, {}, None)["stars"] == 1.0
    assert SP.within_stored_precision(row, FACE_BEFORE, {}, None) is True


def test_only_the_multipliers_half_step_explains_this_miss():
    # 12 ft is on size_score's plateau (5.0 from 10 ft), so the face's rounding moves nothing.
    # wind_mult 0.863: 0.863**0.35 = 0.949740 -> 2 x raw = 9.4974 -> 4.5 stars. All four
    # multipliers half a step up: 0.8635**0.35 x 1.0005**0.65 = 0.950241 -> 9.5024 -> 5.0.
    row = _mop(face_ft=12.0, wind_dir=None, wind_speed=None, wind_mult=0.863, chop_ratio=None,
               stars=5.0)
    assert SP.facing_rerate(row, FACE_BEFORE, {}, None)["stars"] == 4.5
    assert SP.within_stored_precision(row, FACE_BEFORE, {}, None) is True


def test_compare_breaks_down_each_spot_whose_window_moved_by_source():
    # The rows of test_compare_counts_only_reproduced_rows: A moves WEST -> NW (its one
    # reproduced hour 3.0 -> 1.5, see there), B keeps WEST and is not listed.
    names = {1: ("A", "Hawaii"), 2: ("B", "California")}
    rows = [
        dict(_mop(), spot_id=1, valid_time="2026-10-15T00:00:00+00:00", stars=3.0),
        dict(_mop(), spot_id=1, valid_time="2026-10-15T01:00:00+00:00", stars=2.0),
        dict(_mop(), spot_id=2, valid_time="2026-10-15T00:00:00+00:00", stars=3.0),
    ]
    rep = SP.compare(rows, {"A": WEST, "B": WEST}, {"A": NW, "B": WEST}, names)
    assert list(rep["window_changed_spots"]) == ["A"]
    a = rep["window_changed_spots"]["A"]
    assert (a["optimal_swell_dir"], a["hours"], a["by_source"]) == ([270, 315], 1, {"MOP": {-1.5: 1}})
    assert a["swell_window_arcs"] == [WEST["swell_window_arcs"], NW["swell_window_arcs"]]
    # the window detail (window_spot_detail): the one hour is a loss of 1.5, over the 0.5 flag
    assert (a["ups"], a["downs"], a["biggest_up"]) == (0, 1, None)
    assert a["biggest_down"]["delta"] == -1.5 and [e["delta"] for e in a["losses_over_0_5"]] == [-1.5]


def _h(t, dir_b, dir_a, sb, sa):
    b = {"dir": dir_b, "stars": sb, "path": "WW3"}
    a = {"dir": dir_a, "stars": sa, "path": "WW3"}
    return (t, b, a, round(sa - sb, 1))


def test_window_spot_detail_counts_flags_and_calls_out_the_w_nw_hours():
    hours = [
        _h("t1", 275.0, 275.0, 2.0, 3.5),   # W, up 1.5 (the best moved onto it)
        _h("t2", 200.0, 200.0, 3.0, 2.0),   # S, down 1.0: flagged (> 0.5)
        _h("t3", 200.0, 290.0, 3.0, 2.5),   # another partition takes over from the WNW: down 0.5
        _h("t4", 180.0, 180.0, 2.0, 2.0),   # no change
        _h("t5", 310.0, 310.0, 1.0, 1.5),   # NW, up 0.5
    ]
    d = SP.window_spot_detail(hours)
    assert (d["hours"], d["ups"], d["downs"]) == (5, 2, 2)
    assert d["biggest_up"]["valid_time"] == "t1" and d["biggest_down"]["valid_time"] == "t2"
    assert [e["valid_time"] for e in d["losses_over_0_5"]] == ["t2"]       # 0.5 exactly is not over
    assert d["losses_over_0_5"][0]["cause"] == "same direction"
    # W-NW (250-330 either side): t1, t3 (after 290) and t5
    assert (d["wnw_hours"], d["wnw_ups"], d["wnw_downs"]) == (3, 2, 1)
    assert d["wnw_delta"] == {-0.5: 1, 0.5: 1, 1.5: 1}


def test_the_w_nw_band():
    assert SP.in_band(250.0) and SP.in_band(330.0) and SP.in_band(-80.0)       # 280
    assert not SP.in_band(249.9) and not SP.in_band(331.0) and not SP.in_band(None)


def test_window_changes_lists_a_spot_whose_optimal_alone_or_window_alone_moves():
    only_optimal = dict(WEST, optimal_swell_dir=280)
    only_window = dict(WEST, swell_window_arcs=[{"min": 250, "max": 300, "span": 50}])
    got = SP.window_changes({"A": WEST, "B": WEST, "C": WEST},
                            {"A": only_optimal, "B": only_window, "C": dict(WEST)})
    assert sorted(got) == ["A", "B"]
    assert got["A"]["optimal_swell_dir"] == [270, 280]
    assert got["B"]["swell_window_arcs"][1] == [{"min": 250, "max": 300, "span": 50}]


def test_the_window_compare_reads_the_wired_rater(monkeypatch):
    """Run 85 compared 0 of Leadbetter Beach's 117 hours: the bare rescore leaves out the
    calibration factor, so a calibrated spot's hours did not reproduce and were dropped.
    wired_rescore keeps rescore's direction, gain and path and takes the wired rater's stars."""
    seen = []
    monkeypatch.setattr(SP, "rescore", lambda row, spot: {"stars": 1.0, "gain": 0.5, "dir": 270.0,
                                                          "path": "nwps", "eff": 3.0, "pq": 1.0,
                                                          "tp": 12.0})
    monkeypatch.setattr(SP, "spot_factor", lambda spot, factors, slug: factors.get(spot["name"]))

    def fake_wired(row, spot, rb, factor, m):
        seen.append((factor, m))
        return 2.5
    monkeypatch.setattr(SP, "wired_rater", fake_wired)
    got = SP.wired_rescore({"A": 0.8}, 1.1)({"stars": 2.5}, {"name": "A"})
    assert got == {"stars": 2.5, "gain": 0.5, "dir": 270.0, "path": "nwps", "eff": 3.0,
                   "pq": 1.0, "tp": 12.0}
    assert seen == [(0.8, 1.1)]
    monkeypatch.setattr(SP, "rescore", lambda row, spot: {"stars": None, "why": "x"})
    assert SP.wired_rescore({}, None)({}, {"name": "A"}) == {"stars": None, "why": "x"}


def test_the_window_compare_s_after_side_keeps_the_baseline_wind_bearing(monkeypatch):
    got = []
    monkeypatch.setattr(SP, "rescore", lambda row, spot: got.append(spot["offshore_wind_deg"]) or
                        {"stars": 1.0, "gain": 1.0, "dir": 0.0, "path": "nwps", "eff": 1.0,
                         "pq": 1.0, "tp": 10.0})
    monkeypatch.setattr(SP, "wired_rater", lambda row, spot, rb, factor, m: 1.0)
    SP.wired_rescore({}, None, wind_from={"A": {"offshore_wind_deg": 45}})(
        {}, {"name": "A", "offshore_wind_deg": 90})
    assert got == [45]


# --------------------------------------------------------------------------- #
# A new face-factors file against the published one (--factors-old/--factors-new) #
# --------------------------------------------------------------------------- #
# The rater is stood in by a rule worked by hand: stars = 2.0 x M / F (F = 1.0 where the spot
# has no factor), so each hour's before and after can be read off the factors. Old file: A 2.0,
# B 1.0, C 1.0 -> M_old = 1.0 (median of 1.0, 1.0, 2.0). New file: A 1.0, B 1.0, C 4.0 ->
# M_new = 1.0. A: 2 x 1/2 = 1.0 -> 2 x 1/1 = 2.0 (+1.0). B: 2.0 -> 2.0. C: 2.0 -> 0.5 (-1.5).
# D (no factor in either): 2.0 -> 2.0. B's second hour is published 3.0, which the old factors do
# not give (2.0): it is not reproduced and not compared.
FACTOR_NAMES = {1: ("A", "California"), 2: ("B", "California"), 3: ("C", "California"),
                4: ("D", "California")}


def _factor_rows():
    return [{"spot_id": 1, "valid_time": "t1", "stars": 1.0},
            {"spot_id": 2, "valid_time": "t1", "stars": 2.0},
            {"spot_id": 2, "valid_time": "t2", "stars": 3.0},
            {"spot_id": 3, "valid_time": "t1", "stars": 2.0},
            {"spot_id": 4, "valid_time": "t1", "stars": 2.0}]


def _factor_patch(monkeypatch, calls):
    monkeypatch.setattr(SP, "rescore", lambda row, spot: {"stars": 1.0, "why": None})
    monkeypatch.setattr(SP, "_slug", lambda name: name.lower())

    def rater(row, spot, rb, factor, m):
        calls.append((spot["name"], factor, m))
        return 2.0 * m / (factor or 1.0)
    monkeypatch.setattr(SP, "wired_rater", rater)


def test_a_new_factors_file_moves_only_the_hours_its_factors_move(monkeypatch):
    calls = []
    _factor_patch(monkeypatch, calls)
    old = {"a": {"factor": 2.0}, "b": {"factor": 1.0}, "c": {"factor": 1.0}}
    new = {"a": {"factor": 1.0}, "b": {"factor": 1.0}, "c": {"factor": 4.0}}
    spots = {n: {"name": n} for n in "ABCD"}
    rep = SP.factors_compare(_factor_rows(), spots, FACTOR_NAMES, old, new)
    assert (rep["median_factor_old"], rep["median_factor_new"]) == (1.0, 1.0)
    assert rep["replay"] == {"NOT reproduced": 1, "reproduced": 4}
    assert (rep["compared_hours"], rep["changed_hours"], rep["up_hours"], rep["down_hours"]) == (4, 2, 1, 1)
    assert rep["delta_hours"] == {"-1.5": 1, "0.0": 2, "1.0": 1}
    assert (rep["spots_compared"], rep["spots_changed"], rep["spots_up"], rep["spots_down"]) == (4, 2, 1, 1)
    c, a = rep["most_moved"]                                   # largest mean change first
    assert (c["spot"], c["factor_old"], c["factor_new"], c["mean_change"], c["max_down"]) == (
        "C", 1.0, 4.0, -1.5, -1.5)
    assert (a["spot"], a["mean_change"], a["max_up"], a["changed"], a["hours"]) == ("A", 1.0, 1.0, 1, 1)
    # before with each spot's old factor and the old M, after with the new ones
    assert ("A", 2.0, 1.0) in calls and ("A", 1.0, 1.0) in calls and ("D", None, 1.0) in calls


def test_the_median_factor_moves_spots_with_no_factor_too(monkeypatch):
    _factor_patch(monkeypatch, [])
    old = {"a": {"factor": 1.0}}                               # M_old 1.0: D published 2.0
    new = {"a": {"factor": 2.0}}                               # M_new 2.0: D 4.0
    rows = [{"spot_id": 4, "valid_time": "t1", "stars": 2.0}]
    rep = SP.factors_compare(rows, {"D": {"name": "D"}}, FACTOR_NAMES, old, new)
    assert rep["delta_hours"] == {"2.0": 1} and rep["most_moved"][0]["factor_new"] is None


def test_the_shown_height_under_a_factor_and_with_none():
    """shown_face, worked by hand (the Steamer Lane fixture of test_face_correction): raw 7.71.
    A factor 3.0 shows 7.71 / 3.0 = 2.57. With none: an NWPS-override hour shows the surf height,
    Hs 7.71 / (period_factor(13.0, 'ww3') 1.175 x 3.281) = 1.99991 m at 13.0 s, broken at
    0.78 x depth from 10 m: Hb 8.33851 ft x 0.70 = 5.84; any other hour shows the raw face."""
    spot = {"swell_window_arcs": [{"min": 180, "max": 260, "span": 84}], "orientation_deg": 220.0}
    row = {"face_ft": 2.57, "face_ft_raw": 7.71, "swell_tp": 13.0, "swell_dp": 220.0,
           "swell_source": "nwps"}
    assert SP.shown_face(row, spot, 3.0) == 2.57
    assert SP.shown_face(row, spot, None) == 5.84
    assert SP.shown_face(dict(row, swell_source="ww3"), spot, None) == 7.71
    assert SP.shown_face({"face_ft": None}, spot, None) is None


def test_the_switch_to_no_factors_moves_heights_and_stars_only_where_there_was_a_factor(monkeypatch):
    """--factors-new none: the old file against no factors. A stand-in rater, stars = 2.0 x M / F
    with a missing M or F read as 1.0, and the shown height as raw / F (raw with no factor).
    M_old = median(2.0, 1.0) = 1.5; with no factors M is None.
      A (F 2.0, raw 4.0): stars 2.0 x 1.5 / 2.0 = 1.5 -> 2.0 x 1 / 1 = 2.0; height 2.0 -> 4.0.
      B (F 1.0, raw 3.0): stars 3.0 -> 2.0; height 3.0 -> 3.0.
      D (no factor, Oregon): stars 3.0 -> 2.0, because this stand-in's M reaches every spot (the
        real rater applies M only where F is set); height 5.0 -> 5.0."""
    monkeypatch.setattr(SP, "rescore", lambda row, spot: {"stars": 1.0, "why": None})
    monkeypatch.setattr(SP, "_slug", lambda name: name.lower())
    monkeypatch.setattr(SP, "wired_rater", lambda row, spot, rb, f, m: 2.0 * (m or 1.0) / (f or 1.0))
    monkeypatch.setattr(SP, "shown_face", lambda row, spot, f: round(row["face_ft_raw"] / (f or 1.0), 2))
    names = {1: ("A", "California"), 2: ("B", "California"), 4: ("D", "Oregon")}
    rows = [{"spot_id": 1, "valid_time": "t1", "stars": 1.5, "face_ft": 2.0, "face_ft_raw": 4.0},
            {"spot_id": 2, "valid_time": "t1", "stars": 3.0, "face_ft": 3.0, "face_ft_raw": 3.0},
            {"spot_id": 4, "valid_time": "t1", "stars": 3.0, "face_ft": 5.0, "face_ft_raw": 5.0}]
    spots = {n: {"name": n} for n in "ABD"}
    rep = SP.factors_compare(rows, spots, names, {"a": {"factor": 2.0}, "b": {"factor": 1.0}}, {})
    h = rep["height"]
    assert (h["reproduced"], h["not_reproduced"], h["changed_hours"]) == (3, 0, 1), h
    assert h["changed_by_state"] == {"California": 1}
    # after / before: A 4.0 / 2.0 = 2.0, B 1.0, D 1.0 -> sorted [1, 1, 2]: p25 1.0, median 1.0
    assert h["ratio_after_over_before"] == {"n": 3, "p25": 1.0, "median": 1.0, "p75": 2.0}
    assert h["spots_changed"] == 1 and h["most_raised"][0]["spot"] == "A"
    assert (h["most_raised"][0]["height_before"], h["most_raised"][0]["height_after"]) == (2.0, 4.0)
    assert rep["star_changes_by_state"] == {"California": 2, "Oregon": 1}


def test_factors_new_none_means_no_factors(monkeypatch, capsys):
    """--factors-new none loads nothing for the new side."""
    seen = {}
    monkeypatch.setattr(SP, "_fetch", lambda client, since: ({}, []))
    monkeypatch.setattr(SP, "_by_name", lambda path: {})
    monkeypatch.setattr(SP, "load_face_factors", lambda path=None: {"x": {"factor": 2.0}})
    monkeypatch.setattr(SP, "factors_compare",
                        lambda rows, before, names, old, new: seen.update(old=old, new=new) or
                        {"median_factor_old": 2.0, "median_factor_new": None})
    monkeypatch.setattr(SP, "_print_factors", lambda rep, since: None)
    monkeypatch.setenv("SUPABASE_URL", "http://x")
    monkeypatch.setenv("SUPABASE_SERVICE_KEY", "k")
    import supabase
    monkeypatch.setattr(supabase, "create_client", lambda url, key: object())
    SP.main(["--baseline", "b.json", "--factors-old", "a.json", "--factors-new", "none",
             "--out", "/dev/null"])
    assert seen == {"old": {"x": {"factor": 2.0}}, "new": {}}


@pytest.mark.parametrize("argv, message", [
    (["--factors-old", "a.json"], "--factors-old and --factors-new go together"),
    (["--factors-new", "b.json"], "--factors-old and --factors-new go together"),
    (["--factors-old", "a.json", "--factors-new", "b.json", "--arcs", "x.json"],
     "--factors-new runs on its own"),
])
def test_the_factors_preview_runs_on_its_own(argv, message, capsys):
    with pytest.raises(SystemExit):
        SP.main(argv)
    assert message in capsys.readouterr().err
