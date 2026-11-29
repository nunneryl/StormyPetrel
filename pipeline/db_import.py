"""Push enriched spots + forecasts / buoys / tides to Supabase.

Reads the local pipeline output (spots_enriched.json, ratings.json,
buoys.json, tides.json) and upserts into the corresponding Supabase
tables defined in migrations/001_initial_schema.sql.

Authentication: reads SUPABASE_URL and SUPABASE_SERVICE_KEY from the
environment. Never log or echo the key. The service-role key bypasses
RLS so this script does NOT require row-level-security policies on the
target tables.

CLI:
    python -m pipeline.db_import                # everything but tide_predictions
    python -m pipeline.db_import --spots-only
    python -m pipeline.db_import --forecasts-only
    python -m pipeline.db_import --all           # explicit (default)
    python -m pipeline.db_import --tides-only    # by hand only: tide_predictions

TIDE_PREDICTIONS IS NO LONGER WRITTEN BY THE PIPELINE (from the change after the 23 Nov 2026
accuracy report). Nothing reads the table: the spot page's tide chart is drawn from each forecast
row's tide_level_ft (frontend/components/TideChart.tsx), and the ratings take the tide from
tides.json, which forecast/tides.py still fetches every run. The table grew about 0.7 MB a day
for nothing. Its rows from 21 Apr to 31 Oct are archived in the retention-archive bucket
(pipeline/retention.py, 679,186 rows); November's are archived once the month is complete. No
row is deleted here. --tides-only still writes it, for a deliberate one-off by hand.
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

from .cleanup_spots import load_excluded_names
from .descriptions import description_payload, description_signature, is_v2, render
from .config import (
    BUOYS_FORECAST_FILE,
    COORD_DERIVED_DIST_TOLERANCE_KM,
    DEFAULT_ENRICHED_OUTPUT,
    NWPS_FRESHNESS_FILE,
    NWPS_READS_FILE,
    RATINGS_FILE,
    TIDES_FORECAST_FILE,
    TIDE_TIME_ZONE,
)

log = logging.getLogger("pipeline.db_import")

_SLUG_RE = re.compile(r"[^a-z0-9]+")
_DEFAULT_BATCH = 200

# Safety cap on per-run spot deletions driven by excluded_spots.json. A run
# that would delete more than this many rows almost certainly means the
# exclusion file is truncated, swapped, or corrupted — so we refuse rather
# than wipe the roster. Routine deletes are 1-2 at a time; bump only with a
# deliberate reason.
SAFETY_DELETE_CAP = 10

# Every column each upsert below can send, by table, in the order its record is built. The
# column preflight (pipeline/column_preflight.py) checks these against the live tables at the
# start of a run, before the fetch, so a migration that was never applied is found before it
# can refuse an upsert. test_column_preflight.py holds each list to what its builder really
# sends: a column added to a builder but not here fails the suite rather than slip past the
# check. The spots upsert also sends back columns read from the live table itself (the
# preserve merge in import_spots); those exist by construction, so they are not listed.
WRITTEN_COLUMNS: dict[str, tuple[str, ...]] = {
    "buoys": ("id", "lat", "lng", "name"),
    "spots": (
        "slug", "name", "lat", "lng", "state", "region", "swell_window_arcs", "data_sources",
        "orientation_deg", "offshore_wind_deg", "optimal_swell_dir",
        "break_type", "break_type_source", "break_type_source_url", "break_type_evidence",
        "bottom", "bottom_source", "bottom_source_url", "bottom_evidence",
        "tide_preference", "tide_preference_source", "tide_preference_source_url",
        "tide_preference_evidence", "crowd_factor", "hazards",
        "nearest_buoy_id", "nearest_buoy_dist_km",
        "nearest_tide_station_id", "nearest_tide_station_dist_km",
        "nwps_wfo", "time_zone", "fallback_buoy_ids", "swell_window_source",
        "tide_height_suppressed",
        "review_status", "description", "description_signature",
    ),
    "forecasts": (
        "spot_id", "valid_time", "hs", "tp", "dp", "wind_speed", "wind_dir",
        "swell_hs", "swell_tp", "swell_dp",
        "swell_1_hs", "swell_1_tp", "swell_1_dp", "swell_2_hs", "swell_2_tp", "swell_2_dp",
        "swell_3_hs", "swell_3_tp", "swell_3_dp", "wind_wave_hs", "wind_wave_tp", "wind_wave_dp",
        "swell_source", "tide_level_ft", "tide_norm", "face_ft", "face_lo_ft", "face_hi_ft",
        "face_ft_raw", "face_correction_version", "dir_gain", "wind_mult", "tide_mult",
        "chop_ratio", "chop_mult", "period_quality", "effective_size_ft", "stars",
        "nwps_cycle", "source",
    ),
    "buoy_observations": (
        "buoy_id", "observed_at", "hs", "tp", "dp", "swell_hs", "swell_tp", "swell_dp",
        "wind_speed", "wind_dir", "water_temp",
    ),
    "tide_predictions": ("station_id", "predicted_at", "level_ft", "type"),
    "nwps_cycle_reads": ("wfo", "nwps_cycle", "read_at", "run_id", "subset_bytes",
                         "subset_sha256", "filter_headers", "file_last_modified", "file_bytes",
                         "head_error"),
    "nwps_office_freshness": ("fetched_at", "wfo", "run_id", "listing", "newest_listed",
                              "cycle_used", "source", "hours_behind", "age_h", "failed",
                              "stale_reason", "spots", "spots_written"),
}

# The ON CONFLICT key of each upsert. A key column can never be left out: the upsert has
# nothing to match rows on without it, so a missing key column fails exactly as before.
UPSERT_KEYS: dict[str, tuple[str, ...]] = {
    "buoys": ("id",),
    "spots": ("slug",),
    "forecasts": ("spot_id", "valid_time", "source"),
    "buoy_observations": ("buoy_id", "observed_at"),
    "tide_predictions": ("station_id", "predicted_at"),
    "nwps_cycle_reads": ("wfo", "nwps_cycle", "read_at"),
    "nwps_office_freshness": ("wfo", "fetched_at"),
}

# Names the column preflight's result file. Only when it is set does db_import leave anything
# out, so a run without the preflight (a manual or local one) sends every column, as before.
PREFLIGHT_RESULT_ENV = "COLUMN_PREFLIGHT_RESULT"


def _without(chunk: list[dict], leave_out, table: str) -> list[dict]:
    """The rows to send to *table*, minus the columns the start-of-run preflight found missing
    from it. With nothing to leave out, which is every normal run, this returns *chunk*
    itself: what is sent is exactly what was built."""
    drop = (leave_out or {}).get(table)
    if not drop:
        return chunk
    return [{k: v for k, v in r.items() if k not in drop} for r in chunk]


def preflight_leave_out(environ=None) -> dict[str, frozenset[str]]:
    """{table: columns} to leave out, read from the column preflight's result. Empty (send
    every column, as before) unless PREFLIGHT_RESULT_ENV names the result of a check that
    completed. Only non-key columns db_import writes can be named; anything else is ignored."""
    environ = os.environ if environ is None else environ
    path = environ.get(PREFLIGHT_RESULT_ENV)
    if not path:
        return {}
    try:
        result = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        log.warning("db_import: no column preflight result at %s (%s) — sending every column, "
                    "as before", path, type(e).__name__)
        return {}
    if not isinstance(result, dict) or result.get("status") != "checked":
        return {}
    out: dict[str, frozenset[str]] = {}
    for table, cols in (result.get("leave_out") or {}).items():
        if table not in WRITTEN_COLUMNS:
            continue
        drop = frozenset(cols) & (frozenset(WRITTEN_COLUMNS[table]) - frozenset(UPSERT_KEYS[table]))
        if drop:
            out[table] = drop
    return out


def _slugify(name: str) -> str:
    """Lowercase, hyphen-join, drop everything that isn't [a-z0-9-]."""
    if not name:
        return ""
    s = _SLUG_RE.sub("-", name.lower())
    return s.strip("-")


