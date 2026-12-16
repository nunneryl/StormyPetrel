"""The Learn pages' copies of two rating rules agree with the pipeline's.

frontend/lib/ratingRules.cases.json holds hand-written cases for the direction score
(interpret.directional_gain) and the wind star cap (interpret.wind_star_cap). The Learn calculators
compute the same cases through frontend/lib/ratingRules.ts (lib/ratingRules.test.mts), so a number
changed on either side fails one of the two tests.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from pipeline import interpret as I

CASES = json.loads((Path(__file__).resolve().parents[2] / "frontend" / "lib"
                    / "ratingRules.cases.json").read_text())


@pytest.mark.parametrize("case", CASES["direction"], ids=lambda c: c["name"])
def test_direction(case):
    gain = I.directional_gain(case["dp"], case["arcs"], case["optimal"], case["facing"])
    assert gain == pytest.approx(case["gain"], abs=5e-4), case


@pytest.mark.parametrize("case", CASES["wind_cap"], ids=lambda c: c["name"])
def test_wind_cap(case):
    cap = I.wind_star_cap(case["wind_dir"], case["kt"] * I.KT_TO_MS, case["offshore"], case["period"])
    assert cap == case["cap"], case


def test_the_constants_the_frontend_copies():
    """The frontend copies these by value; the cases above exercise them, and this names them."""
    assert I.KT_TO_MS == 0.514444
    assert I.WIND_CAP_ONSHORE == ((13.0, 3.0), (15.0, 2.0), (20.0, 1.5))
    assert I.WIND_CAP_CROSS == ((13.0, 3.0), (15.0, 2.5), (20.0, 1.5))
    assert (I.WIND_CAP_BLOWN_OUT_MS, I.WIND_CAP_BLOWN_OUT) == (6.0, 2.5)
    assert (I.WIND_CAP_OFFSHORE_STRONG_KT, I.WIND_CAP_OFFSHORE_STRONG) == (20.0, 3.0)
    assert (I.WIND_CAP_UNSURFABLE_KT, I.WIND_CAP_UNSURFABLE, I.WIND_CAP_UNSURFABLE_OFFSHORE) == (25.0, 1.0, 2.0)


@pytest.mark.parametrize("case", CASES["composite"], ids=lambda c: c["name"])
def test_composite(case):
    """A whole rating as /learn/what-the-stars-mean's widget builds it (ratingRules.rate): the
    raters' factors, the wind cap and the sand beach-break ceiling, through composite_stars."""
    ws = case["wind_mph"] / 2.23694
    stars = I.composite_stars(
        case["face"],
        I.wind_multiplier(case["wind_dir"], ws, case["offshore"], case["chop"]),
        I.tide_multiplier(case["tide_norm"], case["pref"]),
        I.chop_multiplier(case["chop"]),
        I.period_quality(case["period"]),
        star_cap=I.wind_star_cap(case["wind_dir"], ws, case["offshore"], case["period"]),
        closeout_face_ft=case["face"] if case["beach"] else None,
    )
    assert stars == case["stars"], case


def test_the_curves_the_frontend_copies():
    """ratingRules.ts copies these curves and weights by value; the composite cases exercise them
    and this names them."""
    assert I._SIZE_POINTS == [(0.0, 0.0), (1.0, 1.0), (2.0, 2.0), (3.0, 2.5), (4.0, 3.0), (5.0, 3.5),
                              (6.0, 4.0), (8.0, 4.5), (10.0, 5.0), (50.0, 5.0)]
    assert I._BEACH_SIZE_POINTS == [(0.0, 0.0), (1.0, 1.0), (2.0, 2.0), (3.0, 2.5), (4.0, 3.0),
                                    (5.0, 3.5), (6.0, 4.0), (8.0, 4.5), (10.0, 4.5), (12.0, 3.5),
                                    (15.0, 2.5), (20.0, 1.5), (50.0, 1.5)]
    assert I.CLOSEOUT_START_FT == 8.0
    assert I._PERIOD_QUALITY_POINTS == [(0.0, 0.5), (6.0, 0.5), (7.0, 0.6), (8.0, 0.7), (9.0, 0.8),
                                        (10.0, 0.85), (11.0, 0.9), (12.0, 0.95), (13.0, 1.0),
                                        (16.0, 1.05), (99.0, 1.05)]
    assert I._CHOP_POINTS == [(0.0, 1.0), (0.2, 1.0), (0.4, 0.85), (0.6, 0.65), (0.8, 0.45), (1.0, 0.3)]
    assert I.COMPOSITE_FACTOR_EXPONENTS == {"wind_mult": 0.35, "tide_mult": 0.15, "chop_mult": 0.25,
                                            "period_quality": 0.25}
