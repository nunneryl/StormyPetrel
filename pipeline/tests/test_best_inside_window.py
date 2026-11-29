"""Every spot's stored best swell direction lies inside its own swell window.

WHY. On the global-model (WW3) path a swell from outside the window is graded by the
soft-outside ladder (directional_gain: 0.40 within 45 degrees of an edge, 0.15 to 90, 0
beyond), and combine_ww3_partitions weights each partition by the same gain. A best direction
that sits outside the window therefore scores a swell from that very direction at 0.40 at best:
the spot's ideal swell is rated as a poor one. On the NWPS no-arcs branch the window only picks
the partition, so the damage there is the choice of partition, not the score.

The roster-wide sample of 2026-11-29 found nine spots in this state, most with the best
direction a few degrees into an island gap. Each is either fixed (hold or override, with its
guides) or listed below as a justified exception with its reason. The list is exact: a new spot
in this state fails, and so does an exception that no longer needs to be one.

Membership is interpret.in_any_arc, the shared rule (true sector edges: bounds widened by the
derived pad). Nothing here re-implements it.
"""
from __future__ import annotations

import json

from pipeline.config import DEFAULT_ENRICHED_OUTPUT
from pipeline.enrichment.swell_window_holds import slug
from pipeline.interpret import in_any_arc

# slug -> why the stored best direction is allowed to sit outside the window.
_BLOCK_ISLAND = (
    "Block Island's shadow. The guides' best is SSE (surf-forecast Greenhill \"the ideal swell "
    "direction is from the south southeast\"; surfnerd Breachway \"Workable swell SE - S\"), and on the "
    "ray-cast's GSHHG coastline Block Island spans 157-175 degrees from Charlestown at 14-20 km, "
    "which the cast closes as 153-171. The stored best keeps the guides' side of it; whether swell "
    "refills a shadow 20 km behind a 10 km island is a window question, not settled here.")
JUSTIFIED_EXCEPTIONS: dict[str, str] = {
    "charlestown-town-beach": _BLOCK_ISLAND,
    "east-beach": _BLOCK_ISLAND,
    "breachway": _BLOCK_ISLAND,
    "table-tops-aguadilla": (
        "Wrong coordinates, not a wrong direction. The record sits at 18.434, -67.157 on Aguadilla's "
        "west coast (geocode_confidence town_fallback); every guide puts Table Top on the north coast "
        "at Ramey next to Surfer's Beach (surfnerd 18.508, -67.139; surf-forecast 18.509, -67.150), "
        "facing NNW, where the stored best 350 (surf-forecast \"from the north\") faces open water. "
        "The window is the west-coast point's. Fixed by moving the pin, after which this entry goes."),
}


def _outside():
    out = {}
    for s in json.loads(DEFAULT_ENRICHED_OUTPUT.read_text()):
        if s.get("is_valid_surf_spot") is False:
            continue
        best, arcs = s.get("optimal_swell_dir"), s.get("swell_window_arcs") or []
        if best is None or not arcs:
            continue
        if not in_any_arc(float(best), arcs):
            out[slug(s["name"])] = (best, [(a["min"], a["max"], a.get("span")) for a in arcs])
    return out


def test_every_best_direction_is_inside_its_own_window_or_a_listed_exception():
    outside = _outside()
    unexplained = {k: v for k, v in outside.items() if k not in JUSTIFIED_EXCEPTIONS}
    assert unexplained == {}, f"best direction outside the spot's own window: {unexplained}"


def test_no_exception_is_stale():
    stale = sorted(set(JUSTIFIED_EXCEPTIONS) - set(_outside()))
    assert stale == [], f"listed as exceptions but now inside their window: {stale}"


def test_every_exception_gives_a_reason():
    for key, why in JUSTIFIED_EXCEPTIONS.items():
        assert len(why) > 40, key


def test_the_rule_on_hand_worked_cases():
    # Charlestown Town Beach's arcs: [97-151 span 58] pad 2 -> 95-153; [173-216 span 47] pad 2 -> 171-218.
    arcs = [{"min": 97, "max": 151, "span": 58}, {"min": 173, "max": 216, "span": 47}]
    assert in_any_arc(153.0, arcs) and in_any_arc(171.0, arcs)
    assert not in_any_arc(156.0, arcs)               # the stored best: 3 degrees into the gap
    # A wrap arc, Flemings Beach's [349-31 span 46]: pad 2 -> 347-33.
    wrap = [{"min": 349, "max": 31, "span": 46}]
    assert in_any_arc(347.0, wrap) and in_any_arc(0.0, wrap) and not in_any_arc(344.0, wrap)