def get_client():
    """Return a configured supabase client. Raises if env vars are missing.

    Lazy-imports supabase so the module stays importable in environments
    without the dependency installed.
    """
    from supabase import create_client

    url = os.environ.get("SUPABASE_URL")
    key = os.environ.get("SUPABASE_SERVICE_KEY")
    if not url or not key:
        raise RuntimeError(
            "SUPABASE_URL and SUPABASE_SERVICE_KEY must be set in the environment"
        )
    return create_client(url, key)


# ---------------------------------------------------------------------------
# Spots
# ---------------------------------------------------------------------------

def _spot_record(spot: dict, tide_freshness: dict | None = None) -> dict:
    """Map a spots_enriched.json entry to a spots-table row.

    Returns a *partial* record — only includes keys whose source-of-truth
    is present in *spot*. The caller (`import_spots`) merges these
    partials with the current DB row so an absent key leaves the
    existing DB value untouched.

    Two distinct concerns are blended in this function:

    1. Source → DB column mapping. The block below lists every
       enriched-JSON key whose name matches a spots-table column.
       Adding a new source key (e.g. a future ``swell_window_confidence``)
       requires adding it here so it actually gets written from source.
    2. Preserve safety net. Handled in import_spots via SELECT * and a
       per-record merge — completely schema-wide, no list to maintain.
       So a column we DON'T add to this list is still safe from
       silent NULL: it'll just keep its existing DB value.

    Always-written keys (the upsert key, geometric anchors, and fields
    derived fresh every pipeline run): slug, name, lat, lng, state,
    region, swell_window_arcs, data_sources.

    review_status is DELIBERATELY NOT WRITTEN HERE. It used to be, as the
    literal "auto", which made the column incapable of holding a human
    review: a reviewer's verdict was overwritten by the next pipeline run,
    within 8 hours. It is not derived from source at all — nothing in
    spots_enriched.json produces it — so leaving it out of the partial
    record is exactly right, and concern (2) above then preserves whatever
    the DB holds. A brand-new spot has nothing to preserve, so import_spots
    seeds it "auto" at the one place a new row is identified.
    """
    # Tide freshness for THIS spot's station (honesty marker — never present old tides as current):
    #   tide_asof  = when the station's predictions were fetched (ISO), or None
    #   tide_stale = the data is aging/absent and could not be refreshed this run
    # None/None when the spot has no tide station; True when its station is missing from tides.json.
    _sid = spot.get("nearest_tide_station_id")
    _tf = (tide_freshness or {}).get(_sid) if _sid else None
    if not _sid:
        _tide_asof, _tide_stale = None, None
    elif _tf is None:
        _tide_asof, _tide_stale = None, True
    else:
        _tide_asof, _tide_stale = _tf.get("asof"), bool(_tf.get("stale"))
    rec = {
        "slug": _slugify(spot.get("name") or ""),
        "name": spot.get("name"),
        "lat": spot.get("lat"),
        "lng": spot.get("lng"),
        # state / region collapse to region_hint for now; aka_names left null
        # until we have a multi-name source.
        "state": spot.get("region_hint"),
        "region": spot.get("region_hint"),
        "swell_window_arcs": spot.get("swell_window_arcs") or [],
        # Provenance — what source produced each authoritative field. Lets
        # the frontend show "scrape from surf-forecast.com" or "manual".
        # Rebuilt fresh each pipeline run (always written).
        "data_sources": {
            "orientation_source": spot.get("orientation_source"),
            "verification_confidence": spot.get("verification_confidence"),
            "surf_forecast_url": spot.get("surf_forecast_url"),
            "swell_window_source": spot.get("swell_window_source"),
            # NWPS swell-DIRECTION provenance: "verified" (buoy trust PASS) vs "pending" (placed on
            # NWPS height, direction not yet buoy-verified — option B). Absent/None for non-nwps spots.
            "nwps_direction_status": spot.get("nwps_direction_status"),
            "tide_asof": _tide_asof,
            "tide_stale": _tide_stale,
            "coord_fix_applied": spot.get("coord_fix_applied", False),
            "sources": spot.get("sources") or {},
        },
    }
    # Source-to-DB column mapping: any enriched-JSON key in this list whose
    # name matches a spots-table column gets written through. Keys absent
    # from *spot* are not written; the preserve safety net in import_spots
    # fills them from the existing DB row at merge time. Concern (1)
    # from the docstring; concern (2) is import_spots' responsibility.
    # break_type travels with its source and citation; break_type_confidence does not travel
    # at all — migration 020 computes it in the database from break_type_source (see
    # _DB_MANAGED_COLUMNS). bottom is the same under migration 021. tide_preference travels
    # with its source and citation (migration 022).
    for k in (
        "orientation_deg", "offshore_wind_deg", "optimal_swell_dir",
        "break_type", "break_type_source", "break_type_source_url", "break_type_evidence",
        "bottom", "bottom_source", "bottom_source_url", "bottom_evidence",
        "tide_preference", "tide_preference_source", "tide_preference_source_url",
        "tide_preference_evidence", "crowd_factor", "hazards",
        "nearest_buoy_id", "nearest_buoy_dist_km",
        "nearest_tide_station_id", "nearest_tide_station_dist_km",
        "nwps_wfo", "time_zone",
    ):
        if k in spot:
            rec[k] = spot[k]
    # fallback_buoy_ids — the secondary NDBC buoy list (pipeline/enrichment/buoys.py). Mapped from
    # source like nearest_buoy_id above so the real list reaches the DB instead of the column only ever
    # being [] (from validation) or preserved-from-DB. Coerced to [] (never NULL) so a spot with no
    # fallbacks matches migration 013's DEFAULT '{}'. Only an absent key falls through to the
    # preserve/coord-derived-exclude path, exactly as nearest_buoy_id does.
    if "fallback_buoy_ids" in spot:
        rec["fallback_buoy_ids"] = spot["fallback_buoy_ids"] or []
    # Swell-source provenance as a top-level flag for the frontend's CDIP
    # attribution. Only the non-default source is persisted; orientation-derived
    # (the default) stays NULL per migration 010. Full verbatim provenance for
    # every spot still lives in data_sources.swell_window_source above.
    _sws = spot.get("swell_window_source")
    rec["swell_window_source"] = _sws if _sws and _sws != "orientation_derived" else None
    # The tide's timing but not its height (migration 034): written true or false on every spot,
    # never left to the preserve merge, so a spot whose flag is dropped from the roster reads
    # false at the next import. The roster carries the key only where it is true (enrich).
    rec["tide_height_suppressed"] = bool(spot.get("tide_height_suppressed"))
    return rec


