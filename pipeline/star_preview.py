"""Star preview: what the PUBLISHED forecast window would rate with a different swell window.

READ-ONLY. It SELECTs from the spots and forecasts tables and writes nothing to Supabase.
The only file it writes is its own report (--out).

    python -m pipeline.star_preview --arcs ARCS.json [--baseline BASELINE.json] [--out OUT.json]

ARCS and BASELINE are spots files in the spots_enriched.json shape; each spot's
swell_window_arcs, optimal_swell_dir, orientation_deg and mop_shore_normal are what it reads.
BASELINE is the geometry the published window was rated with (the roster on main); ARCS is
the geometry to preview.

HOW A ROW IS RE-SCORED. Every rater ends in composite_stars(effective_face, wind_mult,
tide_mult, chop_mult, period_quality), and the forecasts row stores the four multipliers, the
face, the WW3 partitions and the direction it was rated on. Only the swell window moves
here, so each row is replayed through the path that wrote it — read from its swell_source —
with the geometry swapped:

  nwps_height_ww3_dir, nwps   apply_nwps_overrides, through the rater's own nwps_stars.
                              Direction and period come from combine_ww3_partitions over
                              the row's partitions (the window chooses), and fall back to
                              NWPS dirpw/perpw (the row's dp/tp) when no partition has any
                              gain. The height takes the alignment term only, no window
                              rung (since run 19). The face scales with period_factor
                              when the dominant partition, and so the period, changes.
                              legacy_rescore keeps the rule rows were published under
                              before that: the window's gain, rung and all.
  cdip_mop                    apply_mop_overrides / mop_stars: the MOP direction against the
                              MOP shore normal; the face does not depend on the window.
  ww3                         rate_spot's WW3 path: the combined height and the dominant
                              partition are recomputed. If no partition keeps any gain the
                              hour would fall to rate_spot's NWPS path, whose inputs are not
                              stored: counted as NOT REPLAYABLE, never guessed.
  nwps_swell, buoy,           rate_spot's NWPS path: face x gain on the stored direction,
  nwps_total, none            unless the new window gives a partition gain, which moves the
                              hour onto the WW3 path (as rate_spot would).

THE REPLAY CHECK. Each row is first re-scored with BASELINE and compared with the stars
actually published. The swell-window compare reads the WIRED rater (wired_rescore: the
calibration factor, the wind cap and the beach ceiling) since run 85, whose bare rescore left
out every hour a calibrated spot's factor moved. Only rows that reproduce are counted in the before/after comparison;
the rest are reported by path, so a path the replay gets wrong is visible rather than
silently mixed into the result. Stored multipliers are rounded to 3 decimals, which can
move a rating that sits on a half-star boundary.

WHAT IT CANNOT SEE. A swell window also feeds the NWPS trust tier (nwps_nearshore._spot_tier)
and, through it, which spots the trust gate reports on. That is not a per-row quantity and
is not previewed here.

THE TIDE PREVIEW (--tide). The same replay, with the swell window held and the stored
tide_mult replaced on every hour of a spot whose tide preference is UNVERIFIED — its
tide_preference_source in the live spots table is not one of config.TIDE_RATED_SOURCES
(reviewed, researched, scraped), the sources the rating trusts:

    keep        tide_mult unchanged (the replay check alone)
    neutral     tide_mult = 1.0, as if the preference were 'all'
    damp:K      tide_mult = 1 - K x (1 - tide_mult): K of the penalty kept, 0 < K < 1
    rated       the rater's own rule, on every spot: tide_mult = interpret.tide_multiplier(
                the row's tide_norm, interpret.rated_tide_preference(the spot in
                --tide-roster)). With every source unverified it must equal neutral hour for
                hour — the check that the rating now publishes what neutral previewed.
    times       each hour of a spot whose preference the rating applies, rated on the tide at
                its own time: tide_norm is the stored tide_norm of the hour (true local offset
                in the spot's time_zone - round(lng / 15)) away, the tide the UTC fetch gives
                that hour (forecast/tides.py), and tide_mult the rater's rule on it. Hours by
                shift, hours retimed and the spots retimed are reported with the star change.

    python -m pipeline.star_preview --tide neutral,rated [--baseline B.json]
        [--tide-roster R.json] [--out OUT.json]

It also prints a census: the live spots' (tide_preference, tide_preference_source) counts,
and over the window the stored tide_mult values, by preference, and how many of them the rater's
rule reproduces from the row's tide_norm and the spot's live preference and source
(interpret.tide_multiplier of interpret.rated_tide_preference).

THE NWPS SHELTER MEASUREMENT (--nwps-shelter). Does the swell window cut, a second time, energy
NWPS already delivers? An NWPS row's height is the node's swh, after SWAN has refracted and
sheltered it; nwps_stars then multiplies it by directional_gain on the dominant WW3 partition's
deep-water direction. For every nwps_height_ww3_dir row, with the BASELINE geometry:

    rung    where the dominant partition sits: inside the window, or on the 0.40 / 0.15 rung
    share   that partition's hs² over all the swell partitions' hs²; only hours at
            SHELTER_SHARE_MIN or more are ATTRIBUTABLE, so the node's swell height is its
    R       node swell height (the row's swell_hs, NWPS shts) / the partition's deep-water hs
    R_rel   R on an outside hour / the median R of the same spot's attributable INSIDE hours in
            the same period band — which cancels shoaling and the node's depth
    real    R_rel >= SHELTER_REAL_ENERGY: the window cut an hour NWPS delivers with real energy

reported overall and by period band, state, rung and the node's distance from the spot, with
how often the row's dp (NWPS dirpw at the node) is inside the window on the outside hours. Then
every NWPS row is replayed with NO window gate (the spot's arcs removed, so directional_gain
falls to max(0.25, cos²(Δ/2)) about the optimal), against the published stars: A. Two more
replays keep the window's choice of partition and drop only its multiplier on the height —
B on that partition's direction, C on NWPS dirpw where the row has one. Each reports ups and
downs, the change by cause (same direction, another partition, or another source of
direction), and every spot with an hour moving by more than BIG_MOVE stars. Last, R: the
rater on this checkout replayed (nwps_stars), and checked against B hour for hour. All four
take legacy_rescore as their baseline, the rule the published rows carried until the
alignment-only rater ships; once its rows are published, the hours it changed read as not
reproduced against that baseline. SELECT only.

    python -m pipeline.star_preview --nwps-shelter [--baseline B.json] [--out OUT.json]

THE RATING PREVIEW (--rating). The strong-wind cap and the beach-break ceiling, replayed on every
row that reproduces its published stars with BASELINE (rows rated before the rules were wired;
once rows rated with them are published, the hours they changed read as not reproduced):

    cap         previous_wind_cap, the cap as published from #266 until the 20 kt changes:
                cross-shore or onshore wind above 13 kt, less a knot per second of period
                above 8 s, caps the stars (the /learn/wind ladder); above 25 kt measured the
                cap is 1.0, and 2.0 offshore
    ceiling     beach and jetty breaks over sand (is_sand_beach_break) keep
                interpret.closeout_factor of their size credit: all of it to 8 ft, then less,
                read at the CALIBRATED face where the spot has a MOP factor
                (face_correction.spot_factor) and the raw face elsewhere; the size credit
                itself stays on the raw face. Every spot it moves whose break type or bottom
                is unverified is listed
    both        the two together

Each reports the star change by source, state, cause and wind band, the 20 most-changed spots,
and the homepage's "Best conditions right now" before and after; the ceiling rules list every
hour where the ceiling at the calibrated face differs from the raw one. THE MERGE GATE for wiring
them into the rater: rater_check replays every reproduced row through the rater's own code
(wired_rater) and counts the hours where it differs from 'both', which must be none. --explain
prints every rating factor of each named spot's soonest hour, how the composite combines them,
and where its NWPS node sits. SELECT only.

    python -m pipeline.star_preview --rating cap,both [--explain slug,slug] [--baseline B.json]
        [--out OUT.json]

VARIANTS OF THE LIVE RATER (--variants). Since #266 the published stars carry the cap and the
ceiling, so the baseline replay is the live rater (rescore, then 'both'), and each variant keeps
both rules and changes one input: cal-median and cal-all rate on the calibrated face (see
VARIANTS), swell-height sizes NWPS rows on the node's swell height instead of its total. Each
reports the change by source and state, what the spots with a MOP factor did, and the homepage
list; --explain adds the live cap, the face the ceiling reads, the period the allowance used,
the WW3 partitions and the NWPS node's total and swell heights. With cal-median it also runs THE
MERGE GATE for rating on the calibrated face: cal_rater_check replays every reproduced row through
the rater's own code with M (wired_rater) and counts the hours where it differs from the
cal-median variant, which must be none. SELECT only.

    python -m pipeline.star_preview --variants cal-median,swell-height [--explain slug,slug]
        [--baseline B.json] [--out OUT.json]

THE 20 KT WIND-CAP CHANGES (--wind), against the published rater (see WIND_RULES): no period
allowance above 20 kt measured (no-allowance-20), a 3.0 cap on offshore wind above 20 kt
measured (offshore-20), and the two together (wind-both), which interpret.wind_star_cap now
applies. Each reports the change by source, state and wind band, the 20 most-changed spots and
the homepage list; --explain adds each named spot's wind class, measured knots, allowance, the
published and wired caps, and the cap and stars under each rule. With wind-both it runs THE
MERGE GATE: wind_rater_check replays every reproduced row through the rater's own code
(wired_rater with M) and counts the hours where it differs from wind-both, which must be none.
SELECT only.

    python -m pipeline.star_preview --wind no-allowance-20,offshore-20,wind-both
        [--explain slug,slug] [--baseline B.json] [--out OUT.json]

THE FACING (with --arcs, whenever a spot's orientation_deg or offshore_wind_deg differs between
ARCS and BASELINE). The swell-window replay above keeps each row's stored wind_mult, and the
wind is where a facing matters most: wind_multiplier and the wind cap both read the hour's wind
against the spot's offshore bearing. facing_compare re-rates every row with the wind recomputed
(facing_rerate): wind_mult by interpret.wind_multiplier from the row's stored wind_dir,
wind_speed and chop_ratio against the spot's offshore_wind_deg, rounded to 3 decimals as the
row stores it (kept as stored when the row has no wind or the spot no bearing, as the rater
does), then the row re-scored with the spot's geometry (rescore) and rated by the wired rater
(wired_rater, with the MOP face factors and their median), whose cap reads the same bearing.

THE GATE, on every --arcs preview, facing changed or not (main against main included). With
BASELINE, every row must reproduce both its stored wind_mult and its published stars, hour for
hour; the rows that do not are counted by source and reason and listed, and only the rows that
do are compared. A row whose stars come back only for some reading of its stored face (2
decimals) and multipliers (3) inside their rounding is "within stored precision"
(within_stored_precision): counted and listed apart, never hidden, and not compared; any other
miss is NOT reproduced, which must be 0. The replay recovers an NWPS row's height from its
stored face without the float round trip that dropped a 0.50 ft face under the flat line
(_hs_for_face). Rows at spots whose facing, window and optimal are all unchanged must not move
(a self-check, every such row listed); rows at spots whose window or optimal changed but whose
facing did not are expected to move, and are counted by spot apart from it. The change is reported by source and state, and for each spot whose facing
changes, by source, by measured wind band and by how the wind's class (offshore, cross,
onshore) moves. SELECT only.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
from collections import Counter, defaultdict
from contextlib import nullcontext
from datetime import datetime, timezone
from statistics import median

from .config import TIDE_RATED_SOURCES
from .forecast.face_correction import factors_for_rows, load_face_factors, spot_factor
from .forecast.mop import mop_optimal
from .forecast.nwps_nearshore import _bearing, _haversine_km, nwps_stars
from .interpret import (
    _min_offset_from_arcs,
    combine_ww3_partitions,
    composite_stars,
    directional_gain,
    face_ft,
    in_any_arc,
    period_factor,
    COMPOSITE_FACTOR_EXPONENTS,
    _angle_off,
    beach_size_score,
    closeout_factor,
    period_quality,
    rated_tide_preference,
    rule_keywords,
    size_score,
    wind_class,
    wind_multiplier,
    wind_star_cap,
    KT_TO_MS,
    WIND_CAP_CROSS,
    WIND_CAP_ONSHORE,
    WIND_CAP_PERIOD_BASE_S,
    WIND_CAP_UNSURFABLE,
    WIND_CAP_UNSURFABLE_KT,
    WIND_CAP_UNSURFABLE_OFFSHORE,
    tide_multiplier,
    M_TO_FT,
)

NWPS_KINDS = ("nwps_height_ww3_dir", "nwps")
MOP_KINDS = ("cdip_mop",)
WW3_KINDS = ("ww3",)
GROUP = {**{k: "NWPS" for k in NWPS_KINDS}, **{k: "MOP" for k in MOP_KINDS},
         **{k: "WW3" for k in WW3_KINDS}}

PARTITION_COLS = tuple(f"{p}_{f}" for p in ("swell_1", "swell_2", "swell_3", "wind_wave")
                       for f in ("hs", "tp", "dp"))
FORECAST_COLS = ("spot_id, valid_time, hs, tp, dp, swell_hs, swell_tp, swell_dp, "
                 + ", ".join(PARTITION_COLS)
                 + ", swell_source, face_ft, face_ft_raw, dir_gain, wind_mult, tide_mult, "
                   "chop_mult, period_quality, effective_size_ft, stars, tide_norm, "
                   "wind_speed, wind_dir, chop_ratio, face_correction_version")


def group_of(kind):
    """'NWPS', 'MOP', 'WW3' or 'other' (rate_spot's NWPS-path fallbacks)."""
    return GROUP.get(kind, "other")


def _num(v):
    return None if v is None else float(v)


def _face(row):
    """The face the rater produced, before any face correction divided it."""
    raw = row.get("face_ft_raw")
    return _num(raw if raw is not None else row.get("face_ft"))


def _partitions(row):
    """The row's WW3 partitions in the shape combine_ww3_partitions reads, or None."""
    entry = {c: row.get(c) for c in PARTITION_COLS if row.get(c) is not None}
    return entry or None


def _slug(name):
    """A spot name as the site's slug: lower case, runs of anything else to one hyphen."""
    return re.sub(r"[^a-z0-9]+", "-", (name or "").lower()).strip("-")


def _period(row):
    """The swell period a MOP or NWPS-path row was rated on: swell_tp, else tp."""
    tp = row.get("swell_tp")
    return _num(tp if tp is not None else row.get("tp"))


def _mults(row):
    return (_num(row.get("wind_mult")) if row.get("wind_mult") is not None else 1.0,
            _num(row.get("tide_mult")) if row.get("tide_mult") is not None else 1.0,
            _num(row.get("chop_mult")) if row.get("chop_mult") is not None else 1.0)


def _nwps_inputs(row, spot, use_dirpw=False):
    """(direction, period, path, swh) for an NWPS row as apply_nwps_overrides reads it: the
    spot's own arcs pick the partition (combine_ww3_partitions) and NWPS dirpw/perpw stand in
    when none keeps any gain. swh is recovered from the stored face. With *use_dirpw* the
    row's dp (NWPS dirpw) is the direction whenever it is present; the period stays the
    partition's. None when the row cannot be replayed."""
    arcs = spot.get("swell_window_arcs") or []
    optimal = spot.get("optimal_swell_dir")
    orient = spot.get("orientation_deg")
    parts = _partitions(row)
    face = _face(row)
    comb = combine_ww3_partitions(parts, arcs, optimal, orient) if parts else None
    if comb is not None:
        d, per, path = comb["dp"], comb["tp"], "nwps_height_ww3_dir"
    else:
        d, per, path = _num(row.get("dp")), _num(row.get("tp")), "nwps"
    dirpw = _num(row.get("dp"))
    if use_dirpw and dirpw is not None and comb is not None:
        d, path = dirpw, path + "+dirpw"
    old_per = _num(row.get("swell_tp"))
    if d is None or per is None or face is None or not old_per or orient is None:
        return None
    return d, per, path, _hs_for_face(face, old_per)


def _hs_for_face(face, tp):
    """The height whose face_ft(hs, tp, "ww3") is *face* exactly, as near as floats allow.

    face / (period_factor x M_TO_FT) and back through face_ft (hs x period_factor x M_TO_FT,
    multiplied left to right) is not the identity: for about 15% of stored faces (2 decimals,
    0.01-20 ft) and periods (4-22 s) it comes back one float step low or high. At the flat line
    that is a star: a stored 0.50 ft at 4 s comes back 0.49999999999999994, under 0.5, and the
    hour replays as 0 where it was published at 1.0 (Plum Island, run 78). So the quotient is
    stepped (math.nextafter) to the smallest height whose face is not below the stored one: the
    stored face itself where a float gives it (82% of those pairs), else a float step or three
    above it, never below."""
    k = period_factor(tp, "ww3") * M_TO_FT
    hs = face / k
    for _ in range(8):                      # up until not below
        if face_ft(hs, tp, "ww3") >= face:
            break
        hs = math.nextafter(hs, math.inf)
    for _ in range(8):                      # down while the step below is still not below
        lower = math.nextafter(hs, -math.inf)
        if face_ft(lower, tp, "ww3") < face:
            break
        hs = lower
    return hs


def _nwps_rescore(row, spot, gain_arcs, use_dirpw=False):
    """An NWPS row re-scored with its height's gain read against *gain_arcs*: the spot's own
    arcs for the rule the window published under until run 19 (the rung), [] for the
    alignment term alone (run 19's B; C with *use_dirpw*)."""
    got = _nwps_inputs(row, spot, use_dirpw)
    if got is None:
        return {"stars": None, "why": "nwps: direction, period or face missing"}
    d, per, path, swh = got
    optimal, orient = spot.get("optimal_swell_dir"), spot.get("orientation_deg")
    wm, tm, cm = _mults(row)
    dg = directional_gain(d, gain_arcs, optimal if optimal is not None else orient, orient)
    return {"stars": composite_stars(face_ft(swh, per, "ww3") * dg, wm, tm, cm,
                                     period_quality(per)),
            "gain": dg, "dir": d, "path": path}


def _rater_nwps(row, spot):
    """An NWPS row replayed through the RATER ITSELF: nwps_nearshore.nwps_stars, given the
    direction and period the window chose and the stored wind, tide and chop multipliers."""
    got = _nwps_inputs(row, spot)
    if got is None:
        return {"stars": None, "why": "nwps: direction, period or face missing"}
    d, per, path, swh = got
    wm, tm, cm = _mults(row)
    stars, face, dg, _, pq = nwps_stars(swh, per, d, None, spot.get("orientation_deg"), wm, tm,
                                        optimal=spot.get("optimal_swell_dir"),
                                        chop=(_num(row.get("chop_ratio")), cm))
    return {"stars": stars, "gain": dg, "dir": d, "path": path,
            "eff": None if face is None else face * dg, "pq": pq, "tp": per}


def legacy_rescore(row, spot):
    """rescore under the rule NWPS rows were published with until run 19: the NWPS height took
    the window's gain, rung and all. Every other row as rescore."""
    if row.get("swell_source") in NWPS_KINDS:
        return _nwps_rescore(row, spot, spot.get("swell_window_arcs") or [])
    return rescore(row, spot)


def rescore(row, spot):
    """Re-score one published row with *spot*'s geometry.

    Returns {"stars", "gain", "dir", "path"} or {"stars": None, "why": ...} when the row
    cannot be replayed from what is stored."""
    kind = row.get("swell_source")
    arcs = spot.get("swell_window_arcs") or []
    optimal = spot.get("optimal_swell_dir")
    orient = spot.get("orientation_deg")
    wm, tm, cm = _mults(row)
    parts = _partitions(row)
    face = _face(row)

    if kind in NWPS_KINDS:
        return _rater_nwps(row, spot)

    if kind in MOP_KINDS:
        sn = spot.get("mop_shore_normal")
        if sn is None:
            sn = orient
        d, pq = _num(row.get("swell_dp")), _num(row.get("period_quality"))
        if d is None or face is None or sn is None or pq is None:
            return {"stars": None, "why": "mop: direction, face, shore normal or period missing"}
        mopt = mop_optimal(spot)
        dg = directional_gain(d, arcs, mopt if mopt is not None else sn, sn)
        return {"stars": composite_stars(face * dg, wm, tm, cm, pq),
                "gain": dg, "dir": d, "path": "cdip_mop",
                "eff": face * dg, "pq": pq, "tp": _period(row)}

    comb = combine_ww3_partitions(parts, arcs, optimal, orient) if parts else None
    if comb is not None:
        fft = face_ft(comb["hs"], comb["tp"], "ww3")
        return {"stars": composite_stars(fft, wm, tm, cm, period_quality(comb["tp"])),
                "gain": comb["dir_gain"], "dir": comb["dp"], "path": "ww3",
                "eff": fft, "pq": period_quality(comb["tp"]), "tp": comb["tp"]}
    if kind in WW3_KINDS:
        return {"stars": None, "why": "ww3: no partition keeps any gain, so the hour moves to "
                                      "rate_spot's NWPS path, whose inputs are not stored"}
    d = row.get("swell_dp") if row.get("swell_dp") is not None else row.get("dp")
    pq = _num(row.get("period_quality"))
    if face is None or pq is None:
        return {"stars": None, "why": f"{kind}: face or period missing"}
    dg = directional_gain(float(d), arcs, optimal, orient) if d is not None else 0.0
    return {"stars": composite_stars(face * dg, wm, tm, cm, pq),
            "gain": dg, "dir": _num(d), "path": kind or "none",
            "eff": face * dg, "pq": pq, "tp": _period(row)}


BIG_MOVE = 1.5                 # a spot is flagged when any hour moves by more than this
# A window PR's per-spot detail: every hour of a moved spot that LOSES more than this (the Lovers
# Point lesson of run 81: a wider window can let a partition from outside the old window take
# over and pull the stars down), and the hours whose rated swell comes from the W-NW band,
# called out apart (the Santa Barbara Channel windows of 2026-11-29 open that band).
WINDOW_LOSS_FLAG = 0.5
WNW_BAND = (250.0, 330.0)


def in_band(d, band=WNW_BAND):
    return d is not None and band[0] <= float(d) % 360.0 <= band[1]


def window_spot_detail(hours):
    """One moved spot's hours [(valid_time, before, after, delta)] (before/after are rescore's
    results) -> ups, downs, the biggest change each way, every hour losing more than
    WINDOW_LOSS_FLAG, and the same counts for the hours rated on W-NW swell (either side)."""
    def one(t, b, a, d):
        return {"valid_time": t, "dir_before": b["dir"], "dir_after": a["dir"],
                "stars_before": b["stars"], "stars_after": a["stars"], "delta": d,
                "cause": change_cause(b, a)}
    moved = [h for h in hours if h[3]]
    ups = [h for h in moved if h[3] > 0]
    downs = [h for h in moved if h[3] < 0]
    wnw = [h for h in hours if in_band(h[1]["dir"]) or in_band(h[2]["dir"])]
    return {
        "hours": len(hours), "ups": len(ups), "downs": len(downs),
        "biggest_up": one(*max(ups, key=lambda h: h[3])) if ups else None,
        "biggest_down": one(*min(downs, key=lambda h: h[3])) if downs else None,
        "losses_over_0_5": [one(*h) for h in downs if h[3] < -WINDOW_LOSS_FLAG],
        "wnw_hours": len(wnw),
        "wnw_ups": sum(h[3] > 0 for h in wnw), "wnw_downs": sum(h[3] < 0 for h in wnw),
        "wnw_delta": dict(sorted(Counter(h[3] for h in wnw).items())),
    }


def window_changes(before, after):
    """{name: {swell_window_arcs: [before, after], optimal_swell_dir: [before, after]}} for every
    spot in both spots files whose window or optimal differs."""
    out = {}
    for name in sorted(set(before) & set(after)):
        b, a = before[name], after[name]
        if (b.get("swell_window_arcs") != a.get("swell_window_arcs")
                or b.get("optimal_swell_dir") != a.get("optimal_swell_dir")):
            out[name] = {"swell_window_arcs": [b.get("swell_window_arcs"), a.get("swell_window_arcs")],
                         "optimal_swell_dir": [b.get("optimal_swell_dir"), a.get("optimal_swell_dir")]}
    return out


def _fmt_arcs(arcs):
    return ", ".join(f"{x['min']}-{x['max']}" for x in arcs or []) or "none"


def change_cause(before, after):
    """Why an hour's stars moved: 'same direction', 'another partition' (the direction moved
    and the path did not), or 'PATH -> PATH' when the direction came from somewhere else."""
    if abs(((after["dir"] - before["dir"] + 540.0) % 360.0) - 180.0) < 0.01:
        return "same direction"
    if after["path"] == before["path"]:
        return "another partition"
    return f"{before['path']} -> {after['path']}"


def compare(rows, before_spots, after_spots, names, row_after=None, rescore_after=None,
            rescore_before=None):
    """Replay every row with BASELINE and with ARCS. *names* maps spot_id -> (name, state).

    *row_after*, when given, maps a row to the row the AFTER replay reads (the tide preview
    swaps its tide_mult); each change then also records the tide it was rated on.
    *rescore_after*, when given, re-scores the AFTER replay in place of rescore, and
    *rescore_before* the BASELINE replay (the one checked against the published stars).

    Returns the report dict (see main for its keys)."""
    replay = Counter()
    unreplayable = Counter()
    changed = []
    by_group = defaultdict(Counter)
    by_state = defaultdict(Counter)
    moved = window_changes(before_spots, after_spots)
    by_moved_spot = {n: defaultdict(Counter) for n in moved}
    moved_hours = {n: [] for n in moved}
    for row in rows:
        name, state = names.get(row["spot_id"], (None, None))
        b, a = before_spots.get(name), after_spots.get(name)
        kind = row.get("swell_source") or "none"
        grp = group_of(kind)
        if b is None or a is None or row.get("stars") is None:
            unreplayable[f"{grp}: spot not in both spots files or no published stars"] += 1
            continue
        rb = (rescore_before or rescore)(row, b)
        if rb["stars"] is None:
            unreplayable[f"{grp}: {rb['why']}"] += 1
            continue
        ok = rb["stars"] == float(row["stars"])
        replay[(grp, ok)] += 1
        if not ok:
            continue
        row_a = row_after(row) if row_after else row
        ra = (rescore_after or rescore)(row_a, a)
        if ra["stars"] is None:
            unreplayable[f"{grp} (after): {ra['why']}"] += 1
            continue
        delta = round(ra["stars"] - rb["stars"], 1)
        by_group[grp][delta] += 1
        by_state[state][delta] += 1
        if name in by_moved_spot:
            by_moved_spot[name][grp][delta] += 1
            moved_hours[name].append((row["valid_time"], rb, ra, delta))
        if delta:
            change = {"spot": name, "state": state, "valid_time": row["valid_time"],
                      "group": grp, "dir_before": rb["dir"], "dir_after": ra["dir"],
                      "gain_before": round(rb["gain"], 3), "gain_after": round(ra["gain"], 3),
                      "stars_before": rb["stars"], "stars_after": ra["stars"],
                      "delta": delta, "cause": change_cause(rb, ra)}
            if row_after:
                change.update(tide_norm=row.get("tide_norm"),
                              tide_mult_before=_mults(row)[1], tide_mult_after=_mults(row_a)[1])
            changed.append(change)
    per_spot = defaultdict(list)
    for c in changed:
        per_spot[c["spot"]].append(c)
    top = sorted(per_spot.items(),
                 key=lambda kv: (-len(kv[1]), -max(abs(c["delta"]) for c in kv[1]), kv[0]))[:20]
    big = []
    for spot, cs in per_spot.items():
        over = [c for c in cs if abs(c["delta"]) > BIG_MOVE]
        if over:
            big.append({"spot": spot, "state": cs[0]["state"], "hours_over": len(over),
                        "largest_up": max([c["delta"] for c in over if c["delta"] > 0], default=None),
                        "largest_down": min([c["delta"] for c in over if c["delta"] < 0], default=None)})
    big.sort(key=lambda r: (-r["hours_over"], r["spot"]))
    cause = Counter(f"{'up' if c['delta'] > 0 else 'down'}: {c['cause']}" for c in changed)
    return {
        "rows": len(rows),
        "replay": {f"{g} {'reproduced' if ok else 'NOT reproduced'}": n
                   for (g, ok), n in sorted(replay.items())},
        "unreplayable": dict(sorted(unreplayable.items())),
        "compared": sum(sum(c.values()) for c in by_group.values()),
        "changed_spot_hours": len(changed),
        "changed_spots": len(per_spot),
        "ups": sum(c["delta"] > 0 for c in changed),
        "downs": sum(c["delta"] < 0 for c in changed),
        "change_by_cause": dict(sorted(cause.items())),
        "spots_moving_over_1_5": big,
        "delta_by_group": {g: dict(sorted(c.items())) for g, c in sorted(by_group.items())},
        "delta_by_state": {s: dict(sorted(c.items())) for s, c in sorted(by_state.items(), key=lambda kv: str(kv[0]))},
        "window_changed_spots": {
            n: {**moved[n],
                "hours": sum(sum(c.values()) for c in by_moved_spot[n].values()),
                "by_source": {g: dict(sorted(c.items())) for g, c in sorted(by_moved_spot[n].items())},
                **window_spot_detail(moved_hours[n])}
            for n in sorted(moved)},
        "top20": [{"spot": s, "changed_hours": len(cs),
                   # the largest change; the earliest such hour, since rows come in time order
                   "example": max(cs, key=lambda c: abs(c["delta"]))}
                  for s, cs in top],
    }


# --------------------------------------------------------------------------- #
# --rating: the strong-wind cap and the beach-break ceiling                    #
# --------------------------------------------------------------------------- #
# Each rule is (wind cap, beach ceiling, the ceiling also on jetty breaks over sand). Jetty
# breaks over sand are on the ceiling (decided after rating-preview run 29).
RATING_RULES = {
    "cap": (True, False, False),
    "ceiling": (False, True, True),
    "both": (True, True, True),
}


def is_sand_beach_break(spot, also_jetty=False):
    """break_type 'beach' on a 'sand' bottom (with *also_jetty*, 'jetty' on sand too)."""
    kinds = ("beach", "jetty") if also_jetty else ("beach",)
    return spot.get("break_type") in kinds and spot.get("bottom") == "sand"


def cited(spot):
    """Do both the break type and the bottom come from a source the rating trusts (the tide
    rule's config.TIDE_RATED_SOURCES: reviewed, researched, scraped)?"""
    return (spot.get("break_type_source") in TIDE_RATED_SOURCES
            and spot.get("bottom_source") in TIDE_RATED_SOURCES)


def _kt_band(kt):
    if kt is None:
        return "no wind"
    for top in (13, 15, 20, 25):
        if kt <= top:
            return f"<={top} kt"
    return ">25 kt"


def closeout_face(spot, rb, factors, calibrated=True):
    """The face the ceiling reads for a replayed hour: the effective face divided by the
    spot's MOP factor where it has one (and *calibrated*), else the effective face itself."""
    f = spot_factor(spot, factors or {}, _slug) if calibrated else None
    return rb["eff"] if f is None else rb["eff"] / f


def rating_after(row, spot, rb, rule, factors=None, calibrated=True, cap_fn=None):
    """The stars *rb* (a reproduced replay of *row*) gets under *rule*, and why it moved.

    *factors* are the MOP face factors (face_correction.load_face_factors); the ceiling reads
    the calibrated face where the spot has one, unless *calibrated* is False (the raw face
    everywhere, as rating-preview run 30 did).

    The cap is *cap_fn*, by default previous_wind_cap: the cap the published rows carry,
    before the 20 kt changes (run 34). rater_check passes interpret.wind_star_cap.

    Returns (stars, cause): cause lists "wind cap" when the cap is below the stars the hour
    would otherwise get, and "beach ceiling" when the ceiling changes them."""
    cap_on, ceiling_on, jetty = RATING_RULES[rule]
    wm, tm, cm = _mults(row)
    cap = ((cap_fn or previous_wind_cap)(_num(row.get("wind_dir")), _num(row.get("wind_speed")),
                                         spot.get("offshore_wind_deg"), rb["tp"])
           if cap_on else 5.0)
    beach = ceiling_on and is_sand_beach_break(spot, jetty)
    face = closeout_face(spot, rb, factors, calibrated) if beach else None
    uncapped = composite_stars(rb["eff"], wm, tm, cm, rb["pq"], closeout_face_ft=face)
    stars = composite_stars(rb["eff"], wm, tm, cm, rb["pq"], star_cap=cap, closeout_face_ft=face)
    cause = []
    if beach and uncapped != rb["stars"]:
        cause.append("beach ceiling")
    if cap < uncapped:
        cause.append("wind cap")
    return stars, " + ".join(cause)


def _wind(row, spot):
    """(class, knots) of a row's wind against the spot's offshore bearing, or (None, None)."""
    wd, ws, off = _num(row.get("wind_dir")), _num(row.get("wind_speed")), spot.get("offshore_wind_deg")
    if wd is None or ws is None or off is None:
        return None, None
    return wind_class(wd, off), ws / KT_TO_MS


def rating_compare(rows, spots, names, rule, factors=None):
    """Every reproduced row before and after *rule*, by source, state, cause and wind."""
    replay, unreplayable = Counter(), Counter()
    by_group, by_state = defaultdict(Counter), defaultdict(Counter)
    by_cause, by_wind, by_prov, changed = Counter(), Counter(), Counter(), []
    unverified = {}
    for row in rows:
        name, state = names.get(row["spot_id"], (None, None))
        spot = spots.get(name)
        grp = group_of(row.get("swell_source") or "none")
        if spot is None or row.get("stars") is None:
            unreplayable[f"{grp}: spot not in the spots file or no published stars"] += 1
            continue
        rb = rescore(row, spot)
        if rb["stars"] is None:
            unreplayable[f"{grp}: {rb['why']}"] += 1
            continue
        ok = rb["stars"] == float(row["stars"])
        replay[(grp, ok)] += 1
        if not ok:
            continue
        after, cause = rating_after(row, spot, rb, rule, factors)
        delta = round(after - rb["stars"], 1)
        by_group[grp][delta] += 1
        by_state[state][delta] += 1
        if delta:
            cls, kt = _wind(row, spot)
            by_cause[cause] += 1
            by_wind[f"{cls or 'no wind'} {_kt_band(kt)}"] += 1
            if "beach ceiling" in cause:
                by_prov["cited" if cited(spot) else "model recall or unattributed"] += 1
                if not cited(spot):
                    u = unverified.setdefault(name, {
                        "spot": name, "state": state, "break_type": spot.get("break_type"),
                        "break_type_source": spot.get("break_type_source"),
                        "bottom": spot.get("bottom"), "bottom_source": spot.get("bottom_source"),
                        "hours": 0, "largest_drop": 0.0, "largest_eff_ft": 0.0})
                    u["hours"] += 1
                    u["largest_drop"] = min(u["largest_drop"], delta)
                    u["largest_eff_ft"] = max(u["largest_eff_ft"], round(rb["eff"], 2))
            changed.append({"spot": name, "state": state, "valid_time": row["valid_time"],
                            "group": grp, "stars_before": rb["stars"], "stars_after": after,
                            "delta": delta, "cause": cause, "wind": cls,
                            "wind_kt": None if kt is None else round(kt, 1),
                            "eff_ft": round(rb["eff"], 2), "tp": rb["tp"]})
    per_spot = defaultdict(list)
    for c in changed:
        per_spot[c["spot"]].append(c)
    top = sorted(per_spot.items(),
                 key=lambda kv: (-len(kv[1]), min(c["delta"] for c in kv[1]), kv[0]))[:20]
    return {
        "rule": rule,
        "rows": len(rows),
        "replay": {f"{g} {'reproduced' if ok else 'NOT reproduced'}": n
                   for (g, ok), n in sorted(replay.items())},
        "unreplayable": dict(sorted(unreplayable.items())),
        "compared": sum(sum(c.values()) for c in by_group.values()),
        "changed_spot_hours": len(changed),
        "changed_spots": len(per_spot),
        "ups": sum(c["delta"] > 0 for c in changed),
        "downs": sum(c["delta"] < 0 for c in changed),
        "change_by_cause": dict(sorted(by_cause.items())),
        "change_by_wind": dict(sorted(by_wind.items())),
        "ceiling_hours_by_provenance": dict(sorted(by_prov.items())),
        # Every spot the ceiling moved whose break type or bottom is not from a trusted source,
        # most hours first: the list to check for a reef or point mislabelled as a beach.
        "ceiling_unverified_spots": sorted(unverified.values(),
                                           key=lambda u: (-u["hours"], u["spot"])),
        "delta_by_group": {g: dict(sorted(c.items())) for g, c in sorted(by_group.items())},
        "delta_by_state": {s: dict(sorted(c.items()))
                           for s, c in sorted(by_state.items(), key=lambda kv: str(kv[0]))},
        "top20": [{"spot": s, "changed_hours": len(cs),
                   "example": min(cs, key=lambda c: c["delta"])} for s, cs in top],
    }


def leaderboard(rows, spots, names, rule, n=10, factors=None):
    """The homepage's "Best conditions right now" before and after *rule*.

    The page (frontend/app/page.tsx) takes each spot's soonest row at or after now, sorts by
    stars, highest first, and shows ten; equal stars keep spot id order. Rows here come one
    spot at a time in time order from --since (default now), so a spot's first row is that
    row. A row that does not reproduce keeps its published stars in the AFTER table and is
    marked."""
    first = {}
    for row in rows:
        if row.get("stars") is not None and row["spot_id"] not in first:
            first[row["spot_id"]] = row
    before, after = [], []
    for sid, row in first.items():
        name, state = names.get(sid, (None, None))
        pub = float(row["stars"])
        spot = spots.get(name)
        rb = rescore(row, spot) if spot is not None else {"stars": None}
        replayed = rb["stars"] == pub
        new = rating_after(row, spot, rb, rule, factors)[0] if replayed else pub
        before.append((pub, sid, name, state, row["valid_time"]))
        after.append((new, sid, name, state, row["valid_time"], replayed))
    before.sort(key=lambda r: (-r[0], r[1]))
    after.sort(key=lambda r: (-r[0], r[1]))
    top_b, top_a = before[:n], after[:n]
    a_ids = {r[1] for r in top_a}
    b_ids = {r[1] for r in top_b}
    new_stars = {r[1]: r[0] for r in after}
    return {
        "before": [{"spot": r[2], "state": r[3], "stars": r[0], "valid_time": r[4]} for r in top_b],
        "after": [{"spot": r[2], "state": r[3], "stars": r[0], "replayed": r[5]} for r in top_a],
        "drop_out": [{"spot": r[2], "state": r[3], "stars_before": r[0],
                      "stars_after": new_stars[r[1]]} for r in top_b if r[1] not in a_ids],
        "come_in": [{"spot": r[2], "state": r[3], "stars": r[0]}
                    for r in top_a if r[1] not in b_ids],
    }


def calibration_diff(rows, spots, names, rule, factors):
    """Every reproduced hour whose stars under *rule* differ between the ceiling read at the
    raw face (rating-preview run 30) and at the calibrated face, time order within spot."""
    hours = []
    for row in rows:
        name, state = names.get(row["spot_id"], (None, None))
        spot = spots.get(name)
        if spot is None or row.get("stars") is None:
            continue
        if spot_factor(spot, factors, _slug) is None or not is_sand_beach_break(spot, True):
            continue
        rb = rescore(row, spot)
        if rb["stars"] is None or rb["stars"] != float(row["stars"]):
            continue
        raw = rating_after(row, spot, rb, rule, factors, calibrated=False)[0]
        cal = rating_after(row, spot, rb, rule, factors)[0]
        if raw != cal:
            hours.append({"spot": name, "state": state, "valid_time": row["valid_time"],
                          "eff_ft": round(rb["eff"], 2),
                          "calibrated_ft": round(closeout_face(spot, rb, factors), 2),
                          "factor": spot_factor(spot, factors, _slug),
                          "stars_published": rb["stars"], "stars_raw_ceiling": raw,
                          "stars_calibrated_ceiling": cal})
    return {"rule": rule, "hours": len(hours), "ups": sum(h["stars_calibrated_ceiling"] >
                                                          h["stars_raw_ceiling"] for h in hours),
            "spots": sorted({h["spot"] for h in hours}), "changes": hours}


def wired_rater(row, spot, rb, factor, median_factor=None):
    """The stars the WIRED rater gives a replayed row, through the rater's own code: an NWPS
    row through nwps_stars with the spot, the hour's wind and *factor* (as apply_nwps_overrides
    calls it); any other row through composite_stars with interpret.rule_keywords (as rate_spot
    and mop_stars call it). The preview's own rules (rating_after) build the same two rules
    independently, from wind_star_cap, is_sand_beach_break and closeout_face here.

    With *median_factor* the rater sizes on the calibrated face (cal-median), as interpret.main
    runs it once the cal-median rater is merged: an MOP row as factor 1.0, as mop_stars does."""
    wm, tm, cm = _mults(row)
    wd, ws = _num(row.get("wind_dir")), _num(row.get("wind_speed"))
    if row.get("swell_source") in NWPS_KINDS:
        d, per, _, swh = _nwps_inputs(row, spot)
        return nwps_stars(swh, per, d, None, spot.get("orientation_deg"), wm, tm,
                          optimal=spot.get("optimal_swell_dir"),
                          chop=(_num(row.get("chop_ratio")), cm), spot=spot,
                          wind_dir=wd, wind_speed=ws, face_factor=factor,
                          median_factor=median_factor)[0]
    if row.get("swell_source") in MOP_KINDS:
        factor = 1.0
    return composite_stars(rb["eff"], wm, tm, cm, rb["pq"],
                           **rule_keywords(spot, wd, ws, rb["tp"], rb["eff"], factor,
                                           median_factor))


def shown_face(row, spot, factor):
    """The height the site shows for a published row under *factor*: raw / factor at a spot with
    a factor (the seam); else the surf height on an NWPS-override hour (forecast/surf_height.py,
    as apply_surf_height computes it) and the producer's face (face_ft_raw) on any other. None
    when the row has no face."""
    from .forecast.surf_height import NWPS_OVERRIDE_SOURCES, sized_hs, surf_face_ft, surf_period
    raw = _num(row.get("face_ft_raw"))
    if raw is None:
        raw = _num(row.get("face_ft"))
    if raw is None:
        return None
    from .forecast.canyon import canyon_multiplier, rated_period
    if factor:
        return round(raw / factor, 2)
    shown = raw
    if row.get("swell_source") in NWPS_OVERRIDE_SOURCES:
        hs = sized_hs(row)
        tp, _ws = surf_period(row, spot.get("swell_window_arcs"), spot.get("orientation_deg"))
        if hs is not None and tp:
            shown = round(float(surf_face_ft([hs], [tp])[0]), 2)
    # the canyon multiplier in force (forecast/canyon.py: the committed table, or a using() block's),
    # at the hour's rated period, as canyon.apply_canyon writes it after the surf height
    p = rated_period(row)
    return round(shown * canyon_multiplier(spot, p), 2) if p is not None else shown


def factors_compare(rows, spots, names, old_factors, new_factors, n=25, *, old_canyon=None,
                    new_canyon=None):
    """A NEW FACE-FACTORS FILE against the factors the published window was rated with.

    Every published row is replayed through the wired rater (wired_rater: the rater's own code,
    each spot's factor and the median factor M of the file) with *old_factors*; only the hours
    that reproduce their published stars are compared, so a difference can only come from the
    factors. Those hours are then rated with *new_factors* and their own M. A spot's factor
    moves its stars through the calibrated face (size x M / F) and the beach ceiling (face / F);
    a spot with no factor in either file still moves when M moves. SELECT only.

    *old_canyon* / *new_canyon*: canyon tables (forecast/canyon.py) to rate and show the before and
    after with, in place of the committed one; canyon_compare passes no table before and the file
    after, with the same factors on both sides."""
    from .forecast import canyon as CY
    m_old, m_new = median_factor(old_factors), median_factor(new_factors)

    def _ctx(t):
        return CY.using(t) if t is not None else nullcontext()
    replay, unreplayable = Counter(), Counter()
    height = {"reproduced": 0, "not reproduced": 0, "changed": 0, "ratios": [],
              "by_state": Counter(), "stars_by_state": Counter()}
    deltas, per_spot = Counter(), defaultdict(lambda: {"hours": 0, "changed": 0, "up": 0,
                                                        "down": 0, "max_up": 0.0,
                                                        "max_down": 0.0, "sum": 0.0})
    for row in rows:
        name, state = names.get(row["spot_id"], (None, None))
        spot = spots.get(name)
        if spot is None or row.get("stars") is None:
            unreplayable["spot not in the spots file or no published stars"] += 1
            continue
        rb = rescore(row, spot)
        if rb["stars"] is None:
            unreplayable[rb["why"]] += 1
            continue
        f_old = spot_factor(spot, old_factors or {}, _slug)
        with _ctx(old_canyon):
            before = wired_rater(row, spot, rb, f_old, m_old)
            shown_before = shown_face(row, spot, f_old)
        ok = before == float(row["stars"])
        replay["reproduced" if ok else "NOT reproduced"] += 1
        if not ok:
            continue
        f_new = spot_factor(spot, new_factors or {}, _slug)
        with _ctx(new_canyon):
            after = wired_rater(row, spot, rb, f_new, m_new)
            shown_after = shown_face(row, spot, f_new)
        d = round(after - before, 1)
        deltas[d] += 1
        if d:
            height["stars_by_state"][state or "none"] += 1
        # THE HEIGHT SHOWN, before and after: before must reproduce the published face_ft.
        h0, h1 = _num(row.get("face_ft")), None
        ps = per_spot[name]
        if h0 is not None and shown_before == round(h0, 2):
            height["reproduced"] += 1
            h1 = shown_after
            if h1 is not None and h1 != round(h0, 2):
                height["changed"] += 1
                height["by_state"][state or "none"] += 1
            if h1 is not None and h0 > 0:
                height["ratios"].append(h1 / h0)
                ps.setdefault("h_before", []).append(h0)
                ps.setdefault("h_after", []).append(h1)
        elif h0 is not None:
            height["not reproduced"] += 1
        ps.update(state=state, factor_old=f_old, factor_new=f_new)
        ps["hours"] += 1
        ps["sum"] += d
        if d:
            ps["changed"] += 1
            ps["up" if d > 0 else "down"] += 1
            ps["max_up"] = max(ps["max_up"], d)
            ps["max_down"] = min(ps["max_down"], d)
    spots_out = []
    for name, ps in per_spot.items():
        ps = dict(ps)
        ps["mean_change"] = round(ps.pop("sum") / ps["hours"], 2) if ps["hours"] else 0.0
        hb, ha = ps.pop("h_before", []), ps.pop("h_after", [])
        ps["height_before"] = round(median(hb), 2) if hb else None
        ps["height_after"] = round(median(ha), 2) if ha else None
        spots_out.append(dict(spot=name, **ps))
    moved = sorted((x for x in spots_out if x["changed"]),
                   key=lambda x: (-abs(x["mean_change"]), x["spot"]))
    return {
        "median_factor_old": m_old, "median_factor_new": m_new, "rows": len(rows),
        "replay": dict(sorted(replay.items())), "unreplayable": dict(sorted(unreplayable.items())),
        "compared_hours": sum(deltas.values()),
        "changed_hours": sum(k for d, k in deltas.items() if d),
        "up_hours": sum(k for d, k in deltas.items() if d > 0),
        "down_hours": sum(k for d, k in deltas.items() if d < 0),
        "delta_hours": {str(d): k for d, k in sorted(deltas.items())},
        "spots_compared": len(spots_out), "spots_changed": len(moved),
        "spots_up": sum(x["mean_change"] > 0 for x in moved),
        "spots_down": sum(x["mean_change"] < 0 for x in moved),
        "most_moved": moved[:n],
        "star_changes_by_state": dict(sorted(height["stars_by_state"].items())),
        "height": {
            "reproduced": height["reproduced"], "not_reproduced": height["not reproduced"],
            "changed_hours": height["changed"],
            "changed_by_state": dict(sorted(height["by_state"].items())),
            "ratio_after_over_before": _quartiles(height["ratios"]),
            "spots_changed": sum(1 for x in spots_out
                                 if x["height_before"] is not None and x["height_after"] is not None
                                 and x["height_before"] != x["height_after"]),
            "most_raised": sorted((x for x in spots_out if x["height_before"]),
                                  key=lambda x: -(x["height_after"] / x["height_before"]))[:n],
            "most_lowered": sorted((x for x in spots_out if x["height_before"]),
                                   key=lambda x: x["height_after"] / x["height_before"])[:n],
        },
    }


def _quartiles(v):
    """{n, p25, median, p75} of *v*, rounded to 3 places; {n: 0} when empty."""
    if not v:
        return {"n": 0}
    v = sorted(v)
    return {"n": len(v), "p25": round(v[len(v) // 4], 3), "median": round(median(v), 3),
            "p75": round(v[(3 * len(v)) // 4], 3)}


def canyon_compare(rows, spots, names, factors, table, n=25):
    """A CANYON-MULTIPLIERS FILE (forecast/canyon.py) against none: every published row replayed
    through the wired rater and shown with no multiplier (the published window was rated before
    the file existed, so it must reproduce), then rated and shown with *table*. The factors are
    the ones the rows were rated with (*factors*) on both sides, so only the multipliers move a
    star or a height. factors_compare's report shape. SELECT only."""
    rep = factors_compare(rows, spots, names, factors, factors, n=n,
                          old_canyon={"version": 0, "spots": {}}, new_canyon=table)
    rep["canyon_spots"] = sorted(table["spots"])
    return rep


def _print_factors(rep, since, title="New face factors vs the published ones"):
    print(f"\n=== {title} — window from {since} ===")
    print(f"  median factor M: {rep['median_factor_old']} -> {rep['median_factor_new']}")
    print(f"  replayed: {rep['replay']}  (only reproduced hours are compared)")
    print(f"  compared hours: {rep['compared_hours']}; changed {rep['changed_hours']} "
          f"(up {rep['up_hours']}, down {rep['down_hours']})")
    print(f"  change in stars, hours: {rep['delta_hours']}")
    print(f"  spots compared {rep['spots_compared']}; changed {rep['spots_changed']} "
          f"(on average up {rep['spots_up']}, down {rep['spots_down']})")
    for x in rep["most_moved"]:
        print(f"    {x['spot']:32} {x['state'] or '':12} factor {x['factor_old']} -> {x['factor_new']}"
              f"  mean {x['mean_change']:+.2f}  {x['changed']}/{x['hours']} h  "
              f"max +{x['max_up']} / {x['max_down']}")
    h = rep["height"]
    print(f"  star changes by state: {rep['star_changes_by_state']}")
    print(f"  height shown: before reproduced on {h['reproduced']} hours (not on {h['not_reproduced']});"
          f" changed on {h['changed_hours']}, by state {h['changed_by_state']}; after / before "
          f"{h['ratio_after_over_before']}; {h['spots_changed']} spots' median height moved")
    for label, key in (("raised most", "most_raised"), ("lowered most", "most_lowered")):
        print(f"  {label}:")
        for x in h[key][:10]:
            print(f"    {x['spot']:32} {x['state'] or '':12} {x['height_before']} -> {x['height_after']} ft")


def wired_rescore(factors, m, wind_from=None):
    """rescore with the stars the WIRED rater gives (wired_rater: the spot's calibration factor,
    the wind cap and the beach ceiling, at median factor *m*): a drop-in for compare's
    rescore_before / rescore_after. The direction, gain and path stay rescore's, so a change's
    cause reads as before.

    *wind_from* ({name: spot}), for the AFTER side of a swell-window compare: the wind cap reads
    that spot's offshore_wind_deg, so a facing change in the same file is left to the facing
    preview (which also recomputes wind_mult) and the window compare measures the window."""
    def _rescore(row, spot):
        if wind_from is not None and spot.get("name") in wind_from:
            spot = dict(spot, offshore_wind_deg=wind_from[spot["name"]].get("offshore_wind_deg"))
        r = rescore(row, spot)
        if r["stars"] is None:
            return r
        return dict(r, stars=wired_rater(row, spot, r, spot_factor(spot, factors or {}, _slug), m))
    return _rescore


def rater_check(rows, spots, names, factors):
    """The merge gate: the wired rater against the preview's 'both', hour for hour, on every row
    that reproduces its published stars. Also the wired rater's own change against the
    published stars, by source, which must equal 'both'."""
    same = differ = 0
    examples, by_group = [], defaultdict(Counter)
    for row in rows:
        name, state = names.get(row["spot_id"], (None, None))
        spot = spots.get(name)
        if spot is None or row.get("stars") is None:
            continue
        rb = rescore(row, spot)
        if rb["stars"] is None or rb["stars"] != float(row["stars"]):
            continue
        # The wired rater carries the CURRENT cap (the 20 kt changes since run 34), so 'both'
        # is built with it here; the replays elsewhere read published rows with the previous.
        preview = rating_after(row, spot, rb, "both", factors, cap_fn=wind_star_cap)[0]
        wired = wired_rater(row, spot, rb, spot_factor(spot, factors or {}, _slug))
        by_group[group_of(row.get("swell_source") or "none")][round(wired - rb["stars"], 1)] += 1
        if wired == preview:
            same += 1
        else:
            differ += 1
            if len(examples) < 20:
                examples.append({"spot": name, "state": state, "valid_time": row["valid_time"],
                                 "published": rb["stars"], "preview": preview, "wired": wired})
    return {"hours": same + differ, "same": same, "different": differ, "examples": examples,
            "wired_delta_by_group": {g: dict(sorted(c.items())) for g, c in sorted(by_group.items())}}


def cal_rater_check(rows, spots, names, factors, m):
    """THE MERGE GATE for rating on the calibrated face: on every row that reproduces its
    published stars under the live rater, the wired rater (wired_rater with M) against the
    preview's cal-median variant (variant_stars), hour for hour. Must be 0 differences."""
    same = differ = 0
    examples = []
    for row in rows:
        name, state = names.get(row["spot_id"], (None, None))
        spot = spots.get(name)
        if spot is None or row.get("stars") is None:
            continue
        rb = rescore(row, spot)
        if rb["stars"] is None or live_stars(row, spot, rb, factors) != float(row["stars"]):
            continue
        preview = variant_stars(row, spot, rb, factors, "cal-median", m, cap_fn=wind_star_cap)
        wired = wired_rater(row, spot, rb, spot_factor(spot, factors or {}, _slug), m)
        if wired == preview:
            same += 1
        else:
            differ += 1
            if len(examples) < 20:
                examples.append({"spot": name, "state": state, "valid_time": row["valid_time"],
                                 "published": float(row["stars"]), "preview": preview,
                                 "wired": wired})
    return {"hours": same + differ, "same": same, "different": differ, "examples": examples}


def _print_cal_rater_check(c):
    print(f"\n=== Wired rater vs preview 'cal-median': {c['different']} differences in "
          f"{c['hours']} reproduced hours ({c['same']} equal) ===")
    for e in c["examples"]:
        print(f"  {e['spot']} ({e['state']}) {e['valid_time']}: published {e['published']}, "
              f"preview {e['preview']}, wired {e['wired']}")


def _print_rater_check(c):
    print(f"\n=== Wired rater vs preview 'both': {c['different']} differences in {c['hours']} "
          f"reproduced hours ({c['same']} equal) ===")
    for e in c["examples"]:
        print(f"  {e['spot']} ({e['state']}) {e['valid_time']}: published {e['published']}, "
              f"preview {e['preview']}, wired {e['wired']}")
    print("wired rater against the published stars, by source (delta: hours):")
    for g, d in c["wired_delta_by_group"].items():
        print(f"  {g}: {d}")


def node_position(spot):
    """Where the spot's NWPS node sits: its coordinates, and its distance (km) and bearing
    (degrees) from the spot, or None when the roster has no node."""
    nlat, nlng = spot.get("nwps_node_lat"), spot.get("nwps_node_lng")
    if nlat is None or nlng is None:
        return None
    return {"lat": nlat, "lng": nlng,
            "km": _haversine_km(spot["lat"], spot["lng"], nlat, nlng),
            "bearing": _bearing(spot["lat"], spot["lng"], nlat, nlng)}


def explain(row, spot, rules=tuple(RATING_RULES), factors=None):
    """Every factor of one published row, how the composite combines them, and the stars
    under each proposed rule. Pure: reads the row and the spot only."""
    rb = rescore(row, spot)
    wm, tm, cm = _mults(row)
    wd, ws, off = _num(row.get("wind_dir")), _num(row.get("wind_speed")), spot.get("offshore_wind_deg")
    out = {
        "valid_time": row["valid_time"], "source": row.get("swell_source"),
        "published_stars": _num(row.get("stars")),
        "face_ft": _num(row.get("face_ft")), "face_ft_raw": _num(row.get("face_ft_raw")),
        "dir_gain": _num(row.get("dir_gain")), "effective_size_ft": _num(row.get("effective_size_ft")),
        "swell_dp": _num(row.get("swell_dp")), "swell_tp": _num(row.get("swell_tp")),
        "wind_dir": wd, "wind_ms": ws,
        "wind_kt": None if ws is None else ws / KT_TO_MS,
        "wind_mph": None if ws is None else ws * 2.236936,
        "offshore_wind_deg": off,
        "wind_angle_off_offshore": None if wd is None or off is None else _angle_off(wd, off),
        "wind_class": None if wd is None or off is None else wind_class(wd, off),
        "wind_mult": wm, "tide_norm": _num(row.get("tide_norm")), "tide_mult": tm,
        "chop_ratio": _num(row.get("chop_ratio")), "chop_mult": cm,
        "period_quality": _num(row.get("period_quality")),
        "break_type": spot.get("break_type"), "bottom": spot.get("bottom"),
        "orientation_deg": spot.get("orientation_deg"),
        "optimal_swell_dir": spot.get("optimal_swell_dir"),
        "swell_window_arcs": spot.get("swell_window_arcs"),
        "nwps_node": node_position(spot) if spot.get("lat") is not None else None,
    }
    if rb["stars"] is None:
        out["replay"] = rb["why"]
        return out
    e = COMPOSITE_FACTOR_EXPONENTS
    terms = {"size_score": size_score(rb["eff"]), "wind": wm ** e["wind_mult"],
             "tide": tm ** e["tide_mult"], "chop": cm ** e["chop_mult"],
             "period": rb["pq"] ** e["period_quality"]}
    raw = 1.0
    for v in terms.values():
        raw *= v
    out.update(replay_eff_ft=rb["eff"], replay_tp=rb["tp"], replay_pq=rb["pq"],
               terms=terms, raw=raw, replay_stars=rb["stars"],
               reproduced=rb["stars"] == out["published_stars"],
               beach_size_score=beach_size_score(rb["eff"]),
               face_factor=spot_factor(spot, factors or {}, _slug),
               closeout_face_ft=closeout_face(spot, rb, factors),
               closeout_factor=closeout_factor(closeout_face(spot, rb, factors)),
               wind_cap=previous_wind_cap(wd, ws, off, rb["tp"]),
               proposed={r: rating_after(row, spot, rb, r, factors) for r in rules})
    return out


def _f(v, fmt="{:.2f}"):
    return "—" if v is None else fmt.format(v)


def _print_explain(name, x):
    print(f"\n--- {name} @ {x['valid_time']} [{x['source']}]  published {x['published_stars']} stars")
    print(f"  face {_f(x['face_ft'])} ft (raw {_f(x['face_ft_raw'])}), dir_gain {_f(x['dir_gain'], '{:.3f}')}, effective "
          f"{_f(x['effective_size_ft'])} ft; swell {_f(x['swell_dp'], '{:.0f}')}° "
          f"{_f(x['swell_tp'], '{:.1f}')} s")
    print(f"  wind {_f(x['wind_dir'], '{:.0f}')}° {_f(x['wind_ms'], '{:.1f}')} m/s = "
          f"{_f(x['wind_kt'], '{:.1f}')} kt = {_f(x['wind_mph'], '{:.1f}')} mph; offshore "
          f"{_f(x['offshore_wind_deg'], '{:.0f}')}°, {_f(x['wind_angle_off_offshore'], '{:.0f}')}° "
          f"off it: {x['wind_class']}; wind_mult {_f(x['wind_mult'], '{:.3f}')}")
    print(f"  tide_norm {_f(x['tide_norm'], '{:.3f}')} tide_mult {_f(x['tide_mult'], '{:.3f}')}; "
          f"chop_ratio {_f(x['chop_ratio'], '{:.3f}')} chop_mult {_f(x['chop_mult'], '{:.3f}')}; "
          f"period_quality {_f(x['period_quality'], '{:.3f}')}; {x['break_type']} / {x['bottom']}")
    n = x.get("nwps_node")
    print(f"  faces {_f(x['orientation_deg'], '{:.0f}')}°, optimal swell "
          f"{_f(x['optimal_swell_dir'], '{:.0f}')}°, window "
          + ", ".join(f"{a['min']}-{a['max']}" for a in x.get("swell_window_arcs") or [])
          + ("; NWPS node " + (f"{n['lat']:.5f}, {n['lng']:.5f}: {n['km']:.2f} km at "
                               f"{n['bearing']:.0f}° from the spot" if n else "none")))
    if "terms" not in x:
        print(f"  not replayable: {x['replay']}")
        return
    t = x["terms"]
    print(f"  composite = size_score({x['replay_eff_ft']:.2f} ft) {t['size_score']:.3f}"
          f" x wind^0.35 {t['wind']:.3f} x tide^0.15 {t['tide']:.3f} x chop^0.25 {t['chop']:.3f}"
          f" x period^0.25 {t['period']:.3f} (pq {x['replay_pq']:.3f} at {x['replay_tp']:.1f} s)"
          f" = {x['raw']:.3f} -> {x['replay_stars']} stars "
          f"({'reproduces' if x['reproduced'] else 'DOES NOT reproduce'} the published value)")
    print(f"  ceiling reads {x['closeout_face_ft']:.2f} ft (MOP factor {x['face_factor']}), "
          f"keeps {x['closeout_factor']:.3f} of the size credit")
    print(f"  proposed: wind cap {x['wind_cap']}, beach size score {x['beach_size_score']:.3f}; "
          + "; ".join(f"{r} {s} ({c or 'no change'})" for r, (s, c) in x["proposed"].items()))


def _print_calibration_diff(d):
    print(f"ceiling at the calibrated face against the raw face ({d['rule']}): {d['hours']} hours "
          f"differ, {d['ups']} up, at {len(d['spots'])} spots")
    for h in d["changes"]:
        print(f"  {h['spot']} ({h['state']}) {h['valid_time']}: effective {h['eff_ft']} ft / "
              f"factor {h['factor']} = {h['calibrated_ft']} ft; published {h['stars_published']}, "
              f"raw ceiling {h['stars_raw_ceiling']} -> calibrated {h['stars_calibrated_ceiling']}")


def _print_rating(rep, lb, since):
    print(f"\n=== rule: {rep['rule']} — published window from {since}: {rep['rows']} rows ===")
    for k, v in rep["replay"].items():
        print(f"  {k}: {v}")
    for k, v in rep["unreplayable"].items():
        print(f"  not replayable — {k}: {v}")
    print(f"compared (reproduced rows): {rep['compared']}")
    print(f"changed spot-hours: {rep['changed_spot_hours']}   changed spots: {rep['changed_spots']}"
          f"   ups: {rep['ups']}   downs: {rep['downs']}")
    print(f"change by cause (hours): {rep['change_by_cause']}")
    print(f"change by wind (hours): {rep['change_by_wind']}")
    print("hours the beach ceiling moved, by the source of break type and bottom: "
          f"{rep['ceiling_hours_by_provenance']}")
    unv = rep["ceiling_unverified_spots"]
    print(f"spots the ceiling moved whose break type or bottom is unverified: {len(unv)}")
    for u in unv:
        print(f"  {u['spot']} ({u['state']}): {u['break_type']} [{u['break_type_source']}] / "
              f"{u['bottom']} [{u['bottom_source']}]; {u['hours']} h, largest drop "
              f"{u['largest_drop']}, largest effective face {u['largest_eff_ft']} ft")
    print("star change by source (delta: hours):")
    for g, c in rep["delta_by_group"].items():
        print(f"  {g}: {c}")
    print("star change by state (delta: hours):")
    for s, c in rep["delta_by_state"].items():
        print(f"  {s}: {c}")
    print("20 most-changed spots (changed hours; largest drop):")
    for t in rep["top20"]:
        e = t["example"]
        print(f"  {t['spot']} ({e['state']}): {t['changed_hours']} h; {e['valid_time']} [{e['group']}] "
              f"{e['stars_before']}->{e['stars_after']} ({e['cause']}; wind {e['wind']} "
              f"{e['wind_kt']} kt; eff {e['eff_ft']} ft; {e['tp']} s)")
    print("homepage 'Best conditions right now', before:")
    for i, r in enumerate(lb["before"], 1):
        print(f"  {i}. {r['spot']} ({r['state']}) {r['stars']}  [{r['valid_time']}]")
    print("after:")
    for i, r in enumerate(lb["after"], 1):
        print(f"  {i}. {r['spot']} ({r['state']}) {r['stars']}"
              f"{'' if r['replayed'] else '  (not replayed: published stars)'}")
    print(f"drop out: {[(d['spot'], d['stars_before'], d['stars_after']) for d in lb['drop_out']]}")
    print(f"come in: {[(d['spot'], d['stars']) for d in lb['come_in']]}")


# --------------------------------------------------------------------------- #
# --variants: against the LIVE rater (the cap and ceiling of #266)              #
# --------------------------------------------------------------------------- #
# Since #266 the published stars carry the wind cap and the beach-break ceiling, so the
# BEFORE replay is the live rater: rescore, then the two rules exactly as the raters apply
# them (interpret.rule_keywords with the spot's face factor). A variant changes one input and
# keeps both rules.
#
#   cal-median    stars on the calibrated face, on the yardstick of the median factor M: a
#                 spot with a MOP factor F is sized on effective x M / F; every other spot
#                 is unchanged. Same as dividing every spot by its own factor (or M) and
#                 sliding the size curve up by M, so the curve keeps its tuning.
#   cal-all       stars on the calibrated face, size curve unchanged: F where the spot has
#                 one, M everywhere else, so every rating moves.
#   swell-height  NWPS rows sized on the node's SWELL height (shts) instead of its total
#                 (swh), as rate_spot's own NWPS path already does; WW3 and MOP rows unchanged.
#
# A MOP row's face is MOP's own height, the reference the factors were measured against, so it
# counts as factor 1.0 (cal-median sizes it at x M, cal-all leaves it). The ceiling reads what
# it reads live in every variant: the calibrated face where the spot has a factor.
VARIANTS = ("cal-median", "cal-all", "swell-height")


def median_factor(factors):
    """M: the median MOP face factor over the factors file (1.5907 in the file of 2026-10-06)."""
    vals = sorted(r["factor"] for r in (factors or {}).values())
    return median(vals) if vals else None


def live_stars(row, spot, rb, factors):
    """The stars the live rater gives a replayed row: the preview's own 'both' rule."""
    return rating_after(row, spot, rb, "both", factors)[0]


def variant_scale(row, spot, factors, variant, m):
    """The multiplier a variant puts on the effective face before size_score, or None when the
    row cannot be read for it."""
    f = spot_factor(spot, factors or {}, _slug)
    if row.get("swell_source") in MOP_KINDS:
        f = 1.0
    if variant == "cal-median":
        return 1.0 if f is None else m / f
    if variant == "cal-all":
        return 1.0 / (f if f is not None else m)
    if variant == "swell-height":
        if row.get("swell_source") not in NWPS_KINDS:
            return 1.0
        got = _nwps_inputs(row, spot)
        shts = _num(row.get("swell_hs"))
        if got is None or shts is None or not got[3]:
            return None
        return shts / got[3]
    raise ValueError(variant)


def variant_stars(row, spot, rb, factors, variant, m, cap_fn=None):
    """A replayed row under *variant*, with the ceiling and the cap *cap_fn* (default
    previous_wind_cap, the cap the published rows carry; cal_rater_check passes
    interpret.wind_star_cap, the wired rater's)."""
    scale = variant_scale(row, spot, factors, variant, m)
    if scale is None:
        return None
    wm, tm, cm = _mults(row)
    f = spot_factor(spot, factors or {}, _slug)
    wd, ws = _num(row.get("wind_dir")), _num(row.get("wind_speed"))
    # The ceiling reads the calibrated face, as live. swell-height changes the face itself,
    # so its ceiling reads the swell face (calibrated where the spot has a factor).
    ceiling_eff = rb["eff"] * scale if variant == "swell-height" else rb["eff"]
    rules = rule_keywords(spot, wd, ws, rb["tp"], ceiling_eff, f)
    rules["star_cap"] = (cap_fn or previous_wind_cap)(wd, ws, spot.get("offshore_wind_deg"),
                                                      rb["tp"])
    return composite_stars(rb["eff"] * scale, wm, tm, cm, rb["pq"], **rules)


def variant_compare(rows, spots, names, factors, variant, m, n=10):
    """Every row that reproduces its published stars under the live rater, before and after
    *variant*: by source and state, the most-changed spots, the homepage list, and what the
    calibrated spots did."""
    replay, unreplayable = Counter(), Counter()
    by_group, by_state, changed = defaultdict(Counter), defaultdict(Counter), []
    first, cal = {}, Counter()
    for row in rows:
        name, state = names.get(row["spot_id"], (None, None))
        spot = spots.get(name)
        grp = group_of(row.get("swell_source") or "none")
        if spot is None or row.get("stars") is None:
            unreplayable[f"{grp}: spot not in the spots file or no published stars"] += 1
            continue
        rb = rescore(row, spot)
        if rb["stars"] is None:
            unreplayable[f"{grp}: {rb['why']}"] += 1
            continue
        live = live_stars(row, spot, rb, factors)
        ok = live == float(row["stars"])
        replay[(grp, ok)] += 1
        after = variant_stars(row, spot, rb, factors, variant, m) if ok else None
        if row["spot_id"] not in first:
            first[row["spot_id"]] = (float(row["stars"]), after, row["valid_time"])
        if not ok:
            continue
        if after is None:
            unreplayable[f"{grp} (after): no swell height on the row"] += 1
            continue
        delta = round(after - live, 1)
        by_group[grp][delta] += 1
        by_state[state][delta] += 1
        if spot_factor(spot, factors or {}, _slug) is not None:
            cal["calibrated hours"] += 1
            cal["calibrated hours up" if delta > 0 else
                "calibrated hours down" if delta < 0 else "calibrated hours same"] += 1
        if delta:
            changed.append({"spot": name, "state": state, "valid_time": row["valid_time"],
                            "group": grp, "stars_before": live, "stars_after": after,
                            "delta": delta, "eff_ft": round(rb["eff"], 2)})
    per_spot = defaultdict(list)
    for c in changed:
        per_spot[c["spot"]].append(c)
    top = sorted(per_spot.items(), key=lambda kv: (-len(kv[1]), kv[0]))[:20]
    before = sorted(((v[0], sid) for sid, v in first.items()), key=lambda r: (-r[0], r[1]))
    after = sorted(((v[1] if v[1] is not None else v[0], sid) for sid, v in first.items()),
                   key=lambda r: (-r[0], r[1]))
    top_b, top_a = before[:n], after[:n]
    nm = lambda sid: names.get(sid, (None, None))
    a_ids, b_ids = {sid for _, sid in top_a}, {sid for _, sid in top_b}
    new = {sid: st for st, sid in after}
    return {
        "variant": variant, "median_factor": m, "rows": len(rows),
        "replay": {f"{g} {'reproduced' if ok else 'NOT reproduced'}": k
                   for (g, ok), k in sorted(replay.items())},
        "unreplayable": dict(sorted(unreplayable.items())),
        "compared": sum(sum(c.values()) for c in by_group.values()),
        "changed_spot_hours": len(changed), "changed_spots": len(per_spot),
        "ups": sum(c["delta"] > 0 for c in changed),
        "downs": sum(c["delta"] < 0 for c in changed),
        "calibrated": dict(sorted(cal.items())),
        "delta_by_group": {g: dict(sorted(c.items())) for g, c in sorted(by_group.items())},
        "delta_by_state": {s_: dict(sorted(c.items()))
                           for s_, c in sorted(by_state.items(), key=lambda kv: str(kv[0]))},
        "top20": [{"spot": sp, "changed_hours": len(cs),
                   "example": max(cs, key=lambda c: abs(c["delta"]))} for sp, cs in top],
        "leaderboard": {
            "before": [{"spot": nm(sid)[0], "state": nm(sid)[1], "stars": st} for st, sid in top_b],
            "after": [{"spot": nm(sid)[0], "state": nm(sid)[1], "stars": st} for st, sid in top_a],
            "drop_out": [{"spot": nm(sid)[0], "stars_before": st, "stars_after": new[sid]}
                         for st, sid in top_b if sid not in a_ids],
            "come_in": [{"spot": nm(sid)[0], "stars": st} for st, sid in top_a if sid not in b_ids],
        },
    }


def _print_variant(rep, since):
    print(f"\n=== variant: {rep['variant']} (median factor {rep['median_factor']}) — window from "
          f"{since}: {rep['rows']} rows; before = the live rater ===")
    for k, v in rep["replay"].items():
        print(f"  {k}: {v}")
    for k, v in rep["unreplayable"].items():
        print(f"  not replayable — {k}: {v}")
    print(f"compared: {rep['compared']}   changed spot-hours: {rep['changed_spot_hours']}   "
          f"changed spots: {rep['changed_spots']}   ups: {rep['ups']}   downs: {rep['downs']}")
    print(f"at spots with a MOP factor: {rep['calibrated']}")
    print("star change by source (delta: hours):")
    for g, c in rep["delta_by_group"].items():
        print(f"  {g}: {c}")
    print("star change by state (delta: hours):")
    for s_, c in rep["delta_by_state"].items():
        print(f"  {s_}: {c}")
    print("20 most-changed spots (changed hours; largest change):")
    for t in rep["top20"]:
        e = t["example"]
        print(f"  {t['spot']} ({e['state']}): {t['changed_hours']} h; {e['valid_time']} [{e['group']}] "
              f"{e['stars_before']}->{e['stars_after']} (effective {e['eff_ft']} ft)")
    lb = rep["leaderboard"]
    print("homepage 'Best conditions right now', before (published):")
    for i, r in enumerate(lb["before"], 1):
        print(f"  {i}. {r['spot']} ({r['state']}) {r['stars']}")
    print("after:")
    for i, r in enumerate(lb["after"], 1):
        print(f"  {i}. {r['spot']} ({r['state']}) {r['stars']}")
    print(f"drop out: {[(d['spot'], d['stars_before'], d['stars_after']) for d in lb['drop_out']]}")
    print(f"come in: {[(d['spot'], d['stars']) for d in lb['come_in']]}")


def live_explain(row, spot, factors, m, variants=VARIANTS):
    """The live rater's view of one row, for --explain: its cap and the face its ceiling reads,
    the period the allowance used, the WW3 partitions and the NWPS node's total and swell
    heights, and the stars under each variant. None when the row cannot be replayed."""
    rb = rescore(row, spot)
    if rb["stars"] is None:
        return None
    f = spot_factor(spot, factors or {}, _slug)
    rules = rule_keywords(spot, _num(row.get("wind_dir")), _num(row.get("wind_speed")),
                          rb["tp"], rb["eff"], f)
    live = live_stars(row, spot, rb, factors)
    got = _nwps_inputs(row, spot) if row.get("swell_source") in NWPS_KINDS else None
    return {"star_cap": previous_wind_cap(_num(row.get("wind_dir")), _num(row.get("wind_speed")),
                                          spot.get("offshore_wind_deg"), rb["tp"]), "closeout_face_ft": rules["closeout_face_ft"],
            "stars": live, "reproduced": live == _num(row.get("stars")), "period_s": rb["tp"],
            "partitions": {p: tuple(_num(row.get(f"{p}_{k}")) for k in ("hs", "tp", "dp"))
                           for p in ("swell_1", "swell_2", "swell_3", "wind_wave")},
            "swh_m": got[3] if got else None, "shts_m": _num(row.get("swell_hs")),
            "variants": {v: variant_stars(row, spot, rb, factors, v, m) for v in variants}}


def _print_live_explain(name, x):
    """The live breakdown --variants adds to --explain."""
    lv = x.get("live")
    if not lv:
        return
    print(f"  live: cap {lv['star_cap']}, ceiling reads {_f(lv['closeout_face_ft'])} ft; live stars "
          f"{lv['stars']} ({'reproduces' if lv['reproduced'] else 'DOES NOT reproduce'} the "
          f"published value); allowance read at {_f(lv['period_s'], '{:.1f}')} s")
    parts = "; ".join(f"{p} {_f(v[0])} m {_f(v[1], '{:.1f}')} s {_f(v[2], '{:.0f}')}°"
                      for p, v in lv["partitions"].items() if v[0] is not None)
    print(f"  WW3 partitions: {parts or 'none'}; NWPS node total swh {_f(lv['swh_m'])} m, swell "
          f"shts {_f(lv['shts_m'])} m")
    print("  variants: " + "; ".join(f"{k} {v}" for k, v in lv["variants"].items()))


# --------------------------------------------------------------------------- #
# --wind: the 20 kt changes to the strong-wind cap, against the published rater #
# --------------------------------------------------------------------------- #
# WIRED after rating-preview run 34: interpret.wind_star_cap is now 'wind-both'. The preview
# keeps its own copy of the rule (proposed_wind_cap) and of the cap every row published before
# it carries (previous_wind_cap), so the merge gate (wind_rater_check) compares the wired rater
# with an independent build, and the replays still reproduce the published window.
#
# Evidence of 2026-10-21. Jennettes Pier: 26 mph (22.6 kt) north wind, cross-shore, at 12 s
# reads 22.6 - 4 = 18.6 kt on the ladder and is capped at 2.5; Surfline "Very Poor". Ocean City
# NJ: 4.5 stars at 8-10 ft in a 25 mph NNE offshore wind, where offshore is uncapped below
# 25 kt; Surfline "Fair" (about 3), the forecaster "solid but unruly, target protected spots".
#
#   no-allowance-20  above 20 kt MEASURED, the period allowance stops: cross-shore and onshore
#                    read the measured speed, so anything over 20 kt is capped at 1.5
#   offshore-20      offshore above 20 kt measured is capped at 3.0 (above 25 kt stays 2.0)
#   wind-both        the two together
#
# THE BASELINE IS THE PUBLISHED RATER, which since #267 sizes a calibrated spot on face x M / F
# (the cal-median variant). A row published before that rater ran reproduces only under the
# one before it (rescore, then 'both'); each row is replayed with whichever rater reproduces
# its published stars, the counts of each are reported, and the change is applied on that
# rater. A row neither reproduces is not compared.
WIND_RULES = {
    # (no allowance above WIND_NO_ALLOWANCE_ABOVE_KT, offshore cap above WIND_OFFSHORE_CAP_KT)
    "no-allowance-20": (True, False),
    "offshore-20": (False, True),
    "wind-both": (True, True),
}
WIND_NO_ALLOWANCE_ABOVE_KT = 20.0
WIND_OFFSHORE_CAP_KT = 20.0
WIND_OFFSHORE_CAP = 3.0


def proposed_wind_cap(wind_dir, wind_speed_ms, offshore_wind_deg, period_s, rule):
    """The previous cap with *rule*'s changes (WIND_RULES); 5.0 is no cap."""
    return _ladder_cap(wind_dir, wind_speed_ms, offshore_wind_deg, period_s, *WIND_RULES[rule])


def previous_wind_cap(wind_dir, wind_speed_ms, offshore_wind_deg, period_s):
    """The cap every row published before the 20 kt changes carries (#266 to run 34): the
    period allowance up to 25 kt measured, offshore uncapped up to 25 kt."""
    return _ladder_cap(wind_dir, wind_speed_ms, offshore_wind_deg, period_s, False, False)


def _ladder_cap(wind_dir, wind_speed_ms, offshore_wind_deg, period_s, no_allowance, offshore_cap):
    """The wind cap built here, independently of interpret.wind_star_cap, with or without each
    20 kt change."""
    if wind_dir is None or wind_speed_ms is None or offshore_wind_deg is None:
        return 5.0
    cls = wind_class(wind_dir, offshore_wind_deg)
    kt = wind_speed_ms / KT_TO_MS
    if kt > WIND_CAP_UNSURFABLE_KT:
        return WIND_CAP_UNSURFABLE_OFFSHORE if cls == "offshore" else WIND_CAP_UNSURFABLE
    if cls == "offshore":
        return WIND_OFFSHORE_CAP if offshore_cap and kt > WIND_OFFSHORE_CAP_KT else 5.0
    if no_allowance and kt > WIND_NO_ALLOWANCE_ABOVE_KT:
        tol = 0.0
    else:
        tol = max(0.0, (period_s or 0.0) - WIND_CAP_PERIOD_BASE_S)
    cap = 5.0
    for above, c in (WIND_CAP_ONSHORE if cls == "onshore" else WIND_CAP_CROSS):
        if kt - tol > above:
            cap = c
    return cap


def _wind_stars(row, spot, rb, factors, scale, cap):
    """The published rater on a replayed row, sized at eff x *scale*, with the wind cap *cap*
    (None: previous_wind_cap, the published cap). Mirrors variant_stars' cal-median arm."""
    wm, tm, cm = _mults(row)
    f = spot_factor(spot, factors or {}, _slug)
    rules = rule_keywords(spot, _num(row.get("wind_dir")), _num(row.get("wind_speed")),
                          rb["tp"], rb["eff"], f)
    rules["star_cap"] = cap if cap is not None else previous_wind_cap(
        _num(row.get("wind_dir")), _num(row.get("wind_speed")), spot.get("offshore_wind_deg"),
        rb["tp"])
    return composite_stars(rb["eff"] * scale, wm, tm, cm, rb["pq"], **rules)


def wind_baseline(row, spot, rb, factors, m):
    """(rater, scale, stars) for the rater that reproduces *row*'s published stars: the live
    cal-median rater first, then the one before #267; None when neither does."""
    published = _num(row.get("stars"))
    scale = variant_scale(row, spot, factors, "cal-median", m)
    live = _wind_stars(row, spot, rb, factors, scale, None)
    if live == published:
        return "cal-median", scale, live
    before = live_stars(row, spot, rb, factors)
    if before == published:
        return "before #267", 1.0, before
    return None


def wind_stars(row, spot, rb, factors, rule, m):
    """(baseline stars, stars under *rule*, rater) for a replayed row; None when no rater
    reproduces it."""
    base = wind_baseline(row, spot, rb, factors, m)
    if base is None:
        return None
    rater, scale, live = base
    cap = proposed_wind_cap(_num(row.get("wind_dir")), _num(row.get("wind_speed")),
                            spot.get("offshore_wind_deg"), rb["tp"], rule)
    return live, _wind_stars(row, spot, rb, factors, scale, cap), rater


def _at_or_after(valid_time, board_from):
    return board_from is None or (datetime.fromisoformat(str(valid_time).replace("Z", "+00:00"))
                                  >= datetime.fromisoformat(board_from.replace("Z", "+00:00")))


def wind_compare(rows, spots, names, factors, rule, m, n=10, board_from=None, focus=()):
    """Every row a rater reproduces, before and after *rule*: by source, state and wind band,
    the most-changed spots and the homepage list.

    The homepage list reads each spot's first row at or after *board_from* (default: the first
    in the window), so the window can reach back to the evidence while the list stays current.
    *focus* names spots whose every compared hour is listed with its wind and stars."""
    replay, unreplayable, raters = Counter(), Counter(), Counter()
    by_group, by_state, by_wind, changed = defaultdict(Counter), defaultdict(Counter), Counter(), []
    first = {}
    focused = {f: {"compared": 0, "changed": []} for f in focus}
    for row in rows:
        name, state = names.get(row["spot_id"], (None, None))
        spot = spots.get(name)
        grp = group_of(row.get("swell_source") or "none")
        if spot is None or row.get("stars") is None:
            unreplayable[f"{grp}: spot not in the spots file or no published stars"] += 1
            continue
        rb = rescore(row, spot)
        if rb["stars"] is None:
            unreplayable[f"{grp}: {rb['why']}"] += 1
            continue
        got = wind_stars(row, spot, rb, factors, rule, m)
        replay[(grp, got is not None)] += 1
        if row["spot_id"] not in first and _at_or_after(row["valid_time"], board_from):
            first[row["spot_id"]] = (float(row["stars"]), got[1] if got else None)
        if got is None:
            continue
        live, after, rater = got
        raters[rater] += 1
        delta = round(after - live, 1)
        by_group[grp][delta] += 1
        by_state[state][delta] += 1
        if name in focused:
            focused[name]["compared"] += 1
        if delta:
            cls, kt = _wind(row, spot)
            by_wind[f"{cls or 'no wind'} {_kt_band(kt)}"] += 1
            c = {"spot": name, "state": state, "valid_time": row["valid_time"],
                 "group": grp, "stars_before": live, "stars_after": after,
                 "delta": delta, "wind": cls, "wind_kt": None if kt is None else round(kt, 1),
                 "tp": rb["tp"], "eff_ft": round(rb["eff"], 2)}
            changed.append(c)
            if name in focused:
                focused[name]["changed"].append(c)
    per_spot = defaultdict(list)
    for c in changed:
        per_spot[c["spot"]].append(c)
    top = sorted(per_spot.items(), key=lambda kv: (-len(kv[1]), kv[0]))[:20]
    before = sorted(((v[0], sid) for sid, v in first.items()), key=lambda r: (-r[0], r[1]))
    after = sorted(((v[1] if v[1] is not None else v[0], sid) for sid, v in first.items()),
                   key=lambda r: (-r[0], r[1]))
    top_b, top_a = before[:n], after[:n]
    nm = lambda sid: names.get(sid, (None, None))
    a_ids, b_ids = {sid for _, sid in top_a}, {sid for _, sid in top_b}
    new = {sid: st for st, sid in after}
    return {
        "rule": rule, "median_factor": m, "rows": len(rows),
        "replay": {f"{g} {'reproduced' if ok else 'NOT reproduced'}": k
                   for (g, ok), k in sorted(replay.items())},
        "reproduced_by": dict(sorted(raters.items())),
        "unreplayable": dict(sorted(unreplayable.items())),
        "compared": sum(sum(c.values()) for c in by_group.values()),
        "changed_spot_hours": len(changed), "changed_spots": len(per_spot),
        "ups": sum(c["delta"] > 0 for c in changed),
        "downs": sum(c["delta"] < 0 for c in changed),
        "delta_by_group": {g: dict(sorted(c.items())) for g, c in sorted(by_group.items())},
        "delta_by_state": {s_: dict(sorted(c.items()))
                           for s_, c in sorted(by_state.items(), key=lambda kv: str(kv[0]))},
        "changed_by_wind": dict(sorted(by_wind.items())),
        "focus": focused,
        "top20": [{"spot": sp, "changed_hours": len(cs),
                   "example": max(cs, key=lambda c: abs(c["delta"]))} for sp, cs in top],
        "leaderboard": {
            "before": [{"spot": nm(sid)[0], "state": nm(sid)[1], "stars": st} for st, sid in top_b],
            "after": [{"spot": nm(sid)[0], "state": nm(sid)[1], "stars": st} for st, sid in top_a],
            "drop_out": [{"spot": nm(sid)[0], "stars_before": st, "stars_after": new[sid]}
                         for st, sid in top_b if sid not in a_ids],
            "come_in": [{"spot": nm(sid)[0], "stars": st} for st, sid in top_a if sid not in b_ids],
        },
    }


def _print_wind(rep, since):
    print(f"\n=== wind: {rep['rule']} — window from {since}: {rep['rows']} rows; before = the "
          f"live rater (median factor {rep['median_factor']}) ===")
    for k, v in rep["replay"].items():
        print(f"  {k}: {v}")
    print(f"  reproduced by: {rep['reproduced_by']}")
    for k, v in rep["unreplayable"].items():
        print(f"  not replayable — {k}: {v}")
    print(f"compared: {rep['compared']}   changed spot-hours: {rep['changed_spot_hours']}   "
          f"changed spots: {rep['changed_spots']}   ups: {rep['ups']}   downs: {rep['downs']}")
    print("star change by source (delta: hours):")
    for g, c in rep["delta_by_group"].items():
        print(f"  {g}: {c}")
    print("star change by state (delta: hours):")
    for s_, c in rep["delta_by_state"].items():
        print(f"  {s_}: {c}")
    print(f"changed hours by wind (class, measured kt): {rep['changed_by_wind']}")
    print("20 most-changed spots (changed hours; largest change):")
    for t in rep["top20"]:
        e = t["example"]
        print(f"  {t['spot']} ({e['state']}): {t['changed_hours']} h; {e['valid_time']} [{e['group']}] "
              f"{e['stars_before']}->{e['stars_after']} ({e['wind']} {e['wind_kt']} kt, "
              f"{_f(e['tp'], '{:.1f}')} s, effective {e['eff_ft']} ft)")
    lb = rep["leaderboard"]
    print("homepage 'Best conditions right now', before (published):")
    for i, r in enumerate(lb["before"], 1):
        print(f"  {i}. {r['spot']} ({r['state']}) {r['stars']}")
    print("after:")
    for i, r in enumerate(lb["after"], 1):
        print(f"  {i}. {r['spot']} ({r['state']}) {r['stars']}")
    print(f"drop out: {[(d['spot'], d['stars_before'], d['stars_after']) for d in lb['drop_out']]}")
    print(f"come in: {[(d['spot'], d['stars']) for d in lb['come_in']]}")
    for name, f in rep["focus"].items():
        print(f"{name}: {len(f['changed'])} of {f['compared']} compared hours change")
        for c in f["changed"][:48]:
            print(f"  {c['valid_time']} {c['wind']} {c['wind_kt']} kt, {_f(c['tp'], '{:.1f}')} s, "
                  f"effective {c['eff_ft']} ft: {c['stars_before']} -> {c['stars_after']}")
        if len(f["changed"]) > 48:
            print(f"  ... and {len(f['changed']) - 48} more (in the JSON)")


def wind_explain(row, spot, factors, m, rules=tuple(WIND_RULES)):
    """One row's wind under the live cap and each proposed rule, for --explain: class,
    measured knots, period, the allowance, the caps and the stars. None when no rater
    reproduces the row."""
    rb = rescore(row, spot)
    if rb["stars"] is None:
        return None
    base = wind_baseline(row, spot, rb, factors, m)
    if base is None:
        return None
    wd, ws, off = _num(row.get("wind_dir")), _num(row.get("wind_speed")), spot.get("offshore_wind_deg")
    cls, kt = _wind(row, spot)
    out = {"rater": base[0], "stars": base[2], "wind": cls,
           "wind_kt": None if kt is None else round(kt, 2), "period_s": rb["tp"],
           "allowance_kt": max(0.0, (rb["tp"] or 0.0) - WIND_CAP_PERIOD_BASE_S),
           "published_cap": previous_wind_cap(wd, ws, off, rb["tp"]),
           "wired_cap": wind_star_cap(wd, ws, off, rb["tp"]), "rules": {}}
    for r in rules:
        _, after, _ = wind_stars(row, spot, rb, factors, r, m)
        out["rules"][r] = {"cap": proposed_wind_cap(wd, ws, off, rb["tp"], r), "stars": after}
    return out


def _print_wind_explain(name, x):
    w = x.get("wind")
    if w is None:
        print(f"\n--- {name}: the soonest row does not reproduce under either rater")
        return
    print(f"\n--- {name} @ {x['valid_time']}: {w['stars']} stars ({w['rater']} rater); "
          f"{w['wind']} {_f(w['wind_kt'], '{:.1f}')} kt measured, {_f(w['period_s'], '{:.1f}')} s "
          f"(allowance {w['allowance_kt']:.1f} kt); published cap {w['published_cap']}, wired "
          f"cap {w['wired_cap']}")
    print("  " + "; ".join(f"{r}: cap {v['cap']} -> {v['stars']} stars" for r, v in w["rules"].items()))


def wind_rater_check(rows, spots, names, factors, m):
    """THE MERGE GATE for the 20 kt changes: on every row the published cal-median rater
    reproduces, the wired rater (wired_rater with M, interpret's new cap) against the
    preview's wind-both (proposed_wind_cap, built here), hour for hour. Must be 0 differences.
    Rows reproduced only by the rater before #267 are counted and skipped: the wired rater
    sizes calibrated spots on the cal-median scale, which those rows were not published on."""
    same = differ = skipped = 0
    examples, by_group = [], defaultdict(Counter)
    for row in rows:
        name, state = names.get(row["spot_id"], (None, None))
        spot = spots.get(name)
        if spot is None or row.get("stars") is None:
            continue
        rb = rescore(row, spot)
        if rb["stars"] is None:
            continue
        got = wind_stars(row, spot, rb, factors, "wind-both", m)
        if got is None:
            continue
        live, preview, rater = got
        if rater != "cal-median":
            skipped += 1
            continue
        wired = wired_rater(row, spot, rb, spot_factor(spot, factors or {}, _slug), m)
        by_group[group_of(row.get("swell_source") or "none")][round(wired - live, 1)] += 1
        if wired == preview:
            same += 1
        else:
            differ += 1
            if len(examples) < 20:
                examples.append({"spot": name, "state": state, "valid_time": row["valid_time"],
                                 "published": live, "preview": preview, "wired": wired})
    return {"hours": same + differ, "same": same, "different": differ,
            "skipped_before_267": skipped, "examples": examples,
            "wired_delta_by_group": {g: dict(sorted(c.items())) for g, c in sorted(by_group.items())}}


def _print_wind_rater_check(c):
    print(f"\n=== merge gate: wired rater vs preview wind-both, hour for hour ===\n"
          f"hours {c['hours']}: same {c['same']}, DIFFERENT {c['different']} (must be 0); "
          f"skipped (published before #267) {c['skipped_before_267']}")
    print(f"wired rater against the published stars, by source: {c['wired_delta_by_group']}")
    for e in c["examples"]:
        print(f"  {e['spot']} ({e['state']}) {e['valid_time']}: published {e['published']} "
              f"preview {e['preview']} wired {e['wired']}")


# --------------------------------------------------------------------------- #
# --onshore: an onshore cap rung at the "Blown out" label's threshold           #
# --------------------------------------------------------------------------- #
# The Conditions tile reads "Blown out" from 120 deg off the offshore bearing or more at
# 6 m/s or more (frontend/lib/ratings.ts classifySurface); the onshore cap's first rung is
# over 13 kt. Indialantic showed "Blown out" at 2.5 stars in 14 mph (12.2 kt) onshore. Each
# rule puts a first onshore rung at the label's threshold, 6 m/s = 11.663 kt, read with the
# period allowance as today, and keeps the existing onshore rungs below that cap:
#
#   blown-2.5   from 6 m/s 2.5; over 15 kt 2.0, over 20 kt 1.5 (the over-13 3.0 rung is above
#               2.5, so it no longer binds)
#   blown-3.0   the existing first rung (3.0) moved down from over 13 kt to 6 m/s
#   blown-2.5-measured   blown-2.5 with the 6 m/s rung read at the MEASURED speed (no period
#               allowance); the rungs over 15 and 20 kt keep the allowance
#
# Two "Blown out" labels are counted beside each rule (display only, the rater never reads
# them): LABELS["6ms"], today's (120 off or more at 6 m/s or more), and LABELS["15kt"]
# (the same direction at 15 kt or more measured; below it, over 2.5 m/s, the tile reads
# "Choppy").
#
# Baseline: the rater the window was published with, i.e. the wired rater with the cap as it
# stood before blown-2.5-measured was wired (published_cap, built here: #275's cap); it must
# reproduce the published stars. A rule is applied by putting its cap in place of
# interpret.wind_star_cap for the replay, so every rater path (rate_spot, NWPS, MOP), which all
# take the cap through interpret.rule_keywords, reads it.
#
# WIRED 2026-10-23: interpret.wind_star_cap is now blown-2.5-measured (WIND_CAP_BLOWN_OUT_MS).
# THE MERGE GATE (onshore_rater_check): the wired rater against this preview's
# blown-2.5-measured, built here independently, hour for hour; must be 0 differences.
BLOWN_OUT_MS = 6.0
# rule: (the first onshore rung's cap, whether that rung reads the measured speed)
ONSHORE_RULES = {"blown-2.5": (2.5, False), "blown-3.0": (3.0, False),
                 "blown-2.5-measured": (2.5, True)}
# label: the measured speed (m/s) "Blown out" starts at, 120 off the offshore bearing or more
LABELS = {"6ms": BLOWN_OUT_MS, "15kt": 15.0 * KT_TO_MS}


def blown_out(wind_dir, wind_speed_ms, offshore_wind_deg, label="6ms"):
    """The Conditions tile's "Blown out" under *label* (LABELS): 120 off the offshore
    bearing or more (120 itself is onshore, as in the cap) at the label's measured speed or more (classifySurface: under 2.5 m/s it
    reads clean whatever the direction; between, onshore reads "Choppy")."""
    if wind_dir is None or wind_speed_ms is None or offshore_wind_deg is None:
        return False
    return (_angle_off(wind_dir, offshore_wind_deg) >= 120.0
            and wind_speed_ms >= LABELS[label])


def _surface(wind_dir, wind_speed_ms, offshore_wind_deg):
    """classifySurface below "Blown out": unknown, clean (under 2.5 m/s, or up to 60 off),
    mixed (under 120 off), else choppy."""
    if wind_dir is None or wind_speed_ms is None or offshore_wind_deg is None:
        return "unknown"
    if wind_speed_ms < 2.5:
        return "Clean"
    off = _angle_off(wind_dir, offshore_wind_deg)
    return "Clean" if off <= 60.0 else "Mixed" if off < 120.0 else "Choppy"


def published_cap(wind_dir, wind_speed_ms, offshore_wind_deg, period_s):
    """The cap the rows published before blown-2.5-measured carry (#275), built here: under
    90 deg off the offshore rungs (over 25 kt 2.0, over 20 kt 3.0, else none); from 90 deg the
    #270 ladder (proposed_wind_cap 'wind-both': 90-120 cross-shore, 120 and over onshore)."""
    if wind_dir is None or wind_speed_ms is None or offshore_wind_deg is None:
        return 5.0
    if _angle_off(wind_dir, offshore_wind_deg) < 90.0:
        kt = wind_speed_ms / KT_TO_MS
        if kt > WIND_CAP_UNSURFABLE_KT:
            return WIND_CAP_UNSURFABLE_OFFSHORE
        return WIND_OFFSHORE_CAP if kt > WIND_OFFSHORE_CAP_KT else 5.0
    return proposed_wind_cap(wind_dir, wind_speed_ms, offshore_wind_deg, period_s, "wind-both")


def onshore_rung_cap(wind_dir, wind_speed_ms, offshore_wind_deg, period_s, rule):
    """The published cap (published_cap) with *rule*'s first onshore rung (ONSHORE_RULES) at
    BLOWN_OUT_MS, read at the measured speed or the speed less the period allowance as the
    rule says; the onshore rungs below that cap keep their thresholds and the allowance.
    Anything not onshore, or over 25 kt, is the published cap."""
    from .interpret import WIND_CAP_NO_ALLOWANCE_ABOVE_KT
    cap = published_cap(wind_dir, wind_speed_ms, offshore_wind_deg, period_s)
    if wind_dir is None or wind_speed_ms is None or offshore_wind_deg is None:
        return cap
    if wind_class(wind_dir, offshore_wind_deg) != "onshore":
        return cap
    kt = wind_speed_ms / KT_TO_MS
    if kt > WIND_CAP_UNSURFABLE_KT:
        return cap
    tol = (0.0 if kt > WIND_CAP_NO_ALLOWANCE_ABOVE_KT
           else max(0.0, (period_s or 0.0) - WIND_CAP_PERIOD_BASE_S))
    first, measured = ONSHORE_RULES[rule]
    new = 5.0
    if (kt if measured else kt - tol) >= BLOWN_OUT_MS / KT_TO_MS:
        new = first
    for above, c in WIND_CAP_ONSHORE:
        if c < first and kt - tol > above:
            new = c
    return new


class _cap_in_place:
    """Within the block, interpret.wind_star_cap is *fn* (with the wired cap's signature)."""
    def __init__(self, fn):
        self.fn = fn

    def __enter__(self):
        from . import interpret
        self.saved = interpret.wind_star_cap
        interpret.wind_star_cap = self.fn

    def __exit__(self, *exc):
        from . import interpret
        interpret.wind_star_cap = self.saved
        return False


def onshore_stars(row, spot, rb, factors, m, rule=None):
    """The wired rater's stars for *row* with the cap in place: *rule* None, the published cap
    (published_cap); "wired", interpret.wind_star_cap as it is; else onshore_rung_cap(rule)."""
    f = spot_factor(spot, factors or {}, _slug)
    if rule == "wired":
        return wired_rater(row, spot, rb, f, m)
    cap = (published_cap if rule is None
           else lambda wd, ws, off, tp: onshore_rung_cap(wd, ws, off, tp, rule))
    with _cap_in_place(cap):
        return wired_rater(row, spot, rb, f, m)


def onshore_rater_check(rows, spots, names, factors, m, rule="blown-2.5-measured"):
    """THE MERGE GATE for blown-2.5-measured: on every row the published rater reproduces, the
    wired rater (interpret.wind_star_cap as it is) against this preview's *rule*, built here,
    hour for hour. Must be 0 differences."""
    same = differ = 0
    examples, by_state = [], defaultdict(Counter)
    for row in rows:
        name, state = names.get(row["spot_id"], (None, None))
        spot = spots.get(name)
        if spot is None or row.get("stars") is None:
            continue
        rb = rescore(row, spot)
        if rb["stars"] is None or onshore_stars(row, spot, rb, factors, m) != float(row["stars"]):
            continue
        preview = onshore_stars(row, spot, rb, factors, m, rule)
        wired = onshore_stars(row, spot, rb, factors, m, "wired")
        by_state[state][round(wired - float(row["stars"]), 1)] += 1
        if wired == preview:
            same += 1
        else:
            differ += 1
            if len(examples) < 20:
                examples.append({"spot": name, "state": state, "valid_time": row["valid_time"],
                                 "published": float(row["stars"]), "preview": preview,
                                 "wired": wired})
    return {"rule": rule, "hours": same + differ, "same": same, "different": differ,
            "examples": examples,
            "wired_delta_by_state": {s_: dict(sorted(c.items())) for s_, c in
                                     sorted(by_state.items(), key=lambda kv: str(kv[0]))}}


def _print_onshore_rater_check(c):
    print(f"\n=== merge gate: wired rater vs preview {c['rule']}, hour for hour ===\n"
          f"hours {c['hours']}: same {c['same']}, DIFFERENT {c['different']} (must be 0)")
    print(f"wired rater against the published stars, by state: {c['wired_delta_by_state']}")
    for e in c["examples"]:
        print(f"  {e['spot']} ({e['state']}) {e['valid_time']}: published {e['published']} "
              f"preview {e['preview']} wired {e['wired']}")


def onshore_compare(rows, spots, names, factors, m, rule, n=10, board_from=None, focus=()):
    """Every row the wired rater reproduces, before and after *rule*: by state and wind band,
    the most-changed spots, the homepage list, every changed hour at *focus*, and the
    "Blown out" hours still above 2.5 stars before and after."""
    replay, by_state, by_wind, changed = Counter(), defaultdict(Counter), Counter(), []
    blown = {lb: Counter() for lb in LABELS}
    label_changes = 0
    first = {}
    focused = {f: {"compared": 0, "changed": []} for f in focus}
    for row in rows:
        name, state = names.get(row["spot_id"], (None, None))
        spot = spots.get(name)
        if spot is None or row.get("stars") is None:
            replay["spot not in the spots file or no published stars"] += 1
            continue
        rb = rescore(row, spot)
        if rb["stars"] is None:
            replay[f"not replayable: {rb['why']}"] += 1
            continue
        live = onshore_stars(row, spot, rb, factors, m)
        if live != float(row["stars"]):
            replay["published rater does NOT reproduce"] += 1
            continue
        replay["published rater reproduces"] += 1
        after = onshore_stars(row, spot, rb, factors, m, rule)
        delta = round(after - live, 1)
        by_state[state][delta] += 1
        wd, ws, off = _num(row.get("wind_dir")), _num(row.get("wind_speed")), spot.get("offshore_wind_deg")
        for lb, c in blown.items():
            if blown_out(wd, ws, off, lb):
                c["hours"] += 1
                c["before"] += live > 2.5
                c["after"] += after > 2.5
        label_changes += blown_out(wd, ws, off, "6ms") != blown_out(wd, ws, off, "15kt")
        if row["spot_id"] not in first and _at_or_after(row["valid_time"], board_from):
            first[row["spot_id"]] = (live, after)
        if name in focused:
            focused[name]["compared"] += 1
        if delta:
            cls, kt = _wind(row, spot)
            by_wind[f"{cls or 'no wind'} {_kt_band(kt)}"] += 1
            c = {"spot": name, "state": state, "valid_time": row["valid_time"],
                 "group": group_of(row.get("swell_source") or "none"),
                 "stars_before": live, "stars_after": after, "delta": delta, "wind": cls,
                 "wind_kt": None if kt is None else round(kt, 1), "tp": rb["tp"],
                 "blown_out": blown_out(wd, ws, off),
                 "cap_before": published_cap(wd, ws, off, rb["tp"]),
                 "cap_after": onshore_rung_cap(wd, ws, off, rb["tp"], rule)}
            changed.append(c)
            if name in focused:
                focused[name]["changed"].append(c)
    per_spot = Counter(c["spot"] for c in changed)
    b = sorted(((v[0], sid) for sid, v in first.items()), key=lambda r: (-r[0], r[1]))
    a = sorted(((v[1], sid) for sid, v in first.items()), key=lambda r: (-r[0], r[1]))
    nm = lambda sid: names.get(sid, (None, None))
    return {"rule": rule, "replay": dict(replay),
            "compared": sum(sum(c.values()) for c in by_state.values()),
            "changed": len(changed), "ups": sum(c["delta"] > 0 for c in changed),
            "downs": sum(c["delta"] < 0 for c in changed),
            "delta_by_state": {s_: dict(sorted(c.items()))
                               for s_, c in sorted(by_state.items(), key=lambda kv: str(kv[0]))},
            "changed_by_wind": dict(sorted(by_wind.items())),
            "blown_out": {lb: {"hours": c["hours"], "above_2_5_before": c["before"],
                               "above_2_5_after": c["after"]} for lb, c in blown.items()},
            "label_15kt_changes": label_changes,
            "top20": per_spot.most_common(20),
            "homepage_before": [(nm(sid)[0], nm(sid)[1], st) for st, sid in b[:n]],
            "homepage_after": [(nm(sid)[0], nm(sid)[1], st) for st, sid in a[:n]],
            "focus": focused}


def _print_onshore(rep, since):
    print(f"\n=== onshore rung {rep['rule']} — window from {since}; before = the published "
          f"rater (the cap before blown-2.5-measured was wired) ===")
    print(f"  replay: {rep['replay']}")
    print(f"compared: {rep['compared']}   changed: {rep['changed']}   ups: {rep['ups']}   "
          f"downs: {rep['downs']}")
    print("star change by state (delta: hours):")
    for s_, c in rep["delta_by_state"].items():
        print(f"  {s_}: {c}")
    print(f"changed hours by wind (class, measured kt): {rep['changed_by_wind']}")
    for lb, b in rep["blown_out"].items():
        print(f"'Blown out' from {lb}: {b['hours']} h; above 2.5 stars today "
              f"{b['above_2_5_before']}, under {rep['rule']} {b['above_2_5_after']}")
    print(f"hours whose label changes from 'Blown out' to 'Choppy' with the 15 kt label: "
          f"{rep['label_15kt_changes']}")
    print(f"20 most-changed spots: {rep['top20']}")
    print("homepage 'Best conditions right now', before:")
    for i, r in enumerate(rep["homepage_before"], 1):
        print(f"  {i}. {r[0]} ({r[1]}) {r[2]}")
    print("after:")
    for i, r in enumerate(rep["homepage_after"], 1):
        print(f"  {i}. {r[0]} ({r[1]}) {r[2]}")
    for name, f in rep["focus"].items():
        print(f"{name}: {len(f['changed'])} of {f['compared']} compared hours change")
        for c in f["changed"][:48]:
            print(f"  {c['valid_time']} [{c['group']}] {c['wind']} {c['wind_kt']} kt, "
                  f"{_f(c['tp'], '{:.1f}')} s{', Blown out' if c['blown_out'] else ''}: cap "
                  f"{c['cap_before']} -> {c['cap_after']}, {c['stars_before']} -> {c['stars_after']}")


def onshore_explain(row, spot, factors, m, rules=tuple(ONSHORE_RULES)):
    """One row's wind, label, allowance and caps, and the stars before and under each rule;
    None when the published rater does not reproduce it."""
    rb = rescore(row, spot)
    if rb["stars"] is None or onshore_stars(row, spot, rb, factors, m) != _num(row.get("stars")):
        return None
    wd, ws, off = _num(row.get("wind_dir")), _num(row.get("wind_speed")), spot.get("offshore_wind_deg")
    cls, kt = _wind(row, spot)
    return {"valid_time": row["valid_time"], "stars": _num(row.get("stars")), "wind": cls,
            "wind_kt": None if kt is None else round(kt, 2), "period_s": rb["tp"],
            "allowance_kt": max(0.0, (rb["tp"] or 0.0) - WIND_CAP_PERIOD_BASE_S),
            "blown_out": blown_out(wd, ws, off),
            "label": {lb: "Blown out" if blown_out(wd, ws, off, lb) else _surface(wd, ws, off)
                      for lb in LABELS},
            "published_cap": published_cap(wd, ws, off, rb["tp"]),
            "wired_cap": wind_star_cap(wd, ws, off, rb["tp"]),
            "rules": {r: {"cap": onshore_rung_cap(wd, ws, off, rb["tp"], r),
                          "stars": onshore_stars(row, spot, rb, factors, m, r)} for r in rules}}


def _print_onshore_explain(name, x):
    if x is None:
        print(f"\n--- {name}: the soonest row does not reproduce under the published rater")
        return
    print(f"\n--- {name} @ {x['valid_time']}: {x['stars']} stars; {x['wind']} "
          f"{_f(x['wind_kt'], '{:.1f}')} kt, {_f(x['period_s'], '{:.1f}')} s (allowance "
          f"{x['allowance_kt']:.1f} kt); label {x['label']['6ms']} (6 m/s), "
          f"{x['label']['15kt']} (15 kt); published cap {x['published_cap']}, wired cap "
          f"{x['wired_cap']}")
    print("  " + "; ".join(f"{r}: cap {v['cap']} -> {v['stars']} stars" for r, v in x["rules"].items()))


# --------------------------------------------------------------------------- #
# --nwps-shelter                                                               #
# --------------------------------------------------------------------------- #
SHELTER_SHARE_MIN = 0.8        # the dominant partition's share of the swell energy
SHELTER_REAL_ENERGY = 0.5      # R_rel at or above this: NWPS delivers the energy the window cut
SWELL_PARTITIONS = ("swell_1", "swell_2", "swell_3")
OUTSIDE_RUNGS = ("0.40", "0.15", "blocked")


def period_band(tp):
    return "<=9 s" if tp <= 9.0 else ("9-13 s" if tp <= 13.0 else ">13 s")


def node_band(distance_m):
    """The NWPS node's distance from the spot, in the bands the report splits by."""
    if distance_m is None:
        return "unknown"
    km = float(distance_m) / 1000.0
    return "<1 km" if km < 1.0 else ("1-2.5 km" if km <= 2.5 else ">2.5 km")


def window_rung(dp, arcs):
    """Where *dp* sits against the window, in directional_gain's own terms."""
    if not arcs:
        return "no window"
    if in_any_arc(dp, arcs):
        return "inside"
    off = _min_offset_from_arcs(dp, arcs)
    return "0.40" if off < 45.0 else ("0.15" if off < 90.0 else "blocked")


def _swell_energy(row):
    """Σ hs² over the swell partitions combine_ww3_partitions would read."""
    total = 0.0
    for p in SWELL_PARTITIONS:
        hs, tp, dp = row.get(f"{p}_hs"), row.get(f"{p}_tp"), row.get(f"{p}_dp")
        if hs is None or tp is None or dp is None or float(hs) <= 0 or float(tp) <= 0:
            continue
        total += float(hs) ** 2
    return total


def shelter_hour(row, spot):
    """One NWPS row, measured: {"kind"} for a dirpw row; for an nwps_height_ww3_dir row also
    rung, band, node, share, R, dirpw_in_window and whether the dominant partition is the
    direction the row was published on. None for a row that is not NWPS."""
    kind = row.get("swell_source")
    if kind not in NWPS_KINDS:
        return None
    rec = {"kind": kind}
    if kind != "nwps_height_ww3_dir":
        return rec
    arcs = spot.get("swell_window_arcs") or []
    parts = _partitions(row)
    comb = combine_ww3_partitions(parts, arcs, spot.get("optimal_swell_dir"),
                                  spot.get("orientation_deg")) if parts else None
    if comb is None:
        rec["status"] = "no partition keeps any gain"
        return rec
    hs = float(row[f"{comb['dominant_partition']}_hs"])
    stored = _num(row.get("swell_dp"))
    node_hs = _num(row.get("swell_hs"))
    dirpw = _num(row.get("dp"))
    rec.update(
        rung=window_rung(comb["dp"], arcs),
        band=period_band(comb["tp"]),
        node=node_band(spot.get("nwps_node_distance_m")),
        share=hs * hs / _swell_energy(row),
        R=node_hs / hs if node_hs is not None else None,
        dirpw_in_window=None if dirpw is None or not arcs else in_any_arc(dirpw, arcs),
        matches_published=stored is not None and abs(stored - comb["dp"]) < 0.01,
    )
    return rec


def _shelter_table(hours, key):
    """{value: {hours, with_reference, median_R_rel, real_energy, real_share}} over *hours*."""
    groups = defaultdict(list)
    for h in hours:
        groups[h[key] if key else "all"].append(h)
    out = {}
    for value, hs in sorted(groups.items(), key=lambda kv: str(kv[0])):
        rel = [h["R_rel"] for h in hs if h["R_rel"] is not None]
        real = sum(r >= SHELTER_REAL_ENERGY for r in rel)
        out[value] = {"hours": len(hs), "with_reference": len(rel),
                      "median_R_rel": round(median(rel), 3) if rel else None,
                      "real_energy": real,
                      "real_share": round(real / len(rel), 3) if rel else None}
    return out


def shelter_report(rows, spots, names):
    """The --nwps-shelter measurement over the published rows (see the module docstring)."""
    by_source = Counter(row.get("swell_source") or "none" for row in rows)
    recs, no_spot = [], 0
    for row in rows:
        if row.get("swell_source") not in NWPS_KINDS:
            continue
        name, state = names.get(row["spot_id"], (None, None))
        spot = spots.get(name)
        if spot is None:
            no_spot += 1
            continue
        rec = shelter_hour(row, spot)
        rec.update(spot=name, state=state)
        recs.append(rec)
    ww3_dir = [r for r in recs if r["kind"] == "nwps_height_ww3_dir"]
    placed = [r for r in ww3_dir if "rung" in r]
    attributable = [r for r in placed if r["share"] >= SHELTER_SHARE_MIN and r["R"] is not None]
    inside = defaultdict(list)
    for r in attributable:
        if r["rung"] == "inside":
            inside[(r["spot"], r["band"])].append(r["R"])
    reference = {k: median(v) for k, v in inside.items()}
    outside = []
    for r in attributable:
        if r["rung"] not in OUTSIDE_RUNGS:
            continue
        ref = reference.get((r["spot"], r["band"]))
        outside.append(dict(r, R_rel=r["R"] / ref if ref else None))
    placed_outside = [r for r in placed if r["rung"] in OUTSIDE_RUNGS]
    return {
        "rows": len(rows),
        "by_swell_source": dict(sorted(by_source.items())),
        "nwps_rows_without_a_spot": no_spot,
        "ww3_dir_rows": len(ww3_dir),
        "no_partition_keeps_gain": len(ww3_dir) - len(placed),
        "dominant_matches_published_direction": dict(sorted(
            Counter(r["matches_published"] for r in placed).items())),
        "by_rung": dict(sorted(Counter(r["rung"] for r in placed).items())),
        "outside_not_attributable": {
            "share below %.2f" % SHELTER_SHARE_MIN:
                sum(r["share"] < SHELTER_SHARE_MIN for r in placed_outside),
            "no node swell height":
                sum(r["share"] >= SHELTER_SHARE_MIN and r["R"] is None for r in placed_outside),
        },
        "inside_reference": {"hours": sum(len(v) for v in inside.values()),
                             "spot_bands": len(reference),
                             "median_R": round(median([r for v in inside.values() for r in v]), 3)
                             if inside else None},
        "outside": {"all": _shelter_table(outside, None)["all"] if outside else
                    {"hours": 0, "with_reference": 0, "median_R_rel": None, "real_energy": 0,
                     "real_share": None},
                    "by_period_band": _shelter_table(outside, "band"),
                    "by_state": _shelter_table(outside, "state"),
                    "by_rung": _shelter_table(outside, "rung"),
                    "by_node_distance": _shelter_table(outside, "node")},
        "dirpw_inside_window_on_outside_hours": {
            str(k): n for k, n in sorted(Counter(r["dirpw_in_window"] for r in placed_outside).items(),
                                         key=lambda kv: str(kv[0]))},
    }


def ungated(spots):
    """The spots with no window: directional_gain falls to cos² about the optimal, floor 0.25."""
    return {n: dict(s, swell_window_arcs=[]) for n, s in spots.items()}


def _nwps_rows(rows):
    return [r for r in rows if r.get("swell_source") in NWPS_KINDS]


def no_gate_compare(rows, spots, names):
    """A: every NWPS row replayed with the spot's window removed, against the published stars.
    The window goes from the partition choice too, so a blocked partition can win it."""
    return compare(_nwps_rows(rows), spots, ungated(spots), names,
                   rescore_before=legacy_rescore)


def selected_alignment_compare(rows, spots, names, use_dirpw=False):
    """B (use_dirpw False): the window still picks WHICH partition's direction is used, but
    the NWPS height takes no window multiplier, only max(0.25, cos²(Δ/2)) on that direction.
    C (use_dirpw True): as B, with the row's NWPS dirpw as the direction when it has one."""
    return compare(_nwps_rows(rows), spots, spots, names,
                   rescore_after=lambda row, spot: _nwps_rescore(row, spot, [], use_dirpw),
                   rescore_before=legacy_rescore)


def rater_compare(rows, spots, names):
    """R: every NWPS row replayed through the rater itself (rescore -> nwps_stars) against
    the published stars, from the window-rung baseline the window was published under."""
    return compare(_nwps_rows(rows), spots, spots, names, rescore_before=legacy_rescore)


def rater_against_b(rows, spots, names):
    """The rater (nwps_stars) and B, hour for hour, on every NWPS row both can replay:
    {hours, equal, different, not_replayable, examples (up to 20 differences)}."""
    equal, examples, skipped, hours = 0, [], 0, 0
    for row in _nwps_rows(rows):
        name, state = names.get(row["spot_id"], (None, None))
        spot = spots.get(name)
        r = _rater_nwps(row, spot) if spot else {"stars": None}
        b = _nwps_rescore(row, spot, []) if spot else {"stars": None}
        if r["stars"] is None or b["stars"] is None:
            skipped += 1
            continue
        hours += 1
        if (r["stars"], r["gain"], r["dir"]) == (b["stars"], b["gain"], b["dir"]):
            equal += 1
        elif len(examples) < 20:
            examples.append({"spot": name, "state": state, "valid_time": row.get("valid_time"),
                             "rater": r, "b": b})
    return {"hours": hours, "equal": equal, "different": hours - equal,
            "not_replayable": skipped, "examples": examples}


def _print_shelter(rep):
    print(f"published window: {rep['rows']} rows, by swell_source: {rep['by_swell_source']}")
    if rep["nwps_rows_without_a_spot"]:
        print(f"NWPS rows whose spot is not in the baseline: {rep['nwps_rows_without_a_spot']}")
    print(f"nwps_height_ww3_dir rows: {rep['ww3_dir_rows']}  (no partition keeps any gain: "
          f"{rep['no_partition_keeps_gain']})")
    print(f"dominant partition is the published direction: "
          f"{rep['dominant_matches_published_direction']}")
    print(f"dominant partition, by rung: {rep['by_rung']}")
    print(f"outside hours not attributable: {rep['outside_not_attributable']}")
    ref = rep["inside_reference"]
    print(f"inside reference: {ref['hours']} attributable hours over {ref['spot_bands']} "
          f"spot x period-band pairs, median R {ref['median_R']}")
    print(f"outside hours (attributable; R_rel >= {SHELTER_REAL_ENERGY} counts as real energy):")
    print(f"  all: {rep['outside']['all']}")
    for title, key in (("period band", "by_period_band"), ("state", "by_state"),
                       ("rung", "by_rung"), ("node distance", "by_node_distance")):
        print(f"  by {title}:")
        for value, row in rep["outside"][key].items():
            print(f"    {value}: {row}")
    print(f"NWPS dirpw inside the window on outside hours: "
          f"{rep['dirpw_inside_window_on_outside_hours']}")


def tide_mode(spec):
    """'keep', 'neutral' or 'damp:K' -> (label, f) where f maps a stored tide_mult to the new one.
    ('rated' is not a map of the stored value; main builds it with rated_row_after.)"""
    if spec == "keep":
        return spec, lambda tm: tm
    if spec == "neutral":
        return spec, lambda tm: 1.0
    if spec.startswith("damp:"):
        k = float(spec.split(":", 1)[1])
        if not 0.0 < k < 1.0:
            raise ValueError(f"{spec}: K must be strictly between 0 and 1")
        return spec, lambda tm: 1.0 - k * (1.0 - tm)
    raise ValueError(f"unknown tide mode {spec!r}: keep, neutral, damp:K, rated or times")


def unverified(tide):
    """Is a spot's tide preference unverified — its source not one the rating trusts
    (config.TIDE_RATED_SOURCES)? *tide* is the spot's {"tide_preference",
    "tide_preference_source"} from the live table."""
    return (tide or {}).get("tide_preference_source") not in TIDE_RATED_SOURCES


def tide_row_after(tides, f):
    """The AFTER row for the tide preview: *f* applied to the stored tide_mult on a spot whose
    preference is unverified; a verified spot's row, and a row with no tide_mult, unchanged."""
    def after(row):
        tm = row.get("tide_mult")
        if tm is None or not unverified(tides.get(row["spot_id"])):
            return row
        return dict(row, tide_mult=f(float(tm)))
    return after


def rated_row_after(roster, names):
    """The AFTER row for the 'rated' mode: tide_mult recomputed by the rater's own rule from the
    row's tide_norm and the spot as *roster* (name -> spot) holds it. A row whose spot is not in
    the roster is unchanged."""
    def after(row):
        name = names.get(row["spot_id"], (None, None))[0]
        spot = roster.get(name)
        if spot is None:
            return row
        return dict(row, tide_mult=tide_multiplier(_num(row.get("tide_norm")),
                                                   rated_tide_preference(spot)))
    return after


def tide_time_shift_hours(spot, valid_time):
    """Hours between the tide the pipeline rated a published hour on and the tide at that hour.

    Before the tide times were UTC (forecast/tides.py TIDE_TIME_ZONE), the station's predictions
    came in its local clock, daylight saving included (CO-OPS lst_ldt), and interpret read them
    at the forecast hour plus round(lng / 15) hours, a standard-time offset guessed from
    longitude. So a published hour v carries the tide of v + (L - T), where L = round(lng / 15)
    and T is the local offset at v in the spot's own zone (spots_enriched.json time_zone): the
    tide at v is the stored tide of the hour v + (T - L). Returns T - L in whole hours (0 where
    the guess was right), or None when the spot has no zone or no longitude."""
    from zoneinfo import ZoneInfo
    tz, lng = spot.get("time_zone"), spot.get("lng")
    if not tz or lng is None:
        return None
    when = datetime.fromisoformat(str(valid_time).replace("Z", "+00:00"))
    true_h = when.astimezone(ZoneInfo(tz)).utcoffset().total_seconds() / 3600.0
    return int(round(true_h - round(float(lng) / 15.0)))


def times_row_after(roster, names, rows, summary):
    """The AFTER row for the 'times' mode: each hour of a spot whose tide preference the rating
    applies, rated on the tide at its own time. Its tide_norm is the stored tide_norm of the hour
    tide_time_shift_hours away (the same run's series, as every hour of a run is written from one
    tide series), and tide_mult the rater's rule on it. An hour whose neighbour is not in the
    window keeps its row and is counted. Every other spot's row is unchanged, so a change can only
    come from a spot with a rated preference. *summary* collects the counts."""
    by_hour = {}
    for r in rows:
        t = datetime.fromisoformat(str(r["valid_time"]).replace("Z", "+00:00"))
        by_hour[(r["spot_id"], int(t.timestamp() // 3600))] = r
    shifts, missing, retimed, spots_retimed = Counter(), 0, 0, set()

    def after(row):
        nonlocal missing, retimed
        name = names.get(row["spot_id"], (None, None))[0]
        spot = roster.get(name)
        pref = rated_tide_preference(spot) if spot else None
        if spot is None or pref is None:
            return row
        shift = tide_time_shift_hours(spot, row["valid_time"])
        shifts[shift] += 1
        if not shift:
            return row
        t = datetime.fromisoformat(str(row["valid_time"]).replace("Z", "+00:00"))
        other = by_hour.get((row["spot_id"], int(t.timestamp() // 3600) + shift))
        if other is None or other.get("tide_norm") is None:
            missing += 1
            return row
        retimed += 1
        spots_retimed.add(name)
        norm = _num(other.get("tide_norm"))
        return dict(row, tide_norm=norm, tide_mult=tide_multiplier(norm, pref))

    def done():
        summary.update({"hours_by_shift": {str(k): v for k, v in sorted(shifts.items(), key=lambda kv: str(kv[0]))},
                        "hours_retimed": retimed, "hours_without_the_neighbour": missing,
                        "spots_retimed": sorted(spots_retimed)})
    after.done = done
    return after


def tide_census(rows, tides):
    """What the live table holds for the tide, and what the window's stored tide_mult did."""
    spots = Counter((t.get("tide_preference"), t.get("tide_preference_source"))
                    for t in tides.values())
    by_pref, repro, below = defaultdict(Counter), Counter(), Counter()
    for row in rows:
        pref = (tides.get(row["spot_id"]) or {}).get("tide_preference")
        tm = row.get("tide_mult")
        by_pref[str(pref)]["None" if tm is None else f"{float(tm):g}"] += 1
        if tm is None:
            continue
        if float(tm) < 1.0:
            below[str(pref)] += 1
        # The rater's own rule (interpret.rated_tide_preference): only a trusted source's
        # preference is applied, so since #251 an unattributed one rates 1.0.
        expected = round(tide_multiplier(_num(row.get("tide_norm")),
                                         rated_tide_preference(tides.get(row["spot_id"]) or {})), 3)
        repro["reproduced" if expected == round(float(tm), 3) else "NOT reproduced"] += 1
    return {
        "spots": {f"{p} / {s}": n for (p, s), n in sorted(spots.items(), key=str)},
        "rows": len(rows),
        "tide_mult_by_preference": {p: dict(sorted(c.items())) for p, c in sorted(by_pref.items())},
        "hours_below_1_by_preference": dict(sorted(below.items())),
        "tide_mult_from_tide_norm_and_preference": dict(sorted(repro.items())),
    }


# --------------------------------------------------------------------------- #
# The facing: the wind multiplier and the wind cap at another offshore bearing #
# --------------------------------------------------------------------------- #

def facing_changes(before, after):
    """{name: {orientation_deg: [before, after], offshore_wind_deg: [before, after]}} for every
    spot in both spots files whose orientation_deg or offshore_wind_deg differs."""
    out = {}
    for name in sorted(set(before) & set(after)):
        b, a = before[name], after[name]
        if (b.get("orientation_deg") != a.get("orientation_deg")
                or b.get("offshore_wind_deg") != a.get("offshore_wind_deg")):
            out[name] = {"orientation_deg": [b.get("orientation_deg"), a.get("orientation_deg")],
                         "offshore_wind_deg": [b.get("offshore_wind_deg"),
                                               a.get("offshore_wind_deg")]}
    return out


def facing_rerate(row, spot, factors, m):
    """The live rater on *row* at *spot*'s facing: {"stars", "wind_mult"}, or stars None with
    "why" when the row cannot be replayed. wind_mult is interpret.wind_multiplier of the row's
    stored wind_dir, wind_speed and chop_ratio against the spot's offshore_wind_deg, rounded to
    3 decimals as the row stores it; the stored value where the row has no wind or the spot no
    bearing (the rater keeps it then too). The row is then re-scored with the spot's geometry
    (rescore) and rated by wired_rater, whose wind cap reads the same bearing."""
    wd, ws = _num(row.get("wind_dir")), _num(row.get("wind_speed"))
    off = spot.get("offshore_wind_deg")
    wm = row.get("wind_mult")
    if wd is not None and ws is not None and off is not None:
        wm = round(wind_multiplier(wd, ws, off, _num(row.get("chop_ratio"))), 3)
    new = dict(row, wind_mult=wm)
    rb = rescore(new, spot)
    if rb["stars"] is None:
        return {"stars": None, "why": rb["why"], "wind_mult": wm}
    return {"stars": wired_rater(new, spot, rb, spot_factor(spot, factors or {}, _slug), m),
            "wind_mult": wm}


# How precisely a forecasts row stores what the replay reads back: face_ft (and face_ft_raw) to 2
# decimals, wind_mult, tide_mult, chop_mult and period_quality to 3 (interpret.rate_spot,
# mop.apply_mop_overrides, nwps_nearshore.apply_nwps_overrides). The value the rater used lies
# within half a step of the stored one.
STORED_FACE_HALF_STEP = 0.005
STORED_MULT_HALF_STEP = 0.0005
_FACE_NUDGES = (-1.0, -0.5, 0.0, 0.5, 1.0)       # x STORED_FACE_HALF_STEP
_MULT_NUDGES = (-1.0, 0.0, 1.0)                  # x STORED_MULT_HALF_STEP, all four together


def within_stored_precision(row, spot, factors, m):
    """Does the wired rater give *row* its published stars for SOME reading of the stored face
    and multipliers inside their rounding (STORED_FACE_HALF_STEP, STORED_MULT_HALF_STEP)? The
    stars rise with the face (to the beach ceiling) and with every multiplier, so the face at five
    points across its half-steps, each with the four multipliers all low, as stored, and all
    high, spans what the rounding allows. True means a miss is explained by stored precision;
    False leaves it unexplained."""
    target = float(row["stars"])
    face_key = "face_ft_raw" if row.get("face_ft_raw") is not None else "face_ft"
    face = _num(row.get(face_key))
    f = spot_factor(spot, factors or {}, _slug)
    for fn in _FACE_NUDGES:
        for mn in _MULT_NUDGES:
            new = dict(row)
            if face is not None:
                new[face_key] = face + fn * STORED_FACE_HALF_STEP
            for k in ("wind_mult", "tide_mult", "chop_mult", "period_quality"):
                v = _num(row.get(k))
                if v is not None:
                    new[k] = v + mn * STORED_MULT_HALF_STEP
            rb = rescore(new, spot)
            if rb["stars"] is not None and wired_rater(new, spot, rb, f, m) == target:
                return True
    return False


WITHIN_PRECISION = "stars within stored precision"
NOT_IN_FILES = "not in both spots files or no published stars"


def _same_mult(stored, recomputed):
    if stored is None or recomputed is None:
        return stored is None and recomputed is None
    return round(float(stored), 3) == round(float(recomputed), 3)


def facing_compare(rows, before, after, names, factors, m, examples=20):
    """THE GATE and the change for a facing preview (see the module docstring)."""
    changed = facing_changes(before, after)
    gate = defaultdict(Counter)
    gate_changed = defaultdict(Counter)
    misses, within = [], []
    by_group, by_state = defaultdict(Counter), defaultdict(Counter)
    unchanged_moved = []                       # every row, no cap: each one is a fault
    window_moved = Counter()                   # rows moved at spots whose window/optimal changed
    window_changed = set(window_changes(before, after))
    after_unreplayable = Counter()
    per = {n: {"state": None, "by_source": defaultdict(Counter),
               "by_wind_band": defaultdict(Counter), "wind_class_moves": Counter(),
               "changed": []} for n in changed}
    for row in rows:
        name, state = names.get(row["spot_id"], (None, None))
        b, a = before.get(name), after.get(name)
        grp = group_of(row.get("swell_source") or "none")
        if b is None or a is None or row.get("stars") is None:
            gate[grp][NOT_IN_FILES] += 1
            continue
        rb = facing_rerate(row, b, factors, m)
        if rb["stars"] is None:
            why = f"not replayable: {rb['why']}"
        elif not _same_mult(row.get("wind_mult"), rb["wind_mult"]):
            why = "wind_mult NOT reproduced"
        elif rb["stars"] != float(row["stars"]):
            why = (WITHIN_PRECISION if within_stored_precision(row, b, factors, m)
                   else "stars NOT reproduced")
        else:
            why = "reproduced"
        gate[grp][why] += 1
        if name in changed:
            gate_changed[name][why] += 1
        if why != "reproduced":
            bucket = within if why == WITHIN_PRECISION else misses
            if len(bucket) < examples:
                bucket.append({"spot": name, "state": state, "valid_time": row["valid_time"],
                               "group": grp, "why": why, "stored_wind_mult": row.get("wind_mult"),
                               "wind_mult": rb["wind_mult"], "published": float(row["stars"]),
                               "stars": rb["stars"]})
            continue
        ra = facing_rerate(row, a, factors, m)
        if ra["stars"] is None:
            after_unreplayable[f"{grp}: {ra['why']}"] += 1
            continue
        delta = round(ra["stars"] - rb["stars"], 1)
        by_group[grp][delta] += 1
        by_state[state][delta] += 1
        if name not in changed:
            if delta and name in window_changed:
                window_moved[name] += 1
            elif delta:
                unchanged_moved.append({"spot": name, "valid_time": row["valid_time"],
                                        "delta": delta})
            continue
        p = per[name]
        p["state"] = state
        wd, ws = _num(row.get("wind_dir")), _num(row.get("wind_speed"))
        band = _kt_band(None if ws is None else ws / KT_TO_MS)
        p["by_source"][grp][delta] += 1
        p["by_wind_band"][band][delta] += 1
        offs = (b.get("offshore_wind_deg"), a.get("offshore_wind_deg"))
        if wd is not None and None not in offs:
            p["wind_class_moves"][f"{wind_class(wd, offs[0])} -> {wind_class(wd, offs[1])}"] += 1
        if delta:
            p["changed"].append({"valid_time": row["valid_time"], "group": grp,
                                 "wind_dir": wd, "wind_kt": None if ws is None else round(ws / KT_TO_MS, 1),
                                 "wind_mult": [rb["wind_mult"], ra["wind_mult"]],
                                 "stars": [rb["stars"], ra["stars"]], "delta": delta})
    not_reproduced = sum(n for c in gate.values() for k, n in c.items()
                         if k not in ("reproduced", NOT_IN_FILES, WITHIN_PRECISION))
    within_n = sum(c.get(WITHIN_PRECISION, 0) for c in gate.values())
    per_spot = {}
    for n, p in per.items():
        ch = p["changed"]
        per_spot[n] = {
            "state": p["state"], **changed[n],
            "hours": sum(sum(c.values()) for c in p["by_source"].values()),
            "ups": sum(c["delta"] > 0 for c in ch), "downs": sum(c["delta"] < 0 for c in ch),
            "by_source": {g: dict(sorted(c.items())) for g, c in sorted(p["by_source"].items())},
            "by_wind_band": {w: dict(sorted(c.items())) for w, c in sorted(p["by_wind_band"].items())},
            "wind_class_moves": dict(sorted(p["wind_class_moves"].items())),
            "largest": sorted(ch, key=lambda c: (-abs(c["delta"]), c["valid_time"]))[:examples]}
    return {
        "spots_changed": len(changed),
        "gate": {g: dict(sorted(c.items())) for g, c in sorted(gate.items())},
        "gate_not_reproduced": not_reproduced,
        "gate_within_stored_precision": within_n,
        "gate_by_changed_spot": {n: dict(sorted(gate_changed[n].items())) for n in changed},
        "gate_examples": misses,
        "gate_within_precision_examples": within,
        "not_replayable_after": dict(sorted(after_unreplayable.items())),
        "unchanged_spots_moved": unchanged_moved,
        "window_changed_spots_moved": dict(sorted(window_moved.items())),
        "delta_by_group": {g: dict(sorted(c.items())) for g, c in sorted(by_group.items())},
        "delta_by_state": {s: dict(sorted(c.items()))
                           for s, c in sorted(by_state.items(), key=lambda kv: str(kv[0]))},
        "per_spot": per_spot,
    }


def _print_facing(rep, since):
    print(f"\n=== The facing: {rep['spots_changed']} spots whose facing changes; every row "
          f"re-rated with the wind recomputed (published window from {since}) ===")
    print(f"GATE (BASELINE reproduces the stored wind_mult and the published stars, hour for "
          f"hour): {rep['gate_not_reproduced']} rows NOT reproduced (must be 0); "
          f"{rep['gate_within_stored_precision']} reproduced only within the stored values' "
          f"rounding (face 2 decimals, multipliers 3; reported, and left out of the comparison)")
    for g, c in rep["gate"].items():
        print(f"  {g}: {c}")
    for n, c in rep["gate_by_changed_spot"].items():
        print(f"  at {n}: {c}")
    for e in rep["gate_examples"] + rep["gate_within_precision_examples"]:
        print(f"  {e['spot']} ({e['state']}) {e['valid_time']} [{e['group']}] {e['why']}: "
              f"stored wind_mult {e['stored_wind_mult']} -> {e['wind_mult']}, published "
              f"{e['published']} -> {e['stars']}")
    for k, v in rep["not_replayable_after"].items():
        print(f"  reproduced, but not replayable with ARCS — {k}: {v}")
    print(f"SELF-CHECK: rows that moved at spots whose facing, window and optimal are all "
          f"unchanged: {len(rep['unchanged_spots_moved'])} (must be 0)")
    for e in rep["unchanged_spots_moved"]:
        print(f"  {e['spot']} {e['valid_time']}: {e['delta']}")
    wm = rep.get("window_changed_spots_moved", {})
    print(f"rows that moved at spots whose window or optimal changed (expected; see "
          f"window_changed_spots): {sum(wm.values())}")
    for n, k in wm.items():
        print(f"  {n}: {k} rows")
    print("star change by source (delta: hours):")
    for g, c in rep["delta_by_group"].items():
        print(f"  {g}: {c}")
    for n, p in rep["per_spot"].items():
        print(f"\n--- {n} ({p['state']}): facing {p['orientation_deg'][0]} -> "
              f"{p['orientation_deg'][1]}, offshore bearing {p['offshore_wind_deg'][0]} -> "
              f"{p['offshore_wind_deg'][1]}; {p['hours']} hours compared, {p['ups']} up, "
              f"{p['downs']} down")
        print(f"  by source (delta: hours): {p['by_source']}")
        print("  by measured wind band (delta: hours):")
        for w, c in p["by_wind_band"].items():
            print(f"    {w}: {c}")
        print(f"  wind class, before -> after (hours): {p['wind_class_moves']}")
        for c in p["largest"][:10]:
            print(f"  {c['valid_time']} [{c['group']}] wind {c['wind_dir']} deg {c['wind_kt']} kt: "
                  f"wind_mult {c['wind_mult'][0]} -> {c['wind_mult'][1]}, stars "
                  f"{c['stars'][0]} -> {c['stars'][1]}")


def _by_name(path):
    return {s["name"]: s for s in json.load(open(path)) if s.get("name")}


def _fetch(client, since):
    """Every spot, then the published window ONE SPOT AT A TIME.

    One query per spot, filtered on spot_id, source and valid_time — the forecasts table's
    UNIQUE(spot_id, valid_time, source) key — so each read is a short index range. The first
    version paged the whole window with ORDER BY spot_id, valid_time and a growing OFFSET;
    Supabase cancelled it with a statement timeout (57014) partway through, in sw1-raycast
    run 11."""
    names, frm = {}, 0
    while True:
        rows = (client.table("spots").select("id, name, state").order("id")
                .range(frm, frm + 999).execute().data or [])
        names.update({r["id"]: (r["name"], r.get("state")) for r in rows})
        if len(rows) < 1000:
            break
        frm += 1000
    out = []
    for sid in sorted(names):
        frm = 0
        while True:
            rows = (client.table("forecasts").select(FORECAST_COLS)
                    .eq("spot_id", sid).eq("source", "nwps").gte("valid_time", since)
                    .order("valid_time")
                    .range(frm, frm + 999).execute().data or [])
            out.extend(rows)
            if len(rows) < 1000:
                break
            frm += 1000
    return names, out


def _fetch_tides(client):
    """{spot_id: {tide_preference, tide_preference_source}} from the live spots table, SELECT
    only. Before migration 018 there is no source column: then every source reads None (so
    every preference is unverified) and the census says so."""
    out, frm, cols = {}, 0, "id, tide_preference, tide_preference_source"
    while True:
        try:
            rows = (client.table("spots").select(cols).order("id")
                    .range(frm, frm + 999).execute().data or [])
        except Exception as e:  # noqa: BLE001 — a missing column is reported, not fatal
            if "tide_preference_source" not in cols:
                raise
            print(f"spots.tide_preference_source could not be read ({e}); reading the "
                  "preference alone, every source as None")
            out, frm, cols = {}, 0, "id, tide_preference"
            continue
        out.update({r["id"]: {"tide_preference": r.get("tide_preference"),
                              "tide_preference_source": r.get("tide_preference_source")}
                    for r in rows})
        if len(rows) < 1000:
            return out
        frm += 1000


def _print_census(c):
    print("live spots, tide_preference / tide_preference_source:")
    for k, v in c["spots"].items():
        print(f"  {k}: {v}")
    print(f"published window: {c['rows']} rows")
    print("stored tide_mult by the spot's preference (value: hours):")
    for p, d in c["tide_mult_by_preference"].items():
        print(f"  {p}: {d}")
    print(f"hours with tide_mult < 1 by preference: {c['hours_below_1_by_preference']}")
    print("stored tide_mult recomputed from tide_norm and the live preference: "
          f"{c['tide_mult_from_tide_norm_and_preference']}")


def _print(rep, since):
    print(f"published window from {since}: {rep['rows']} rows (source='nwps')")
    print("replay with BASELINE against the published stars:")
    for k, v in rep["replay"].items():
        print(f"  {k}: {v}")
    for k, v in rep["unreplayable"].items():
        print(f"  not replayable — {k}: {v}")
    print(f"compared (reproduced rows): {rep['compared']}")
    print(f"changed spot-hours: {rep['changed_spot_hours']}   changed spots: {rep['changed_spots']}")
    print(f"ups: {rep['ups']}   downs: {rep['downs']}")
    print("change by cause (hours):")
    for k, v in rep["change_by_cause"].items():
        print(f"  {k}: {v}")
    print("star change by source (delta: hours):")
    for g, c in rep["delta_by_group"].items():
        print(f"  {g}: {c}")
    print("star change by state (delta: hours):")
    for s, c in rep["delta_by_state"].items():
        print(f"  {s}: {c}")
    print("20 most-changed spots (changed hours; example hour: time, dir before->after, "
          "gain before->after, stars before->after):")
    for t in rep["top20"]:
        e = t["example"]
        tide = (f" tide_norm {e['tide_norm']} tide_mult {e['tide_mult_before']}->"
                f"{e['tide_mult_after']:.3f}" if "tide_mult_before" in e else "")
        print(f"  {t['spot']} ({e['state']}): {t['changed_hours']} h; {e['valid_time']} "
              f"[{e['group']}; {e['cause']}] dir {e['dir_before']}->{e['dir_after']} "
              f"gain {e['gain_before']}->{e['gain_after']}{tide} "
              f"stars {e['stars_before']}->{e['stars_after']}")
    if rep.get("window_changed_spots"):
        print("spots whose window or optimal changes, star change by source on reproduced hours "
              "(delta: hours):")
        for n, w in rep["window_changed_spots"].items():
            print(f"  {n}: window {_fmt_arcs(w['swell_window_arcs'][0])} -> "
                  f"{_fmt_arcs(w['swell_window_arcs'][1])}, optimal {w['optimal_swell_dir'][0]} -> "
                  f"{w['optimal_swell_dir'][1]}; {w['hours']} hours: {w['by_source']}")
            print(f"    up {w['ups']}, down {w['downs']}; W-NW ({WNW_BAND[0]:.0f}-{WNW_BAND[1]:.0f}) hours "
                  f"{w['wnw_hours']} (up {w['wnw_ups']}, down {w['wnw_downs']}): {w['wnw_delta']}")
            for k in ("biggest_up", "biggest_down"):
                if w[k]:
                    e = w[k]
                    print(f"    {k}: {e['valid_time']} dir {e['dir_before']}->{e['dir_after']} "
                          f"stars {e['stars_before']}->{e['stars_after']} [{e['cause']}]")
            for e in w["losses_over_0_5"]:
                print(f"    LOSS > {WINDOW_LOSS_FLAG}: {e['valid_time']} dir {e['dir_before']}->"
                      f"{e['dir_after']} stars {e['stars_before']}->{e['stars_after']} [{e['cause']}]")
    big = rep["spots_moving_over_1_5"]
    print(f"spots with an hour moving by more than {BIG_MOVE} stars: {len(big)}")
    for b in big:
        print(f"  {b['spot']} ({b['state']}): {b['hours_over']} h, largest up {b['largest_up']}, "
              f"largest down {b['largest_down']}")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--arcs", default=None,
                   help="spots file whose swell windows to preview (default: --baseline)")
    p.add_argument("--baseline", default="pipeline/spots_enriched.json",
                   help="spots file the published window was rated with (default: the roster)")
    p.add_argument("--tide", default=None,
                   help="comma-separated tide modes to preview: keep, neutral, damp:K, rated")
    p.add_argument("--tide-roster", default=None,
                   help="spots file whose tide preference and source the 'rated' mode reads "
                        "(default: --baseline)")
    p.add_argument("--nwps-shelter", action="store_true",
                   help="measure the window's cut on NWPS rows, and replay them with no window")
    p.add_argument("--rating", default=None,
                   help="comma-separated proposed rating rules to preview: "
                        + ", ".join(RATING_RULES))
    p.add_argument("--variants", default=None,
                   help="comma-separated variants of the live rater to preview: "
                        + ", ".join(VARIANTS))
    p.add_argument("--wind", default=None,
                   help="comma-separated proposed wind-cap rules to preview against the live "
                        "rater: " + ", ".join(WIND_RULES))
    p.add_argument("--onshore", default=None,
                   help="comma-separated onshore-rung rules to preview against the wired rater: "
                        + ", ".join(ONSHORE_RULES))
    p.add_argument("--explain", default="",
                   help="(with --rating or --variants) comma-separated spot slugs: print every "
                        "rating factor of each one's soonest published hour")
    p.add_argument("--factors-old", default=None,
                   help="face-factors file the published window was rated with (with --factors-new)")
    p.add_argument("--factors-new", default=None,
                   help="a new face-factors file to preview against --factors-old; runs on its own")
    p.add_argument("--canyon-new", default=None,
                   help="a canyon-multipliers file (forecast/canyon.py) to preview against none; "
                        "runs on its own, with --baseline")
    p.add_argument("--since", default=None, help="ISO start of the window (default: now)")
    p.add_argument("--out", default=None, help="write the report as JSON here")
    args = p.parse_args(argv)
    if args.nwps_shelter and (args.arcs is not None or args.tide is not None):
        p.error("--nwps-shelter runs on its own, with --baseline")
    rules = [r.strip() for r in args.rating.split(",") if r.strip()] if args.rating else []
    variants = [v.strip() for v in args.variants.split(",") if v.strip()] if args.variants else []
    winds = [w.strip() for w in args.wind.split(",") if w.strip()] if args.wind else []
    onshores = [o.strip() for o in args.onshore.split(",") if o.strip()] if args.onshore else []
    if onshores and (rules or variants or winds or args.arcs is not None
                     or args.tide is not None or args.nwps_shelter):
        p.error("--onshore runs on its own, with --baseline")
    for o in onshores:
        if o not in ONSHORE_RULES:
            p.error(f"unknown onshore rule {o!r}: {', '.join(ONSHORE_RULES)}")
    if (rules or variants or winds) and (args.arcs is not None or args.tide is not None
                                         or args.nwps_shelter):
        p.error("--rating, --variants and --wind run on their own, with --baseline")
    for w in winds:
        if w not in WIND_RULES:
            p.error(f"unknown wind rule {w!r}: {', '.join(WIND_RULES)}")
    for r in rules:
        if r not in RATING_RULES:
            p.error(f"unknown rating rule {r!r}: {', '.join(RATING_RULES)}")
    for v in variants:
        if v not in VARIANTS:
            p.error(f"unknown variant {v!r}: {', '.join(VARIANTS)}")
    if bool(args.factors_old) != bool(args.factors_new):
        p.error("--factors-old and --factors-new go together")
    if args.factors_new and (args.arcs is not None or args.tide is not None or args.nwps_shelter
                             or rules or variants or winds or onshores):
        p.error("--factors-new runs on its own, with --baseline")
    if args.canyon_new and (args.factors_new or args.arcs is not None or args.tide is not None
                            or args.nwps_shelter or rules or variants or winds or onshores):
        p.error("--canyon-new runs on its own, with --baseline")
    if (args.arcs is None and args.tide is None and not args.nwps_shelter and not rules
            and not variants and not winds and not onshores and not args.factors_new
            and not args.canyon_new):
        p.error("give --arcs (a swell-window preview), --tide (a tide preview), or both; "
                "or --nwps-shelter, --rating, --variants, --wind or --onshore")
    specs = [m.strip() for m in args.tide.split(",")] if args.tide else []
    modes = [(m, None) if m in ("rated", "times") else tide_mode(m) for m in specs]
    from supabase import create_client
    client = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_KEY"])
    since = args.since or datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    names, rows = _fetch(client, since)
    before = _by_name(args.baseline)
    after = _by_name(args.arcs) if args.arcs else before
    out = {"since": since}
    if args.canyon_new:
        from .forecast.canyon import load_table
        factors = factors_for_rows(rows, load_face_factors())
        out["canyon"] = canyon_compare(rows, before, names, factors, load_table(args.canyon_new))
        _print_factors(out["canyon"], since, title="Canyon multipliers vs none")
    elif args.factors_new:
        from pathlib import Path
        old = load_face_factors(Path(args.factors_old))
        # "none": the factors applied nowhere (face_correction.FACTORS_APPLIED False), the
        # California yardstick's switch, previewed against the baseline's applied factors.
        new = {} if args.factors_new == "none" else load_face_factors(Path(args.factors_new))
        out["factors"] = factors_compare(rows, before, names, old, new)
        _print_factors(out["factors"], since)
    elif onshores:
        factors = factors_for_rows(rows, load_face_factors())
        m = median_factor(factors)
        now = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
        slugs = [x.strip() for x in args.explain.split(",") if x.strip()]
        by_slug = {_slug(n): sid for sid, (n, _) in names.items()}
        out["explain"] = {}
        for sl in slugs:
            sid = by_slug.get(sl)
            row = next((r for r in rows if r["spot_id"] == sid
                        and _at_or_after(r["valid_time"], now)), None) if sid else None
            name = names[sid][0] if sid else sl
            if row is None or before.get(name) is None:
                print(f"\n--- {sl}: no published row from {now} or not in the spots file")
                continue
            out["explain"][sl] = onshore_explain(row, before[name], factors, m, onshores)
            _print_onshore_explain(name, out["explain"][sl])
        if "blown-2.5-measured" in onshores:
            out["onshore_rater_check"] = onshore_rater_check(rows, before, names, factors, m)
            _print_onshore_rater_check(out["onshore_rater_check"])
        out["onshore"] = {}
        for o in onshores:
            out["onshore"][o] = onshore_compare(rows, before, names, factors, m, o, board_from=now,
                                                focus=[names[by_slug[sl]][0] for sl in slugs
                                                       if sl in by_slug])
            _print_onshore(out["onshore"][o], since)
    elif rules or variants or winds:
        factors = factors_for_rows(rows, load_face_factors())
        m = median_factor(factors)
        out["explain"] = {}
        slugs = [x.strip() for x in args.explain.split(",") if x.strip()]
        by_slug = {_slug(n): sid for sid, (n, _) in names.items()}
        # With --wind the window may reach back to the evidence (--since); the explained hour
        # and the homepage list are still the first at or after now.
        now = datetime.now(timezone.utc).replace(microsecond=0).isoformat() if winds else None
        for sl in slugs:
            sid = by_slug.get(sl)
            row = next((r for r in rows if r["spot_id"] == sid
                        and _at_or_after(r["valid_time"], now)), None) if sid else None
            name = names[sid][0] if sid else sl
            if row is None or before.get(name) is None:
                print(f"\n--- {sl}: no published row from {now or since} or not in the spots file")
                continue
            out["explain"][sl] = explain(row, before[name], rules or ("both",), factors)
            if variants:
                out["explain"][sl]["live"] = live_explain(row, before[name], factors, m, variants)
            if winds:
                out["explain"][sl]["wind"] = wind_explain(row, before[name], factors, m, winds)
            _print_explain(name, out["explain"][sl])
            _print_live_explain(name, out["explain"][sl])
            if winds:
                _print_wind_explain(name, out["explain"][sl])
        if "cal-median" in variants:
            out["cal_rater_check"] = cal_rater_check(rows, before, names, factors, m)
            _print_cal_rater_check(out["cal_rater_check"])
        if "wind-both" in winds:
            out["wind_rater_check"] = wind_rater_check(rows, before, names, factors, m)
            _print_wind_rater_check(out["wind_rater_check"])
        out["wind"] = {}
        for w in winds:
            out["wind"][w] = wind_compare(rows, before, names, factors, w, m, board_from=now,
                                          focus=[names[by_slug[sl]][0] for sl in slugs
                                                 if sl in by_slug])
            _print_wind(out["wind"][w], since)
        out["variants"] = {}
        for v in variants:
            out["variants"][v] = variant_compare(rows, before, names, factors, v, m)
            _print_variant(out["variants"][v], since)
        if rules:
            out["rater_check"] = rater_check(rows, before, names, factors)
            _print_rater_check(out["rater_check"])
        out["rating"] = {}
        for r in rules:
            rep = rating_compare(rows, before, names, r, factors)
            lb = leaderboard(rows, before, names, r, factors=factors)
            _print_rating(rep, lb, since)
            out["rating"][r] = dict(rep, leaderboard=lb)
            if RATING_RULES[r][1]:
                d = calibration_diff(rows, before, names, r, factors)
                out["rating"][r]["calibration_diff"] = d
                _print_calibration_diff(d)
    elif args.nwps_shelter:
        out["nwps_shelter"] = shelter_report(rows, before, names)
        _print_shelter(out["nwps_shelter"])
        print("\n=== A: NWPS rows with no window gate, in the partition choice too (cos² about the "
              "optimal, floor 0.25) ===")
        out["no_gate"] = no_gate_compare(rows, before, names)
        _print(out["no_gate"], since)
        print("\n=== B: the window picks the partition; the NWPS height takes the alignment term "
              "only, on that partition's direction ===")
        out["variant_b"] = selected_alignment_compare(rows, before, names)
        _print(out["variant_b"], since)
        print("\n=== C: as B, with NWPS dirpw as the direction where the row has one ===")
        out["variant_c"] = selected_alignment_compare(rows, before, names, use_dirpw=True)
        _print(out["variant_c"], since)
        print("\n=== R: the rater on this checkout (nwps_stars), replayed ===")
        out["rater"] = rater_compare(rows, before, names)
        _print(out["rater"], since)
        out["rater_against_b"] = rater_against_b(rows, before, names)
        m = out["rater_against_b"]
        print(f"the rater against B, hour for hour: equal on {m['equal']} of {m['hours']} hours, "
              f"different on {m['different']} (not replayable: {m['not_replayable']})")
        for e in m["examples"]:
            print(f"  {e['spot']} ({e['state']}) {e['valid_time']}: rater {e['rater']} B {e['b']}")
    elif not modes:
        # The swell window is compared on the WIRED rater (calibration factor, wind cap, beach
        # ceiling), the rater the facing gate below shows reproduces every published hour. The
        # bare rescore left a calibrated spot's hours out wherever its factor moved the stars:
        # run 85 compared 0 of Leadbetter Beach's 117 hours and a third of Campus Point's.
        factors = factors_for_rows(rows, load_face_factors())
        m = median_factor(factors)
        rep = compare(rows, before, after, names, rescore_before=wired_rescore(factors, m),
                      rescore_after=wired_rescore(factors, m, wind_from=before))
        _print(rep, since)
        out.update(rep)
        # The wired-rater gate runs on every swell-window or facing preview, main against main
        # included: it says how far the replay can be trusted before anything is compared.
        out["facing"] = facing_compare(rows, before, after, names, factors, median_factor(factors))
        _print_facing(out["facing"], since)
    else:
        tides = _fetch_tides(client)
        out["census"] = tide_census(rows, tides)
        _print_census(out["census"])
        out["tide"] = {}
        roster = _by_name(args.tide_roster) if args.tide_roster else before
        for label, f in modes:
            if label == "times":
                print(f"\n=== tide: times — each hour rated on the tide at its own time, UTC "
                      f"(forecast/tides.py), not the local clock read at a longitude offset "
                      f"({sum(rated_tide_preference(s) is not None for s in roster.values())} "
                      f"spots whose preference the rating applies) ===")
                times_summary = {}
                row_after = times_row_after(roster, names, rows, times_summary)
                rep = compare(rows, before, after, names, row_after=row_after)
                row_after.done()
                rep["times"] = times_summary
                _print(rep, since)
                print(f"times: hours by shift {times_summary['hours_by_shift']}; retimed "
                      f"{times_summary['hours_retimed']}, without the neighbour hour "
                      f"{times_summary['hours_without_the_neighbour']}; spots retimed "
                      f"{len(times_summary['spots_retimed'])}: {', '.join(times_summary['spots_retimed'])}")
                out["tide"][label] = rep
                continue
            if label == "rated":
                print(f"\n=== tide: rated — the rater's rule on the sources in "
                      f"{args.tide_roster or args.baseline} "
                      f"({sum(rated_tide_preference(s) is not None for s in roster.values())} "
                      f"spots whose preference the rating applies) ===")
                row_after = rated_row_after(roster, names)
            else:
                print(f"\n=== tide: {label} on every unverified preference "
                      f"({sum(unverified(t) and t.get('tide_preference') is not None for t in tides.values())} "
                      f"spots with a preference and no source the rating trusts) ===")
                row_after = tide_row_after(tides, f)
            rep = compare(rows, before, after, names, row_after=row_after)
            _print(rep, since)
            out["tide"][label] = rep
    if args.out:
        with open(args.out, "w") as f:
            json.dump(out, f, indent=2, default=str)
    return 0


if __name__ == "__main__":
    sys.exit(main())
