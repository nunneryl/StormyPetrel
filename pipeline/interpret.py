"""Phase 2: per-spot, per-hour surf rating engine.

Reads spots_enriched.json plus the three forecast files (nwps.json,
buoys.json, tides.json) and emits forecast_data/ratings.json — for every
spot, every hour, a dict carrying all raw inputs plus the computed
components and a 0-5 star composite.

Rating pipeline per hour:

1. Breaking face height (face_ft)  = hs * period_factor(tp) * 3.281
2. Directional gain (dir_gain)     ∈ [0, 1]; 0 if dp is outside all
                                     swell_window_arcs, cos²(offset) inside.
3. Wind quality (wind_mult)        ∈ [0.44, 1.2] as implemented; blended
                                     toward 1.0 when wind_speed < 5 m/s.
                                     (0.44 = 0.55 * 0.8, the deepest direction
                                     band times the gale factor. This figure
                                     and wind_multiplier's own docstring now
                                     agree; both are pinned by value in
                                     tests/test_wind_multiplier.py.)
4. Tide quality (tide_mult)        ∈ {0.6, 0.7, 0.8, 1.0} using
                                     tide_preference and the current
                                     normalized tide position — but only
                                     when tide_preference_source is reviewed,
                                     researched or scraped
                                     (rated_tide_preference); any other
                                     source, or none, scores the neutral 1.0.
5. Chop penalty (chop_mult)        ∈ [0.3, 1.0] from chop_ratio — the wind-sea
                                     fraction of total Hs. chop_ratio is NULL
                                     when the inputs cannot support a ratio, and
                                     an unknown scores the neutral 1.0. Both are
                                     produced by one call to chop_factors, so
                                     chop_multiplier(chop_ratio) == chop_mult on
                                     every path.
6. Period quality (period_quality) ∈ [0.5, 1.05] from the swell period. One of
                                     the TWO factors that can exceed 1.0; the
                                     other is wind_mult, which reaches 1.2 at
                                     the best direction band (see 3 above).
                                     tide_mult and chop_mult both cap at 1.0.
7. Composite stars (0 or 1-5, 0.5 increments): size_score(effective face)
   scaled by the WEIGHTED GEOMETRIC MEAN of factors 3-6 (unit-sum exponents,
   COMPOSITE_FACTOR_EXPONENTS), not by their raw product. See composite_stars.

Usage:
    python -m pipeline.interpret
    python -m pipeline.interpret --sample "Mavericks"
"""
from __future__ import annotations

import argparse
import json
import logging
import math
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .config import (
    BUOYS_FORECAST_FILE,
    DEFAULT_ENRICHED_OUTPUT,
    HRRR_FORECAST_FILE,
    NWPS_FORECAST_FILE,
    RATINGS_FILE,
    TIDES_FORECAST_FILE,
    TIDE_RATED_SOURCES,
    TIDE_TIME_ZONE,
    WW3_FORECAST_FILE,
)

log = logging.getLogger("pipeline.interpret")

M_TO_FT = 3.281


# ---------------------------------------------------------------------------
# Scoring components
# ---------------------------------------------------------------------------

# Period factor — converts an offshore Hs to an "at the break" face height.
# Two calibration tables because the input Hs comes from very different
# physical references depending on source:
#
#   - NWPS swell_hs (SHTS) is *nearshore* significant height. The wave has
#     already partially shoaled, so the remaining deep→break amplification
#     is moderate: 1.2× at and below 6 s, rising to 1.6× at 16 s.
#   - WW3 swell_n_hs is the *deep-ocean* partition height before any
#     coastal shoaling. Beach-break shoaling multiplies that by rather less,
#     depending on bathymetry and period: 1.0× at and below 6 s, 1.25× at 16 s.
#
# THE TWO TABLES ARE SHAPED DIFFERENTLY PAST 16 s AND ONLY ONE OF THEM PLATEAUS.
# State them separately; a single combined range misdescribes both.
#
#   NWPS ends (16.0, 1.6) → (99.0, 1.6). Both y are equal, so the last segment is
#   genuinely horizontal: every period at or above 16 s returns exactly 1.6. The
#   1.2–1.6× range above is therefore both the nominal AND the reachable range.
#
#   WW3 ends (16.0, 1.25) → (99.0, 1.3). It keeps climbing linearly across an
#   83-second span and has no plateau at all, so 1.3 IS NOT A REACHABLE VALUE in
#   any physical sea state — it occurs only AT tp = 99 s, the table's last anchor
#   and the clamp beyond it. In the surfable range the curve tops out just above
#   1.25:  tp 16 → 1.25,  tp 20 → 1.2524,  tp 40 → 1.2645,  tp 60 → 1.2765.
#   The REALISTIC WW3 range is 1.0–1.25×; 1.0–1.3× is the table's endpoints, not
#   its output. (An earlier version of this comment stated "1.0–1.3×" flat, which
#   overstated the ceiling by 4% for every period a forecast actually carries.)
#
# Both shapes are pinned by value in pipeline/tests/test_period_factor.py — see
# test_the_ww3_tail_segment_does_not_plateau_the_way_the_nwps_one_does, which
# asserts the four figures above rather than leaving them to be trusted.
#
# Mis-applying the NWPS curve to WW3 was over-amplifying long-period swells
# by ~30% (Pipeline showing 3.5 ft when Surfline reads 1–2 ft); split here.
_PERIOD_FACTOR_NWPS = [
    (0.0, 1.2), (6.0, 1.2), (8.0, 1.3), (10.0, 1.4),
    (12.0, 1.5), (14.0, 1.55), (16.0, 1.6), (99.0, 1.6),
]
_PERIOD_FACTOR_WW3 = [
    (0.0, 1.0), (6.0, 1.0), (8.0, 1.05), (10.0, 1.1),
    (12.0, 1.15), (14.0, 1.2), (16.0, 1.25), (99.0, 1.3),
]


# Distinct unrecognised period_factor sources already reported, so the warning below
# cannot flood. period_factor runs once per WW3 partition per spot-hour — on the order of
# 648 spots × 145 hours × 3 partitions per cycle — so an unguarded warning on one mistyped
# source would emit hundreds of thousands of identical lines and bury every other
# diagnostic in the run. Keyed by repr() so an unhashable source (a list, a dict) cannot
# raise inside the guard either.
#
# HARD-CAPPED, because "bounded by the number of call sites" is only true while every
# caller passes a LITERAL. Today they all do — rate_spot passes the two strings and both
# override raters pass RATING_SOURCE — but a future caller passing a COMPUTED string (a
# slug, a WFO id, an f-string carrying a spot name) would add one entry per distinct value
# and the set would grow for the lifetime of the process, unbounded, in a long-running
# pipeline run. 32 is chosen as far more than the number of distinct sources any correct
# program has (there are two) while staying small enough that the set can never be a
# memory concern. Past the cap the warning STILL FIRES — the diagnostic is never silenced,
# it just stops being deduplicated, which is the right way round: a flood of warnings is
# recoverable and visible, a silent unbounded set is neither.
_UNKNOWN_PERIOD_SOURCES_MAX = 32
_UNKNOWN_PERIOD_SOURCES_WARNED: set[str] = set()


def period_factor(tp: float, source: str = "nwps") -> float:
    """Hs → face amplification factor. *source* is "nwps" or "ww3"."""
    points = _PERIOD_FACTOR_WW3 if source == "ww3" else _PERIOD_FACTOR_NWPS
    # REPORT, NEVER RAISE — and never change which table was selected above.
    #
    # The match is exact and case-sensitive, so EVERY value that is not the literal "ww3"
    # lands on the NWPS table. That is correct for "nwps" and silent for everything else:
    # at tp 16 the NWPS curve is 1.6 against WW3's 1.25, so a typo buys a 28% amplification
    # with no other visible symptom. This warning exists to make that findable.
    #
    # DO NOT "IMPROVE" THIS INTO A RAISE, and do not add a fallback that picks a different
    # table. period_factor runs inside interpret.compute_ratings, whose output db_import
    # pushes; db_import.run_all calls import_spots FIRST with no try around it, so an
    # exception raised on this path takes the entire Supabase push down and the site ships
    # nothing for that cycle. A rating computed from the wrong curve is wrong by 28% and
    # self-corrects on the next run once the caller is fixed. A blank site does not.
    # Reporting loudly and continuing is the deliberate trade.
    if source != "ww3" and source != "nwps":
        key = repr(source)
        if key not in _UNKNOWN_PERIOD_SOURCES_WARNED:
            # Record only while under the cap; warn either way. Once the set is full the
            # dedup stops and every subsequent unrecognised call re-reports — noisy by
            # design, because reaching 32 distinct bad sources already means something is
            # badly wrong upstream and the noise is the signal. See
            # test_the_seen_set_is_bounded_and_keeps_warning_past_the_cap.
            if len(_UNKNOWN_PERIOD_SOURCES_WARNED) < _UNKNOWN_PERIOD_SOURCES_MAX:
                _UNKNOWN_PERIOD_SOURCES_WARNED.add(key)
            log.warning(
                "interpret: unrecognised period_factor source %s — expected 'nwps' or "
                "'ww3'. USED THE NWPS TABLE (the heavier nearshore curve: 1.6 vs 1.25 at "
                "tp 16 s, +28%%). The rating is published anyway, not withheld; fix the "
                "caller. Reported once per distinct value per process.", key)
    return _interp(tp, points)


def face_ft(hs_m: float, tp_s: float, source: str = "nwps") -> float:
    return hs_m * period_factor(tp_s, source) * M_TO_FT


def arc_pad_deg(arc: dict) -> float:
    """Half-step pad, in degrees, between an arc's stored bounds and its TRUE sector edges.

    ``min`` and ``max`` are the first and last RAY BEARINGS that passed the raycast, and each
    ray stands for the whole step-wide sector it samples — so the open window really runs half
    a step beyond each bound. ``span`` is the sector measure that already accounts for this
    (swell_window._make_arc: ``span = hi - lo + step``), which makes the pad recoverable from
    the arc alone:

        pad = (span - ((max - min) mod 360)) / 2

    DERIVED, never assumed: this formula reproduces every convention without a table —
        pad 2.0   708 arcs  raycast at sw1_raycast.RUN_STEP_DEG = 4 (how the roster was built)
        pad 1.0     0 arcs  raycast at config.SWELL_RAY_STEP_DEG = 2 (12 before the own-land
                            recompute re-cast those spots at 4)
        pad 0.5    14 arcs  swell_window_fallback wrap-split halves (span = 360-lo, and hi+1)
        pad 0.0    72 arcs  swell_window_fallback._centered_arc, non-wrapping (span = max-min)
    The 0.0 cases are correct at 0: a synthesised centred arc is not a ray sample and its
    bounds ARE its sector edges. An arc with no ``span`` gets pad 0 and is logged — that is a
    provenance gap, not a shape to guess at. Pure apart from the log."""
    try:
        lo, hi, span = arc["min"], arc["max"], arc.get("span")
    except (KeyError, TypeError):
        return 0.0
    if span is None:
        log.debug("arc_pad_deg: arc without span, padding 0 (bounds treated as sector edges): %r", arc)
        return 0.0
    return (float(span) - ((float(hi) - float(lo)) % 360.0)) / 2.0


def bearing_in_arc(dp: float, arc: dict) -> bool:
    """Is bearing *dp* inside ONE arc's true sector — its stored bounds widened by arc_pad_deg?

    Wrap-safe by construction: everything is measured as a forward offset from the padded
    start, so an arc with min > max (a genuine 0/360 wrap, e.g. {min: 340, max: 20}) needs no
    special case. Inclusive at BOTH padded edges, symmetrically.

    THE SECTOR LENGTH IS ``span``: width + 2*pad collapses to span whenever span is present,
    which is what keeps this consistent with _min_offset_from_arcs and with the width the
    tiering code sums."""
    try:
        lo, hi = float(arc["min"]), float(arc["max"])
    except (KeyError, TypeError, ValueError):
        return False
    pad = arc_pad_deg(arc)
    total = ((hi - lo) % 360.0) + 2.0 * pad
    if total >= 360.0:
        return True                      # fully open window
    return ((float(dp) - lo + pad) % 360.0) <= total


def in_any_arc(dp: float, arcs: list[dict] | None) -> bool:
    """THE shared arc-membership test. Every caller in the repo routes here.

    Previously three production copies and three test copies compared ``min <= dp <= max``,
    treating ray bearings as inclusive sector bounds and so clipping half a step off each end
    of every window. Measured on live WW3 partition bearings that misclassified 2019 of 94898
    (2.13%), with gain swings from -0.150 to +0.600."""
    for arc in (arcs or []):
        if bearing_in_arc(dp, arc):
            return True
    return False


# Back-compat alias — the private name predates the shared helper and is still imported.
_in_any_arc = in_any_arc


def _angle_off(a: float, b: float) -> float:
    """Smallest positive angle between two bearings, in [0, 180]."""
    d = abs(a - b) % 360.0
    return min(d, 360.0 - d)


def _min_offset_from_arcs(dp: float, arcs: list[dict]) -> float:
    """Smallest angular distance from *dp* to the nearest swell-window arc edge.

    Returns 0 when *dp* is inside any arc. Used to grade refracted-swell
    penalties: a swell coming from 30° outside the window can still wrap
    into the break, but one coming from 120° outside is physically
    blocked by the coastline and won't.

    Measured from the PADDED edge, the same sector boundary in_any_arc uses. Measuring from
    the raw bound while membership used the padded one would not remove the discontinuity, it
    would relocate it: a bearing just outside the sector would report a positive offset while
    a bearing just inside reported 0, leaving the same cliff half a step further out.
    """
    if in_any_arc(dp, arcs):
        return 0.0
    min_off = 360.0
    for arc in (arcs or []):
        try:
            lo, hi = float(arc["min"]), float(arc["max"])
        except (KeyError, TypeError, ValueError):
            continue
        pad = arc_pad_deg(arc)
        min_off = min(min_off, _angle_off(dp, lo - pad), _angle_off(dp, hi + pad))
    return min_off