# Columns that are DB-managed and must never be sent back through the
# upsert: the auto-incrementing PK, the trigger-derived PostGIS geometry,
# the timestamp columns, and break_type_confidence and bottom_confidence,
# which migrations 020 and 021 make GENERATED columns computed from their
# sources — Postgres refuses any write to them, so sending back the value the
# SELECT read would fail the whole spots upsert. Anything else in the spots table is treated
# as preserve-by-default: an absent key in the source dict gets filled
# from the current DB row at merge time. That's the schema-wide
# generic rule — adding a new column to the schema can't reopen the
# silent-NULL bug class because the preserve happens by SELECT *,
# not by name list.
_DB_MANAGED_COLUMNS = frozenset({"id", "geom", "created_at", "updated_at",
                                 "break_type_confidence", "bottom_confidence"})

# Coordinate-DERIVED fields: their value is only meaningful for the coords they were computed from.
# The preserve-merge must NOT resurrect them from the DB when a spot's coordinates have changed, or a
# stale value silently rides the new location — how a Newport-Beach buoy stayed on a spot moved to New
# Jersey, and how North Jetty kept nwps_wfo=mlb at San Diego coords. On a coord change these are left
# absent (→ NULLed) so the next enrich recomputes them: a transient null beats a confidently-wrong value.
_COORD_DERIVED_FIELDS = frozenset({
    "nearest_buoy_id", "nearest_buoy_dist_km", "fallback_buoy_ids",
    "nearest_tide_station_id", "nearest_tide_station_dist_km", "nwps_wfo",
})
# Above this many degrees of lat/lng movement we consider the coordinates "changed" — comfortably over
# DB numeric round-trip (~1e-6) and well under any move that could change the nearest buoy/tide (~1e-3).
_COORD_CHANGE_EPS = 1e-4


def _coords_changed(rec: dict, base: dict) -> bool:
    """True when rec's lat/lng differ materially from the stored DB row's — i.e. the spot moved and its
    coord-derived fields can no longer be trusted. False (conservative: preserve) if either is missing."""
    try:
        return (abs(float(rec["lat"]) - float(base["lat"])) > _COORD_CHANGE_EPS
                or abs(float(rec["lng"]) - float(base["lng"])) > _COORD_CHANGE_EPS)
    except (KeyError, TypeError, ValueError):
        return False


def description_columns(rec: dict) -> tuple[str, str, list[str]]:
    """(text, signature, problems): the description template t4 gives *rec*, its v2 signature, and
    every way the text fails generate_descriptions' output check ([] passes).

    THE PIPELINE WRITES THE DESCRIPTIONS. They are template text from committed facts only (no
    model), so import_spots renders and writes them on every run, with their signature: a change to
    the template or to anything a description states reaches the pages on the next run, and nothing
    is left blank waiting for a manual step. `rec` is the roster's record before the database fills
    it, the same view pipeline/generate_descriptions.py renders from, so the two always agree (and
    tests/test_descriptions_current.py holds the committed spot_descriptions.json to it)."""
    from .generate_descriptions import check_description     # lazily: it imports this module
    payload = description_payload(rec)
    text = render(payload)
    return text, description_signature(payload), check_description(text, payload)


def description_blank_reason(rec: dict, base: dict) -> str | None:
    """Why the stored description must be blanked this run, or None to leave it.

    `rec` is the record as the ROSTER gives it, before the merge fills absent keys from the database,
    so the payload here is exactly the one generate_descriptions built from the same roster (both use
    pipeline/descriptions.py). Only a v2 signature is compared, and only generate_descriptions writes
    one, together with the text it describes. A version-1 or missing signature means "written before
    v2": that text is left alone until the generator rewrites it, so merging the v2 change blanks
    nothing. A description that is already blank needs no blanking."""
    stored = base.get("description_signature")
    if not is_v2(stored) or not base.get("description"):
        return None
    current = description_signature(description_payload(rec))
    return None if stored == current else f"signature {stored} != {current}"


# Coarse global backstop for GROSS corruption (the ~3800-4000 km fabrications), deliberately NOT
# regional. The precise per-spot detector is the tolerance check below (recompute vs stored, 5 km): it
# catches a fabricated 22 km next to a 4000 km truth regardless of magnitude. This cap only needs to sit
# comfortably above the farthest LEGITIMATE pairing and far below the fabrications. The farthest legit
# pairing today is Siesta Key ↔ buoy 42039 at 381 km (sparse SW-Florida Gulf coverage), so 400 left only
# 19 km of headroom — one snapshot-coordinate wobble from false-flagging a real spot. 500 keeps ~120 km
# of headroom over the farthest legit spot while still catching the 3800 km+ corruption by a >7x margin.
# A REGIONAL cap (matching BUOY_CAP_KM) was rejected: all 8 spots that sit >300 km from their buoy have a
# 150 km regional cap, so a regional backstop would NULL every one of them — including the legit Siesta
# Key ↔ 42039 pairing — while adding nothing the tolerance check doesn't already do. (Those 8 already sit
# ABOVE their 150 km ASSIGNMENT cap, a stale-assignment symptom to fix by re-running enrichment / widening
# the SW-Florida Gulf cap — see _regional_cap_km's lng<-83 gate — not by conflating policy with corruption.)
_COORD_DERIVED_SANE_CAP_KM = 500.0


