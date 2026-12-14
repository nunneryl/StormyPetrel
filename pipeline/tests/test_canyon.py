"""The canyon multiplier (pipeline/forecast/canyon.py, pipeline/data/canyon_multipliers.json).

Blacks Beach only, approved 2026-12-14: x1.45 under 10 s, x1.65 from 10 to 13 s, x1.95 from 13 s, on
the period the hour is rated on (swell_tp, else tp), applied to the size credit and beach-break
ceiling (interpret.rule_keywords) and to the height shown (canyon.apply_canyon). Every expected value
below is written out by hand.
"""
from __future__ import annotations

import contextlib
import io
import json
import logging
import tempfile
from pathlib import Path

import pytest

from pipeline.forecast import canyon as CY
from pipeline.interpret import rule_keywords

BLACKS = {"name": "San Diego Blacks Beach", "break_type": "beach", "bottom": "sand",
          "offshore_wind_deg": 83.0}
OTHER = dict(BLACKS, name="Torrey Pines")


# --------------------------------------------------------------------------- #
# The committed table                                                          #
# --------------------------------------------------------------------------- #

def test_the_committed_table_is_blacks_beach_alone():
    t = CY.load_table()
    assert t["version"] == 1
    assert list(t["spots"]) == ["san-diego-blacks-beach"]
    rec = t["spots"]["san-diego-blacks-beach"]
    assert rec["name"] == "San Diego Blacks Beach"
    assert rec["bands"] == [{"below_s": 10, "multiplier": 1.45},
                            {"below_s": 13, "multiplier": 1.65},
                            {"below_s": None, "multiplier": 1.95}]
    assert "run 102" in rec["measured"]["source"]
    assert rec["measured"]["window"].startswith("2026-11-10 to 2026-12-11")


def test_the_table_names_a_roster_spot():
    roster = {CY._slug(s["name"]): s for s in json.loads(Path("pipeline/spots_enriched.json").read_text())}
    for slug, rec in CY.load_table()["spots"].items():
        assert roster[slug]["name"] == rec["name"], slug


@pytest.mark.parametrize("period,expected", [
    (9.99, 1.45), (10.0, 1.65), (12.99, 1.65), (13.0, 1.95), (21.0, 1.95), (None, 1.0)])
def test_the_band_an_hour_falls_in(period, expected):
    bands = CY.load_table()["spots"]["san-diego-blacks-beach"]["bands"]
    assert CY.band_multiplier(bands, period) == expected


def test_only_blacks_beach_gets_a_multiplier():
    assert CY.canyon_multiplier(BLACKS, 14.0) == 1.95
    assert CY.canyon_multiplier(OTHER, 14.0) == 1.0
    assert CY.canyon_multiplier(None, 14.0) == 1.0
    assert CY.canyon_multiplier(BLACKS, "not a number") == 1.0


def test_using_swaps_the_table_for_a_block():
    with CY.using({"version": 0, "spots": {}}):
        assert CY.canyon_multiplier(BLACKS, 14.0) == 1.0
        with CY.using(None):
            assert CY.canyon_multiplier(BLACKS, 14.0) == 1.0
    assert CY.canyon_multiplier(BLACKS, 14.0) == 1.95


def _write(tmp_path, doc):
    p = tmp_path / "c.json"
    p.write_text(json.dumps(doc))
    return p


@pytest.mark.parametrize("bands,why", [
    ([{"below_s": 10, "multiplier": 5.0}, {"below_s": None, "multiplier": 1.0}], "outside 0.25-4"),
    ([{"below_s": 13, "multiplier": 1.2}, {"below_s": 10, "multiplier": 1.2},
      {"below_s": None, "multiplier": 1.2}], "must rise"),
    ([{"below_s": 10, "multiplier": 1.2}], "open-ended"),
    ([{"below_s": None, "multiplier": 1.2}, {"below_s": 10, "multiplier": 1.2}], "only the last"),
    ([{"multiplier": 1.2}], "no below_s"),
    ([], "no bands"),
])
def test_a_malformed_table_stops_the_run(tmp_path, bands, why):
    with pytest.raises(ValueError, match=why):
        CY.load_table(_write(tmp_path, {"version": 1, "spots": {"x": {"bands": bands}}}))


def test_no_version_or_no_spots_stops_the_run(tmp_path):
    with pytest.raises(ValueError, match="version"):
        CY.load_table(_write(tmp_path, {"spots": {}}))
    with pytest.raises(ValueError, match="spots"):
        CY.load_table(_write(tmp_path, {"version": 1}))


def test_no_file_is_no_multipliers(tmp_path):
    assert CY.load_table(tmp_path / "absent.json") == {"version": 0, "spots": {}}


# --------------------------------------------------------------------------- #
# The rating                                                                   #
# --------------------------------------------------------------------------- #