def directional_gain(
    dp: float,
    swell_window_arcs: list[dict] | None,
    optimal_swell_dir: float | None,
    orientation_deg: float | None,
    *,
    soft_outside: bool = True,
) -> float:
    """Directional gain for a swell with bearing *dp* against the spot's window.

    Inside the window:
      cos²(offset_from_optimal / 2), floored at 0.25 — direct on-axis swells
      score 1.0, oblique on-axis ones taper smoothly.

      CALIBRATED AGAINST CDIP MOP, not chosen for elegance. Each candidate
      kernel was correlated against per-site refraction transfer coefficients
      (swl_et, 72 directions x 10 swell frequency bands, ~14 s band) at 31
      California sites with shoreFlag == 1:

          arcs + cos²(delta/2) in-window   mean r=+0.645  median +0.672  best at 29/31
          cos²(delta/2), no arcs           mean r=+0.598  median +0.617  best at  2/31
          cos²(delta) in-window            mean r=+0.295  median +0.341  best at  0/31

      Two conclusions, both load-bearing: arc gating HELPS (it is not merely a
      cheap approximation of the ungated curve), and the in-window kernel must
      be the WIDE half-angle form. The full-angle cos²(delta) that used to live
      here scores less than half the correlation of either half-angle variant.

      SAMPLE CAVEAT: 31 sites, all California. MOP publishes transfer
      coefficients only for the CDIP-instrumented California coast, so this is
      not a check on Hawaii, Puerto Rico, or the Atlantic seaboard — the curve
      is applied everywhere but validated on one coast.

    Outside the window (*soft_outside* path, default on):
      The wave model already accounts for refraction / diffraction at
      grid resolution, so "outside the window" doesn't mean "no swell" —
      it means "swell wraps in via coastal geometry." Graduated by how
      far outside:
        <45° off:    gain = 0.40  (refracted swell, real but reduced)
        45–90° off:  gain = 0.15  (heavily refracted, fringe)
        >90° off:    gain = 0.0   (physically blocked by the headland)

      "Off" is measured from the arc's TRUE sector edge (bound ± arc_pad_deg),
      matching in_any_arc, so the ladder starts where the window actually ends.

      Without this, spots like Steamer Lane (south-facing) zero-out under
      Surfline's listed NW swells even though refraction around the
      headland is precisely how those swells reach the lineup.

    Setting *soft_outside=False* restores the legacy hard-zero behavior
    (kept for any out-of-rater diagnostic that wants the raw "is the
    swell physically aligned" signal).

    Empty `swell_window_arcs` falls back to a plain cos² peak about
    `optimal_swell_dir` (or `orientation_deg` if optimal is null) with
    the same 0.25 floor as the in-window path. This is the SW-1 Phase
    0 invariant: a spot with an orientation can never silently flatline
    to 0 stars just because its SW-2 fallback hasn't been re-derived
    yet (e.g. a freshly-added spot between an orientation override and
    the next enrich). Only returns 0.0 when neither arcs nor any
    target direction are available — the spot truly has no signal to
    rate against.
    """
    if not swell_window_arcs:
        target = optimal_swell_dir if optimal_swell_dir is not None else orientation_deg
        if target is None:
            return 0.0
        diff = ((dp - target + 540.0) % 360.0) - 180.0
        # cos²(diff/2) is the proper unidirectional response: peak at 0
        # (head-on), zero at ±180° (from behind). cos²(diff) would have a
        # spurious second peak at ±180°; that's safe inside an arc
        # (arcs bound diff to ~±80°) but here diff is unbounded.
        gain = math.cos(math.radians(diff / 2.0)) ** 2
        return max(0.25, gain)

    in_window = _in_any_arc(dp, swell_window_arcs)
    if not in_window:
        if not soft_outside:
            return 0.0
        offset = _min_offset_from_arcs(dp, swell_window_arcs)
        if offset < 45.0:
            return 0.40
        if offset < 90.0:
            return 0.15
        return 0.0

    target = optimal_swell_dir if optimal_swell_dir is not None else orientation_deg
    if target is None:
        return 0.5  # neutral inside-window gain when we can't resolve a target

    # Smallest signed angular difference in (-180, 180].
    diff = ((dp - target + 540.0) % 360.0) - 180.0
    # HALF-ANGLE, the same curve the no-arcs branch above uses. Both branches now
    # share one kernel and differ only in TARGET (optimal vs orientation) and in
    # GATING (arc membership vs none). See the docstring for the MOP calibration.
    gain = math.cos(math.radians(diff / 2.0)) ** 2
    return max(0.25, gain)


def wind_multiplier(
    wind_dir: float,
    wind_speed_ms: float,
    offshore_wind_deg: float | None,
    chop_ratio_val: float = 0.0,
) -> float:
    """0.44–1.2 based on offset from the spot's offshore bearing, blended
    toward neutral 1.0 when winds are light (< 5 m/s). Adjusted downward
    when chop is heavy (the swell isn't clean even if local wind looks
    offshore) and when the wind is too strong to paddle into.

    THE MINIMUM IS 0.44, NOT THE 0.4 THIS DOCSTRING USED TO CLAIM. 0.4 is
    unreachable twice over, and neither mechanism can produce it:

      1. The deepest direction band is 0.55 (the `else` below, ang >= 150°).
         No band is 0.4, so 0.4 cannot arrive from direction alone.
      2. The only thing that goes below a band value is the gale factor,
         which is multiplicative: 0.55 * 0.8 = 0.44. That is the floor.

    Nothing else reaches lower. The light-wind blend only pulls values UP
    toward 1.0 and cannot coexist with the gale (one needs < 5 m/s, the other
    > 20 m/s); the chop cap floors at 0.8 and requires base > 1.0, which the
    > 15 m/s branch has already ruled out at gale speeds.

    0.44 is pinned by value in pipeline/tests/test_wind_multiplier.py — see
    test_the_implemented_range_is_zero_point_four_four_to_one_point_two, which
    sweeps 3601 bearings × 15 speeds × 5 chop values and asserts both ends.
    Check it there rather than trusting this line.
    """
    if offshore_wind_deg is None:
        return 1.0

    ang = _angle_off(wind_dir, offshore_wind_deg)
    if ang < 30.0:
        base = 1.2
    elif ang < 60.0:
        base = 1.0
    elif ang < 120.0:
        base = 0.8
    elif ang < 150.0:
        base = 0.6
    else:
        base = 0.55

    # Light wind blends toward 1.0 — direction matters less when calm.
    if wind_speed_ms < 5.0:
        blend = max(0.0, wind_speed_ms) / 5.0
        base = 1.0 * (1.0 - blend) + base * blend

    # Strong offshore can't be paddled into. Cap the bonus at 1.0 once
    # the wind exceeds 15 m/s (~30 kt) regardless of direction.
    if wind_speed_ms > 15.0 and base > 1.0:
        base = 1.0

    # Heavy chop overrides the "offshore is clean" assumption — when the
    # wind sea is half the total energy, the lineup is junked even with
    # offshore wind. Cap the offshore bonus at 0.8.
    # None = chop is UNKNOWN for this hour, so the cap cannot be judged and is not
    # applied. The threshold and the 0.8 cap are unchanged; only the None case is new,
    # and it exists because chop_ratio can now say "unknown" instead of claiming 0.0.
    #
    # THIS BRANCH IS DEAD ABOVE 15 m/s. Documented, NOT fixed — deciding whether to
    # reorder it is a separate change with its own before/after, because it would move
    # published ratings.
    #
    # The `> 15.0` branch immediately above has already assigned base = 1.0 to anything
    # that was over 1.0, and every other band is at or below 1.0 to begin with. So once
    # the wind is above 15 m/s the `base > 1.0` guard here can never hold, and chop_ratio
    # cannot affect the result at any value. Confirmed by exhaustive sweep — 9 speeds
    # above 15 × 9 bearings × 4 chop ratios = 324 inputs, and chop changes the outcome in
    # ZERO of them (test_wind_multiplier.test_the_chop_cap_is_dead_above_fifteen...).
    # It is alive at and below 15.0, so this is an ordering artefact, not a dead
    # condition everywhere. Benign in practice: above 15 m/s the wind penalty is already
    # doing the work the chop cap would have done.
    #
    # NOTE ON `min`: when this branch DOES fire, base is necessarily > 1.0, so
    # min(base, 0.8) is ALWAYS exactly 0.8 — measured across every firing input, the
    # result set is the single value {0.8}. The `min` selects nothing; it is defensive
    # spelling for "cap at 0.8". The window where base lies between 0.8 and 1.0 — where a
    # min would actually choose — is excluded by the `base > 1.0` guard and never reaches
    # here.
    if chop_ratio_val is not None and chop_ratio_val > 0.4 and base > 1.0:
        log.debug("wind: chop_ratio %.2f > 0.4 with offshore wind; capping wind_mult at 0.8",
                  chop_ratio_val)
        base = min(base, 0.8)

    # Gale: blanket multiplicative penalty regardless of direction.
    if wind_speed_ms > 20.0:
        base *= 0.8

    return base


def rated_tide_preference(spot: dict) -> str | None:
    """The tide preference the rating applies: the spot's own, when its source is one of
    config.TIDE_RATED_SOURCES (reviewed, researched, scraped), else None — which
    tide_multiplier scores as the neutral 1.0, the same as 'all'.

    An unverified preference is not a weaker preference, it is no evidence at all: the 444
    held when this rule was made were all 'unattributed' model answers, and tide_mult can only
    lower a rating. See config.TIDE_RATED_SOURCES for the measurement behind it.
    """
    if spot.get("tide_preference_source") not in TIDE_RATED_SOURCES:
        return None
    return spot.get("tide_preference")


def tide_multiplier(tide_norm: float | None, preference: str | None) -> float:
    """0.6–1.0 based on normalized tide position vs preference bucket.

    "unknown" IS NOT "all". They return the same 1.0 and always will, but they mean
    different things and the distinction is the reason this widening exists: "all" is a
    claim that the spot is genuinely tide-tolerant, "unknown" is the absence of a claim.
    Collapsing them here is safe only because a neutral multiplier is the honest answer to
    both; anything that wants to tell them apart must read tide_preference, not tide_mult.

    THE COMPOUND BUCKETS ARE ONE-SIDED, not a narrower band. low_mid means "works from low
    through mid and falls off above", so it is 1.0 across the whole lower two-thirds rather
    than 1.0 only in some new middle band — a spot that works at both low and mid is not
    fussier than one that works at mid alone. mid_high is its mirror. Their penalty is 0.7,
    matching "mid", because the shape of the claim is the same: one soft edge, not two hard
    ones like low/high.

    THE 0.3/0.7 BOUNDARY ASYMMETRY IS PRESERVED DELIBERATELY. low uses `< 0.3`, mid uses an
    inclusive `0.3 <= n <= 0.7`, high uses `> 0.7`, so at exactly 0.3 low gives 0.8 while
    high gives 0.6. That is not a bug being fixed here. Changing it would move ratings on
    the 429 spots already carrying low/mid/high, which is a separate change with a separate
    blast radius; this one must be additive. The new buckets follow mid's inclusive
    convention (`<= 0.7`, `>= 0.3`) so they agree with the bucket they overlap.
    """
    if tide_norm is None or preference in (None, "all", "", "unknown"):
        return 1.0
    if preference == "low":
        if tide_norm < 0.3:
            return 1.0
        if tide_norm < 0.7:
            return 0.8
        return 0.6
    if preference == "low_mid":
        return 1.0 if tide_norm <= 0.7 else 0.7
    if preference == "mid":
        if 0.3 <= tide_norm <= 0.7:
            return 1.0
        return 0.7
    if preference == "mid_high":
        return 1.0 if tide_norm >= 0.3 else 0.7
    if preference == "high":
        if tide_norm > 0.7:
            return 1.0
        if tide_norm > 0.3:
            return 0.8
        return 0.6
    return 1.0


def _interp(x: float, points: list[tuple[float, float]]) -> float:
    """Piecewise-linear interpolation through *points* (sorted by x).
    Clamps at endpoints — values outside the table take the boundary y.
    """
    if not points:
        return 0.0
    if x <= points[0][0]:
        return points[0][1]
    if x >= points[-1][0]:
        return points[-1][1]
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        if x0 <= x <= x1:
            if x1 == x0:
                return y0
            return y0 + (x - x0) / (x1 - x0) * (y1 - y0)
    return points[-1][1]


# Recalibrated size_score: 1ft beats 0★, 5★ requires legitimate 10ft+ face.
# The old table capped at 8ft → 5★ which over-rewarded any spot that hit
# total-Hs amplification; the new table delays the 5★ ceiling and gives
# more granularity in the head-high to overhead range surfers actually care
# about.
_SIZE_POINTS = [
    (0.0, 0.0), (1.0, 1.0), (2.0, 2.0), (3.0, 2.5), (4.0, 3.0),
    (5.0, 3.5), (6.0, 4.0), (8.0, 4.5), (10.0, 5.0), (50.0, 5.0),
]


def size_score(effective_face_ft: float) -> float:
    return _interp(effective_face_ft, _SIZE_POINTS)


# ---------------------------------------------------------------------------
# The strong-wind cap and the sand beach-break size ceiling.
#
# Decided 2026-10-20 after rating-preview runs 29 and 30: Jennettes Pier, Avalon Pier,
# Avon Pier and Kill Devil Hills rated 4.5 stars in 24-26 kt cross-shore wind on 11-12 ft
# storm surf, which Surfline called "Very Poor". The geometric mean shrank the cross-shore
# wind score (0.8) to a 7.5% cut, and size credit stayed at 5.0 however big a beach break got.
#
# Every rater applies both through rule_keywords: rate_spot, and the NWPS and MOP overrides
# through nwps_stars and mop_stars. composite_stars' star_cap and closeout_face_ft keywords
# default to no change, which is what star_preview's replays of rows published before this
# rely on.
# ---------------------------------------------------------------------------

KT_TO_MS = 0.514444