def _validate_coord_derived(records: list[dict]) -> int:
    """Item 4 — the check whose absence let a fabricated 22 km persist next to a 4000 km truth.

    For every record with a nearest buoy / tide station, recompute the great-circle distance to the
    station's ACTUAL coordinates (from the committed buoy snapshot / tide-station metadata) and NULL the
    pairing when the stored distance disagrees by more than COORD_DERIVED_DIST_TOLERANCE_KM, or the true
    distance exceeds _COORD_DERIVED_SANE_CAP_KM. NULL (not keep) so the next enrich reassigns from the
    correct location. Degrades to a no-op when the snapshot / tide metadata are absent (logged), so it
    can't fail a CI run that lacks them. Returns the number of pairings NULLed."""
    from .geo import haversine_m
    from .enrichment.geodata import load_buoy_snapshot, load_tide_stations

    buoys = load_buoy_snapshot()
    tides = {str(s["id"]).lower(): s for s in load_tide_stations()}
    if not buoys and not tides:
        log.info("db_import: coord-derived validation skipped — no buoy snapshot or tide-station "
                 "metadata present (run pipeline.snapshot_buoys / download geodata to enable)")
        return 0

    tol = COORD_DERIVED_DIST_TOLERANCE_KM
    flagged = 0

    def _check(rec, station, id_field, dist_field, extra_null=()):
        lat, lng = rec.get("lat"), rec.get("lng")
        if lat is None or lng is None or station is None:
            return False   # can't compute → don't touch (conservative; incomplete metadata is not proof)
        gc = haversine_m(lat, lng, station["lat"], station["lng"]) / 1000.0
        stored = rec.get(dist_field)
        reason = None
        if gc > _COORD_DERIVED_SANE_CAP_KM:
            reason = f"great-circle {gc:.0f} km exceeds {_COORD_DERIVED_SANE_CAP_KM:.0f} km"
        elif stored is not None and abs(gc - stored) > tol:
            reason = f"stored {stored:.1f} km vs great-circle {gc:.1f} km"
        if reason:
            log.warning("db_import: spot %r %s=%s inconsistent (%s) — NULLing the stale pairing",
                        rec.get("name"), id_field, rec.get(id_field), reason)
            rec[id_field] = None
            rec[dist_field] = None
            for k in extra_null:
                rec[k] = [] if k == "fallback_buoy_ids" else None
            return True
        return False

    for rec in records:
        bid = rec.get("nearest_buoy_id")
        if bid and buoys and _check(rec, buoys.get(str(bid).lower()), "nearest_buoy_id",
                                    "nearest_buoy_dist_km", extra_null=("fallback_buoy_ids",)):
            flagged += 1
        tid = rec.get("nearest_tide_station_id")
        if tid and tides and _check(rec, tides.get(str(tid).lower()), "nearest_tide_station_id",
                                    "nearest_tide_station_dist_km"):
            flagged += 1

    if flagged:
        log.warning("db_import: NULLed %d inconsistent coord-derived pairing(s) at import — their "
                    "stored distance did not match the station's actual location", flagged)
    return flagged


def _fetch_existing_spots(client) -> dict[str, dict]:
    """Return ``{slug: {col: value}}`` for every existing spot, stripped of
    DB-managed columns.

    Pulled once per import_spots call. The per-row merge then fills any
    column absent from the partial source-derived record with the existing
    DB value, so a column the source doesn't carry is never NULLed by the
    upsert. Pages through Supabase's default 1000-row cap defensively
    (the roster is 648 today — the committed spots_enriched.json count —
    but a future expansion shouldn't silently truncate).

    Uses ``select("*")`` deliberately: any column added to the spots
    schema later is automatically preserved here without touching this
    function or maintaining a separate at-risk list. The 13-column
    hardcoded list this replaces could go stale with every schema
    migration; ``*`` can't.
    """
    out: dict[str, dict] = {}
    page = 1000
    offset = 0
    while True:
        rows = (
            client.table("spots")
            .select("*")
            .range(offset, offset + page - 1)
            .execute()
        )
        data = rows.data or []
        for r in data:
            slug = r.pop("slug", None)
            if not slug:
                continue
            for k in _DB_MANAGED_COLUMNS:
                r.pop(k, None)
            out[slug] = r
        if len(data) < page:
            break
        offset += page
    return out


def _dedupe_by_slug(records: list[dict]) -> tuple[list[dict], list[tuple[str, str]]]:
    """Drop slug-duplicates from *records* (keeping the first occurrence) and
    return ``(unique, collisions)``. Two spot names can produce the same slug
    when they differ only in characters _slugify strips (Unicode apostrophes,
    diacritics, punctuation). Without this dedup, supabase-py upserts a batch
    with two rows that share the unique-key value and Postgres rejects the
    whole batch with ``21000 ON CONFLICT DO UPDATE command cannot affect row
    a second time``.
    """
    seen: dict[str, dict] = {}
    collisions: list[tuple[str, str]] = []
    for r in records:
        slug = r.get("slug")
        if not slug:
            continue
        if slug in seen:
            collisions.append((slug, r.get("name") or "(unnamed)"))
        else:
            seen[slug] = r
    return list(seen.values()), collisions


def _dedupe_by_keys(records: list[dict], keys: tuple[str, ...]) -> tuple[list[dict], int]:
    """Drop records whose composite key tuple repeats; keep the first.
    Returns ``(unique, dropped_count)``. Same Postgres "21000 ON CONFLICT
    can't affect a row twice" failure mode as _dedupe_by_slug, just for
    multi-column unique constraints (forecasts, buoys, tides).
    """
    seen: set[tuple] = set()
    out: list[dict] = []
    dropped = 0
    for r in records:
        k = tuple(r.get(k_) for k_ in keys)
        if k in seen:
            dropped += 1
            continue
        seen.add(k)
        out.append(r)
    return out, dropped


def _excluded_slugs() -> set[str]:
    """Slugs derived from `excluded_spots.json` names.

    The same `_slugify` rule that maps a record's name to its DB slug also
    maps an excluded entry to the slug we want to skip / delete. Curly
    quotes etc. are already folded by `load_excluded_names` via
    `normalize_name`. Empty results (file missing, empty file) are fine
    — the caller short-circuits to a no-op.
    """
    excluded = load_excluded_names()
    return {_slugify(name) for name in excluded if name}


def _find_excluded_in_db(client, excluded_slugs: set[str]) -> list[dict]:
    """Return rows in `spots` whose slug appears in the exclusion list.

    Used pre-flight by `import_spots` to (a) enforce the safety cap before
    we touch anything and (b) drive the deletion + log lines after the
    upsert.
    """
    if not excluded_slugs:
        return []
    result = (
        client.table("spots")
        .select("slug,name")
        .in_("slug", sorted(excluded_slugs))
        .execute()
    )
    return result.data or []


def _read_forecast_json(path: Path, label: str):
    """Load a forecast JSON file, or return None (logged) when it is ABSENT — so db_import ships the
    tables it CAN (spots + whatever was fetched) instead of crashing if a fetch step was cut short
    (e.g. the fetch_all STEP timed out mid-fetcher and left a forecast file unwritten, then db_import
    ran via `if: !cancelled()`). A present-but-EMPTY file loads normally and imports 0 rows — sane,
    never bad rows. Spots (the committed enriched input) are NOT routed through this — a missing spots
    file is a real error worth failing on."""
    if not Path(path).exists():
        log.warning("db_import: %s file missing (%s) — skipping that table (fetch likely cut short)",
                    label, path)
        return None
    try:
        return json.loads(Path(path).read_text())
    except (OSError, json.JSONDecodeError) as e:
        log.warning("db_import: %s file unreadable (%s: %s) — skipping that table", label, path, e)
        return None


