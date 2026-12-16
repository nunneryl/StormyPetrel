"""The worked examples on /learn/surf-height-vs-buoy-height are the formula's own output.

frontend/lib/surfHeightExamples.json holds the numbers the page prints. This test recomputes
each row with pipeline/forecast/surf_height.py and checks the constants the page states (the
10 m starting depth, breaking at 0.78 of the depth, showing 70%), so a change to the formula
fails here until the page is updated with it.
"""
import json
from pathlib import Path

import pytest

from pipeline.forecast import surf_height as sh

EXAMPLES = json.loads(
    (Path(__file__).resolve().parents[2] / "frontend" / "lib" / "surfHeightExamples.json").read_text()
)


def test_the_constants_the_page_states():
    assert EXAMPLES["depth_m"] == sh.D0_M
    assert EXAMPLES["gamma"] == sh.GAMMA
    assert EXAMPLES["scale"] == sh.SURF_K


@pytest.mark.parametrize("row", EXAMPLES["examples"], ids=lambda r: f"{r['hs_m']}m-{r['period_s']}s")
def test_each_example(row):
    breaking = float(sh.typical_face_ft([row["hs_m"]], [row["period_s"]])[0])
    surf = float(sh.surf_face_ft([row["hs_m"]], [row["period_s"]])[0])
    assert breaking == pytest.approx(row["breaking_ft"], abs=0.006)
    assert surf == pytest.approx(row["surf_ft"], abs=0.006)


def test_longer_period_breaks_bigger():
    ones = [r for r in EXAMPLES["examples"] if r["hs_m"] == 1.0]
    periods = [r["period_s"] for r in ones]
    assert periods == sorted(periods)
    surfs = [r["surf_ft"] for r in ones]
    assert surfs == sorted(surfs) and surfs[0] < surfs[-1]