# The wind speed ladder on /learn/wind, in knots, read as a ceiling on the stars:
#   10-15 kt  "junky on most beach breaks under onshore"
#   15-25 kt  "Onshore: blown out at almost every exposed spot"
#   >25 kt    "Generally unsurfable, even when offshore"
# Each row is (above this many knots after the period allowance, cap). Cross-shore is half
# a star milder than onshore from 15 to 20 kt only (decided after rating-preview run 29).
WIND_CAP_ONSHORE = ((13.0, 3.0), (15.0, 2.0), (20.0, 1.5))
WIND_CAP_CROSS = ((13.0, 3.0), (15.0, 2.5), (20.0, 1.5))
# "Rough rule: one extra knot of tolerance per second of period above 8, up to about 20 kt"
# (/learn/wind). It shifts the rungs above, and only up to 20 kt MEASURED: above that the
# ladder reads the measured speed. The page gives "above 25 kt" for any swell, so that is
# measured too.
WIND_CAP_PERIOD_BASE_S = 8.0
WIND_CAP_NO_ALLOWANCE_ABOVE_KT = 20.0
WIND_CAP_UNSURFABLE_KT = 25.0
# Above 25 kt measured: cross-shore and onshore 1.0, offshore 2.0 ("Generally unsurfable,
# even when offshore"; an offshore gale still holds the faces up better than one onshore).
WIND_CAP_UNSURFABLE = 1.0
WIND_CAP_UNSURFABLE_OFFSHORE = 2.0
# Offshore above 20 kt measured: 3.0 ("15-25 kt: Stiff. Offshore this strong holds the lip
# up so long that drops go vertical and late, and paddling against it is hard").
WIND_CAP_OFFSHORE_STRONG_KT = 20.0
WIND_CAP_OFFSHORE_STRONG = 3.0
# For the CAP, cross-offshore wind (60-90 deg off the offshore bearing) counts as offshore: it
# reads the offshore rungs, not the cross-shore ladder. The wind SCORE keeps wind_class's 60/120
# bands. Decided 2026-10-22 with the true-north fix to HRRR's wind (data-quality run 37): turned
# to true north, Ocean City NJ's 21 Oct 16Z wind moved from 58 deg off (offshore, 3.0) to 72 deg
# off (cross-shore), where the cross-shore ladder put a wind blowing partly offshore at 1.5.
WIND_CAP_OFFSHORE_SIDE_DEG = 90.0
# Onshore at 6 m/s MEASURED or more: 2.5. The Conditions tile reads "Blown out" from 6 m/s
# onshore (frontend/lib/ratings.ts classifySurface, 120 off or more); this rung starts there
# and reads the same measured speed, with no period allowance, so a "Blown out" hour never
# rates above 2.5 stars. The rungs over 15 and 20 kt keep the allowance; the over-13 3.0 rung
# of WIND_CAP_ONSHORE no longer binds onshore (anything over 13 kt is over 6 m/s). Decided
# 2026-10-23 after rating-preview run 44 (1,783 of 94,913 spot-hours lower, none higher;
# "Blown out" hours above 2.5 stars 1,777 -> 0): Indialantic showed "Blown out" at 3.0 stars
# in a 15.5 kt onshore wind on a 12.2 s swell, read at 11.3 kt after the allowance.
WIND_CAP_BLOWN_OUT_MS = 6.0
WIND_CAP_BLOWN_OUT = 2.5
#
# THE 20 KT CHANGES, decided 2026-10-21 after rating-preview run 34 (2,612 of 95,107
# spot-hours lower, none higher). Jennettes Pier read a 21.8 kt cross-shore wind at 11.9 s as
# 17.9 kt and kept 2.5 stars; Surfline called it "Very Poor". Ocean City NJ and Atlantic City
# rated 4.5 in a 22-24 kt offshore wind on 8-10 ft; Surfline "Fair", the forecaster "solid
# but unruly, target protected spots". The step at 20 kt is deliberate, like the rungs.


def wind_class(wind_dir: float, offshore_wind_deg: float) -> str:
    """'offshore', 'cross' or 'onshore', on wind_multiplier's own band edges: under 60°
    off the offshore bearing is offshore (its 1.2 and 1.0 bands), 60–120° is cross-shore
    (0.8), 120° and over is onshore (0.6 and 0.55)."""
    ang = _angle_off(wind_dir, offshore_wind_deg)
    if ang < 60.0:
        return "offshore"
    return "cross" if ang < 120.0 else "onshore"


def wind_star_cap(
    wind_dir: float | None,
    wind_speed_ms: float | None,
    offshore_wind_deg: float | None,
    period_s: float | None,
) -> float:
    """The most stars an hour can have in this wind; 5.0 is no cap.

    Offshore here is under 90 deg off the offshore bearing (WIND_CAP_OFFSHORE_SIDE_DEG), so
    cross-offshore counts as offshore; 90-120 is cross-shore and 120 and over onshore.
    Above 25 kt measured, whatever the period: 1.0 cross-shore or onshore, 2.0 offshore.
    Offshore above 20 kt measured: 3.0; offshore is otherwise never capped. Cross-shore and
    onshore read their ladder, capping above 13 kt, at knots - max(0, period - 8) up to 20 kt
    measured and at the measured knots above it. Onshore at 6 m/s MEASURED or more is also
    capped at 2.5 (WIND_CAP_BLOWN_OUT), the "Blown out" label's threshold, with no allowance."""
    if wind_dir is None or wind_speed_ms is None or offshore_wind_deg is None:
        return 5.0
    cls = ("offshore" if _angle_off(wind_dir, offshore_wind_deg) < WIND_CAP_OFFSHORE_SIDE_DEG
           else wind_class(wind_dir, offshore_wind_deg))
    kt = wind_speed_ms / KT_TO_MS
    if kt > WIND_CAP_UNSURFABLE_KT:
        return WIND_CAP_UNSURFABLE_OFFSHORE if cls == "offshore" else WIND_CAP_UNSURFABLE
    if cls == "offshore":
        return WIND_CAP_OFFSHORE_STRONG if kt > WIND_CAP_OFFSHORE_STRONG_KT else 5.0
    tol = (0.0 if kt > WIND_CAP_NO_ALLOWANCE_ABOVE_KT
           else max(0.0, (period_s or 0.0) - WIND_CAP_PERIOD_BASE_S))
    cap = 5.0
    for above, c in (WIND_CAP_ONSHORE if cls == "onshore" else WIND_CAP_CROSS):
        if kt - tol > above:
            cap = c
    if cls == "onshore" and wind_speed_ms >= WIND_CAP_BLOWN_OUT_MS:
        cap = min(cap, WIND_CAP_BLOWN_OUT)
    return cap


# Sand beach breaks close out as they get big: size credit follows _SIZE_POINTS to 8 ft,
# holds 4.5 to 10 ft, then falls. No research doc gives the numbers; the shape is the
# proposal and the preview shows what it does. Which spots are sand beach breaks is read
# from the roster by is_sand_beach_break.
_BEACH_SIZE_POINTS = [
    (0.0, 0.0), (1.0, 1.0), (2.0, 2.0), (3.0, 2.5), (4.0, 3.0),
    (5.0, 3.5), (6.0, 4.0), (8.0, 4.5), (10.0, 4.5), (12.0, 3.5),
    (15.0, 2.5), (20.0, 1.5), (50.0, 1.5),
]


def beach_size_score(effective_face_ft: float) -> float:
    return _interp(effective_face_ft, _BEACH_SIZE_POINTS)


# The ceiling starts here: below it a beach break's size credit is size_score's.
CLOSEOUT_START_FT = 8.0


def closeout_factor(face_ft: float) -> float:
    """The share of size credit a sand beach break keeps at *face_ft*: 1.0 up to 8 ft, then
    beach_size_score / size_score (0.9 at 10 ft, 0.7 at 12, 0.5 at 15, 0.3 from 20).

    THE CEILING READS THE CALIBRATED FACE, THE SIZE CREDIT READS THE RAW ONE. Stars stay on the
    raw face at every spot (one yardstick; see forecast/face_correction.py), but the ceiling
    models real closeouts, so it is read at the height the waves actually are: the calibrated
    face where the spot has a MOP factor, the raw face elsewhere. The credit is then
    size_score(raw) x closeout_factor(calibrated). Where the two faces are equal this is
    beach_size_score(raw), up to float rounding."""
    if face_ft <= CLOSEOUT_START_FT:
        return 1.0
    return beach_size_score(face_ft) / size_score(face_ft)


# Chop penalty — the more of total Hs that's wind sea (vs swell), the more
# textured / less clean the lineup, regardless of size.
#   chop_ratio = (hs_total - swell_hs) / hs_total
_CHOP_POINTS = [
    (0.0, 1.0), (0.2, 1.0), (0.4, 0.85), (0.6, 0.65), (0.8, 0.45), (1.0, 0.3),
]
# Decimal places both chop columns persist at (db_import writes forecasts.chop_ratio
# and forecasts.chop_mult from the rounded values). chop_factors rounds the RATIO to
# this precision and derives the multiplier from the rounded value, which is what makes
# chop_multiplier(stored_ratio) reproduce stored_mult exactly. Not a calibration knob:
# changing it changes storage precision, not the curve.
_CHOP_ROUND_DP = 3


# Break types the ceiling applies to over a sand bottom. Jetty breaks were added after
# rating-preview run 29: a jetty's sandbar closes out like a beach's.
SAND_CEILING_BREAK_TYPES = ("beach", "jetty")


def is_sand_beach_break(spot: dict) -> bool:
    """A beach or jetty break over sand: the spots the size ceiling applies to.

    Whatever the source of break_type and bottom, model recall included (decided after
    run 30, where all 56 unverified spots it touched were sand beaches and jetties)."""
    return (spot.get("break_type") in SAND_CEILING_BREAK_TYPES
            and spot.get("bottom") == "sand")


def _float_or_none(v) -> float | None:
    return None if v is None else float(v)


def rule_keywords(
    spot: dict,
    wind_dir,
    wind_speed_ms,
    period_s,
    effective_face_ft: float,
    face_factor: float | None = None,
    median_factor: float | None = None,
) -> dict:
    """composite_stars' star_cap, closeout_face_ft and size_scale for one hour at *spot*.

    star_cap is wind_star_cap of the hour's wind against the spot's offshore bearing, at the
    period the hour is rated on. closeout_face_ft is None (no ceiling) unless the spot is a
    sand beach or jetty break; then it is the effective face divided by the spot's MOP face
    factor where it has one (face_correction.spot_factor), else the effective face itself:
    the ceiling models real closeouts, so it reads the calibrated height.

    size_scale puts the size credit on the calibrated face, ON THE YARDSTICK OF THE MEDIAN
    FACTOR (cal-median): *median_factor* / *face_factor* where the spot has a factor, 1.0
    where it has none, so an uncalibrated spot is rated exactly as before. Dividing every spot
    by its own factor would move every rating in the country with nothing measured outside
    California to justify it (rating-preview run 32, cal-all: 70,007 of 85,470 hours lower);
    sizing a calibrated spot at face x M / F is the same as calibrating it and sliding the size
    curve up by M, so the curve keeps its tuning. The MOP override passes F = 1.0: its face is
    MOP's own height, the reference the factors were measured against.

    Decided 2026-10-21 after run 32: six of the ten homepage spots were calibrated California
    spots shown at 1-4 ft and rated 4-4.5 stars on raw faces up to 3.2 times that.

    THE CANYON MULTIPLIER (forecast/canyon.py, Blacks Beach since 2026-12-14) scales both by the
    spot's multiplier at *period_s*, the period the hour is rated on: the size credit and the face
    the ceiling reads, as the height shown is scaled (canyon.apply_canyon). 1.0 at any other spot."""
    from .forecast.canyon import canyon_multiplier
    cap = wind_star_cap(_float_or_none(wind_dir), _float_or_none(wind_speed_ms),
                        spot.get("offshore_wind_deg"), _float_or_none(period_s))
    canyon = canyon_multiplier(spot, _float_or_none(period_s))
    face = None
    if is_sand_beach_break(spot):
        face = (effective_face_ft / face_factor if face_factor else effective_face_ft) * canyon
    scale = (median_factor / face_factor if (median_factor and face_factor) else 1.0) * canyon
    return {"star_cap": cap, "closeout_face_ft": face, "size_scale": scale}


def chop_ratio(hs: float | None, swell_hs: float | None) -> float | None:
    """Fraction of total wave height that's wind sea, or None when UNKNOWN.

    0 = pure swell, 1 = pure chop. Only ONE input combination yields a real ratio:
    hs > 0 with 0 <= swell_hs <= hs. Everything else is returned as None.

    NONE MEANS "WE DO NOT KNOW", NOT "NO CHOP". This used to return 0.0 for six
    distinct conditions of which only one — swell_hs == hs — actually meant clean
    water. The other five were missing or impossible data, and because 0.0 maps to
    chop_multiplier's MAXIMUM of 1.0, absent shts scored as glassy. It reached
    users: the frontend's classifyChop renders ratio < 0.2 as "Clean" and
    CurrentConditions prints "{n}% wind sea", so a null shts displayed as
    "Clean — 0% wind sea". classifyChop already maps null to 'unknown', so the
    honest value has somewhere to land.

    The unknown cases, and why each is not zero:
        hs is None      — no total height was read at all
        hs <= 0         — the ratio is undefined at zero total; also the
                          land-cell / sheltered-node signature
        swell_hs is None— shts absent from the grid, or dropped as NaN
        swell_hs > hs   — physically impossible (swell is a COMPONENT of total);
                          used to clamp UP to 0.0, i.e. read as the cleanest
                          possible water
        swell_hs < 0    — impossible; used to fall through and produce a ratio
                          ABOVE 1.0, clamped to exactly 1.0, i.e. maximum chop
                          from garbage input
    """
    if hs is None or hs <= 0:
        return None
    if swell_hs is None or swell_hs < 0 or swell_hs > hs:
        return None
    return max(0.0, min(1.0, (hs - swell_hs) / hs))


def chop_multiplier(chop_ratio_val: float | None) -> float:
    """Rating multiplier for a chop ratio. An UNKNOWN ratio scores NEUTRAL.

    None -> 1.0: an unknown must not silently penalise a spot, and 1.0 is the
    identity for the composite's geometric mean. The curve itself (_CHOP_POINTS)
    is untouched — this only extends the domain to cover "no ratio available",
    which chop_ratio can now express and previously could not.
    """
    if chop_ratio_val is None:
        return 1.0
    return _interp(chop_ratio_val, _CHOP_POINTS)