def _load_tide_freshness(tides_path: Path = TIDES_FORECAST_FILE) -> dict[str, dict]:
    """{station_id: {"asof", "stale"}} from tides.json, for the data_sources freshness marker.
    Empty when tides.json is absent/unreadable — then every spot with a tide station reads
    tide_stale=True (honest: the tide fetch produced nothing this run)."""
    try:
        tides = json.loads(Path(tides_path).read_text())
    except (OSError, json.JSONDecodeError):
        return {}
    return {sid: {"asof": d.get("asof") or d.get("fetched_at"), "stale": bool(d.get("stale"))}
            for sid, d in tides.items() if isinstance(d, dict)}


def import_spots(client, spots_path: Path = DEFAULT_ENRICHED_OUTPUT,
                 batch_size: int = _DEFAULT_BATCH, leave_out=None) -> int:
    """Upsert valid spots from the enriched JSON, then delete any DB rows
    whose slug appears in `excluded_spots.json`.

    Excluded slugs are filtered out of the upsert pass too, so a stale
    `spots_enriched.json` that still contains an excluded entry can't
    resurrect a row that the deletion pass is about to remove. Skips
    invalid + unnamed records as before. Aborts before any write if the
    pre-flight delete count exceeds `SAFETY_DELETE_CAP`.
    """
    spots = json.loads(Path(spots_path).read_text())
    tide_freshness = _load_tide_freshness()
    valid = [
        s for s in spots
        if s.get("name")
        and s.get("lat") is not None
        and s.get("lng") is not None
        and s.get("is_valid_surf_spot") is not False
    ]
    records = [_spot_record(s, tide_freshness) for s in valid]
    records, collisions = _dedupe_by_slug(records)
    if collisions:
        log.warning(
            "spots: %d slug collision(s) — keeping the first occurrence in each:",
            len(collisions),
        )
        for slug, name in collisions:
            log.warning("  slug=%r duplicated by %r — dropped", slug, name)

    excluded_slugs = _excluded_slugs()

    # Pre-flight: check the deletion count BEFORE we upsert anything so a
    # corrupted exclusion file aborts the whole spot pass instead of
    # leaving a half-applied state.
    to_delete = _find_excluded_in_db(client, excluded_slugs)
    if len(to_delete) > SAFETY_DELETE_CAP:
        raise RuntimeError(
            f"spots: refusing to delete {len(to_delete)} rows in one run "
            f"(cap is {SAFETY_DELETE_CAP}). This usually means "
            f"excluded_spots.json is truncated, swapped, or corrupted. "
            f"Inspect the file and retry; raise SAFETY_DELETE_CAP only with a "
            f"deliberate reason. Excluded slugs targeted: "
            f"{[r['slug'] for r in to_delete]}"
        )

    # Drop excluded rows from the upsert so a stale `spots_enriched.json`
    # doesn't refill what we're about to delete.
    pre_excl = len(records)
    records = [r for r in records if r["slug"] not in excluded_slugs]
    skipped_excluded = pre_excl - len(records)

    # SELECT-then-merge: fill in any at-risk column absent from the partial
    # record with the current DB value. PostgREST bulk-upsert NULLs any key
    # missing from a row, so without this merge any column not carried in
    # every spots_enriched.json entry would silently NULL across the roster
    # — the exact bug that mass-NULLed nearest_tide_station_id (see
    # docs/tide_mapping_rebuild_report.md).
    existing = _fetch_existing_spots(client)
    filled_any = 0
    coord_moved = 0
    desc_nulled = 0
    desc_changed = 0
    desc_rejected: list[str] = []
    for rec in records:
        base = existing.get(rec["slug"])
        # The description and its signature, rendered from the roster's view of the spot BEFORE the
        # merge below fills absent keys from the database (see description_columns). A text that
        # fails the output check is not written: the stored one stays while its signature still
        # matches, and is blanked when it does not (description_blank_reason), as before.
        text, signature, problems = description_columns(rec)
        if not problems:
            rec["description"], rec["description_signature"] = text, signature
            if base and (base.get("description"), base.get("description_signature")) != (text, signature):
                desc_changed += 1
        else:
            desc_rejected.append(f"{rec['slug']} ({'; '.join(problems)})")
            if not base:
                # Every row of a batch carries the same keys (PostgREST NULLs a missing one anyway).
                rec["description"], rec["description_signature"] = None, None
        if not base:
            # Brand-new spot: nothing to preserve. review_status is the one column whose
            # value is CREATED here rather than carried from source, so seed it. Two
            # reasons it is set here and not in _spot_record: setting it there wrote
            # "auto" over a human's verdict on EVERY run, and leaving it unset everywhere
            # would give this chunk a ragged key set — PostgREST NULLs a key missing from
            # one row of a batch, which is the exact bug this whole merge exists to
            # prevent, so a new spot would land NULL-reviewed rather than 'auto'.
            rec.setdefault("review_status", "auto")
            continue
        moved = _coords_changed(rec, base)
        if moved:
            coord_moved += 1
        # Before the merge below fills absent keys from the database: see description_blank_reason.
        blank_reason = description_blank_reason(rec, base) if problems else None
        for k, v in base.items():
            if k not in rec:
                # Never resurrect a coord-derived value onto a spot whose coordinates have moved —
                # leave it absent so the upsert NULLs it and the next enrich recomputes it.
                if moved and k in _COORD_DERIVED_FIELDS:
                    continue
                rec[k] = v
                filled_any += 1

        # Only when the template's text failed the check: a stored description whose v2 signature no
        # longer matches states something that has changed (a beach break corrected to reef), so it
        # is blanked rather than left to contradict the page. Its signature is carried through.
        if blank_reason:
            rec["description"] = None
            desc_nulled += 1
            log.info("spots: %s description blanked (%s)", rec["slug"], blank_reason)

    if coord_moved:
        log.info("spots: %d record(s) moved coordinates — their absent coord-derived fields "
                 "(buoy/tide/nwps_wfo) were left NULL to force a recompute, not preserved", coord_moved)
    if desc_changed:
        log.info("spots: %d description(s) rewritten (the template or a fact they state changed)",
                 desc_changed)
    if desc_rejected:
        log.warning("spots: %d description(s) failed the output check and were not written: %s",
                    len(desc_rejected), "; ".join(desc_rejected[:10])
                    + (f" … and {len(desc_rejected) - 10} more" if len(desc_rejected) > 10 else ""))
    if desc_nulled:
        log.warning("spots: blanked %d description(s) whose v2 signature no longer matches the roster "
                    "and whose new text failed the output check", desc_nulled)

    # Item 4: reject any stored buoy/tide pairing whose distance can't be reproduced from the station's
    # actual coordinates, before it reaches the DB.
    _validate_coord_derived(records)

    log.info(
        "spots: upserting %d records (skipped %d invalid/unnamed, %d slug collisions, %d excluded, %d cols filled from DB)",
        len(records), len(spots) - len(valid), len(collisions), skipped_excluded, filled_any,
    )

    written = 0
    for i in range(0, len(records), batch_size):
        chunk = records[i:i + batch_size]
        client.table("spots").upsert(_without(chunk, leave_out, "spots"), on_conflict="slug").execute()
        written += len(chunk)

    # Deletion pass — DB rows matching an excluded entry. The cams FK is
    # `ON DELETE SET NULL` (per docs/spot_delete_workflow.sql) so any cam
    # that still references the slug just gets unassigned, and forecasts
    # CASCADE off automatically.
    if to_delete:
        for row in to_delete:
            log.warning("removing spot: %s (%s)", row["slug"], row.get("name") or "(unnamed)")
        client.table("spots").delete().in_(
            "slug", [row["slug"] for row in to_delete]
        ).execute()

    return written


