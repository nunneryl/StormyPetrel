"""Phase 0B enrichment orchestrator.

Reads spots_seed.json, runs the enrichment algorithms on each spot,
and writes spots_enriched.json with the full schema.

It does not set break_type or anything beside it. Algorithm 3 (break type
from coastline curvature) answered 'beach' for every spot — both of its
thresholds were infinity — and wrote break_type_confidence = 0.5 beside
that answer on every run, which is how the column came to describe nothing
(migration 020). Break types now come only from writers that record their
source; see config.break_type_fields.

CLI:
    python -m pipeline.enrich [--input ...] [--output ...] [--skip-raycast]
"""
from __future__ import annotations

import argparse
import json
import logging
import re
import sys
from pathlib import Path

from .config import (
    DEFAULT_ENRICHED_OUTPUT,
    DEFAULT_OUTPUT,
    ARC_PRUNE_MAX_OFFSET_DEG,
    MANUAL_ORIENTATIONS_FILE,
    SPOT_ORIENTATIONS_FILE,
    SPOT_SWELL_WINDOWS_FILE,
    SPOT_TIDE_STATIONS_FILE,
    TIDE_STATION_MAX_DIST_KM,
    TIDE_STATION_OVERRIDE_DIST_TOLERANCE_KM,
)
from .enrichment.adjust import seaward_adjust
from .enrichment.buoys import compute_nearest_buoy
from .enrichment.geodata import load_land_index
from .enrichment.orientation import compute_orientation
from .enrichment.swell_window import compute_swell_window
from .enrichment.swell_window_fallback import compute_swell_window_fallback
from .enrichment.swell_window_holds import apply_hold, load_holds
from .enrichment.tides import compute_nearest_tide_station, resolve_tide_station_override
from .enrichment.time_zone import time_zone_for

log = logging.getLogger("pipeline.enrich")


def _load_manual_orientations() -> dict[str, dict]:
    """Return {spot_name: {orientation_deg, source?, notes?}} from the
    curated data file. Entries beat the algorithm AND LLM verification —
    they're the escape hatch for spots where both fail (Great Lakes,
    complex harbors, jetties, bay-side geocodes).
    """
    path = MANUAL_ORIENTATIONS_FILE
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text())
    except json.JSONDecodeError as e:
        log.warning("manual orientations file %s corrupt (%s); ignoring", path, e)
        return {}
    entries = data.get("orientations") or {}
    out: dict[str, dict] = {}
    for name, rec in entries.items():
        if not isinstance(rec, dict):
            continue
        try:
            deg = float(rec["orientation_deg"]) % 360.0
        except (KeyError, TypeError, ValueError):
            log.warning("manual orientation for %r missing or invalid; skipping", name)
            continue
        out[name] = {
            "orientation_deg": deg,
            "source": rec.get("source", ""),
            "notes": rec.get("notes", ""),
        }
    return out


_MANUAL_ORIENTATIONS = _load_manual_orientations()


# Mirror db_import._slugify so override lookups use the same key as the row
# that lands in the spots table. Inlined (rather than imported) so enrich
# stays usable in environments without the supabase dependency.
_SLUG_RE = re.compile(r"[^a-z0-9]+")


def _slug_for(name: str | None) -> str:
    if not name:
        return ""
    s = _SLUG_RE.sub("-", name.lower())
    return s.strip("-")


def _load_spot_orientations() -> dict[str, float]:
    """Return {slug: orientation_deg} from the slug-keyed override file.

    This is the comprehensive human-review override — same role for
    orientation that ``spot_coord_fixes.json`` plays for lat/lng. Applied
    by ``_enrich_one`` AFTER the geometric Algorithm 1 *and* AFTER the
    name-keyed manual_orientations.json fallback, so a slug match here
    beats every other source.
    """
    path = SPOT_ORIENTATIONS_FILE
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text())
    except json.JSONDecodeError as e:
        log.warning("spot orientations file %s corrupt (%s); ignoring", path, e)
        return {}
    entries = data.get("orientations") or {}
    out: dict[str, float] = {}
    for slug, rec in entries.items():
        if not isinstance(rec, dict):
            continue
        try:
            out[slug] = float(rec["orientation_deg"]) % 360.0
        except (KeyError, TypeError, ValueError):
            log.warning("spot orientation for slug %r missing or invalid; skipping", slug)
    return out


_SPOT_ORIENTATIONS = _load_spot_orientations()


# The stamp Algo 2d leaves on an overridden spot. A SEPARATE field from
# swell_window_source, deliberately: that one carries the TIER (nwps / cdip_mop / raycast /
# orientation_derived) and decides which forecast reader runs, so overloading it with
# "manual" would silently move a spot off the NWPS tier. The merge passes downstream
# (verify_spots, scrape_surf_forecast) read this stamp — not the file — to know they must
# not overwrite optimal_swell_dir, exactly as they read orientation_source == "manual" to
# leave a hand-set orientation alone.
SWELL_WINDOW_OVERRIDE_SOURCE = "manual"