def chop_factors(hs: float | None, swell_hs: float | None) -> tuple[float | None, float]:
    """(chop_ratio, chop_mult) as ONE computation. The only supported way to get either.

    THE PAIR MUST TRAVEL TOGETHER. chop_ratio had a single writer (rate_spot) while
    chop_mult had three (rate_spot, nwps_stars, mop_stars), and the two overrides wrote
    the multiplier without ever writing the matching ratio. A persisted row could
    therefore carry a ratio and a multiplier computed from different hours (the
    overrides hour-match within +/-1 bucket), different node resolutions, and on the
    MOP path different source data entirely. Measured at 16115 rows (19.5%) where
    recomputing the ratio from the stored hs/swell_hs disagreed with the stored
    chop_ratio; Corolla Beach carried chop_ratio 1.0 with chop_mult 0.507 where the
    curve says 1.0 must give 0.30.

    THE INVARIANT this restores, and the acceptance criterion for the change:
        chop_multiplier(row.chop_ratio) == row.chop_mult    for every row, every path.
    Every writer must persist BOTH values from one call to this function.

    THE RATIO IS ROUNDED HERE, NOT AT THE WRITE SITE, and the multiplier is derived
    FROM THE ROUNDED RATIO. Both columns persist at 3 dp, and the curve is piecewise
    linear with non-integer slopes (-0.75 on the outer segments), so a multiplier
    derived from the full-precision ratio does NOT in general reproduce at 3 dp: at
    ratio 0.2005 the stored ratio is 0.2 but the exact multiplier is 0.999625, which
    stores as 1.0 while chop_multiplier(0.2) is exactly 1.0 — the two agree only by
    luck. Rounding first makes the round-trip exact at the precision anyone can
    actually read back, which is the only precision the invariant can be stated at.
    """
    ratio = chop_ratio(hs, swell_hs)
    if ratio is not None:
        ratio = round(ratio, _CHOP_ROUND_DP)
    return ratio, chop_multiplier(ratio)


# Period quality — short-period (wind) waves are low-quality even when on-axis;
# long-period groundswells are clean.
_PERIOD_QUALITY_POINTS = [
    (0.0, 0.5), (6.0, 0.5), (7.0, 0.6), (8.0, 0.7), (9.0, 0.8),
    (10.0, 0.85), (11.0, 0.9), (12.0, 0.95), (13.0, 1.0),
    (16.0, 1.05), (99.0, 1.05),
]


def period_quality(tp_s: float) -> float:
    return _interp(tp_s, _PERIOD_QUALITY_POINTS)


# Exponents of the WEIGHTED GEOMETRIC MEAN over the four quality factors, keyed
# by the multiplier each one applies to. They must sum to 1.0: that is what makes
# the aggregate a mean rather than a product, so all-factors-at-1.0 reproduces
# size_score exactly and the composite keeps the units of size_score. Under the
# old raw product, four independent sub-1.0 factors compounded — 0.8**4 = 0.41 —
# which drove the whole roster down regardless of size.
#
# TWO SWEEPS PRODUCED THIS SET, AND THEY OPTIMISED FOR DIFFERENT ENDS.
#
# 2026-08-21 — five candidates against 5,000 real rows, optimising THE FLOOR. The
# problem then was that 85.5% of spot-hours sat pinned at the 1-star floor under the
# raw product. Equal weights (0.25 each) won on that criterion and shipped. That
# sweep looked at the BONUS end of the compression and stopped there; nobody checked
# what the same compression does to penalties.
#
# 2026-08-25 — this set, against 6,000 real rows, optimising THE PENALTY CEILING.
# The geometric mean compresses penalties exactly as it compresses bonuses, and the
# worst wind the system can represent is wind_mult = 0.550. Under a 0.25 exponent
# that is 0.550**0.25 = 0.861 — a 14% haircut for fully blown-out conditions, where
# the pre-geometric-mean product took 45%. A big day in moderate-to-strong onshore
# wind therefore still rated well. Measured against a wind-derived condition banding
# (onshore direction, wind speed 6+ m/s — the Encyclopedia of Surfing definition of
# "blown out"), production had 9.31% of blown-out hours at 3.5 stars or better, with
# a 4.0 ceiling: HIGHER than the clean band's 3.95% and triple the choppy band's
# 2.97%. Raising wind's exponent to 0.35 makes the same 0.550 a 19% haircut
# (0.550**0.35 = 0.811) and drops blown-out >=3.5 to 5.26% with a 3.5 ceiling.
#
#   set                       floor   >=3 stars   blown-out >=3.5   ceiling
#   .25/.25/.25/.25 (old)     30.2%     11.57%          9.31%         4.0
#   .35/.15/.25/.25 (THIS)    30.9%     11.47%          5.26%         3.5
#   .40/.15/.20/.25           29.5%     11.40%          5.26%         3.5
#   .50/.10/.20/.20           29.6%     11.07%          3.24%         3.5
#
# THE RELATIVE WEIGHTING OF WIND AGAINST TIDE IS A JUDGEMENT, NOT A DERIVATION. The
# physics does not say how much wind should weigh against tide; both sweeps chose an
# operating point on a curve, they did not find a true value. 0.50/0.10 bought a
# further drop to 3.24% blown-out >=3.5 and was REJECTED because tide at 0.10 makes
# tide nearly irrelevant: tide_mult bottoms at 0.6, and 0.6**0.10 = 0.95 is a 5%
# adjustment at spots — reef passes, river mouths, tidal bars — where the tide is the
# difference between surfable and not. Trading a real effect away to buy 2 points on
# one band was not worth it. If that trade is ever revisited, revisit it deliberately.
#
# CAVEAT ON THE SAMPLE: the blown-out band is only 247 hours of the 6,000. The
# DIRECTION of the effect is firm — a larger wind exponent monotonically lowers the
# blown-out tail, which is arithmetic, not sampling — but the exact percentages above
# carry the error bars of a 247-hour band and should not be quoted as precise.
#
# The values are pinned by test_composite_aggregation.test_the_exponents_are_pinned_
# by_exact_value_and_sum_to_one; every hand-computed expectation in that file was
# recomputed against this set.
COMPOSITE_FACTOR_EXPONENTS = {
    "wind_mult": 0.35,
    "tide_mult": 0.15,
    "chop_mult": 0.25,
    "period_quality": 0.25,
}
# Import-time invariant. NOTE: a bare `assert` is stripped under `python -O`, so
# this guards development, not a hardened runtime.
assert abs(sum(COMPOSITE_FACTOR_EXPONENTS.values()) - 1.0) < 1e-12, (
    "COMPOSITE_FACTOR_EXPONENTS must sum to 1.0 or the aggregate stops being a "
    f"mean and silently rescales every rating: got {sum(COMPOSITE_FACTOR_EXPONENTS.values())!r}"
)

# Floor applied to each factor before exponentiation. This is a NUMERIC guard,
# NOT a physical one: it exists only because a negative base with a fractional
# exponent is well-defined in Python but useless here — (-0.5) ** 0.25 returns a
# COMPLEX number rather than raising, which then survives the multiply and blows
# up several lines later in round() with "type complex doesn't define __round__".
# Clamping converts that into a defined, tiny result at the point of the error.
# It is deliberately far below any value the four production factors can take
# (their implemented minima are wind 0.44, tide 0.6, chop 0.3, period 0.5), so on
# every real path this floor is inert and changes no rating.
_FACTOR_EPSILON = 1e-9


def composite_stars(
    effective_face_ft: float,
    wind_mult: float,
    tide_mult: float,
    chop_mult: float = 1.0,
    period_q: float = 1.0,
    star_cap: float = 5.0,
    closeout_face_ft: float | None = None,
    size_scale: float = 1.0,
) -> float:
    """0 if flat (< 0.5 ft effective, after *size_scale*), else 1–5 in 0.5 increments.

    *star_cap* (wind_star_cap) caps the stars, *closeout_face_ft* puts a sand beach break on
    the size ceiling: size_score(effective) x closeout_factor(closeout_face_ft), the calibrated
    effective face where the spot has one, and *size_scale* multiplies the effective face
    before size_score (M / F at a calibrated spot). rule_keywords builds all three. Their
    defaults change nothing.

    raw = size_score(effective_size)
        × wind_mult**a × tide_mult**b × chop_mult**c × period_quality**d

    where (a, b, c, d) are COMPOSITE_FACTOR_EXPONENTS and SUM TO 1.0 — so the
    four quality factors combine as a WEIGHTED GEOMETRIC MEAN and size_score
    keeps its scale: with every factor at 1.0, raw is exactly size_score(eff).
    Previously they entered as a raw product, where four independent sub-1.0
    factors compounded multiplicatively.

    Each factor is floored at _FACTOR_EPSILON before the power — a numeric
    guard against a negative input silently becoming complex, not a physical
    bound. See the constant.

    The chop and period-quality multipliers were added after a real-world
    verification at Pipeline 2026-04-27 17:00 UTC: total Hs was 1.89 m but
    swell-only Hs was 0.91 m (the rest was 5 ft NE 8 s trade chop).
    Surfline rated it "POOR" / 3-4 ft. The pre-multiplier formula gave 4★;
    with chop_mult ≈ 0.53 and period_quality ≈ 0.91 the rating drops to
    1.5★, matching ground truth. Those figures describe the PRODUCT form;
    under the geometric mean the same hour lands higher.
    """
    sized = effective_face_ft * size_scale
    if sized < 0.5:
        return 0.0
    e = COMPOSITE_FACTOR_EXPONENTS
    raw = (
        size_score(sized)
        * (1.0 if closeout_face_ft is None else closeout_factor(closeout_face_ft))
        * max(_FACTOR_EPSILON, wind_mult) ** e["wind_mult"]
        * max(_FACTOR_EPSILON, tide_mult) ** e["tide_mult"]
        * max(_FACTOR_EPSILON, chop_mult) ** e["chop_mult"]
        * max(_FACTOR_EPSILON, period_q) ** e["period_quality"]
    )
    stars = round(raw * 2.0) / 2.0
    return max(1.0, min(5.0, star_cap, stars))


# ---------------------------------------------------------------------------
# Tide lookup
# ---------------------------------------------------------------------------

def _parse_coops_time(t: str) -> datetime | None:
    """A CO-OPS hourly/hilo `t`, 'YYYY-MM-DD HH:MM', as a naive UTC datetime: forecast/tides.py
    asks for time_zone=gmt (TIDE_TIME_ZONE), so the clock time IS UTC and compares directly with
    the forecast hour. No local offset is applied anywhere."""
    try:
        return datetime.strptime(t, "%Y-%m-%d %H:%M")
    except (ValueError, TypeError):
        return None


def _cosine_interp(v1: float, v2: float, progress: float) -> float:
    """Cosine easing between two extremes — matches real tide-curve shape
    (zero slope at H/L, max slope in between) far better than linear interp.
    """
    return v1 + (v2 - v1) * (1.0 - math.cos(progress * math.pi)) / 2.0


def _sample_points(
    points: list[tuple[datetime, float]],
    target: datetime,
    max_gap_hours: float,
) -> float | None:
    """Return interpolated v at *target*.

    When *target* falls strictly between two points, cosine-interpolate.
    When it falls before/after the series, return the endpoint iff it is
    within *max_gap_hours*. Returns None when out of range.
    """
    from bisect import bisect_left

    if not points:
        return None
    times = [p[0] for p in points]
    i = bisect_left(times, target)

    if i == 0:
        gap_h = (times[0] - target).total_seconds() / 3600.0
        return points[0][1] if gap_h <= max_gap_hours else None
    if i == len(points):
        gap_h = (target - times[-1]).total_seconds() / 3600.0
        return points[-1][1] if gap_h <= max_gap_hours else None

    t1, v1 = points[i - 1]
    t2, v2 = points[i]
    span_s = (t2 - t1).total_seconds()
    if span_s <= 0:
        return v1
    progress = (target - t1).total_seconds() / span_s
    return _cosine_interp(v1, v2, progress)


def build_tide_series(station_block: dict) -> dict | None:
    """Return a tide series built from the station's hourly predictions when
    available, or interpolated from hilo extremes as a fallback.

    CO-OPS subordinate stations publish hilo-only predictions — ~275 spots
    in our data were losing tide multipliers because `hourly` was empty.
    hilo is ~4 samples/day; cosine interpolation between bracketing H/L
    points recovers a usable tide curve.

    Returns {"min", "max", "points": [(dt, v)], "source": "hourly"|"hilo"}
    or None when neither source has parseable predictions.

    THE POINTS ARE UTC. A station block without forecast/tides.py's time_zone marker ("gmt") was
    fetched in the station's local clock, and reading it as UTC would shift the tide by the
    station's offset: it is refused (None, as a station with no predictions), never guessed at.
    """
    if station_block.get("time_zone") != TIDE_TIME_ZONE:
        if station_block.get("hourly") or station_block.get("hilo"):
            log.warning("tides: station %s has predictions but no UTC marker (time_zone=%r); not used",
                        station_block.get("station_id"), station_block.get("time_zone"))
        return None
    for source in ("hourly", "hilo"):
        rows = station_block.get(source) or []
        points: list[tuple[datetime, float]] = []
        for row in rows:
            t = _parse_coops_time(row.get("t"))
            if t is None:
                continue
            try:
                v = float(row.get("v"))
            except (TypeError, ValueError):
                continue
            points.append((t, v))
        if not points:
            continue
        points.sort(key=lambda p: p[0])
        vs = [v for _, v in points]
        # Min/max from hilo is actually more accurate than hourly (hilo hits
        # the true extremes; hourly samples may miss peak/trough by up to 30m).
        return {
            "min": min(vs),
            "max": max(vs),
            "points": points,
            "source": source,
        }
    return None