def _spot_id_map(client) -> dict[str, int]:
    """Fetch name → id map for downstream foreign-key resolution.

    Paginated: Supabase caps select() at 1000 rows by default; for the 648
    spots on the roster today one page is enough but we loop just in case.
    """
    by_name: dict[str, int] = {}
    page_size = 1000
    offset = 0
    while True:
        result = (
            client.table("spots")
            .select("id,name")
            .range(offset, offset + page_size - 1)
            .execute()
        )
        rows = result.data or []
        if not rows:
            break
        for r in rows:
            if r.get("name"):
                by_name[r["name"]] = r["id"]
        if len(rows) < page_size:
            break
        offset += page_size
    return by_name


# ---------------------------------------------------------------------------
# Forecasts (NWPS-derived hourly ratings)
# ---------------------------------------------------------------------------

def import_forecasts(client, ratings_path: Path = RATINGS_FILE,
                     batch_size: int = _DEFAULT_BATCH * 5, leave_out=None) -> int:
    """Upsert per-spot hourly forecasts from ratings.json."""
    ratings = _read_forecast_json(ratings_path, "ratings")
    if ratings is None:
        return 0
    by_name = _spot_id_map(client)

    records: list[dict] = []
    skipped_unknown = 0
    skipped_unknown_names: list[str] = []
    for spot_name, hours in ratings.items():
        spot_id = by_name.get(spot_name)
        if spot_id is None:
            skipped_unknown += 1
            skipped_unknown_names.append(spot_name)
            continue
        for h in hours:
            vt = h.get("valid_time")
            if not vt:
                continue
            records.append({
                "spot_id": spot_id,
                "valid_time": vt,
                "hs": h.get("hs"),
                "tp": h.get("tp"),
                "dp": h.get("dp"),
                "wind_speed": h.get("wind_speed"),
                "wind_dir": h.get("wind_dir"),
                "swell_hs": h.get("swell_hs"),
                "swell_tp": h.get("swell_tp"),
                "swell_dp": h.get("swell_dp"),
                "swell_1_hs": h.get("swell_1_hs"),
                "swell_1_tp": h.get("swell_1_tp"),
                "swell_1_dp": h.get("swell_1_dp"),
                "swell_2_hs": h.get("swell_2_hs"),
                "swell_2_tp": h.get("swell_2_tp"),
                "swell_2_dp": h.get("swell_2_dp"),
                "swell_3_hs": h.get("swell_3_hs"),
                "swell_3_tp": h.get("swell_3_tp"),
                "swell_3_dp": h.get("swell_3_dp"),
                "wind_wave_hs": h.get("wind_wave_hs"),
                "wind_wave_tp": h.get("wind_wave_tp"),
                "wind_wave_dp": h.get("wind_wave_dp"),
                "swell_source": h.get("swell_source"),
                "tide_level_ft": h.get("tide_level_ft"),
                "tide_norm": h.get("tide_norm"),
                "face_ft": h.get("face_ft"),
                # RETIRED (migration 023; 024 drops them). The site prints the ladder step
                # face_ft falls in, at every spot. EXPLICIT None, not a missing key: the
                # upsert would keep the band an earlier run wrote for this hour, and a stale
                # band beside a fresh face_ft is the two-meanings problem this retired.
                "face_lo_ft": None,
                "face_hi_ft": None,
                # Provenance (migration 017). PASSED THROUGH, NEVER DERIVED: it would be easy
                # to write `h.get("face_ft_raw", h.get("face_ft"))` and have the column always
                # populated, and that is exactly the bug this pair exists to prevent — a seam
                # that corrected the face but failed to stamp the raw would then be papered
                # over here, and the row would read as clean. If the seam did not write these,
                # the correct value is NULL: "this row's correction state is unknown".
                "face_ft_raw": h.get("face_ft_raw"),
                "face_correction_version": h.get("face_correction_version"),
                "dir_gain": h.get("dir_gain"),
                "wind_mult": h.get("wind_mult"),
                "tide_mult": h.get("tide_mult"),
                "chop_ratio": h.get("chop_ratio"),
                "chop_mult": h.get("chop_mult"),
                "period_quality": h.get("period_quality"),
                "effective_size_ft": h.get("effective_size_ft"),
                "stars": h.get("stars"),
                # The NWPS cycle that produced this hour (migration 019). The database refuses
                # to let an older cycle overwrite a row a newer one wrote.
                "nwps_cycle": h.get("nwps_cycle"),
                "source": "nwps",
            })

    records, deduped = _dedupe_by_keys(records, ("spot_id", "valid_time", "source"))
    log.info(
        "forecasts: upserting %d rows (%d spots in ratings.json had no spots-table row, %d intra-batch duplicates dropped)",
        len(records), skipped_unknown, deduped,
    )
    # NAME the skipped ones. The count above is easy to scroll past, and this is a
    # condition someone has to ACT on rather than watch: the join is by name, so a spot
    # whose name changed in spots_enriched.json without its DB row following (db_import
    # upserts on the DERIVED slug, so a rename inserts a new row and orphans the old one)
    # silently stops receiving forecasts. That is how st-andews-park and cape-san-b-liss
    # went three weeks with an empty page while every run reported success.
    if skipped_unknown_names:
        log.warning(
            "forecasts: %d spot(s) in ratings.json have no spots-table row — they receive "
            "NO forecast rows at all and their pages render empty: %s",
            len(skipped_unknown_names), ", ".join(sorted(skipped_unknown_names)),
        )
    # SENT IS NOT WRITTEN. Migration 019's trigger skips, row by row, any row a NEWER nwps_cycle
    # already wrote; PostgREST then returns only the rows it applied. That shortfall is the
    # rule working — an older cycle kept off newer data — not an error, and nothing here or
    # downstream treats it as one. It is counted and logged so it is visible, and the applied
    # count is what this returns. A response without a row list (never seen from PostgREST;
    # possible from a test double) counts as applied in full, since nothing says otherwise.
    sent = applied = 0
    for i in range(0, len(records), batch_size):
        chunk = records[i:i + batch_size]
        res = client.table("forecasts").upsert(
            _without(chunk, leave_out, "forecasts"), on_conflict="spot_id,valid_time,source"
        ).execute()
        rows = getattr(res, "data", None)
        sent += len(chunk)
        applied += len(rows) if isinstance(rows, list) else len(chunk)
    kept = sent - applied
    if kept:
        log.info(
            "forecasts: %d of %d rows sent were NOT applied — a newer NWPS cycle already wrote "
            "them, and the database kept it (migration 019). Expected when a run falls back "
            "to an older cycle; not an error.", kept, sent)
    return applied