def _load_spot_swell_windows() -> dict[str, float]:
    """Return {slug: optimal_swell_dir} from the slug-keyed override file.

    Same role for the swell window that ``spot_orientations.json`` plays for orientation,
    and it is needed for the same reason plus one more: ``interpret.directional_gain``
    targets ``optimal_swell_dir`` and falls back to ``orientation_deg`` only when the
    optimal is null, so a hand-corrected orientation does not reach the rating at all.
    Applied by ``_enrich_one`` as Algo 2d, AFTER the raycast, the orientation-derived
    fallback and the tier preserve-guard, so it is the last writer in enrich.

    ONLY optimal_swell_dir is AUTHORED here. ``swell_window_arcs`` are never hand-written —
    that is a much harder task than one bearing, and the raycast's arcs are structurally
    constrained (``_make_arc`` / ``_implied_span`` enforce span-vs-min/max consistency and
    ``_merge_open_arcs`` drops arcs that fail). They are, however, PRUNED against the
    corrected optimal by ``prune_arcs_to_optimal`` — a strict subset operation that removes
    arcs the corrected optimal can no longer reach. A corrected optimal that lands outside
    every remaining arc still moves the response peak onto the right bearing but stays capped
    at directional_gain's 0.40 soft-outside rung; pruning cannot lift that, because removing
    arcs never brings a bearing inside a window.

    A corrupt file degrades to "no overrides" with a warning rather than killing the run —
    same posture as _load_spot_orientations.
    """
    path = SPOT_SWELL_WINDOWS_FILE
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text())
    except json.JSONDecodeError as e:
        log.warning("spot swell windows file %s corrupt (%s); ignoring", path, e)
        return {}
    entries = data.get("windows") or {}
    out: dict[str, float] = {}
    for slug, rec in entries.items():
        if not isinstance(rec, dict):
            continue
        try:
            out[slug] = float(rec["optimal_swell_dir"]) % 360.0
        except (KeyError, TypeError, ValueError):
            log.warning("spot swell window for slug %r missing or invalid; skipping", slug)
    return out


_SPOT_SWELL_WINDOWS = _load_spot_swell_windows()


def _load_spot_mop_optimals() -> dict[str, float]:
    """{slug: mop_optimal_swell_dir} from the same override file, for the entries that carry one.

    The best direction an MOP hour is rated against (forecast.mop.mop_optimal), in MOP's
    nearshore frame; ``optimal_swell_dir`` stays the guides' open-ocean value the forecast days
    are rated in. Measured, not authored: the MOP direction the guides' open-ocean best arrives
    as, from last winter's MOP history paired with an offshore buoy (2026-12-01). A bad file
    degrades to none, as _load_spot_swell_windows does."""
    path = SPOT_SWELL_WINDOWS_FILE
    if not path.exists():
        return {}
    try:
        entries = json.loads(path.read_text()).get("windows") or {}
    except json.JSONDecodeError:
        return {}
    out: dict[str, float] = {}
    for slug, rec in entries.items():
        v = rec.get("mop_optimal_swell_dir") if isinstance(rec, dict) else None
        if v is not None:
            try:
                out[slug] = float(v) % 360.0
            except (TypeError, ValueError):
                log.warning("mop_optimal_swell_dir for slug %r invalid; skipping", slug)
    return out


_SPOT_MOP_OPTIMALS = _load_spot_mop_optimals()

# Swell windows held at their stored values (spot_swell_window_holds.json), applied as Algo 2a.
# load_holds raises on a file it cannot read: running on without it would open every held window.
_SWELL_WINDOW_HOLDS = load_holds()


def _load_spot_tide_stations() -> dict[str, dict]:
    """Return {slug: {station_id, expect_km?, ...}} from the slug-keyed tide-station override file.

    THE DURABLE CHANNEL FOR nearest_tide_station_id, and until now there was none. Every other
    writer of that field either recomputes it or propagates it:

        enrich Algo 5          compute_nearest_tide_station(spot)  — UNCONDITIONAL, every run
        db_import._spot_record copies the enriched value into the DB row
        db_import preserve     fills the column from the DB only when the key is ABSENT
        cleanup_spots          pops it on a coord fix so enrich recomputes

    Algo 5 always writes the key, so db_import never falls through to the DB preserve, so a hand
    edit to spots_enriched.json or to the DB row is gone on the next enrich — and enrich defaults
    to reading spots_enriched.json as its own input, so the edit is read in and overwritten in
    the same run. This file is the only place a tide-station decision survives, which is exactly
    the role spot_orientations.json fills for orientation.

    Only `station_id` is load-bearing. `expect_km` is a tripwire (see _enrich_one Algo 5b) and
    everything else in an entry is prose for the next reader. A corrupt file degrades to "no
    overrides" with a warning rather than killing the run — same posture as the other loaders.
    """
    path = SPOT_TIDE_STATIONS_FILE
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text())
    except json.JSONDecodeError as e:
        log.warning("spot tide stations file %s corrupt (%s); ignoring", path, e)
        return {}
    entries = data.get("stations") or {}
    out: dict[str, dict] = {}
    for slug, rec in entries.items():
        if not isinstance(rec, dict):
            continue
        sid = rec.get("station_id")
        # An entry with no usable id is DROPPED, not written as None: writing None would look
        # like "this spot has no tide station" and would be indistinguishable from the
        # algorithm's own out-of-range answer.
        if sid is None or str(sid).strip() == "":
            log.warning("tide-station override for slug %r has no station_id; skipping", slug)
            continue
        out[slug] = dict(rec, station_id=str(sid))
    return out