def lookup_tide_norm(
    series: dict,
    valid_time_utc: datetime,
) -> tuple[float | None, float | None]:
    """Return (raw_tide_ft, tide_norm in 0-1) for *valid_time_utc*. The series' points are UTC
    (build_tide_series), so the hour is looked up as it is: no local offset."""
    min_v = series["min"]
    max_v = series["max"]
    if max_v - min_v < 1e-9:
        return None, None

    if valid_time_utc.tzinfo is not None:
        valid_time_utc = valid_time_utc.astimezone(timezone.utc)
    utc_naive = valid_time_utc.replace(tzinfo=None)

    # Hilo points are ~6h apart — a hourly forecast will always be strictly
    # bracketed, so allow a 6h gap on the endpoints. Hourly stays tight.
    max_gap_h = 6.0 if series["source"] == "hilo" else 3.0
    v = _sample_points(series["points"], utc_naive, max_gap_h)
    if v is None:
        return None, None
    norm = (v - min_v) / (max_v - min_v)
    return round(v, 3), round(norm, 3)


# ---------------------------------------------------------------------------
# Per-spot rating
# ---------------------------------------------------------------------------

# WW3 partitions in priority order — gfswave numbers them by descending
# energy at the grid cell, so swell_1 is usually the dominant feature.
_WW3_PARTITION_PREFIXES = ("swell_1", "swell_2", "swell_3", "wind_wave")


def _ww3_index(series: list[dict] | None) -> list[tuple[datetime, dict]]:
    """Pre-sort a WW3 series for bisect-based closest-time lookup."""
    if not series:
        return []
    out: list[tuple[datetime, dict]] = []
    for entry in series:
        vt_iso = entry.get("valid_time")
        if not vt_iso:
            continue
        try:
            vt = datetime.fromisoformat(vt_iso.replace("Z", "+00:00"))
        except ValueError:
            continue
        if vt.tzinfo is None:
            vt = vt.replace(tzinfo=timezone.utc)
        out.append((vt, entry))
    out.sort(key=lambda x: x[0])
    return out


def _ww3_at(
    index: list[tuple[datetime, dict]],
    target: datetime,
    max_gap_min: int = 90,
) -> dict | None:
    """Closest WW3 entry to *target*, within ±max_gap_min minutes."""
    if not index:
        return None
    import bisect
    times = [t for t, _ in index]
    pos = bisect.bisect_left(times, target)
    best: dict | None = None
    best_diff: float | None = None
    for cand_pos in (pos, pos - 1):
        if 0 <= cand_pos < len(index):
            vt, entry = index[cand_pos]
            diff = abs((vt - target).total_seconds())
            if diff > max_gap_min * 60:
                continue
            if best_diff is None or diff < best_diff:
                best = entry
                best_diff = diff
    return best


# Exponent on period_quality in the partition SELECTION score (which partition
# supplies tp/dp), not in the combined height. EMPIRICAL, NOT PHYSICAL: there is no
# wave-theory result behind the number 2. It was chosen by sweeping 1, 2 and 4
# against the frozen WW3 file and reading the roster-wide effect:
#     exponent 1 — too weak; the control spots (Lower Trestles, Huntington) did
#                  not flip at all.
#     exponent 4 — roster-wide change rate 34.5%, and the extra churn concentrated
#                  on exposed NorCal spots whose old pick was already correct.
#     exponent 2 — fixes the controls at a 16.3% change rate. Chosen.
# Changing it requires re-running that sweep; it is a calibration, not a constant.
SELECTION_PERIOD_QUALITY_EXPONENT = 2


def combine_ww3_partitions(
    ww3_entry: dict | None,
    arcs: list,
    optimal: float | None,
    orientation: float | None,
) -> dict | None:
    """RMS-combine all WW3 swell partitions that contribute energy to the break.

    Significant wave height adds in quadrature for combined sea states —
    a 0.5 m and 0.3 m swell from different directions don't sum linearly
    to 0.8 m, they combine to sqrt(0.5² + 0.3²) ≈ 0.58 m. Weighting each
    partition's energy by its directional gain gives the at-the-break
    combined Hs:

        combined_hs = sqrt(sum(p_hs² * p_gain) for each partition)

    The dominant partition supplies tp / dp for display and downstream
    period_quality / chop calcs. It is picked by a SEPARATE score that
    weights the same gain-weighted energy by period quality:

        selection_score = p_hs² * p_gain * period_quality(p_tp)**N
        N = SELECTION_PERIOD_QUALITY_EXPONENT

    THE SELECTION SCORE IS NOT THE HEIGHT. combined_hs above keeps the plain
    `sum(p_hs² * p_gain)` with no period term — the two must not be merged back
    into one field, or the weight silently rescales every WW3-path face height.

    WHY. The score used to be exactly `p_hs² * p_gain`, so a fat short-period
    windsea beat a lean groundswell every time, and the spot's published tp/dp
    described the chop rather than the surf. Lower Trestles picked a 5.2 s / 269°
    windsea over a 15.1 s / 200° groundswell; Malibu flipped 13.5 → 6.0 → 10.9 →
    5.5 → 14.5 s across five consecutive records; Ocean Beach SF alternated
    between a 12.2 s groundswell and a 7.1 s windswell.

    MEASURED on the frozen WW3 file (648 spots x 57 records):
      - The picked partition changes at 16.3% of spot-hours (6003 of 36936).
      - 87.0% of flips are between two partitions that both produce a live
        rating; 9.1% both dead; 2.0% revive a dead rating; 1.9% kill one.
      - No height floor is needed, and this was measured rather than assumed:
        flips to sub-0.25 m partitions occur only where BOTH candidates are
        already below the 0.5 ft rating threshold.
      - Flips move selection TOWARD the swell window: the new pick lands on the
        soft-outside ladder at 5.9% of flips, against 20.1% for the old pick.

    KNOWN RESIDUAL, pre-existing and queued separately — do not rediscover this
    as a regression from this change. The remaining bad cases are all in the
    LADDER, not in this rule: every worst case has the new pick at exactly gain
    0.40, the ladder's top rung, which has no period dependence at all. Named
    example: Brookings Beach 08-20T09:00 swaps 1.03 m / 5.7 s (gain 0.85) for
    0.95 m / 11.6 s (gain 0.40) — a real Oregon groundswell underpriced because
    it arrives outside the raycast window.

    Returns ``{hs, tp, dp, dominant_partition, dir_gain, contributions}``
    or None when no swell partition contributes any energy (every
    partition is >90° outside the window — physically blocked).

    The previous "pick a single best partition" logic dropped 60–80% of
    the rideable energy at a multi-component spot like Huntington Beach,
    where a small mid-period south swell layered on a small short-period
    west swell — both in window, neither winning the "single best" race.
    """
    if not ww3_entry:
        return None
    contributions: list[dict] = []
    for prefix in _WW3_PARTITION_PREFIXES:
        # wind_wave is treated as a separate channel (already used for
        # chop_ratio); only swell_1/2/3 enter the combined Hs sum.
        if prefix == "wind_wave":
            continue
        hs = ww3_entry.get(f"{prefix}_hs")
        tp = ww3_entry.get(f"{prefix}_tp")
        dp = ww3_entry.get(f"{prefix}_dp")
        if hs is None or tp is None or dp is None:
            continue
        try:
            hs_f, tp_f, dp_f = float(hs), float(tp), float(dp)
        except (TypeError, ValueError):
            continue
        if hs_f <= 0 or tp_f <= 0:
            continue
        gain = directional_gain(dp_f, arcs, optimal, orientation)
        if gain <= 0:
            continue
        energy = hs_f * hs_f * gain
        contributions.append({
            "partition": prefix,
            "hs": hs_f,
            "tp": tp_f,
            "dp": dp_f,
            "gain": gain,
            # HEIGHT term. Summed into combined_hs below — no period weighting,
            # ever. Keep this field free of the selection weight.
            "energy": energy,
            # SELECTION term. Picks which partition supplies tp/dp; never summed.
            "selection_score": energy * period_quality(tp_f) ** SELECTION_PERIOD_QUALITY_EXPONENT,
        })
    if not contributions:
        return None
    combined_hs_sq = sum(c["energy"] for c in contributions)
    combined_hs = math.sqrt(combined_hs_sq)
    dominant = max(contributions, key=lambda c: c["selection_score"])
    return {
        "hs": combined_hs,
        "tp": dominant["tp"],
        "dp": dominant["dp"],
        "dir_gain": dominant["gain"],
        "dominant_partition": dominant["partition"],
        "contributions": contributions,
    }


# Back-compat alias — older callers may still import the legacy name.
best_in_window_partition = combine_ww3_partitions


def latest_buoy_swell(buoy_block: dict | None) -> dict | None:
    """Return the most recent NDBC .spec observation that has both a swell
    direction (degrees) and a swell period, or None.

    This is what we feed into rate_spot when the NWPS GRIB doesn't carry
    SWDIR / SWPER (which is most WFOs — only SHTS swell-height comes through).
    The buoy is observational, so this stays "now" — for the multi-day
    forecast horizon we persist the same snapshot, which is honest given
    we have no model output that decomposes future swell direction.
    """
    if not buoy_block:
        return None
    spec_history = buoy_block.get("spec_history_24h") or []
    # spec_history is most-recent-first as parsed; scan to skip any leading
    # rows whose swell fields are masked-out.
    for obs in spec_history:
        sdp = obs.get("swell_dir_deg")
        stp = obs.get("swell_period_s")
        if sdp is not None and stp is not None and stp > 0:
            return {
                "swell_dp": float(sdp),
                "swell_tp": float(stp),
                "swell_hs": obs.get("swell_height_m"),
                "observed_at": obs.get("time"),
            }
    # As a last resort, the merged `latest` field may have spec values
    # even when spec_history is empty (some buoys publish spec only as the
    # standalone latest line).
    latest = buoy_block.get("latest") or {}
    sdp = latest.get("swell_dir_deg")
    stp = latest.get("swell_period_s")
    if sdp is not None and stp is not None and stp > 0:
        return {
            "swell_dp": float(sdp),
            "swell_tp": float(stp),
            "swell_hs": latest.get("swell_height_m"),
            "observed_at": latest.get("time"),
        }
    return None


# ===========================================================================
# TEMPORARY INSTRUMENTATION — why is the WW3 path taken for only 7.5% of
# spot-hours in production? REMOVE THIS WHOLE BLOCK (and its four call sites
# in rate_spot / compute_ratings) once the numbers have been read.
#
# Logging ONLY: nothing here feeds a rating, changes control flow, or alters
# an existing log line. Every counter is derived from values the rating path
# already computed, so the instrumented run produces byte-identical ratings.
#
# Already ruled out by measurement, so the counters below are aimed at what
# is left: the fetch writes 648/648 spots × 57/57 hours with parse_failed=0;
# interpret logs "648 ww3 series" loaded; ww3.json ∩ spots_enriched.json is
# 648/648 by name; _ww3_index → _ww3_at → combine_ww3_partitions run locally
# against a fresh ww3.json succeed 48/48 hours for spots in BOTH a 0% and a
# 56% WFO; the failure rate is flat across lead hour and across the offset
# past the 3 h mark (so not timing/windowing); per-WFO usage runs from sgx
# 56.6% down to eighteen WFOs at exactly 0.0% with identical valid_time
# ranges; and the 0% WFOs' partition directions are well aligned with their
# spots' orientations (so directional gain is not the discriminator).
#
# The buckets are MUTUALLY EXCLUSIVE and sum to `hours`, which the summary
# asserts — overlapping buckets would make the percentages unreadable, and
# that matters here precisely because the current 7.5% is the number under
# suspicion. `idx_empty` is split further because "the series never arrived"
# and "the series arrived but every valid_time was unparseable" are different
# bugs that the single counter asked for cannot separate.
_WW3_DIAG_SPOT_LOG_LIMIT = 10      # per-spot len(ww3_series) lines
_WW3_DIAG_SAMPLE_LIMIT = 5         # fully-dumped combine_ww3_partitions→None hours

_WW3_DIAG: dict = {}


def _ww3_diag_reset() -> None:
    """Fresh counters for one compute_ratings call (module-level state, so a
    second call in the same process does not accumulate onto the first)."""
    _WW3_DIAG.clear()
    _WW3_DIAG.update({
        "by_wfo": {},          # wfo -> Counter of the mutually-exclusive buckets
        "spots_logged": 0,
        "spot_series_len": [],  # (name, wfo, len(ww3_series)) for the first N spots
        "samples": [],          # fully-dumped combine→None hours
        # The five samples are the first five HOURS, as asked — which can all be
        # one spot's consecutive hours and look far narrower than the bucket is.
        # These sets say whether the five are representative.
        "combine_none_spots": set(),
        "combine_none_wfos": set(),
    })


def _ww3_diag_bucket(wfo: str | None, *buckets: str) -> None:
    """Count ONE spot-hour. The first bucket is the exclusive outcome; any
    further ones are sub-labels of it (they refine, they do not add an hour)."""
    if not _WW3_DIAG:
        return
    by = _WW3_DIAG["by_wfo"].setdefault(wfo or "?", Counter())
    by["hours"] += 1
    for b in buckets:
        by[b] += 1


def _ww3_diag_sample(spot: dict, vt_iso, ww3_entry: dict) -> None:
    """Full dump of one hour where an entry WAS found but combine returned None."""
    if not _WW3_DIAG:
        return
    _WW3_DIAG["combine_none_spots"].add(spot.get("name"))
    _WW3_DIAG["combine_none_wfos"].add(spot.get("nwps_wfo") or "?")
    if len(_WW3_DIAG["samples"]) >= _WW3_DIAG_SAMPLE_LIMIT:
        return
    parts = {}
    for prefix in _WW3_PARTITION_PREFIXES:
        for field in ("hs", "tp", "dp"):
            key = f"{prefix}_{field}"
            parts[key] = ww3_entry.get(key)
    _WW3_DIAG["samples"].append({
        "spot": spot.get("name"),
        "wfo": spot.get("nwps_wfo"),
        "nwps_valid_time": vt_iso,
        "ww3_valid_time": ww3_entry.get("valid_time"),
        "partitions": parts,
        "arcs": spot.get("swell_window_arcs"),
        "optimal_swell_dir": spot.get("optimal_swell_dir"),
        "orientation_deg": spot.get("orientation_deg"),
    })


