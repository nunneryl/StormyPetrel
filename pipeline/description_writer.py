"""Write one spot's description from its facts (pipeline/descriptions.py description_payload).

Run once per spot by pipeline/generate_descriptions.py, which checks the text (check_text) and stores
it with its facts; the pipeline never calls this on a run. A spot's text is rewritten only when a fact
changes.

THE SHAPE (Lukas, 2026-12-10):
  paragraph 1  what the spot is and how it sits: its break type, bottom, left or right, exposed or
               sheltered (each only when sourced), where it is (near its town, in its state), which
               way the shore faces and the swell window. A spot with no sourced break type says only
               where it is, which way it faces and what swell reaches it.
  paragraph 2  when to surf it, in plain words: the best swell direction, the offshore wind and
               (when sourced) the tide; then at most one short closing line about the cam and the
               nearest buoy, with the buoy's distance only when it is far enough to matter (over
               BUOY_FAR_KM) or close enough to be the spot's own (BUOY_OWN_KM or less).
  last line    'Nearby spots: ...', the line the page links, unchanged.
No degrees, no internal terms, nothing a fact does not hold (no inference, no hazards, crowds,
seasons or wave quality). The wording varies from spot to spot by a choice seeded on the slug, so
the same facts always give the same text and neighbours do not read alike.
"""
from __future__ import annotations

import random
import re

from .descriptions import (BUOY_FAR_KM, BUOY_OWN_KM, is_full, nearby_line)

KIND = {"beach": "beach break", "point": "point break", "reef": "reef break",
        "jetty": "jetty break", "rivermouth": "rivermouth break"}
BOTTOM = {
    "sand": ["over sand", "on a sand bottom", "over a sandy bottom"],
    "rock": ["over rock", "on a rock bottom", "over a rocky bottom"],
    "mixed": ["over a mixed bottom", "on a mixed bottom"],
    "coral": ["over coral", "on a coral bottom"],
    "cobble": ["over cobbles", "on a cobble bottom"],
}
BOTTOM_ALONE = {"sand": "Its bottom is sand.", "rock": "Its bottom is rock.",
                "mixed": "Its bottom is mixed.", "coral": "Its bottom is coral.",
                "cobble": "Its bottom is cobble."}
TIDE = {
    "low": ["Plan around low tide.", "Low tide suits it best.", "It is a low-tide spot."],
    "low_mid": ["It works best from low to mid tide.", "Aim for low to mid tide.",
                "Low to mid tide suits it best."],
    "mid": ["Mid tide suits it best.", "It is at its best around mid tide.",
            "Aim for the middle of the tide."],
    "mid_high": ["It works best from mid to high tide.", "Mid to high tide suits it.",
                 "Aim for the tide between mid and high."],
    "high": ["High tide suits it best.", "It works best around high tide.", "Aim for high tide."],
    "all": ["It works at every stage of the tide.", "Any tide will do.",
            "It works at all stages of the tide."],
}
ISLANDS = {"Hawaii", "Puerto Rico"}


def _a(phrase):
    return "an" if phrase[:1].lower() in "aeiou" else "a"


def _holds(text, word):
    return bool(word) and re.search(r"(?<!\w)" + re.escape(word) + r"(?!\w)", text, re.I) is not None


def _where(p, rng):
    """'near Point Pleasant Beach, New Jersey' / 'in Hawaii' / 'on the Oregon coast', or ''."""
    name, state, town = p["name"], p.get("state"), p.get("town")
    show_state = state and not _holds(name, state)
    if town and show_state:
        return rng.choice([f"near {town}, {state}", f"near {town} in {state}"])
    if town:
        return f"near {town}"
    if show_state:
        return f"in {state}" if state in ISLANDS else rng.choice([f"on the {state} coast", f"in {state}"])
    return ""


def _window(p, rng):
    arcs = p.get("window") or []
    if not arcs:
        return None
    spans = [f"{a} round to {b}" if rng.random() < 0.5 else f"{a} to {b}" for a, b in arcs]
    joined = spans[0] if len(spans) == 1 else ", ".join(spans[:-1]) + " and from " + spans[-1]
    facing = p.get("facing")
    if facing:
        s = rng.choice([
            f"The shore faces {facing}, and swell reaches it from {joined}.",
            f"It faces {facing}, with a swell window from {joined}.",
            f"Facing {facing}, it is open to swell from {joined}.",
        ])
    else:
        s = f"Swell reaches it from {joined}."
    if len(arcs) > 1:
        s += " " + rng.choice(["Swell from between those does not get in.",
                               "Between those, the swell window is closed."])
    return s


