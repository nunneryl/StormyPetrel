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
])
def test_the_check_catches(bad, why):
    problems = ri.check_region_text(bad, STORE["Maryland"]["facts"])
    assert any(why in p for p in problems), problems