def _ww3_diag_log() -> None:
    """Emit the whole diagnostic at the end of compute_ratings."""
    if not _WW3_DIAG:
        return
    by_wfo = _WW3_DIAG["by_wfo"]
    tot = Counter()
    for c in by_wfo.values():
        tot.update(c)
    hours = tot["hours"]
    if not hours:
        log.info("WW3-DIAG: no spot-hours processed (ww3 diagnostic idle)")
        return

    for name, wfo, n in _WW3_DIAG["spot_series_len"]:
        log.info("WW3-DIAG spot: %-34s wfo=%-4s len(ww3_series)=%s", name, wfo or "?", n)

    def pct(n):
        return 100.0 * n / hours if hours else 0.0

    log.info(
        "WW3-DIAG TOTAL over %d spot-hours: ww3_used=%d (%.1f%%), idx_empty=%d (%.1f%%) "
        "[of which series_missing=%d, index_unparseable=%d], ww3_at_none=%d (%.1f%%), "
        "combine_none=%d (%.1f%%)",
        hours, tot["ww3_used"], pct(tot["ww3_used"]),
        tot["idx_empty"], pct(tot["idx_empty"]),
        tot["idx_empty_series_missing"], tot["idx_empty_unparseable"],
        tot["ww3_at_none"], pct(tot["ww3_at_none"]),
        tot["combine_none"], pct(tot["combine_none"]),
    )
    accounted = tot["ww3_used"] + tot["idx_empty"] + tot["ww3_at_none"] + tot["combine_none"]
    if accounted != hours:
        log.warning("WW3-DIAG: buckets do not partition the hours (%d vs %d) — "
                    "the breakdown below is unreliable", accounted, hours)

    # No args on this call, so % is NOT consumed by %-formatting — a literal
    # %% here would print as "%%".
    log.info("WW3-DIAG per-WFO (sorted by ww3_used%, ascending — the 0% WFOs first):")
    log.info("WW3-DIAG   %-5s %7s %8s %9s %9s %9s %9s", "wfo", "hours",
             "ww3_used", "used_pct", "idx_empty", "at_none", "comb_none")
    for wfo, c in sorted(by_wfo.items(),
                         key=lambda kv: (100.0 * kv[1]["ww3_used"] / kv[1]["hours"]
                                         if kv[1]["hours"] else 0.0, kv[0])):
        h = c["hours"]
        log.info("WW3-DIAG   %-5s %7d %8d %8.1f%% %9d %9d %9d",
                 wfo, h, c["ww3_used"],
                 (100.0 * c["ww3_used"] / h) if h else 0.0,
                 c["idx_empty"], c["ww3_at_none"], c["combine_none"])

    samples = _WW3_DIAG["samples"]
    if not samples:
        log.info("WW3-DIAG: no combine_ww3_partitions→None hours with a WW3 entry present "
                 "(so combine_none is NOT where the path is being lost)")
    else:
        log.info("WW3-DIAG: combine_none spans %d distinct spot(s) across %d WFO(s): %s",
                 len(_WW3_DIAG["combine_none_spots"]), len(_WW3_DIAG["combine_none_wfos"]),
                 ", ".join(sorted(_WW3_DIAG["combine_none_wfos"])))
        log.info("WW3-DIAG: first %d hours where a WW3 entry WAS found but "
                 "combine_ww3_partitions returned None (these may be consecutive hours "
                 "of ONE spot — read the span line above before generalising):", len(samples))
        for i, s in enumerate(samples, 1):
            log.info("WW3-DIAG   [%d] %s (wfo=%s)", i, s["spot"], s["wfo"])
            log.info("WW3-DIAG       nwps_valid_time=%s  ww3_valid_time=%s",
                     s["nwps_valid_time"], s["ww3_valid_time"])
            log.info("WW3-DIAG       partitions=%s", s["partitions"])
            log.info("WW3-DIAG       arcs=%s optimal_swell_dir=%s orientation_deg=%s",
                     s["arcs"], s["optimal_swell_dir"], s["orientation_deg"])


# ===================== end TEMPORARY INSTRUMENTATION ========================


def rate_spot(
    spot: dict,
    forecast: list[dict],
    tide_series: dict | None,
    buoy_swell: dict | None = None,
    ww3_series: list[dict] | None = None,
    face_factor: float | None = None,
    median_factor: float | None = None,
) -> list[dict]:
    """Rate a single spot's hourly forecast.

    *face_factor* is the spot's MOP face factor (face_correction.spot_factor), or None, and
    *median_factor* the median over the factor file; rule_keywords reads both, for the
    beach-break ceiling and for sizing on the calibrated face.

    Direction / period resolution chain (highest priority first):
      1. WAVEWATCH III best in-window swell partition (proper spectral
         decomposition: 3 swell partitions + wind sea per cell per hour).
      2. NWPS swell_dp / swell_tp (rare — most WFOs don't publish SWDIR/SWPER).
      3. NDBC buoy spectral SWDIR / SwP from *buoy_swell* (observational, held
         constant across the 7-day horizon).
      4. NWPS total DIRPW / PERPW (last resort — gets dragged by wind sea).

    Size (face_ft) keeps using NWPS swell_hs because NWPS resolves
    nearshore refraction at much higher resolution than gfswave's 0.25°
    global grid.
    """
    orientation = spot.get("orientation_deg")
    offshore = spot.get("offshore_wind_deg")
    arcs = spot.get("swell_window_arcs") or []
    optimal = spot.get("optimal_swell_dir")
    # What directional_gain rates a swell against. With none of the three it returns 0.0 for
    # every direction, which says nothing about the surf: such a spot's hours are unrated.
    has_direction_reference = bool(arcs) or optimal is not None or orientation is not None
    # Only a verified preference moves the rating (rated_tide_preference); an unverified one
    # is no preference, and tide_mult is 1.0 on every hour.
    preference = rated_tide_preference(spot)
    # THE TILE/RATING SPLIT. Written by enrich Algo 5b from spot_tide_stations.json when a
    # spot's station is trusted for PHASE but not for HEIGHT — typically one tens of km up the
    # same open coast. The series still feeds tide_norm, so tide_mult and the star rating are
    # unaffected; only tide_level_ft is withheld. See the row write below.
    suppress_tide_height = bool(spot.get("tide_height_suppressed"))
    buoy_swell_dp = buoy_swell["swell_dp"] if buoy_swell else None
    buoy_swell_tp = buoy_swell["swell_tp"] if buoy_swell else None
    ww3_idx = _ww3_index(ww3_series)

    # TEMP INSTRUMENTATION (remove with the _ww3_diag_* block above).
    _diag_wfo = spot.get("nwps_wfo")
    if _WW3_DIAG and _WW3_DIAG["spots_logged"] < _WW3_DIAG_SPOT_LOG_LIMIT:
        _WW3_DIAG["spots_logged"] += 1
        _WW3_DIAG["spot_series_len"].append(
            (spot.get("name"), _diag_wfo,
             "None" if ww3_series is None else len(ww3_series)))
    # Distinguishes "the series never arrived" from "it arrived but every
    # valid_time failed to parse", which _ww3_index collapses into the same [].
    _diag_idx_empty_why = ("idx_empty_series_missing" if not ww3_series
                           else "idx_empty_unparseable")

    out: list[dict] = []
    for entry in forecast:
        vt_iso = entry.get("valid_time")
        if not vt_iso:
            continue
        try:
            vt = datetime.fromisoformat(vt_iso.replace("Z", "+00:00"))
        except ValueError:
            continue
        if vt.tzinfo is None:
            vt = vt.replace(tzinfo=timezone.utc)

        hs = entry.get("hs")
        swell_hs = entry.get("swell_hs")
        tp = entry.get("tp")
        # Prefer the per-hour swell period in the NWPS entry; if that's
        # missing (most WFOs), fall back to the buoy's observed swell
        # period (held constant across the forecast horizon).
        swell_tp = entry.get("swell_tp")
        if swell_tp is None:
            swell_tp = buoy_swell_tp
        dp = entry.get("dp")
        # Same logic for swell direction. NWPS rarely provides SWDIR; the
        # buoy's spectral SWDIR is the only ground truth we have for which
        # way the swell is actually heading.
        swell_dp = entry.get("swell_dp")
        if swell_dp is None:
            swell_dp = buoy_swell_dp
        wspd = entry.get("wind_speed")
        wdir = entry.get("wind_dir")

        # Size + direction. Three layered priorities, each higher one
        # supersedes the lower:
        #
        #   1. WW3 partitions (gfswave) — RMS-combine all in-window swell
        #      partitions weighted by directional gain (incl. refracted
        #      ones). face uses WW3's deep-water shoaling factor.
        #   2. NWPS swell_hs — already nearshore, use the heavier shoaling
        #      factor. Direction comes from NWPS swell_dp → buoy → NWPS dp.
        #   3. NWPS total hs — last resort, same direction chain.
        #
        # Pipeline / Steamer Lane / Huntington under (1) ratings finally
        # match Surfline because:
        #   - Steamer Lane gets refracted-NW gain instead of zero (Bug 1)
        #   - Huntington's W + S swells RMS-combine instead of dropping
        #     all but one (Bug 3)
        #   - WW3 deep-ocean Hs gets a 1.0–1.3× factor instead of NWPS's
        #     1.2–1.6× (Bug 4) — Pipeline drops from over-rated 3.5 ft
        #     toward Surfline's 1–2 ft surf
        ww3_entry = _ww3_at(ww3_idx, vt) if ww3_idx else None
        ww3_combined = combine_ww3_partitions(ww3_entry, arcs, optimal, orientation)

        # TEMP INSTRUMENTATION (remove with the _ww3_diag_* block above). Reads
        # only what the two lines above already produced — no extra call, no
        # branch the rating path can see. Buckets are mutually exclusive and in
        # the order the path actually short-circuits.
        if _WW3_DIAG:
            if not ww3_idx:
                _ww3_diag_bucket(_diag_wfo, "idx_empty", _diag_idx_empty_why)
            elif ww3_entry is None:
                _ww3_diag_bucket(_diag_wfo, "ww3_at_none")
            elif ww3_combined is None:
                _ww3_diag_bucket(_diag_wfo, "combine_none")
                _ww3_diag_sample(spot, vt_iso, ww3_entry)
            else:
                _ww3_diag_bucket(_diag_wfo, "ww3_used")

        size_dp: float | None = None
        size_tp_eff: float | None = None
        face_source: str = "nwps"

        if ww3_combined is not None:
            # WW3 combined partition path (preferred).
            combined_hs = ww3_combined["hs"]
            size_dp = ww3_combined["dp"]
            size_tp_eff = ww3_combined["tp"]
            dg = ww3_combined["dir_gain"]
            face_source = "ww3"
            fft = face_ft(combined_hs, size_tp_eff, source="ww3")
            size_tp = size_tp_eff  # for period_quality below
        else:
            # Fall back to NWPS-derived size + direction.
            size_hs = swell_hs if (swell_hs is not None and swell_hs > 0) else hs
            size_tp_eff = swell_tp if (swell_tp is not None and swell_tp > 0) else tp
            size_tp = size_tp_eff
            if size_hs is not None and size_tp_eff is not None:
                fft = face_ft(float(size_hs), float(size_tp_eff), source="nwps")
            else:
                fft = None

            # Direction comes from NWPS swell_dp → buoy → NWPS dp. This
            # branch runs both when WW3 had no near-time coverage AND
            # when WW3 covered the hour but every partition's gain
            # against the configured arcs was zero (combine returned
            # None). In the latter case we used to hard-zero dg here,
            # which silently flatlined an orientation-bearing spot
            # whenever WW3's partitions all landed >90° off arc edges.
            # Falling through to directional_gain on the NWPS dp lets
            # the empty-arcs / orientation-fallback guard inside
            # directional_gain produce a real gain instead.
            size_dp = swell_dp if swell_dp is not None else dp
            dg = (
                directional_gain(float(size_dp), arcs, optimal, orientation)
                if size_dp is not None else 0.0
            )

        # Chop ratio + multiplier — degrades the rating when total Hs
        # exceeds swell-only Hs (i.e. wind sea adds energy that shows on
        # buoys but textures the lineup rather than producing rideable face).
        # ONE computation, both values. cr is None when the inputs cannot support a
        # ratio; cm is then the neutral 1.0. Both are persisted below, so the pair is
        # always internally consistent — see chop_factors.
        cr, cm = chop_factors(hs, swell_hs)

        # Period quality — short-period (8-9 s) waves are low-quality even
        # when on-axis; long-period (13 s+) groundswells are clean.
        pq = period_quality(float(size_tp)) if size_tp is not None else 1.0

        wm = (
            wind_multiplier(float(wdir), float(wspd), offshore, cr)
            if wdir is not None and wspd is not None
            else 1.0
        )

        tide_raw, tide_norm = (
            lookup_tide_norm(tide_series, vt) if tide_series else (None, None)
        )
        tm = tide_multiplier(tide_norm, preference)

        # When the WW3 combiner ran the gain weighting INSIDE the RMS sum,
        # combined_hs already represents at-the-break energy — multiplying
        # by dir_gain again would double-count. NWPS path keeps the
        # face × dir_gain form because there gain is computed only once.
        if face_source == "ww3":
            effective = fft or 0.0
        else:
            effective = (fft or 0.0) * dg
        # EMPTY, NOT 0.0, WHEN THE HOUR CANNOT BE RATED. 0.0 is a rating ("flat"), and the site
        # shows it as FLAT; an hour with no surf height (no WW3 partition in the window and no
        # NWPS height, e.g. a sample cell left blank for hours at low tide) or a spot with
        # nothing to rate direction against (no window, no optimal, no orientation) is not
        # flat, it is unknown, and the site shows empty stars as "No data" (#357).
        stars = (
            composite_stars(effective, wm, tm, cm, pq,
                            **rule_keywords(spot, wdir, wspd, size_tp, effective, face_factor,
                                            median_factor))
            if fft is not None and has_direction_reference else None
        )

        # Resolved swell direction / period — what the rater actually used.
        # Priority: WW3 dominant partition → NWPS swell_dp/tp → buoy → null.
        if ww3_combined is not None:
            resolved_swell_dp = ww3_combined["dp"]
            resolved_swell_tp = ww3_combined["tp"]
        else:
            resolved_swell_dp = swell_dp
            resolved_swell_tp = swell_tp

        rated = dict(entry)
        rated.update({
            "face_ft": round(fft, 2) if fft is not None else None,
            "dir_gain": round(dg, 3),
            "wind_mult": round(wm, 3),
            # NULL, not 0.0, when unknown — 0.0 is a real reading ("pure swell") and
            # the frontend renders it as "Clean". null renders as 'unknown'.
            "chop_ratio": round(cr, 3) if cr is not None else None,
            "chop_mult": round(cm, 3),
            "period_quality": round(pq, 3),
            # THE HEIGHT IS WITHHELD, THE PHASE IS NOT — see suppress_tide_height above.
            # tide_norm is what the rating reads (via tide_multiplier, already applied to tm
            # by this line) and tide_level_ft is what every display reads: the Tide tile, the
            # tide chart, the forecast grid column and the two trend arrows. They are separate
            # columns with disjoint consumers, so nulling one leaves the other untouched — no
            # schema change and no frontend change were needed for this, because every display
            # path already null-guards and renders an em dash or "No tide data for this spot".
            #
            # NULL RATHER THAN A ROUNDED OR HEDGED NUMBER. A height in feet measured 50-70 km
            # up the coast is not an imprecise version of this spot's height, it is a different
            # spot's height, and there is no presentation that makes it honest.
            "tide_level_ft": None if suppress_tide_height else tide_raw,
            "tide_norm": tide_norm,
            "tide_mult": round(tm, 3),
            "effective_size_ft": round(effective, 2),
            "stars": stars,
            # Persist the resolved swell direction / period — db_import and
            # the frontend grid read the same value the rater used.
            "swell_dp": round(float(resolved_swell_dp), 3) if resolved_swell_dp is not None else None,
            "swell_tp": round(float(resolved_swell_tp), 3) if resolved_swell_tp is not None else None,
            # Provenance of the swell direction so downstream views can
            # distinguish "spectral truth" from "buoy persistence" from
            # "DIRPW last-resort". One of: ww3 / nwps_swell / buoy / nwps_total / none.
            "swell_source": (
                "ww3" if ww3_combined is not None
                else ("nwps_swell" if entry.get("swell_dp") is not None
                      else ("buoy" if buoy_swell_dp is not None
                            else ("nwps_total" if dp is not None else "none")))
            ),
        })
        # Carry the WW3 partitions through to the DB / frontend so we can
        # render Surfline-style multi-component readouts. ww3_entry might
        # be None if WW3 has no near-time match — leave the keys absent.
        if ww3_entry is not None:
            for prefix in _WW3_PARTITION_PREFIXES:
                for field in ("hs", "tp", "dp"):
                    key = f"{prefix}_{field}"
                    if key in ww3_entry:
                        rated[key] = ww3_entry[key]
        out.append(rated)
    return out


