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