def _load_spot_tide_unassigned() -> set[str]:
    """Slugs the override file marks as DELIBERATELY having no tide station.

    "No station" is a decision, and before this it was the only decision in the tide path
    that nothing recorded. compute_nearest_tide_station returns a NULL pair whenever the
    nearest station is past TIDE_STATION_MAX_DIST_KM, so a blank spot and a deliberately
    blank spot were the same bytes — and the moment a station appears within the cap (a
    refreshed station file, or a raised cap) the algorithm assigns one and the decision is
    silently overturned. Jekyll Island is the live example: it missed the 50 km cap by at
    most a kilometre, so a cap of 55 would pick it up automatically.

    THE STANDARD THESE ARE JUDGED AGAINST, and it is why the blank is worth defending: a
    spot with no tide gets tide_mult = 1.0 (interpret.tide_multiplier short-circuits on a
    None tide_norm), which is the neutral TOP of the 0.6-1.0 range. A wrong tide can only
    move the rating down, and a phase error of a few hours inverts the low/mid/high verdict
    outright. Against that standard "no station" is the correct answer, not a gap.

    The `_comment` key is skipped — it is prose for the reader, not a slug.
    """
    path = SPOT_TIDE_STATIONS_FILE
    if not path.exists():
        return set()
    try:
        data = json.loads(path.read_text())
    except json.JSONDecodeError:
        return set()          # already warned by _load_spot_tide_stations
    entries = data.get("unassigned") or {}
    return {slug for slug in entries if slug != "_comment"}




_SPOT_TIDE_STATIONS = _load_spot_tide_stations()

_SPOT_TIDE_UNASSIGNED = _load_spot_tide_unassigned()

def check_tide_override_conflicts(stations, unassigned):
    """Raise if any slug is in BOTH override blocks. A pure function, deliberately.

    The check itself is one line; making it a function is what makes it testable, because the
    call site runs at IMPORT and a test cannot re-import the module with a doctored file
    without fighting the module cache. Left inline, it survived a mutation that deleted it
    outright — nothing exercised it.

    FATAL, not a warning. The two blocks mean opposite things — assign this station, and
    assign nothing — so a slug in both is not an ambiguity to resolve by ordering, it is a
    decision the file does not actually make. Silently letting Algo 5c win would look like it
    worked.
    """
    both = sorted(set(stations) & set(unassigned))
    if both:
        raise ValueError(
            f"{SPOT_TIDE_STATIONS_FILE}: {len(both)} slug(s) appear in BOTH `stations` and "
            f"`unassigned`: {both}. The two blocks mean opposite things — assign this station, "
            f"and assign nothing — so an entry in both is a decision the file does not "
            f"actually make. Remove one."
        )


check_tide_override_conflicts(_SPOT_TIDE_STATIONS, _SPOT_TIDE_UNASSIGNED)


def arc_offset_from(deg: float, arc: dict) -> float:
    """Angular distance from bearing *deg* to ONE arc's nearest true sector edge; 0 inside.

    Deliberately built from interpret's own primitives — ``bearing_in_arc`` for membership and
    ``arc_pad_deg`` for the half-step pad — rather than comparing raw ``min``/``max``. The
    padded sector IS the window as far as ``directional_gain`` is concerned, so measuring
    against anything else would let the pruning rule and the gain disagree about where an arc
    ends. This is the per-arc form of ``interpret._min_offset_from_arcs``, which returns only
    the minimum across all arcs and so cannot say WHICH arc is far.
    """
    from .interpret import _angle_off, arc_pad_deg, bearing_in_arc
    if bearing_in_arc(float(deg), arc):
        return 0.0
    try:
        lo, hi = float(arc["min"]), float(arc["max"])
    except (KeyError, TypeError, ValueError):
        # An arc we cannot measure is one we cannot justify keeping.
        return 360.0
    pad = arc_pad_deg(arc)
    return min(_angle_off(float(deg), lo - pad), _angle_off(float(deg), hi + pad))


def prune_arcs_to_optimal(arcs, optimal, limit: float = ARC_PRUNE_MAX_OFFSET_DEG):
    """Drop every arc whose nearest edge is further than *limit* from *optimal*. Return a NEW
    list; never mutate the input.

    PRUNE ONLY — this authors nothing. It cannot widen an arc, re-centre one or invent one,
    so a spot's window after pruning is always a SUBSET of what the raycast produced. Two
    consequences worth stating because they are easy to expect wrongly:

      1. It cannot raise the gain at the corrected optimal. If the optimal already falls
         outside every arc, removing arcs leaves it outside. Four of the ten overridden spots
         are in that state and stay at directional_gain's 0.40 rung.
      2. It is not monotonically protective. A bearing that sat INSIDE a dropped arc scored
         the in-window floor of 0.25; once that arc is gone the bearing is graded by the
         ladder against the KEPT arcs, which returns 0.40 when it lands within 45 degrees of a
         kept edge. On four of the ten spots at least one wrong-direction bearing therefore
         scores HIGHER after pruning, not lower. Measured, not theoretical — see the branch
         report and test_pruning_can_raise_the_gain_at_some_bearings.

    The comparison is strictly greater-than, so an arc at exactly *limit* is KEPT.
    """
    return [a for a in (arcs or []) if arc_offset_from(optimal, a) <= limit]


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Enrich seed spots with forecast-grade metadata.")
    p.add_argument(
        "--input", type=Path, default=None,
        help="Input file. Defaults to spots_enriched.json when it exists (so "
             "re-runs respect cleanup and verification), otherwise spots_seed.json.",
    )
    p.add_argument("--output", type=Path, default=DEFAULT_ENRICHED_OUTPUT, help="Output spots_enriched.json")
    p.add_argument(
        "--skip-raycast",
        action="store_true",
        help="Skip Algorithm 2 (swell window ray-casting) — much faster for dev iteration.",
    )
    p.add_argument("--limit", type=int, default=None, help="Only enrich the first N spots (dev).")
    p.add_argument(
        "--allow-tier-demotion",
        action="store_true",
        help="Allow a recompute to demote a spot's swell_window_source from the better "
             "nwps/cdip_mop tier back to raycast/orientation_derived. WITHOUT this flag "
             "demotion is impossible (not merely warned): the NWPS/MOP overlay is applied by "
             "a separate step, so a plain enrich would otherwise silently flatten the tier.",
    )
    p.add_argument("-v", "--verbose", action="store_true")
    return p.parse_args(argv)