# ---------------------------------------------------------------------------
# Buoys
# ---------------------------------------------------------------------------

def _buoy_obs_record(buoy_id: str, obs: dict) -> dict | None:
    t = obs.get("time")
    if not t:
        return None
    # The fetcher merges std + spec fields into the `latest` dict and into
    # any observation we hand here, so a single record can carry both the
    # combined wave (wave_height_m / dominant_period_s / mean_wave_dir_deg)
    # AND the swell-only partition (swell_height_m / swell_period_s /
    # swell_dir_deg). Either side may be null on a given timestamp.
    return {
        "buoy_id": buoy_id,
        "observed_at": t,
        "hs": obs.get("wave_height_m"),
        "tp": obs.get("dominant_period_s"),
        "dp": obs.get("mean_wave_dir_deg"),
        "swell_hs": obs.get("swell_height_m"),
        "swell_tp": obs.get("swell_period_s"),
        "swell_dp": obs.get("swell_dir_deg"),
        "wind_speed": obs.get("wind_speed_ms"),
        "wind_dir": obs.get("wind_dir_deg"),
        "water_temp": obs.get("water_temp_c"),
    }


def import_buoys(client, buoys_path: Path = BUOYS_FORECAST_FILE,
                 batch_size: int = _DEFAULT_BATCH * 5, leave_out=None) -> int:
    """Upsert NDBC buoy observations from buoys.json (latest + 24h history).

    Merges the .std and .spec histories by observed_at so the swell-only
    partition (swell_height_m / swell_period_s / swell_dir_deg) gets
    persisted alongside the combined-wave (.std) values when both are
    reported for the same timestamp.
    """
    buoys = _read_forecast_json(buoys_path, "buoys")
    if buoys is None:
        return 0
    records: list[dict] = []
    for buoy_id, data in buoys.items():
        merged: dict[str, dict] = {}

        # Latest is already a std + spec union from the fetcher; treat it
        # as the canonical entry for its timestamp.
        latest = data.get("latest") or {}
        if latest.get("time"):
            merged[latest["time"]] = dict(latest)

        for obs in data.get("history_24h") or []:
            t = obs.get("time")
            if not t:
                continue
            merged.setdefault(t, {}).update(obs)

        # Spec entries fill in swell_* fields without clobbering anything
        # the std side already populated.
        for obs in data.get("spec_history_24h") or []:
            t = obs.get("time")
            if not t:
                continue
            target = merged.setdefault(t, {"time": t})
            for k, v in obs.items():
                if v is None:
                    continue
                target.setdefault(k, v)

        for obs in merged.values():
            rec = _buoy_obs_record(buoy_id, obs)
            if rec is not None:
                records.append(rec)

    # NDBC's "latest" entry is often also the most recent row in
    # history_24h, so the same (buoy_id, observed_at) pair appears twice
    # within a single buoy. Postgres rejects that with code 21000 unless
    # we collapse them first.
    records, deduped = _dedupe_by_keys(records, ("buoy_id", "observed_at"))
    log.info(
        "buoy_observations: upserting %d rows across %d buoys (%d intra-batch duplicates dropped)",
        len(records), len(buoys), deduped,
    )
    written = 0
    for i in range(0, len(records), batch_size):
        chunk = records[i:i + batch_size]
        client.table("buoy_observations").upsert(
            _without(chunk, leave_out, "buoy_observations"), on_conflict="buoy_id,observed_at"
        ).execute()
        written += len(chunk)
    return written


# ---------------------------------------------------------------------------
# Tides
# ---------------------------------------------------------------------------