def test_the_rating_sizes_and_closes_out_on_the_scaled_face():
    """Effective face 4.0 ft, no wind: at 14 s Blacks is sized at 4.0 x 1.95 (size_scale 1.95) and
    its beach-break ceiling reads 4.0 x 1.95 = 7.8; at 9 s x1.45 -> 5.8; Torrey Pines unchanged."""
    k = rule_keywords(BLACKS, None, None, 14.0, 4.0)
    assert k["size_scale"] == 1.95 and k["closeout_face_ft"] == pytest.approx(7.8)
    k = rule_keywords(BLACKS, None, None, 9.0, 4.0)
    assert k["size_scale"] == 1.45 and k["closeout_face_ft"] == pytest.approx(5.8)
    k = rule_keywords(OTHER, None, None, 14.0, 4.0)
    assert k["size_scale"] == 1.0 and k["closeout_face_ft"] == 4.0
    k = rule_keywords(BLACKS, None, None, None, 4.0)                 # no period: no multiplier
    assert k["size_scale"] == 1.0 and k["closeout_face_ft"] == 4.0
    with CY.using({}):
        k = rule_keywords(BLACKS, None, None, 14.0, 4.0)
        assert k["size_scale"] == 1.0 and k["closeout_face_ft"] == 4.0


def test_a_factor_and_the_multiplier_compose():
    """A spot sized at M / F (2.0 / 1.6 = 1.25) then x 1.95 = 2.4375; its ceiling 4.0 / 1.6 x 1.95."""
    k = rule_keywords(BLACKS, None, None, 14.0, 4.0, face_factor=1.6, median_factor=2.0)
    assert k["size_scale"] == pytest.approx(2.4375)
    assert k["closeout_face_ft"] == pytest.approx(4.875)


# --------------------------------------------------------------------------- #
# The height shown                                                             #
# --------------------------------------------------------------------------- #

def test_apply_canyon_scales_the_height_and_marks_the_row():
    """3.0 ft at swell_tp 14 -> 3.0 x 1.95 = 5.85; 2.0 ft with no swell_tp and tp 11 -> 2.0 x 1.65
    = 3.3; 2.0 ft with no period stays and is counted. face_ft_raw is never touched."""
    ratings = {
        "San Diego Blacks Beach": [
            {"face_ft": 3.0, "face_ft_raw": 4.1, "swell_tp": 14.0, "tp": 9.0,
             "face_correction_version": "2:none:none+surf:k0.70:d10:g0.78"},
            {"face_ft": 2.0, "face_ft_raw": 2.0, "tp": 11.0, "face_correction_version": "2:none:none"},
            {"face_ft": 2.0, "face_ft_raw": 2.0, "face_correction_version": "2:none:none"},
            {"face_ft": None, "swell_tp": 14.0}],
        "Torrey Pines": [{"face_ft": 3.0, "face_ft_raw": 3.0, "swell_tp": 14.0,
                          "face_correction_version": "2:none:none"}]}
    spots = [BLACKS, OTHER]
    stats = CY.apply_canyon(ratings, spots)
    assert stats == {"spots": 1, "hours": 2, "hours_without_period": 1, "version": 1}
    a, b, c, d = ratings["San Diego Blacks Beach"]
    assert (a["face_ft"], a["face_ft_raw"]) == (5.85, 4.1)
    assert a["face_correction_version"] == "2:none:none+surf:k0.70:d10:g0.78+canyon:v1"
    assert (b["face_ft"], b["face_correction_version"]) == (3.3, "2:none:none+canyon:v1")
    assert (c["face_ft"], c["face_correction_version"]) == (2.0, "2:none:none")
    assert d["face_ft"] is None
    assert ratings["Torrey Pines"][0] == {"face_ft": 3.0, "face_ft_raw": 3.0, "swell_tp": 14.0,
                                          "face_correction_version": "2:none:none"}
    assert CY.is_canyon_row(a["face_correction_version"]) and not CY.is_canyon_row("2:x+canyon")


def test_with_no_table_nothing_is_scaled():
    ratings = {"San Diego Blacks Beach": [{"face_ft": 3.0, "swell_tp": 14.0}]}
    with CY.using({}):
        assert CY.apply_canyon(ratings, [BLACKS]) == {"spots": 0, "hours": 0,
                                                      "hours_without_period": 0, "version": 0}
    assert ratings["San Diego Blacks Beach"][0]["face_ft"] == 3.0


