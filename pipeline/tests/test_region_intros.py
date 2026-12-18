"""The thin region pages' intros (pipeline/region_intros.py) say only what their facts hold, and
are rewritten when the facts change."""
import json

import pytest

from pipeline import region_intros as ri

STORE = ri.stored()
STATES = [k for k in STORE if not k.startswith("_")]


def test_the_six_thin_states_have_one():
    assert sorted(STATES) == sorted(["Maryland", "Virginia", "Georgia", "Delaware", "New Hampshire", "Washington"])


@pytest.mark.parametrize("state", STATES)
def test_written_from_the_current_facts(state):
    facts = ri.region_facts(state)
    assert STORE[state]["facts"] == facts, f"{state}'s facts changed: rewrite its intro from them"
    assert STORE[state]["signature"] == ri.signature(facts)


@pytest.mark.parametrize("state", STATES)
def test_says_only_what_the_facts_hold(state):
    assert ri.check_region_text(STORE[state]["text"], STORE[state]["facts"]) == []


def test_the_frontend_copy_matches_the_store():
    assert json.loads(ri.FRONTEND.read_text()) == {s: STORE[s]["text"] for s in sorted(STATES)}


@pytest.mark.parametrize("bad, why", [
    ("Maryland has twelve spots. All twelve are beach breaks.", "a number not in its facts"),
    ("Maryland has three spots, all facing north. All three are beach breaks.", "a direction not in its facts"),
    ("Maryland has three spots near Berlin. All three are beach breaks.", "a name not in its facts"),
    ("Maryland has three spots. All three are reef breaks.", "a reef break no spot has"),
    ("Maryland has three spots over sand. All three are beach breaks.", "a bottom"),
    ("Maryland has three nestled spots. All three are beach breaks.", "a marketing word"),
    ("Maryland has three spots with rip currents. All three are beach breaks.", "a claim no fact holds"),
    ("Maryland has three spots, all from the NWPS model. All three are beach breaks.", "an internal term"),
    ("Maryland has three spots.", "1 sentences"),
    ("Maryland has three spots. Two are beach breaks. It is in Maryland.", "a number not in its facts: two"),
    ("Maryland has three spots. All three read the Bethany Beach buoy. They face east-southeast.", "'reads'"),
    ("Maryland has three spots. They face east-southeast. The Bethany Beach buoy is offshore.", "a buoy not named as the nearest wave buoy"),
    ("Maryland has three spots. They face east-southeast. Swell from the north reaches them.", "a direction not in its facts"),
])
def test_the_check_catches(bad, why):
    problems = ri.check_region_text(bad, STORE["Maryland"]["facts"])
    assert any(why in p for p in problems), problems


def test_a_break_named_at_the_wrong_spot_is_caught():
    f = STORE["Delaware"]["facts"]
    bad = ("Delaware has six spots. They are mostly beach breaks, plus a jetty break at Dewey Beach. "
           "The nearest wave buoy is the Bethany Beach buoy.")
    assert any("Dewey Beach is not a sourced jetty break" in p for p in ri.check_region_text(bad, f))


def test_the_old_wording_fails_the_new_rules():
    # #448's first texts: part counts that did not add up, and "reads the ... buoy".
    old = ("New Hampshire has eight spots, from Pirates Cove in Rye to Hampton Beach, facing between "
           "east and southeast. Three are beach breaks, two are point breaks and Costellos is a reef "
           "break. Every spot reads the Western Maine Shelf buoy.")
    problems = ri.check_region_text(old, STORE["New Hampshire"]["facts"])
    assert any("three" in p for p in problems) and any("reads" in p for p in problems)