# Fields the LLM verification pass claims authority over. For any spot with a
# high/medium-confidence verification record, the enrichment algorithms must
# NOT overwrite these — the LLM's answer is the source of truth. break_type is
# not here because enrich no longer writes it for any spot, verified or not.
_VERIFIED_FIELDS = frozenset({
    "orientation_deg", "offshore_wind_deg", "optimal_swell_dir",
    "tide_preference",
})


def _is_verified(spot: dict) -> bool:
    """True when the LLM verification pass has claimed this spot's derived
    metadata (high or medium confidence).
    """
    return spot.get("verification_confidence") in ("high", "medium")


# The two "better" swell-window tiers. They are overlaid by apply_nwps_assignments /
# apply_mop_assignments AFTER enrich — enrich never recomputes them — so a plain enrich, which
# recomputes the raycast/orientation window, would silently DEMOTE a spot already on one of
# these tiers back to 'raycast'/'orientation_derived' (it flattened nwps 232->0, cdip_mop 48->0
# last session). The preserve-guard below stops that. Mirrors sw1_raycast._PRESERVE_SOURCES.
_PRESERVE_TIERS = ("nwps", "cdip_mop")


def _apply_tier_guard(spot: dict, enriched: dict, confidence: dict,
                      allow_tier_demotion: bool) -> bool:
    """Preserve-guard for the swell-window tier. If *spot* was on a preserve tier
    (nwps/cdip_mop) and the recompute demoted it, restore the tier and the swell-window
    fields that belong to it on *enriched*, and return True (rescued). Returns False (no-op)
    when demotion is allowed, the spot was not on a tier, or it was not demoted.

    Scope is deliberately narrow — the four fields that ARE the swell window (its provenance,
    arcs, optimal direction, and confidence), the same set --skip-raycast carries forward and
    sw1_raycast preserves. It does NOT touch nwps_*/mop_* fields (enrich never computes them,
    so they carry through untouched) and it does NOT touch nearest_buoy_id (the recomputable
    user-facing display buoy — deliberately left free so a dead display buoy can fall out)."""
    orig = spot.get("swell_window_source")
    if allow_tier_demotion or orig not in _PRESERVE_TIERS:
        return False
    if enriched.get("swell_window_source") in _PRESERVE_TIERS:
        return False  # not demoted — nothing to restore
    enriched["swell_window_source"] = orig
    enriched["swell_window_arcs"] = spot.get("swell_window_arcs") or []
    enriched["optimal_swell_dir"] = spot.get("optimal_swell_dir")
    confidence["swell_window"] = (spot.get("enrichment_confidence") or {}).get("swell_window", 0.0)
    return True


def _strip_preserve_markers(records: list[dict]) -> int:
    """Count and REMOVE the transient `_tier_preserved` markers _enrich_one stamps, so the
    marker never leaks into the written spots_enriched.json. Returns how many spots the
    preserve-guard rescued (would have been demoted to raycast)."""
    n = 0
    for r in records:
        if r.pop("_tier_preserved", False):
            n += 1
    return n