def _parse_coops_time(t_str: str) -> str | None:
    """A CO-OPS hilo/hourly time, 'YYYY-MM-DD HH:MM', as an ISO UTC timestamp. forecast/tides.py
    fetches in UTC (config.TIDE_TIME_ZONE = "gmt"), so the clock time is UTC and is stored as such.
    (Rows written before 2026-11-25 hold the station's local clock cast as UTC, as migration 001's
    comment says; nothing reads the table, and --tides-only is by hand.)
    """
    try:
        dt = datetime.strptime(t_str, "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return None
    return dt.isoformat()


def import_tides(client, tides_path: Path = TIDES_FORECAST_FILE,
                 batch_size: int = _DEFAULT_BATCH * 5, leave_out=None) -> int:
    """Upsert CO-OPS tide predictions from tides.json (hilo + hourly)."""
    tides = _read_forecast_json(tides_path, "tides")
    if tides is None:
        return 0
    records: list[dict] = []
    seen: set[tuple[str, str]] = set()  # de-dupe within a station

    for station_id, data in tides.items():
        if data.get("time_zone") != TIDE_TIME_ZONE:
            log.warning("tide_predictions: %s has no UTC marker; not written", station_id)
            continue
        for series_key in ("hilo", "hourly"):
            for entry in data.get(series_key) or []:
                t_str = entry.get("t")
                if not t_str:
                    continue
                predicted_at = _parse_coops_time(t_str)
                if predicted_at is None:
                    continue
                try:
                    level = float(entry.get("v"))
                except (TypeError, ValueError):
                    continue
                key = (station_id, predicted_at)
                if key in seen:
                    continue  # hilo entry takes precedence over a duplicate hourly
                seen.add(key)
                etype = entry.get("type") or None
                records.append({
                    "station_id": station_id,
                    "predicted_at": predicted_at,
                    "level_ft": level,
                    "type": etype if etype else None,
                })

    log.info("tide_predictions: upserting %d rows across %d stations",
             len(records), len(tides))
    written = 0
    for i in range(0, len(records), batch_size):
        chunk = records[i:i + batch_size]
        client.table("tide_predictions").upsert(
            _without(chunk, leave_out, "tide_predictions"), on_conflict="station_id,predicted_at"
        ).execute()
        written += len(chunk)
    return written


def import_nwps_reads(client, reads_path: Path = NWPS_READS_FILE, leave_out=None) -> int:
    """Upsert this run's NWPS cycle reads (nwps.fetch's nwps_reads.json) into nwps_cycle_reads:
    one row per office and cycle read, keyed on (wfo, nwps_cycle, read_at), so a published
    forecast row can be traced to the copy of its cycle that was read (migration 028)."""
    reads = _read_forecast_json(reads_path, "nwps_reads")
    if reads is None:
        return 0
    cols = WRITTEN_COLUMNS["nwps_cycle_reads"]
    records = [{c: r.get(c) for c in cols} for r in reads
               if r.get("wfo") and r.get("nwps_cycle") and r.get("read_at")]
    log.info("nwps_cycle_reads: upserting %d rows", len(records))
    if records:
        client.table("nwps_cycle_reads").upsert(
            _without(records, leave_out, "nwps_cycle_reads"),
            on_conflict="wfo,nwps_cycle,read_at").execute()
    return len(records)


def import_nwps_freshness(client, freshness_path: Path = NWPS_FRESHNESS_FILE,
                          leave_out=None) -> int:
    """Upsert this run's office freshness (nwps.fetch's nwps_freshness.json) into
    nwps_office_freshness: one row per office per run, offices that read no cycle included,
    keyed on (wfo, fetched_at) (migration 029)."""
    rows = _read_forecast_json(freshness_path, "nwps_freshness")
    if rows is None:
        return 0
    cols = WRITTEN_COLUMNS["nwps_office_freshness"]
    records = [{c: r.get(c) for c in cols} for r in rows if r.get("wfo") and r.get("fetched_at")]
    log.info("nwps_office_freshness: upserting %d rows", len(records))
    if records:
        client.table("nwps_office_freshness").upsert(
            _without(records, leave_out, "nwps_office_freshness"),
            on_conflict="wfo,fetched_at").execute()
    return len(records)


# ---------------------------------------------------------------------------
# Buoy coordinate snapshot (durable id -> lat/lng, for SQL audit + import validation)
# ---------------------------------------------------------------------------

def import_buoy_snapshot(client, batch_size: int = _DEFAULT_BATCH * 5, leave_out=None) -> int:
    """Mirror the committed NDBC buoy snapshot (pipeline.snapshot_buoys) into the `buoys` table so
    assignments can be audited/validated in SQL without a live NDBC fetch. No-op (0) when the snapshot
    file is absent, so a run without it doesn't wipe the table."""
    from .enrichment.geodata import load_buoy_snapshot
    snap = load_buoy_snapshot()
    if not snap:
        log.info("buoys: no coordinate snapshot present — skipping buoys-table refresh")
        return 0
    rows = [{"id": bid, "lat": v["lat"], "lng": v["lng"], "name": v.get("name") or None}
            for bid, v in snap.items()]
    written = 0
    for i in range(0, len(rows), batch_size):
        chunk = rows[i:i + batch_size]
        client.table("buoys").upsert(_without(chunk, leave_out, "buoys"), on_conflict="id").execute()
        written += len(chunk)
    log.info("buoys: upserted %d buoy-coordinate rows", written)
    return written


# ---------------------------------------------------------------------------
# Orchestration
# ---------------------------------------------------------------------------

def tables_written(spots: bool = True, forecasts: bool = True, buoys: bool = True,
                   tides: bool = False) -> tuple[str, ...]:
    """The tables run_all writes for these gates, in the order it writes them."""
    return ((("buoys", "spots") if spots else ())
            + (("forecasts",) if forecasts else ())
            + (("buoy_observations",) if buoys else ())
            + (("tide_predictions",) if tides else ())
            + (("nwps_cycle_reads", "nwps_office_freshness") if forecasts else ()))


def run_all(
    spots: bool = True,
    forecasts: bool = True,
    buoys: bool = True,
    tides: bool = False,
    leave_out=None,
) -> dict[str, int]:
    """Library entry point — used by fetch_all.py via --push-to-db.

    Each table is gated independently so the hourly buoy-only cron job
    can call this with just buoys=True. tide_predictions is off unless asked for (tides=True,
    --tides-only): nothing reads it any more (see the module docstring).

    *leave_out* is {table: columns} the start-of-run column preflight found missing from the
    live tables (see preflight_leave_out); those columns, and only those, are left out of
    every row sent. None or {} sends every column.
    """
    client = get_client()
    for table in tables_written(spots, forecasts, buoys, tides):
        if (leave_out or {}).get(table):
            log.warning("db_import: leaving %s out of every %s row — the column preflight found it "
                        "missing from the live table. Everything else is sent.",
                        ", ".join(sorted(leave_out[table])), table)
    stats: dict[str, int] = {}
    if spots:
        # Refresh the buoy-coordinate snapshot table first so it's current for auditing; import_spots
        # then validates each spot's stored buoy/tide distance against the station's real coordinates.
        stats["buoys_meta"] = import_buoy_snapshot(client, leave_out=leave_out)
        stats["spots"] = import_spots(client, leave_out=leave_out)
    if forecasts:
        stats["forecasts"] = import_forecasts(client, leave_out=leave_out)
    if buoys:
        stats["buoy_observations"] = import_buoys(client, leave_out=leave_out)
    if tides:
        stats["tide_predictions"] = import_tides(client, leave_out=leave_out)
    if forecasts:
        # Last, so a problem with this record can never hold back a forecast, buoy or tide row.
        stats["nwps_cycle_reads"] = import_nwps_reads(client, leave_out=leave_out)
        stats["nwps_office_freshness"] = import_nwps_freshness(client, leave_out=leave_out)
    return stats


def _print_summary(stats: dict[str, int]) -> None:
    print()
    print("=" * 60)
    print("Supabase import summary")
    print("=" * 60)
    for table, n in stats.items():
        print(f"  {table:<22} {n:>8} rows upserted")
    print("=" * 60)


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__ and __doc__.splitlines()[0])
    g = p.add_mutually_exclusive_group()
    g.add_argument("--spots-only", action="store_true",
                   help="Push only the spots table.")
    g.add_argument("--forecasts-only", action="store_true",
                   help="Push forecasts + buoys (skip spots; tide_predictions is no longer written).")
    g.add_argument("--buoys-only", action="store_true",
                   help="Push only the buoy_observations table — used by the "
                        "hourly cron that only refreshes buoy data.")
    g.add_argument("--tides-only", action="store_true",
                   help="Push only the tide_predictions table. By hand only: no scheduled run "
                        "writes it any more.")
    g.add_argument("--all", action="store_true", default=True,
                   help="Push every table the pipeline keeps (default): not tide_predictions.")
    p.add_argument("-v", "--verbose", action="store_true")
    return p.parse_args(argv)


def _mode_kwargs(args: argparse.Namespace) -> dict[str, bool]:
    if args.spots_only:
        return dict(spots=True, forecasts=False, buoys=False, tides=False)
    if args.forecasts_only:
        return dict(spots=False, forecasts=True, buoys=True, tides=False)
    if args.buoys_only:
        return dict(spots=False, forecasts=False, buoys=True, tides=False)
    if args.tides_only:
        return dict(spots=False, forecasts=False, buoys=False, tides=True)
    # --all (the default): every table but tide_predictions, which only --tides-only writes now.
    return dict(spots=True, forecasts=True, buoys=True, tides=False)


def tables_for_args(argv: list[str] | None) -> tuple[str, ...]:
    """The tables `python -m pipeline.db_import <argv>` writes. The column preflight takes the
    same flags and checks exactly these, so the two cannot disagree about a mode."""
    return tables_written(**_mode_kwargs(_parse_args(argv)))


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    kwargs = _mode_kwargs(args)

    try:
        stats = run_all(**kwargs, leave_out=preflight_leave_out())
    except RuntimeError as e:
        log.error("%s", e)
        return 1

    _print_summary(stats)
    return 0


if __name__ == "__main__":
    sys.exit(main())