def test_end_to_end_blacks_beach_against_its_twin():
    """interpret.main on the Steamer Lane fixture of test_face_correction (raw face 7.71 ft, surf
    height 5.84 ft at 13.0 s, 4.5 stars), with one spot named San Diego Blacks Beach and its twin.
    The twin rates and shows as there. Blacks is shown 5.84 x 1.95 = 11.388 -> 11.39 ft, keeps the
    raw 7.71, carries the canyon mark, and is sized at 7.71 x 1.95 = 15.03 ft: 5.0 stars."""
    from pipeline import interpret
    tmp = Path(tempfile.mkdtemp())
    geometry = {"lat": 32.8797, "lng": -117.253, "swell_window_source": "nwps",
                "orientation_deg": 220.0, "optimal_swell_dir": 220, "nwps_wfo": "sgx",
                "swell_window_arcs": [{"min": 180, "max": 260, "span": 84}]}
    hour = {"valid_time": "2026-09-01T00:00:00Z", "hs": 2.0, "tp": 13.0, "dp": 220.0, "swell_hs": 2.0}
    (tmp / "spots.json").write_text(json.dumps([
        dict(geometry, name="San Diego Blacks Beach", slug="san-diego-blacks-beach"),
        dict(geometry, name="Blacks Twin", slug="blacks-twin")]))
    (tmp / "nwps.json").write_text(json.dumps({"San Diego Blacks Beach": [dict(hour)],
                                               "Blacks Twin": [dict(hour)]}))
    (tmp / "tides.json").write_text(json.dumps({}))
    try:
        logging.disable(logging.CRITICAL)
        with contextlib.redirect_stdout(io.StringIO()):
            rc = interpret.main(["--spots", str(tmp / "spots.json"), "--nwps", str(tmp / "nwps.json"),
                                 "--tides", str(tmp / "tides.json"), "--output", str(tmp / "out.json")])
        out = json.loads((tmp / "out.json").read_text())
    finally:
        logging.disable(logging.NOTSET)
        for f in tmp.iterdir():
            f.unlink()
        tmp.rmdir()
    assert rc == 0
    blacks, twin = out["San Diego Blacks Beach"][0], out["Blacks Twin"][0]
    assert (twin["face_ft"], twin["face_ft_raw"], twin["stars"]) == (5.84, 7.71, 4.5), twin
    assert twin["face_correction_version"] == "2:none:none+surf:k0.70:d10:g0.78"
    assert (blacks["face_ft"], blacks["face_ft_raw"], blacks["stars"]) == (11.39, 7.71, 5.0), blacks
    assert blacks["face_correction_version"] == "2:none:none+surf:k0.70:d10:g0.78+canyon:v1"
    # nothing else differs between them
    skip = {"face_ft", "stars", "face_correction_version"}
    assert {k: v for k, v in blacks.items() if k not in skip} == {k: v for k, v in twin.items() if k not in skip}


# --------------------------------------------------------------------------- #
# The star preview's canyon mode                                               #
# --------------------------------------------------------------------------- #

def test_the_canyon_compare_replays_with_none_then_with_the_table(monkeypatch):
    """A stand-in rater, stars = 2.0 x the canyon multiplier at the row's swell_tp; the real
    shown_face on WW3 rows (the raw face, times the multiplier). Blacks at 14 s: published 2.0
    (no multiplier) -> 2.0 x 1.95 = 3.9 stars; height 4.0 -> 7.8. Torrey Pines: 2.0 -> 2.0, 3.0 ft."""
    from pipeline import star_preview as SP
    monkeypatch.setattr(SP, "rescore", lambda row, spot: {"stars": 1.0, "why": None})
    monkeypatch.setattr(SP, "wired_rater",
                        lambda row, spot, rb, f, m: round(2.0 * CY.canyon_multiplier(spot, row["swell_tp"]), 2))
    names = {1: ("San Diego Blacks Beach", "California"), 2: ("Torrey Pines", "California")}
    rows = [{"spot_id": 1, "valid_time": "t1", "stars": 2.0, "face_ft": 4.0, "face_ft_raw": 4.0,
             "swell_tp": 14.0, "swell_source": "ww3"},
            {"spot_id": 2, "valid_time": "t1", "stars": 2.0, "face_ft": 3.0, "face_ft_raw": 3.0,
             "swell_tp": 14.0, "swell_source": "ww3"}]
    spots = {"San Diego Blacks Beach": BLACKS, "Torrey Pines": OTHER}
    rep = SP.canyon_compare(rows, spots, names, {}, CY.load_table())
    assert rep["canyon_spots"] == ["san-diego-blacks-beach"]
    assert rep["replay"] == {"reproduced": 2}
    assert rep["delta_hours"] == {"0.0": 1, "1.9": 1}
    assert (rep["spots_changed"], rep["most_moved"][0]["spot"]) == (1, "San Diego Blacks Beach")
    h = rep["height"]
    assert (h["reproduced"], h["changed_hours"]) == (2, 1)
    assert (h["most_raised"][0]["height_before"], h["most_raised"][0]["height_after"]) == (4.0, 7.8)