def _identity(p, rng):
    """Paragraph 1's first sentence: what the spot is and where."""
    name = p["name"]
    where = _where(p, rng)
    kind = KIND.get(p.get("break_type"))
    if not kind:
        if where:
            return rng.choice([f"{name} is {where}.", f"{name} sits {where}."])
        return f"{name} is a surf spot."
    hand = p.get("hand")
    adj = " ".join(w for w in (p.get("exposure"),
                               {"left": "left-hand", "right": "right-hand"}.get(hand)) if w)
    phrase = f"{adj} {kind}".strip()
    bottom = rng.choice(BOTTOM[p["bottom"]]) if p.get("bottom") in BOTTOM else ""
    both = rng.choice([" with lefts as well as rights", " that has both a left and a right"]) \
        if hand == "both" else ""
    tail = " ".join(x for x in (bottom, both.strip()) if x)
    tail = f" {tail}" if tail else ""
    # "<Name>, in <State>, is an exposed beach break" is the frame some surf sites open with
    # ("<Name> in <State> is an exposed beach break that ..."), so an exposed or sheltered spot
    # always puts where it is after what it is.
    if where and not p.get("exposure") and rng.random() < 0.5:
        return f"{name}, {where}, is {_a(phrase)} {phrase}{tail}."
    if where:
        return f"{name} is {_a(phrase)} {phrase}{tail} {where}."
    return f"{name} is {_a(phrase)} {phrase}{tail}."


def _when(p, rng):
    """Paragraph 2's first sentence: the swell and the wind, in plain words."""
    bs, ow = p.get("best_swell"), p.get("offshore_wind")
    if bs and ow:
        return rng.choice([
            f"It works best on {_a(bs)} {bs} swell, with an offshore wind from the {ow}.",
            f"{_a(bs).capitalize()} {bs} swell is the one to wait for, and {_a(ow)} {ow} wind is offshore.",
            f"Swell from the {bs} lines it up best; wind from the {ow} blows offshore.",
            f"The swell it wants comes from the {bs}, and the offshore wind is from the {ow}.",
            f"Look for {_a(bs)} {bs} swell; the offshore wind is from the {ow}.",
            f"Wait for swell from the {bs} and wind from the {ow}, which is offshore here.",
            f"The best swell here comes from the {bs}; the offshore wind is from the {ow}.",
            f"It wants {_a(bs)} {bs} swell and {_a(ow)} {ow} wind, which blows offshore.",
        ])
    if bs:
        return f"It works best on {_a(bs)} {bs} swell."
    if ow:
        return f"The offshore wind is from the {ow}."
    return None


def _buoy(p):
    """The nearest buoy as the text names it: 'the Monterey buoy', or 'the nearest offshore buoy'
    when NDBC gives it no name (never its number), with its distance only when it matters: over
    BUOY_FAR_KM, or BUOY_OWN_KM or less."""
    buoy = p.get("buoy")
    if not buoy:
        return None
    _bid, name, km, kind = buoy
    ref = f"the {name} {kind}" if name else "the nearest offshore buoy"
    if km > BUOY_FAR_KM:
        ref += f", {km} km away"
    elif km <= BUOY_OWN_KM:
        ref += f", just {km} km away"
    return ref


def _closing(p, rng):
    cam, buoy = p.get("cam"), _buoy(p)
    named = bool(buoy) and bool(p["buoy"][1])
    if cam and cam.strip().lower() == p["name"].strip().lower():
        # The cam's owner is named after the spot (Scarborough Beach): "a live cam from Scarborough
        # Beach" would read as the beach's own and say its name twice. Just "a live cam".
        cam_line = "There's a live cam"
    elif cam:
        cam_line = f"There's a live cam from {cam}"
    else:
        cam_line = None
    if cam_line and buoy:
        return (rng.choice([f"{cam_line}, and the nearest buoy is {buoy}.",
                            f"{cam_line}, and wave readings come from {buoy}."]) if named
                else f"{cam_line}, and wave readings come from {buoy}.")
    if cam_line:
        return cam_line + "."
    if buoy:
        return (rng.choice([f"The nearest buoy is {buoy}.", f"Wave readings come from {buoy}."])
                if named else f"Wave readings come from {buoy}.")
    return None


def _placed(p, rng):
    """One sentence for a spot with no sourced break type: where it is, which way it faces and the
    swell it takes ('Davis Park, on the New York coast, faces south-southeast and takes swell from
    east round to west-southwest.'), or None when it lacks the pieces."""
    where, facing, arcs = _where(p, rng), p.get("facing"), p.get("window") or []
    if p.get("break_type") or not where or not facing or len(arcs) != 1:
        return None
    a, b = arcs[0]
    return f"{p['name']}, {where}, faces {facing} and takes swell from {a} round to {b}."


def write(p, slug):
    """The description of the facts *p*, for *slug* (which seeds the choice of wording)."""
    rng = random.Random(f"description:{slug}")
    placed = _placed(p, rng) if rng.random() < 0.5 else None
    p1 = [placed or _identity(p, rng)]
    if not p.get("break_type") and p.get("bottom") in BOTTOM_ALONE:
        p1.append(BOTTOM_ALONE[p["bottom"]])
    if not placed:
        p1.append(_window(p, rng))
    when, tide = _when(p, rng), rng.choice(TIDE[p["tide_preference"]]) if p.get("tide_preference") in TIDE else None
    p2 = [when, tide] if rng.random() < 0.75 or not tide else [tide, when]
    p2.append(_closing(p, rng))
    paras = [" ".join(s for s in p1 if s), " ".join(s for s in p2 if s)]
    near = nearby_line(p)
    return "\n\n".join([x for x in paras if x] + ([near] if near else []))