# ---------------------------------------------------------------------------
# Orchestration + CLI
# ---------------------------------------------------------------------------

def compute_ratings(
    spots: list[dict],
    nwps: dict[str, list[dict]],
    tides: dict[str, dict],
    buoys: dict[str, dict] | None = None,
    ww3: dict[str, list[dict]] | None = None,
    ceiling_factors: dict[str, float | None] | None = None,
    median_factor: float | None = None,
) -> dict[str, list[dict]]:
    """Rate every spot that has NWPS forecast data.

    *ceiling_factors* maps a spot name to its MOP face factor or None (face_factors_by_name);
    the beach-break ceiling reads the calibrated face where there is one, and with
    *median_factor* the size credit is read on it too (rule_keywords).

    Buckets every spot by how its tide source resolved so the dominant
    failure mode is visible in the log:
      - tide_hourly:     primary path — hourly predictions present
      - tide_hilo:       fallback path — hilo extremes interpolated
      - no_station:      spot has no `nearest_tide_station_id` at all
      - station_missing: station_id is set but not a key in tides.json
      - no_tide_data:    station in tides.json has neither hourly nor hilo

    *buoys* is the buoys.json mapping (buoy_id → buoy block). When the NWPS
    GRIB doesn't carry SWDIR / SWPER (most WFOs), each spot's nearest buoy
    is used to source observed swell direction / period.
    """
    spot_by_name = {s.get("name"): s for s in spots if s.get("name")}
    buoys = buoys or {}
    ww3 = ww3 or {}
    _ww3_diag_reset()    # TEMP INSTRUMENTATION (remove with the _ww3_diag_* block)
    # Memoize the latest spec snapshot per buoy so we don't rescan its 24h
    # spec history once per spot.
    buoy_swell_cache: dict[str, dict | None] = {}
    results: dict[str, list[dict]] = {}
    rated = 0
    no_spot = 0
    filtered_invalid = 0
    no_station = 0
    station_missing = 0
    no_tide_data = 0
    tide_hourly = 0
    tide_hilo = 0
    swell_from_ww3 = 0
    swell_from_buoy = 0
    swell_no_source = 0
    missing_examples: list[str] = []

    for name, forecast in nwps.items():
        spot = spot_by_name.get(name)
        if spot is None:
            no_spot += 1
            continue

        # Skip spots the verification pass flagged as not-really-surf-spots
        # (surf shops, duplicates, lakes, rivers, etc.).
        if spot.get("is_valid_surf_spot") is False:
            filtered_invalid += 1
            continue

        station_id = spot.get("nearest_tide_station_id")
        tide_series = None
        if not station_id:
            no_station += 1
        else:
            # Defensive string-cast — some legacy writers stored ints.
            station_block = tides.get(str(station_id))
            if station_block is None:
                station_missing += 1
                if len(missing_examples) < 5:
                    missing_examples.append(f"{name}→{station_id}")
            else:
                tide_series = build_tide_series(station_block)
                if tide_series is None:
                    no_tide_data += 1
                elif tide_series.get("source") == "hilo":
                    tide_hilo += 1
                else:
                    tide_hourly += 1

        # Resolve a swell-direction/period snapshot from the spot's nearest
        # buoy. interpret only consults this when WW3 has no near-time
        # entry AND the NWPS hour has no swell_dp.
        buoy_id = spot.get("nearest_buoy_id")
        buoy_snapshot: dict | None = None
        if buoy_id:
            if buoy_id not in buoy_swell_cache:
                buoy_swell_cache[buoy_id] = latest_buoy_swell(buoys.get(buoy_id))
            buoy_snapshot = buoy_swell_cache[buoy_id]

        ww3_series = ww3.get(name)
        # Bucket each spot by which source ended up driving its swell
        # direction. WW3 is the proper spectral path; the others are
        # fallbacks that get progressively worse — the fallback_to_total_dp
        # bucket is the same FLAT-rating bug we started with.
        nwps_has_swell_dp = any(e.get("swell_dp") is not None for e in forecast)
        if ww3_series:
            swell_from_ww3 += 1
        elif nwps_has_swell_dp:
            pass  # nwps_swell counted implicitly: rated - ww3 - buoy - none
        elif buoy_snapshot is not None:
            swell_from_buoy += 1
        else:
            swell_no_source += 1

        series = rate_spot(spot, forecast, tide_series, buoy_snapshot, ww3_series,
                           face_factor=(ceiling_factors or {}).get(name),
                           median_factor=median_factor)
        if series:
            results[name] = series
            rated += 1

    log.info(
        "interpret: rated %d spots (no_spot=%d, filtered_invalid=%d, "
        "no_station=%d, station_missing=%d, no_tide_data=%d, "
        "tide_hourly=%d, tide_hilo=%d)",
        rated, no_spot, filtered_invalid, no_station, station_missing,
        no_tide_data, tide_hourly, tide_hilo,
    )
    log.info(
        "interpret: swell-direction sourcing (compute_ratings, pre-override) — "
        "ww3_partition=%d, nwps_grib_swdir=%d, buoy_swell_dp=%d, fallback_to_total_dp=%d "
        "(out of %d rated spots); nwps_grib_swdir = spots whose swell dir came from the "
        "NWPS GRIB SWDIR field, NOT the nearshore override (see 'NWPS — N spots NWPS-fed').",
        swell_from_ww3,
        rated - swell_from_ww3 - swell_from_buoy - swell_no_source,
        swell_from_buoy,
        swell_no_source,
        rated,
    )
    if missing_examples:
        log.info("interpret: station_missing sample: %s", ", ".join(missing_examples))
    _ww3_diag_log()      # TEMP INSTRUMENTATION (remove with the _ww3_diag_* block)
    return results


def face_factors_by_name(spots: list[dict], factors: dict) -> dict[str, float | None]:
    """{spot name: MOP face factor or None}, by the correction seam's own rule
    (face_correction.spot_factor): the MOP tier and spots with no record get None."""
    from .enrich import _slug_for                    # noqa: PLC0415 - avoids a cycle
    from .forecast.face_correction import spot_factor  # noqa: PLC0415
    return {s["name"]: spot_factor(s, factors, _slug_for) for s in spots if s.get("name")}


def _fmt_stars(stars) -> str:
    """A star value for a log line: one decimal, or "—" for an unrated hour."""
    return "—" if stars is None else f"{stars:.1f}"


def _star_histogram(ratings: dict[str, list[dict]]) -> Counter:
    """Spot-hours by star value; the hours rate_spot could not rate (stars None) are counted
    under None, apart from the 0.0 ("flat") hours."""
    c: Counter = Counter()
    for series in ratings.values():
        for entry in series:
            c[entry.get("stars")] += 1
    return c


def _zero_star_breakdown(
    ratings: dict[str, list[dict]],
    spots: list[dict],
) -> tuple[int, int, int]:
    """Split 0-star spot-hours into three buckets:

    - null_orientation: spot has orientation_deg == None but is rated against its arcs or
      optimal direction. (With none of the three its hours are unrated, stars None, and are
      not counted here: see rate_spot.)
    - null_arcs: orientation resolved but no arcs (shouldn't happen
      post-fallback, but counted for completeness).
    - flat_conditions: orientation AND arcs resolved — the hour is 0 star
      because swell/size genuinely don't meet the threshold. This is the
      actionable number.
    """
    orient_by_name = {
        s.get("name"): s for s in spots if s.get("name")
    }
    null_orient = 0
    null_arcs = 0
    flat = 0
    for name, series in ratings.items():
        spot = orient_by_name.get(name) or {}
        has_orient = spot.get("orientation_deg") is not None
        has_arcs = bool(spot.get("swell_window_arcs"))
        for entry in series:
            if entry.get("stars") != 0.0:   # unrated hours (None) are not 0-star hours
                continue
            if not has_orient:
                null_orient += 1
            elif not has_arcs:
                null_arcs += 1
            else:
                flat += 1
    return null_orient, null_arcs, flat


def _print_summary(
    ratings: dict[str, list[dict]],
    spots: list[dict],
    sample_name: str | None = None,
) -> None:
    print()
    print("=" * 60)
    print("Interpretation summary")
    print("=" * 60)
    filtered_invalid = sum(1 for s in spots if s.get("is_valid_surf_spot") is False)
    print(f"  spots rated: {len(ratings)}")
    if filtered_invalid:
        print(f"  spots filtered (is_valid_surf_spot=false): {filtered_invalid}")

    total_hours = sum(len(s) for s in ratings.values())
    print(f"  total spot-hours: {total_hours}")

    hist = _star_histogram(ratings)
    print("  star distribution (spot-hours):")
    for stars in sorted(k for k in hist if k is not None):
        bar = "█" * min(50, int(hist[stars] / max(1, total_hours) * 200))
        print(f"    {stars:>3.1f} stars: {hist[stars]:>6d}  {bar}")
    if hist.get(None):
        print(f"    unrated (no height or no direction reference): {hist[None]:>6d}")

    zero_hours = hist.get(0.0, 0)
    if zero_hours:
        null_orient, null_arcs, flat = _zero_star_breakdown(ratings, spots)
        print(f"  0-star breakdown ({zero_hours} hours):")
        print(f"    null-orientation spots (can't score):  {null_orient}")
        if null_arcs:
            print(f"    null-arcs spots:                       {null_arcs}")
        print(f"    orientation + arcs OK, just flat:      {flat}")

    peaks = sorted(
        (
            (name, max((e.get("stars") or 0.0) for e in series), series)
            for name, series in ratings.items()
            if series
        ),
        key=lambda p: p[1],
        reverse=True,
    )
    if peaks:
        print("  top 5 peak ratings in window:")
        for name, peak, _ in peaks[:5]:
            print(f"    {peak:>3.1f}★  {name}")

    # 24-hour sample block
    if sample_name and sample_name in ratings:
        chosen = (sample_name, ratings[sample_name])
    elif peaks:
        chosen = (peaks[0][0], peaks[0][2])
    else:
        chosen = None
    if chosen is not None:
        name, series = chosen
        print()
        print(f"  sample forecast — {name} (first 24 hours):")
        print(f"    {'time':<22}{'hs_m':>6}{'tp_s':>6}{'dp':>5}"
              f"{'face':>7}{'gain':>6}{'wind':>6}{'tide':>6}{'★':>5}")
        for entry in series[:24]:
            print(
                f"    {entry['valid_time']:<22}"
                f"{entry.get('hs', '—'):>6}"
                f"{entry.get('tp', '—'):>6}"
                f"{entry.get('dp', '—'):>5}"
                f"{(entry.get('face_ft') or 0):>7.1f}"
                f"{entry.get('dir_gain', 0):>6.2f}"
                f"{entry.get('wind_mult', 0):>6.2f}"
                f"{entry.get('tide_mult', 0):>6.2f}"
                f"{_fmt_stars(entry.get('stars')):>5}"
            )
    print("=" * 60)