def _enrich_one(spot: dict, skip_raycast: bool, prior_arcs: dict | None = None,
                allow_tier_demotion: bool = False) -> dict:
    """Run all algorithms on one spot; return the enriched record.

    If *skip_raycast* is True and *prior_arcs* contains a matching entry for
    this spot, carry its raycast arcs forward instead of blanking them — this
    lets dev iterations (`--skip-raycast`) reuse a prior full run's swell
    windows without re-running the 30+ min ray-cast.

    Spots already flagged `is_valid_surf_spot: false` by the verification
    pass (surf shops, duplicates, non-surfable rivers/lakes) are passed
    through unchanged — there's no point running orientation / raycast /
    buoy / tide algorithms on them.
    """
    if spot.get("is_valid_surf_spot") is False:
        log.debug(
            "%s: is_valid_surf_spot=false (%s) — skipping enrichment",
            spot.get("name"), spot.get("invalid_reason"),
        )
        return dict(spot)
    # Seaward-adjust spots that sit inside a GSHHG polygon. The output record
    # keeps the original lat/lng; algorithms receive a copy with the adjusted
    # coordinates so their LOS / perpendicular / curvature checks run from a
    # point that's actually in the water.
    land = load_land_index()
    adj_lat, adj_lng, was_adjusted = (spot["lat"], spot["lng"], False)
    if land is not None:
        adj_lat, adj_lng, was_adjusted = seaward_adjust(spot["lat"], spot["lng"], land)
        if was_adjusted:
            log.info(
                "%s @ (%.4f, %.4f): coord inside land, adjusted seaward to (%.4f, %.4f)",
                spot.get("name") or "(unnamed)", spot["lat"], spot["lng"], adj_lat, adj_lng,
            )
    spot_for_algo = {**spot, "_algo_lat": adj_lat, "_algo_lng": adj_lng}

    # Start from a copy of the input — this carries through any fields the
    # upstream passes already set (verification_confidence, crowd_factor,
    # hazards, tide_preference, tags, sources, ...). Algos overlay their
    # computed fields on top, skipping _VERIFIED_FIELDS for verified spots.
    enriched = dict(spot)
    enriched["coord_adjusted"] = was_adjusted

    verified = _is_verified(spot)
    if verified:
        log.debug(
            "%s: verification_confidence=%s — preserving LLM-set fields %s",
            spot.get("name"), spot.get("verification_confidence"),
            sorted(_VERIFIED_FIELDS),
        )

    def _set(key: str, value) -> None:
        """Write to enriched unless the LLM verification owns that field."""
        if verified and key in _VERIFIED_FIELDS:
            return
        enriched[key] = value

    confidence: dict = dict(enriched.get("enrichment_confidence") or {})

    # Algo 1 — orientation
    try:
        r = compute_orientation(spot_for_algo)
        for k, v in r.items():
            if k == "orientation_confidence":
                continue
            _set(k, v)
        confidence["orientation"] = r.get("orientation_confidence", 0.0)
    except Exception as e:  # noqa: BLE001
        log.warning("%s: orientation failed: %s", spot.get("name"), e)
        for k in ("orientation_deg", "orientation_50m", "orientation_200m", "offshore_wind_deg"):
            _set(k, None)
        confidence["orientation"] = 0.0

    # Algo 1b — manual orientation override. The curated data file is the
    # escape hatch for spots where the geometric algorithm can't find a
    # coastline (Great Lakes), or the nearest-edge perpendicular lies 180°
    # from the actual break (barrier islands whose Nominatim fallback
    # landed on the bay side). Overrides algorithm AND verification —
    # a hand-reviewed value wins over both. Stamped with
    # orientation_source="manual" so downstream scrape/verify merges can
    # recognize and preserve it (see merge_into_spots rules).
    manual = _MANUAL_ORIENTATIONS.get(spot.get("name"))
    if manual is not None:
        deg = manual["orientation_deg"]
        enriched["orientation_deg"] = deg
        enriched["offshore_wind_deg"] = (deg + 180.0) % 360.0
        enriched["orientation_source"] = "manual"
        if manual.get("notes"):
            enriched["orientation_note"] = manual["notes"]
        confidence["orientation"] = 1.0
        log.debug("%s: manual orientation %.0f° applied", spot.get("name"), deg)

    # Algo 1c — slug-keyed orientation override. This is the comprehensive
    # human-review file (spot_orientations.json) — same durable-override
    # role for orientation that spot_coord_fixes.json plays for lat/lng.
    # Runs AFTER the name-keyed Algo 1b so a slug match here is the final
    # word. db_import upserts orientation_deg into the spots table, and
    # interpret.directional_gain reads it as the "target" for inside-window
    # cos² gain (and offshore_wind_deg drives wind_multiplier), so writing
    # it here is what makes the human value reach the live rating.
    slug = _slug_for(spot.get("name"))
    override_deg = _SPOT_ORIENTATIONS.get(slug)
    if override_deg is not None:
        enriched["orientation_deg"] = override_deg
        enriched["offshore_wind_deg"] = (override_deg + 180.0) % 360.0
        enriched["orientation_source"] = "manual"
        confidence["orientation"] = 1.0
        log.debug(
            "%s (%s): spot_orientations override %.0f° applied",
            spot.get("name"), slug, override_deg,
        )

    # Algo 2 — swell window (optional). Skip the expensive ray-cast entirely
    # for verified spots whose optimal_swell_dir is set by the LLM — we still
    # need arcs, though, so the fallback runs after.
    if skip_raycast:
        prior = (prior_arcs or {}).get(spot.get("name")) if prior_arcs else None
        if prior and prior.get("swell_window_arcs"):
            enriched["swell_window_arcs"] = prior["swell_window_arcs"]
            _set("optimal_swell_dir", prior.get("optimal_swell_dir"))
            if prior.get("swell_window_source"):
                enriched["swell_window_source"] = prior["swell_window_source"]
            confidence["swell_window"] = prior.get("swell_window_confidence", 0.0)
        else:
            # Blank arcs so the orientation-derived fallback below actually
            # rebuilds them against the current orientation. Preserving the
            # stale arcs from a prior run would short-circuit the fallback
            # (it no-ops when arcs already exist) and leave optimal_swell_dir
            # permanently None for unverified spots — the exact regression
            # we saw post-unmerge.
            enriched["swell_window_arcs"] = []
            if not verified:
                enriched["optimal_swell_dir"] = None
            confidence["swell_window"] = 0.0
    else:
        try:
            r = compute_swell_window(spot_for_algo)
            enriched["swell_window_arcs"] = r["swell_window_arcs"]
            _set("optimal_swell_dir", r["optimal_swell_dir"])
            confidence["swell_window"] = r["swell_window_confidence"]
            # The raycast stamps swell_window_source="raycast" only when it
            # genuinely opened a window. When it comes back empty we leave the
            # source unset so the orientation-derived fallback below owns it.
            if r.get("swell_window_source"):
                enriched["swell_window_source"] = r["swell_window_source"]
        except Exception as e:  # noqa: BLE001
            log.warning("%s: swell window failed: %s", spot.get("name"), e)
            enriched["swell_window_arcs"] = []
            _set("optimal_swell_dir", None)
            confidence["swell_window"] = 0.0

    # Algo 2a — held windows (spot_swell_window_holds.json): a held spot keeps the arcs and
    # optimal it carried when it was held, whatever the ray-cast or the carried-forward arcs
    # say. Direct assignment, like Algo 2d: the held value is the decision.
    if apply_hold(enriched, _SWELL_WINDOW_HOLDS):
        log.debug("%s: swell window held at %s, optimal %s", spot.get("name"),
                  enriched["swell_window_arcs"], enriched["optimal_swell_dir"])

    # Algo 2b — orientation-derived fallback for spots whose arcs are still
    # empty. Already-populated arcs (raycast or carried-forward) are a no-op.
    fallback = compute_swell_window_fallback(enriched)
    if fallback:
        # The fallback produces arcs + optimal_swell_dir + swell_window_source.
        # For verified spots, keep the LLM's optimal_swell_dir; adopt the arcs.
        if "swell_window_arcs" in fallback:
            enriched["swell_window_arcs"] = fallback["swell_window_arcs"]
        if "swell_window_source" in fallback:
            enriched["swell_window_source"] = fallback["swell_window_source"]
        if "optimal_swell_dir" in fallback:
            _set("optimal_swell_dir", fallback["optimal_swell_dir"])

    # Algo 2c — preserve-guard: never let a full enrich SILENTLY demote a spot already on the
    # better nwps/cdip_mop tier back to raycast/orientation_derived. The NWPS/MOP overlay is
    # applied by a separate step (apply_nwps_assignments / apply_mop_assignments), so a plain
    # re-enrich would otherwise flatten the tier. `_tier_preserved` is a transient marker main
    # counts then strips before writing.
    if _apply_tier_guard(spot, enriched, confidence, allow_tier_demotion):
        enriched["_tier_preserved"] = True

    # Algo 2d — slug-keyed optimal_swell_dir override. The comprehensive human-review file
    # (spot_swell_windows.json), and the LAST writer of optimal_swell_dir in enrich: it runs
    # after Algo 2 (raycast), Algo 2b (orientation-derived fallback) and Algo 2c (tier
    # preserve-guard), each of which writes the field unconditionally. Direct assignment,
    # NOT _set, so it beats LLM verification too — the same posture Algo 1b/1c take for
    # orientation, and necessary here because three of the ten overridden spots carry
    # verification_confidence == "high".
    #
    # WHY THIS FIELD AND NOT orientation_deg: interpret.directional_gain reads
    # optimal_swell_dir as the cos²(Δ/2) target and only falls back to orientation_deg when
    # the optimal is null, so a hand-set orientation never reaches the rating on a spot that
    # has an optimal. Every spot in the file already had orientation_source == "manual".
    #
    # ARCS ARE PRUNED, NEVER AUTHORED. The corrected optimal makes some of the raycast's
    # arcs unreachable — Honolua Bay's [161-211] sits 137 degrees from its corrected 350 —
    # and an arc that far away still ADMITS swells arriving inside it at the in-window floor
    # of 0.25 rather than the ladder's 0.15/0.0. Dropping them is a strict subset operation:
    # no arc is widened, re-centred or invented, so the window can only shrink. Applied to
    # OVERRIDDEN SPOTS ONLY — a spot with no entry in the file keeps every arc it had.
    slug = _slug_for(spot.get("name"))
    override_optimal = _SPOT_SWELL_WINDOWS.get(slug)
    if override_optimal is not None:
        enriched["optimal_swell_dir"] = override_optimal
        if slug in _SPOT_MOP_OPTIMALS:
            enriched["mop_optimal_swell_dir"] = _SPOT_MOP_OPTIMALS[slug]
        # Prune against the value we just wrote, not the one the raycast left behind.
        before = enriched.get("swell_window_arcs") or []
        kept = prune_arcs_to_optimal(before, override_optimal)
        # An empty result is LEFT EMPTY, not backfilled. Algo 2b's orientation-derived
        # fallback would happily rebuild a window centred on orientation_deg, but it has
        # already run by now and re-running it here would author exactly the arc this file
        # refuses to author. directional_gain handles empty arcs by falling through to a
        # plain cos²(Δ/2) peak about the optimal, which is the honest answer when the
        # geometry no longer supports any window.
        enriched["swell_window_arcs"] = kept
        # Separate stamp — NOT swell_window_source, which carries the tier and decides which
        # forecast reader runs. verify_spots and scrape_surf_forecast read this to know they
        # must leave the field alone.
        enriched["swell_window_source_override"] = SWELL_WINDOW_OVERRIDE_SOURCE
        log.debug(
            "%s (%s): spot_swell_windows override optimal_swell_dir %.0f° applied; "
            "arcs pruned %d → %d",
            spot.get("name"), slug, override_optimal, len(before), len(kept),
        )

    # Algo 3 (break type) was removed: it answered 'beach' for every spot and stamped
    # break_type_confidence 0.5 beside it. Whatever break_type the spot carries passes
    # through untouched, with its source, in the dict(spot) copy above.

    # Algo 4 — nearest buoy
    try:
        r = compute_nearest_buoy(spot_for_algo)
        enriched["nearest_buoy_id"] = r["nearest_buoy_id"]
        enriched["nearest_buoy_dist_km"] = r["nearest_buoy_dist_km"]
        enriched["fallback_buoy_ids"] = r["fallback_buoy_ids"]
        confidence["nearest_buoy"] = r["buoy_confidence"]
    except Exception as e:  # noqa: BLE001
        log.warning("%s: buoy failed: %s", spot.get("name"), e)
        enriched.update(nearest_buoy_id=None, nearest_buoy_dist_km=None, fallback_buoy_ids=[])
        confidence["nearest_buoy"] = 0.0

    # Algo 5 — tide station
    try:
        r = compute_nearest_tide_station(spot)
        enriched["nearest_tide_station_id"] = r["nearest_tide_station_id"]
        enriched["nearest_tide_station_dist_km"] = r["nearest_tide_station_dist_km"]
        confidence["nearest_tide_station"] = 1.0 if r["nearest_tide_station_id"] else 0.0
    except Exception as e:  # noqa: BLE001
        log.warning("%s: tide failed: %s", spot.get("name"), e)
        enriched.update(nearest_tide_station_id=None, nearest_tide_station_dist_km=None)
        confidence["nearest_tide_station"] = 0.0

    # Algo 5b — durable tide-station override (spot_tide_stations.json)
    #
    # A DELIBERATE OVERRIDE OF THE NEAREST-STATION RULE, NOT A CORRECTION TO IT. Algo 5 answers
    # a geometric question and answers it correctly; it cannot know whether the station it picks
    # is reachable from the environment the pipeline runs in. Kalaloch Beach's nearest is
    # TWC0965 at 12.1 km, which works from a laptop and fails from the GitHub runner every run —
    # so the spot had a station assigned and no tide. See the entry's own `reason` before
    # removing it: re-running the assignment WILL put the nearer station straight back, and that
    # is the expected result rather than evidence the override is stale.
    #
    # Placed OUTSIDE the try/except above on purpose, so an override still lands when Algo 5
    # threw — a spot whose geometric assignment is failing is more in need of a hand-set station,
    # not less.
    tide_override = _SPOT_TIDE_STATIONS.get(_slug_for(spot.get("name")))
    if tide_override is not None:
        r = resolve_tide_station_override(spot, tide_override["station_id"])
        enriched["nearest_tide_station_id"] = r["nearest_tide_station_id"]
        enriched["nearest_tide_station_dist_km"] = r["nearest_tide_station_dist_km"]
        # Confidence tracks whether a station is ASSIGNED, exactly as in Algo 5 — a hand-picked
        # station is not less trustworthy than a computed one, and the id is always non-null here.
        confidence["nearest_tide_station"] = 1.0
        # Separate stamp so a reader of the roster can tell a hand-set station from a computed
        # one without opening the data file. Nothing downstream branches on it.
        enriched["nearest_tide_station_source"] = "override"
        # THE TILE/RATING SPLIT. With suppress_height the spot keeps its tide series — and so
        # keeps tide_norm, tide_mult and the star rating — while interpret writes tide_level_ft
        # NULL so the Tide tile, the tide chart and the forecast grid show nothing. Used when
        # the PHASE is trustworthy but the HEIGHT is not: a station tens of kilometres up the
        # same open coast puts the tide in the right place between the day's low and high, and
        # its feet-above-datum are somebody else's numbers. Applied in interpret.rate_spot;
        # written here as a plain roster field so nothing downstream needs the override file.
        # Only ever written TRUE — an absent key is the default and a False would be a third
        # state to reason about for no gain.
        if tide_override.get("suppress_height"):
            enriched["tide_height_suppressed"] = True
        dist = r["nearest_tide_station_dist_km"]
        expect = tide_override.get("expect_km")
        if dist is not None and expect is not None and \
                abs(dist - float(expect)) > TIDE_STATION_OVERRIDE_DIST_TOLERANCE_KM:
            # The id names a different station than the entry's author believed. Warned, never
            # dropped: the computed distance is the true one and still wins.
            log.warning("%s: tide-station override %s computes %.1f km but the entry documents "
                        "%.1f km — the id may not be the station the entry describes",
                        spot.get("name"), r["nearest_tide_station_id"], dist, float(expect))
        elif dist is not None and dist > TIDE_STATION_MAX_DIST_KM:
            # Not an error — an override is allowed past the automatic cap, which is half the
            # reason the channel exists — but it should never be silent.
            log.warning("%s: tide-station override %s is %.1f km away, past the %.0f km cap the "
                        "automatic assignment applies", spot.get("name"),
                        r["nearest_tide_station_id"], dist, TIDE_STATION_MAX_DIST_KM)
        else:
            log.debug("%s: tide-station override -> %s (%.1f km, was %s)", spot.get("name"),
                      r["nearest_tide_station_id"], dist if dist is not None else float("nan"),
                      tide_override.get("replaces"))

    # Algo 5c — the DELIBERATE BLANK (spot_tide_stations.json `unassigned`)
    #
    # Runs last of the tide steps, so it beats both Algo 5 and Algo 5b. A spot listed here
    # publishes no tide at all, on purpose, and this is what keeps that a decision rather than
    # a coincidence: without it, a refreshed station file or a raised cap would hand the spot a
    # station and nobody would know the recorded judgement had been overturned.
    #
    # LOUD ONLY WHEN IT ACTUALLY DID SOMETHING. If Algo 5 already returned NULL — the normal
    # case today — this is a no-op and says nothing. If it had to CLEAR an assignment, that
    # means the world changed under the entry, which is the one thing a reader needs to see:
    # a station now exists inside the cap, and whether it is still the wrong one is a question
    # for a human.
    if _slug_for(spot.get("name")) in _SPOT_TIDE_UNASSIGNED:
        cleared = enriched.get("nearest_tide_station_id")
        if cleared:
            log.warning(
                "%s: tide station %s was assigned but the spot is marked UNASSIGNED in %s — "
                "clearing it. A station now falls inside the %.0f km cap where none did when "
                "the entry was written; re-read the entry's reason and decide deliberately "
                "rather than deleting it.",
                spot.get("name"), cleared, SPOT_TIDE_STATIONS_FILE, TIDE_STATION_MAX_DIST_KM)
        enriched["nearest_tide_station_id"] = None
        enriched["nearest_tide_station_dist_km"] = None
        enriched["nearest_tide_station_source"] = "unassigned_override"
        # A suppressed height is meaningless without a series; drop it so the roster cannot
        # carry a flag whose only effect would be to null a field that is already null.
        enriched.pop("tide_height_suppressed", None)
        confidence["nearest_tide_station"] = 0.0

    # Algo 6 — time zone, from the spot's own coordinates (enrichment/time_zone.py). A spot
    # with no zone in reach keeps whatever zone it already had; test_time_zone.py fails the
    # suite on a valid spot left without one. A missing timezonefinder is not caught: enrich
    # stops (pip install -r pipeline/requirements-enrich.txt).
    try:
        enriched["time_zone"] = time_zone_for(spot["lat"], spot["lng"])
    except ValueError as e:
        log.warning("%s: time zone failed: %s", spot.get("name"), e)

    enriched["sources"] = spot.get("sources", {})
    enriched["tags"] = spot.get("tags", {})
    enriched["enrichment_confidence"] = confidence
    return enriched


def _summarize(records: list[dict]) -> None:
    n = len(records)
    invalid = sum(1 for r in records if r.get("is_valid_surf_spot") is False)
    valid_n = n - invalid
    print()
    print("=" * 60)
    print(f"Enrichment summary ({n} spots; {valid_n} valid, {invalid} flagged invalid)")
    print("=" * 60)
    def pct(f):
        # Percentages are computed over valid spots only — counting invalid
        # spots as "unresolved" would distort the numbers.
        valid = [r for r in records if r.get("is_valid_surf_spot") is not False]
        return f"{100 * sum(1 for r in valid if f(r)) / max(len(valid), 1):.0f}%"
    print(f"  orientation resolved:       {pct(lambda r: r.get('orientation_deg') is not None)}")
    manual_n = sum(1 for r in records
                   if r.get("is_valid_surf_spot") is not False
                   and r.get("orientation_source") == "manual")
    if manual_n:
        print(f"    manual overrides:         {manual_n}")
    print(f"  swell window resolved:      {pct(lambda r: r.get('optimal_swell_dir') is not None)}")
    print(f"    raycast-resolved:         {pct(lambda r: r.get('optimal_swell_dir') is not None and r.get('swell_window_source') != 'orientation_derived')}")
    print(f"    orientation-derived:      {pct(lambda r: r.get('swell_window_source') == 'orientation_derived')}")
    print(f"  nearest buoy assigned:      {pct(lambda r: r.get('nearest_buoy_id'))}")
    print(f"  nearest tide station ≤50km: {pct(lambda r: r.get('nearest_tide_station_id'))}")
    print("=" * 60)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    # Default: re-enrich the existing spots_enriched.json when it exists so
    # that cleanup_spots and verify_spots results carry through. Otherwise
    # bootstrap from spots_seed.json.
    if args.input is None:
        if DEFAULT_ENRICHED_OUTPUT.exists():
            args.input = DEFAULT_ENRICHED_OUTPUT
            log.info("enrich: resuming from existing enriched file %s", args.input)
        elif DEFAULT_OUTPUT.exists():
            args.input = DEFAULT_OUTPUT
            log.info("enrich: bootstrapping from seed file %s", args.input)
        else:
            log.error("Neither %s nor %s exists. Run `python -m pipeline.seed_spots` first.",
                      DEFAULT_ENRICHED_OUTPUT, DEFAULT_OUTPUT)
            return 1

    if not args.input.exists():
        log.error("Input file %s does not exist.", args.input)
        return 1

    spots = json.loads(args.input.read_text())
    if args.limit:
        spots = spots[: args.limit]
    verified_n = sum(1 for s in spots if _is_verified(s))
    log.info("Enriching %d spots from %s (%d LLM-verified, will preserve %s)",
             len(spots), args.input, verified_n, sorted(_VERIFIED_FIELDS))

    # When --skip-raycast is set, carry forward arcs from a prior full run
    # so dev iteration doesn't wipe 30+ min of ray-cast work. We explicitly
    # *skip* orientation-derived arcs — those are cheap to recompute from
    # the fallback, and carrying them forward would persist stale arcs
    # whenever orientation changes (e.g. the hemisphere flip correcting a
    # barrier-island spot that geocoded to the bay side).
    prior_arcs: dict[str, dict] = {}
    if args.skip_raycast and args.output.exists():
        try:
            prior = json.loads(args.output.read_text())
            for rec in prior:
                name = rec.get("name")
                if not name:
                    continue
                if rec.get("swell_window_source") == "orientation_derived":
                    continue  # recompute from (possibly-corrected) orientation
                prior_arcs[name] = {
                    "swell_window_arcs": rec.get("swell_window_arcs") or [],
                    "optimal_swell_dir": rec.get("optimal_swell_dir"),
                    "swell_window_source": rec.get("swell_window_source"),
                    "swell_window_confidence": (
                        (rec.get("enrichment_confidence") or {}).get("swell_window", 0.0)
                    ),
                }
            carried = sum(1 for v in prior_arcs.values() if v["swell_window_arcs"])
            log.info(
                "enrich: --skip-raycast; carrying %d ray-cast arc sets from %s",
                carried, args.output,
            )
        except (json.JSONDecodeError, OSError) as e:
            log.warning("enrich: could not load prior arcs from %s: %s", args.output, e)

    try:
        from tqdm import tqdm
        iterator = tqdm(spots, desc="enrich", unit="spot")
    except ImportError:
        iterator = spots

    enriched = [_enrich_one(spot, args.skip_raycast, prior_arcs, args.allow_tier_demotion)
                for spot in iterator]

    # Count + strip the transient preserve-guard markers before writing.
    preserved_n = _strip_preserve_markers(enriched)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(enriched, indent=2, ensure_ascii=False))
    log.info("Wrote %d enriched spots to %s", len(enriched), args.output)
    _summarize(enriched)
    if args.allow_tier_demotion:
        demoted_n = sum(1 for s, r in zip(spots, enriched)
                        if s.get("swell_window_source") in _PRESERVE_TIERS
                        and r.get("swell_window_source") not in _PRESERVE_TIERS)
        print(f"--allow-tier-demotion: DEMOTED {demoted_n} spots off the nwps/cdip_mop tiers "
              "to raycast/orientation_derived (guard bypassed)")
    else:
        print(f"preserved {preserved_n} spots on nwps/cdip_mop tiers "
              "(would have been demoted to raycast)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