def _merge_hrrr_into_nwps(
    nwps: dict[str, list[dict]],
    hrrr: dict[str, list[dict]],
) -> tuple[int, int]:
    """Overwrite NWPS wind with HRRR wind in place where the two align.

    HRRR is the higher-resolution, hourly-cycled wind source for CONUS.
    Every NWPS entry whose valid_time matches an HRRR entry for the same
    spot gets its wind_speed / wind_dir replaced; both branches set
    wind_source ("hrrr" or "nwps") for downstream provenance.

    Spots not present in *hrrr* (Hawaii / Puerto Rico / Alaska, plus any
    CONUS spots HRRR's KDTree couldn't resolve) keep NWPS wind on every
    hour. NWPS hours past HRRR's 48 h horizon keep NWPS wind too.

    Returns (n_hours_overwritten, n_hours_kept_on_nwps) for logging.
    """
    overwritten = 0
    kept = 0
    for spot_name, nwps_series in nwps.items():
        hrrr_series = hrrr.get(spot_name) or []
        hrrr_by_vt = {
            e["valid_time"]: e
            for e in hrrr_series
            if e.get("valid_time") is not None
        }
        for entry in nwps_series:
            vt = entry.get("valid_time")
            hrrr_entry = hrrr_by_vt.get(vt) if vt else None
            if (
                hrrr_entry is not None
                and hrrr_entry.get("wind_speed") is not None
                and hrrr_entry.get("wind_dir") is not None
            ):
                entry["wind_speed"] = hrrr_entry["wind_speed"]
                entry["wind_dir"] = hrrr_entry["wind_dir"]
                entry["wind_source"] = "hrrr"
                overwritten += 1
            else:
                entry.setdefault("wind_source", "nwps")
                kept += 1
    return overwritten, kept


def _load_json(path: Path, label: str) -> dict | list:
    if not path.exists():
        log.error("interpret: %s not found at %s", label, path)
        raise SystemExit(1)
    return json.loads(path.read_text())


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__ and __doc__.splitlines()[0])
    p.add_argument("--spots", type=Path, default=DEFAULT_ENRICHED_OUTPUT)
    p.add_argument("--nwps", type=Path, default=NWPS_FORECAST_FILE)
    p.add_argument("--tides", type=Path, default=TIDES_FORECAST_FILE)
    p.add_argument("--buoys", type=Path, default=BUOYS_FORECAST_FILE,
                   help="NDBC buoy observations. Used as the swell direction / "
                        "period source for any spot whose NWPS GRIB doesn't carry "
                        "SWDIR / SWPER (most WFOs).")
    p.add_argument("--ww3", type=Path, default=WW3_FORECAST_FILE,
                   help="WAVEWATCH III (gfswave) per-spot partition forecasts. "
                        "Drives swell direction / period for the rating when "
                        "available; falls back to NWPS / buoy when not.")
    p.add_argument("--hrrr", type=Path, default=HRRR_FORECAST_FILE,
                   help="HRRR (3 km CONUS) hourly wind forecast. When present, "
                        "overrides NWPS wind for any spot-hour HRRR resolved. "
                        "Non-CONUS spots and hours past HRRR's 48 h horizon "
                        "keep using NWPS wind.")
    p.add_argument("--output", type=Path, default=RATINGS_FILE)
    p.add_argument("--sample", type=str, default=None,
                   help="Spot name to print as the 24h sample (defaults to top peak)")
    p.add_argument("-v", "--verbose", action="store_true")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    spots = _load_json(args.spots, "spots_enriched.json")
    nwps = _load_json(args.nwps, "nwps.json")
    tides = _load_json(args.tides, "tides.json")
    # Buoys are optional — interpret degrades to "fallback_to_total_dp" if
    # the file is missing or empty, with a log line counting affected spots.
    buoys: dict = {}
    if args.buoys.exists():
        loaded = json.loads(args.buoys.read_text())
        if isinstance(loaded, dict):
            buoys = loaded
    else:
        log.warning("interpret: %s missing — swell direction will fall back to NWPS DIRPW", args.buoys)
    # WW3 is optional too — when present it's the primary swell-direction
    # source; when absent we fall back to the NWPS / buoy chain.
    ww3: dict = {}
    if args.ww3.exists():
        loaded = json.loads(args.ww3.read_text())
        if isinstance(loaded, dict):
            ww3 = loaded
    else:
        log.warning(
            "interpret: %s missing — swell partitions disabled, falling back to NWPS / buoy",
            args.ww3,
        )
    # HRRR (CONUS-only, hourly 3 km wind). When present, every NWPS forecast
    # entry whose valid_time matches an HRRR hour gets its wind_speed /
    # wind_dir overwritten in-place and tagged wind_source="hrrr"; entries
    # with no HRRR match keep NWPS wind and get tagged wind_source="nwps".
    hrrr: dict = {}
    if args.hrrr.exists():
        loaded = json.loads(args.hrrr.read_text())
        if isinstance(loaded, dict):
            hrrr = loaded
    else:
        log.warning(
            "interpret: %s missing — HRRR wind override disabled, using NWPS wind everywhere",
            args.hrrr,
        )
    log.info(
        "interpret: loaded %d spots, %d nwps series, %d tide stations, %d buoys, %d ww3 series, %d hrrr series",
        len(spots), len(nwps), len(tides), len(buoys), len(ww3), len(hrrr),
    )
    if hrrr:
        n_hours_overwritten, n_hours_kept = _merge_hrrr_into_nwps(nwps, hrrr)
        log.info(
            "interpret: HRRR override — %d hours used HRRR wind, %d hours kept NWPS wind",
            n_hours_overwritten, n_hours_kept,
        )

    # ONE READ OF THE APPLIED FACE FACTORS for the run: the beach-break ceiling in all three
    # raters reads them (the calibrated face), and the correction seam below divides by the same
    # dict, so the height shown and the face the ceiling reads cannot come from two files.
    # applied_face_factors() is {} while face_correction.FACTORS_APPLIED is False (the
    # California yardstick, #432): no spot is divided or sized by a factor, and the surf height
    # reaches every NWPS-override hour. The factors file stays a check against MOP.
    from .forecast.face_correction import applied_face_factors, median_face_factor
    face_factors = applied_face_factors()
    ceiling_factors = face_factors_by_name(spots, face_factors)
    median_factor = median_face_factor(face_factors)
    log.info("interpret: face factors applied at %d spot(s) (median factor M = %s); with none, "
             "every spot is rated and shown on the same formula",
             sum(f is not None for f in ceiling_factors.values()), median_factor)
    ratings = compute_ratings(spots, nwps, tides, buoys, ww3, ceiling_factors=ceiling_factors,
                              median_factor=median_factor)

    # CDIP MOP integration (Stage 2) — additive + reversible. For spots tagged
    # swell_window_source="cdip_mop", override the swell rating with their MOP
    # nowcast (nearshore frame), keeping each hour's wind/tide. No-op until a spot
    # carries the tag; any failure leaves that spot's orientation-path rating
    # intact. Wrapped so MOP can never break the pipeline.
    try:
        from .forecast.mop import apply_mop_overrides
        mop_stats = apply_mop_overrides(ratings, spots, median_factor=median_factor)
        if mop_stats["fed"] or mop_stats["fell_back"] or mop_stats["errored"]:
            log.info("interpret: MOP — %d spots MOP-fed, %d fell back, %d errored",
                     mop_stats["fed"], mop_stats["fell_back"], mop_stats["errored"])
    except Exception:  # noqa: BLE001
        log.exception("interpret: MOP override step failed — keeping orientation-path ratings")

    # NWPS nearshore integration (Stage 2, OKX pilot) — same additive + reversible
    # contract as MOP, for spots tagged swell_window_source="nwps". Unlike MOP it
    # feeds the full f000..f144 horizon, falling back per-hour only beyond it.
    # No-op until a spot carries the tag; wrapped so NWPS can never break the run.
    try:
        from .forecast.nwps_nearshore import apply_nwps_overrides
        # PASS THE ARTIFACT WE ALREADY LOADED. The override reads the fetch stage's own
        # series rather than downloading the cycle a second time, and handing it the very
        # dict compute_ratings rated from is what makes hs/tp/dp and face_ft/swell_*/chop_*
        # provably one read. See nwps_nearshore._make_artifact_fetch.
        nwps_stats = apply_nwps_overrides(ratings, spots, nwps=nwps,
                                          ceiling_factors=ceiling_factors,
                                          median_factor=median_factor)
        if (nwps_stats["fed"] or nwps_stats["fell_back"] or nwps_stats["errored"]
                or nwps_stats.get("not_in_artifact")):
            log.info("interpret: NWPS — %d spots NWPS-fed, %d fell back, %d errored, "
                     "%d absent from the fetch artifact",
                     nwps_stats["fed"], nwps_stats["fell_back"], nwps_stats["errored"],
                     nwps_stats.get("not_in_artifact", 0))
        # WHAT DROVE DIRECTION on the overridden hours. The override takes HEIGHT from
        # NWPS but keeps WW3's swell direction/period; hours with no WW3 identity fall
        # back to whole-spectrum dirpw. That fallback share is the number to watch — it
        # was effectively 100% before, and silent.
        _n_ww3 = nwps_stats.get("hours_ww3_dir", 0)
        _n_dpw = nwps_stats.get("hours_dirpw_dir", 0)
        if _n_ww3 or _n_dpw:
            _tot = _n_ww3 + _n_dpw
            log.info("interpret: NWPS override direction source — %d spot-hours from WW3 "
                     "partitions (%.1f%%), %d fell back to NWPS dirpw (%.1f%%)",
                     _n_ww3, 100.0 * _n_ww3 / _tot, _n_dpw, 100.0 * _n_dpw / _tot)
            _by = nwps_stats.get("by_wfo") or {}
            _worst = sorted(_by.items(),
                            key=lambda kv: -(kv[1]["dirpw_dir"] / (kv[1]["hours"] or 1)))
            for _w, _c in _worst[:8]:
                if _c["dirpw_dir"]:
                    log.info("interpret:   NWPS dirpw fallback — %s: %d/%d hrs (%.1f%%) "
                             "across %d spot(s)", _w, _c["dirpw_dir"], _c["hours"],
                             100.0 * _c["dirpw_dir"] / (_c["hours"] or 1), _c["spots"])
        # VISIBILITY: a whole-WFO download/parse outage degrades every one of that WFO's spots to the
        # coarse orientation path. That must never ship silently — log it LOUDLY (WARNING, named WFOs +
        # affected-spot count) so it is greppable/alertable, distinct from a benign per-hour fallback.
        wfo_down = nwps_stats.get("wfo_unavailable") or {}
        if wfo_down:
            log.warning("interpret: NWPS WFO(s) UNAVAILABLE this run — %d spot(s) shipped orientation-"
                        "path ratings instead of NWPS: %s", nwps_stats["errored"],
                        ", ".join(f"{w} ({r})" for w, r in sorted(wfo_down.items())))
    except Exception:  # noqa: BLE001
        log.exception("interpret: NWPS override step failed — keeping orientation-path ratings")

    # THE SINGLE FACE-CORRECTION SEAM, and it is HERE rather than inside rate_spot because
    # this is where the four producers actually converge. rate_spot writes face_ft (the WW3
    # and NWPS-fallback producers), then apply_mop_overrides overwrites it, then
    # apply_nwps_overrides overwrites it again — both AFTER rate_spot has returned. A seam
    # inside rate_spot would be overwritten by both overrides on every hour they cover, so a
    # spot's face would jump between corrected and uncorrected on adjacent hours, which is
    # the exact failure one seam exists to prevent. Everything above has finished writing
    # face_ft by this line; below it only apply_surf_height writes it, at the spots this
    # seam leaves alone.
    #
    # NOT wrapped in try/except, deliberately, unlike the two override steps above. Those
    # degrade to a coarser rating when they fail, which is a worse forecast but a valid one.
    # This step failing means a factor is mis-keyed or the file is malformed — a spot we
    # believe is corrected is not — and shipping that silently is the thing the explicit
    # None lookup exists to prevent. It fails the run.
    from .forecast.face_correction import apply_face_corrections
    face_stats = apply_face_corrections(ratings, spots, factors=face_factors)
    if face_stats["corrected_spots"]:
        log.info("interpret: face correction — %d spot(s) / %d spot-hours scaled by their "
                 "measured MOP factor; %d spot(s) had no factor, %d skipped on the MOP tier, "
                 "%d with a factor measured before their NWPS node moved",
                 face_stats["corrected_spots"], face_stats["corrected_hours"],
                 face_stats["no_factor"], face_stats["mop_tier_skipped"],
                 face_stats.get("suspended", 0))
    # The stamp on every row this run writes (migration 017). Logged so a run can be tied to
    # the rows it produced without a query, and so a factor regeneration is visible in the log
    # the day it happens rather than the next time someone measures.
    log.info("interpret: face provenance stamp %s — written on every rated hour; "
             "face_ft_raw carries the pre-correction face", face_stats["stamp"])

    # THE SURF HEIGHT, at the spots the seam above did not calibrate: NWPS-override hours only,
    # face_ft and a mark on face_correction_version, nothing the rating reads (see
    # forecast/surf_height.py). AFTER the seam, so face_ft_raw is already the producer's face.
    # Wrapped, like the override steps and unlike the seam: every value is computed before any
    # row is written, so a failure leaves the producer's face, which is what shipped before.
    try:
        from .forecast.surf_height import apply_surf_height, surf_log_line
        surf_stats = apply_surf_height(ratings, spots, face_factors)
        if surf_stats["factors_missing"]:
            log.warning("interpret: surf height NOT applied — no face factors, so the "
                        "calibrated spots cannot be told apart; every face is the producer's")
        else:
            log.info(surf_log_line(surf_stats))
    except Exception:  # noqa: BLE001
        log.exception("interpret: surf height step failed — keeping the producer's face")

    # THE CANYON MULTIPLIER on the height shown (forecast/canyon.py), after the surf height, at
    # the spots in pipeline/data/canyon_multipliers.json: the same multiplier rule_keywords put
    # on their stars, at each hour's rated period. NOT wrapped: the stars already carry it, so a
    # failure here would ship a star and a height that disagree. The table was read and
    # validated when the first hour was rated, so only a bug can fail here.
    from .forecast.canyon import apply_canyon
    canyon_stats = apply_canyon(ratings, spots)
    if canyon_stats["spots"]:
        log.info("interpret: canyon multiplier v%d on %d spot(s), %d hours (%d without a period "
                 "kept as rated)", canyon_stats["version"], canyon_stats["spots"],
                 canyon_stats["hours"], canyon_stats["hours_without_period"])

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(ratings, ensure_ascii=False))
    log.info("interpret: wrote %d spots to %s", len(ratings), args.output)

    _print_summary(ratings, spots, sample_name=args.sample)
    return 0 if ratings else 2


if __name__ == "__main__":
    sys.exit(main())
