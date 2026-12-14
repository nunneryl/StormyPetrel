"""Daily AI surf reports — one per region per day.

For each region bucket (10 buckets covering the US + Hawaii + Puerto
Rico) this script:

  1. Pulls every spot in the bucket from Supabase along with that spot's
     latest forecast and the forecast row 24h from now.
  2. Picks the top 10 spots by current stars; computes a region-wide
     trend (building / steady / fading) from the mean face_ft delta.
  3. Asks Claude for a <100-word morning summary.
  4. Upserts {region, region_label, report_date, summary, top_spots,
     trend} into the daily_reports table (UNIQUE on region+report_date,
     so a same-day re-run overwrites the prior report).

CLI:
    python -m pipeline.daily_report [--regions a,b,...] [--dry-run] [-v]

Env:
    SUPABASE_URL, SUPABASE_SERVICE_KEY — required.
    ANTHROPIC_API_KEY                   — required.
"""
from __future__ import annotations

import argparse
import json
import logging
import math
import os
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Callable

import anthropic

from .db_import import get_client
from .forecast.shown_period import shown_train
from .forecast.canyon import is_canyon_row
from .forecast.surf_height import is_surf_row

log = logging.getLogger("pipeline.daily_report")

# Claude Sonnet 4.6 — same model class we use for tide classification.
MODEL = "claude-sonnet-4-6"
MAX_TOKENS = 400
TOP_N = 10

# Point Conception split for socal / norcal.
POINT_CONCEPTION_LAT = 34.45

# Trend thresholds in feet of face_ft change between now and +24h.
TREND_BUILDING_FT = 0.5
TREND_FADING_FT = -0.5


@dataclass(frozen=True)
class RegionDef:
    key: str
    label: str
    matcher: Callable[[dict], bool]


def _is_state(spot: dict, *names: str) -> bool:
    return (spot.get("state") or "") in names


REGIONS: list[RegionDef] = [
    RegionDef(
        "northeast", "Northeast",
        lambda s: _is_state(s, "Maine", "New Hampshire", "Massachusetts", "Rhode Island"),
    ),
    RegionDef(
        "mid_atlantic", "Mid-Atlantic",
        lambda s: _is_state(s, "New York", "New Jersey", "Delaware", "Maryland", "Virginia"),
    ),
    RegionDef(
        "southeast", "Southeast",
        lambda s: _is_state(s, "North Carolina", "South Carolina"),
    ),
    RegionDef("florida", "Florida", lambda s: _is_state(s, "Florida")),
    RegionDef("gulf", "Gulf", lambda s: _is_state(s, "Texas")),
    RegionDef(
        "socal", "Southern California",
        lambda s: _is_state(s, "California") and (s.get("lat") or 0) < POINT_CONCEPTION_LAT,
    ),
    RegionDef(
        "norcal", "Northern California",
        lambda s: (
            (_is_state(s, "California") and (s.get("lat") or 0) >= POINT_CONCEPTION_LAT)
            or _is_state(s, "Oregon")
        ),
    ),
    RegionDef("pacific_northwest", "Pacific Northwest", lambda s: _is_state(s, "Washington")),
    RegionDef("hawaii", "Hawaii", lambda s: _is_state(s, "Hawaii")),
    RegionDef("puerto_rico", "Puerto Rico", lambda s: _is_state(s, "Puerto Rico")),
]

SYSTEM_PROMPT = (
    "You are a surf forecaster writing a concise morning report for "
    "{region}. Write 2-3 sentences about current conditions, name the "
    "best spots with their ratings, note the wind and when it goes "
    "onshore, and mention what's coming in the next 2-3 days. Sound "
    "like a knowledgeable surfer, not a weather robot. Keep it under "
    "100 words. No hashtags, no emojis. "
    # THE HEIGHTS ARE SURF HEIGHT, AND NOT THE BIGGEST SETS. The site has labelled them "Surf
    # height" since 2026-10-27 ("Swell height" before, which this said too). Without this the
    # model writes "4 ft faces" or "sets to 6 ft" and contradicts the tile the reader is looking
    # at: the number describes the bigger waves on average, not the largest of them.
    "The heights you are given are SURF HEIGHT, the number the site shows "
    "under that name: the bigger waves on average, not the biggest sets. Call "
    "it surf or surf height. Never call it face height, and never describe it "
    "as the size of the sets or of the biggest waves. "
    # NOR ARE THEY ALL ON ONE SCALE, AND NONE IS A MEASUREMENT. This used to say every height
    # was significant wave height "measured" offshore of the surf zone — CDIP MOP's, by the
    # comment above it. That was true of none of them: the 141 calibrated spots are model
    # heights scaled to CDIP, MOP's own rows never reach the report's hours, and every other
    # spot is an uncalibrated model estimate. Each
    # spot's height now arrives tagged with which it is (height_basis, below), and the site
    # shows the same tag beside the same number (frontend/lib/heightBasis.ts).
    "Each height is tagged with what it is. 'calibrated to CDIP': our model "
    "height, scaled to match CDIP's nearshore height at that spot. 'CDIP "
    "nearshore height': CDIP's own. 'model estimate': from the wave models, "
    "not calibrated to anything. None of them is a measurement: never describe a height as "
    "measured or observed, and never describe a model estimate as calibrated "
    "or as CDIP's."
)

_CARDINAL_16 = [
    "N", "NNE", "NE", "ENE",
    "E", "ESE", "SE", "SSE",
    "S", "SSW", "SW", "WSW",
    "W", "WNW", "NW", "NNW",
]


def _cardinal(deg: float | None) -> str:
    if deg is None or (isinstance(deg, float) and math.isnan(deg)):
        return "—"
    norm = (deg % 360 + 360) % 360
    return _CARDINAL_16[round(norm / 22.5) % 16]


def _classify_wind(wind_dir: float | None, offshore_deg: float | None) -> str:
    if wind_dir is None or offshore_deg is None:
        return "unknown"
    diff = abs(((wind_dir - offshore_deg + 540) % 360) - 180)
    if diff < 30: return "offshore"
    if diff < 60: return "cross-offshore"
    if diff < 120: return "cross"
    if diff < 150: return "cross-onshore"
    return "onshore"


def _ms_to_mph(ms: float | None) -> float | None:
    return None if ms is None else ms * 2.23694


# ---------------------------------------------------------------------------
# Data fetch
# ---------------------------------------------------------------------------

_SPOT_COLS = (
    "id, slug, name, state, lat, lng, offshore_wind_deg, swell_window_arcs, orientation_deg"
)

_FCAST_COLS = (
    "spot_id, valid_time, hs, swell_hs, tp, dp, swell_tp, swell_dp, "
    "swell_1_hs, swell_1_tp, swell_1_dp, swell_2_hs, swell_2_tp, swell_2_dp, "
    "swell_3_hs, swell_3_tp, swell_3_dp, wind_wave_hs, wind_wave_tp, wind_wave_dp, "
    "wind_speed, wind_dir, face_ft, face_ft_raw, face_correction_version, swell_source, stars, "
    "tide_level_ft"
)


# ---------------------------------------------------------------------------
# What each height is
# ---------------------------------------------------------------------------

# The tag each basis carries into the prompt. SYSTEM_PROMPT explains all three by these words.
HEIGHT_BASIS_TAG = {
    "calibrated": "calibrated to CDIP",
    "cdip": "CDIP nearshore height",
    "model": "model estimate",
}


def height_basis(row: dict | None) -> str | None:
    """'calibrated', 'cdip' or 'model' for one forecast row, or None when it has no height.

    THE SAME RULE AS frontend/lib/heightBasis.ts, which labels the same rows on the site, and
    both are held to one table of cases (frontend/lib/heightBasis.cases.json). face_correction
    copies face_ft into face_ft_raw on every hour before it divides anything, so the two differ
    exactly where the spot was calibrated — in EITHER direction, since point-arena's factor is
    below 1. apply_mop_overrides tags the hours it feeds 'cdip_mop'. A row with no raw value,
    or one that is not a finite number, is a model estimate: no evidence, no claim. A row
    apply_surf_height wrote (its mark on face_correction_version) is a model estimate first:
    its two faces differ too, and nothing calibrated it. So is a row forecast/canyon.py scaled
    (its CANYON_MARK_TAG): the model's height, scaled for a canyon the grid cannot resolve.
    """
    if not row or row.get("face_ft") is None:
        return None
    version = row.get("face_correction_version")
    if is_surf_row(version) or is_canyon_row(version):
        return "model"
    face, raw = row["face_ft"], row.get("face_ft_raw")
    if (raw is not None and math.isfinite(raw) and math.isfinite(face) and raw != face):
        return "calibrated"
    if row.get("swell_source") == "cdip_mop":
        return "cdip"
    return "model"


def fetch_all_spots(client) -> list[dict]:
    """Pull every spot, paginated past Supabase's REST cap."""
    out: list[dict] = []
    page = 1000
    frm = 0
    while True:
        resp = (
            client.table("spots")
            .select(_SPOT_COLS)
            .order("id")
            .range(frm, frm + page - 1)
            .execute()
        )
        rows = resp.data or []
        if not rows:
            break
        out.extend(rows)
        if len(rows) < page:
            break
        frm += page
    return out


def fetch_forecasts_window(client) -> dict[int, dict]:
    """Per spot, keep the first source='nwps' row at/after now AND the row
    closest to +24h. Returns a dict keyed by spot_id with both rows.

    THE SOURCE FILTER IS LOAD-BEARING. `forecasts` is keyed UNIQUE(spot_id,
    valid_time, source) and ecmwf_wam writes source='ecmwf' rows on a 3-hourly grid
    carrying only hs/tp/dp — no stars, no face_ft, no wind.

    `latest` was the exposed one. Unfiltered, whenever a spot's soonest future hour was
    a multiple of 3 the two writers had rows at the SAME valid_time; rows.sort is stable,
    so it left that tie in whatever order Postgres returned, and rows[0] could be the
    unrated row. That is roughly one run in three. `plus24` was much better protected but
    not by anything deliberate: min() picks the nearest row to the target and the hourly
    nwps grid is always at least as near as the 3-hourly ecmwf one, so an ecmwf row won
    only on an exact tie or when the spot had no nwps rows in the window at all.

    Downstream the failure is silent, not loud — _build_user_prompt reads
    `latest.get("stars") or 0`, so the spot is ranked ★0.0 and drops out of the top 10
    entirely, and _compute_trend skips it because face_ft is None, so the region trend is
    averaged over a smaller sample than it reports.

    Filter on `source`, not on "stars is not null": interpret also writes stars=None when
    it cannot rate an hour (no surf height, or nothing to rate direction against), so a null
    test would drop those nwps rows as well as separate the two writers.
    """
    now = datetime.now(timezone.utc)
    iso_now = now.isoformat()
    iso_end = (now.replace(microsecond=0)).isoformat()
    iso_cap = (datetime.fromtimestamp(now.timestamp() + 30 * 3600, tz=timezone.utc)).isoformat()

    by_spot: dict[int, list[dict]] = {}
    page = 1000
    frm = 0
    while True:
        resp = (
            client.table("forecasts")
            .select(_FCAST_COLS)
            .eq("source", "nwps")
            .gte("valid_time", iso_end)
            .lte("valid_time", iso_cap)
            .order("valid_time")
            .range(frm, frm + page - 1)
            .execute()
        )
        rows = resp.data or []
        if not rows:
            break
        for r in rows:
            by_spot.setdefault(r["spot_id"], []).append(r)
        if len(rows) < page:
            break
        frm += page

    target_24h = now.timestamp() + 24 * 3600
    out: dict[int, dict] = {}
    for spot_id, rows in by_spot.items():
        rows.sort(key=lambda r: r["valid_time"])
        latest = rows[0]
        # Pick row whose valid_time is closest to now + 24h.
        plus24 = min(
            rows,
            key=lambda r: abs(datetime.fromisoformat(r["valid_time"].replace("Z", "+00:00")).timestamp() - target_24h),
        )
        out[spot_id] = {"latest": latest, "plus24": plus24}
    return out


# ---------------------------------------------------------------------------
# Region report
# ---------------------------------------------------------------------------

def _compute_trend(spots_with_fc: list[dict]) -> str:
    """building / steady / fading from mean face_ft delta across top spots."""
    deltas: list[float] = []
    for s in spots_with_fc:
        latest = (s.get("latest") or {}).get("face_ft")
        plus24 = (s.get("plus24") or {}).get("face_ft")
        if latest is None or plus24 is None:
            continue
        deltas.append(plus24 - latest)
    if not deltas:
        return "steady"
    avg = sum(deltas) / len(deltas)
    if avg >= TREND_BUILDING_FT: return "building"
    if avg <= TREND_FADING_FT:   return "fading"
    return "steady"


def _build_user_prompt(region_label: str, trend: str, top: list[dict]) -> str:
    """Compact, structured payload for the model. We give it everything
    it needs to write the summary without burning tokens on prose."""
    lines = [
        f"REGION: {region_label}",
        f"TREND (next 24h, avg surf height change across top spots): {trend}",
        "",
        "TOP SPOTS (by current rating):",
    ]
    for s in top:
        latest = s.get("latest") or {}
        plus24 = s.get("plus24") or {}
        stars = latest.get("stars") or 0
        face = latest.get("face_ft")
        # The train the site shows (forecast/shown_period.py): the rated swell, or the wind sea
        # where that rule shows it, so the report and the page give one period.
        tp, dp, _which = shown_train(latest, s.get("swell_window_arcs"), s.get("orientation_deg"))
        wind_dir = latest.get("wind_dir")
        wind_mph = _ms_to_mph(latest.get("wind_speed"))
        wind_q = _classify_wind(wind_dir, s.get("offshore_wind_deg"))

        # LABELLED IN THE PAYLOAD, not left bare. The model receives a number and a system
        # prompt telling it to write a surf report, so an unlabelled height reads as "the
        # size of the waves" and the prose comes back talking about faces while the site
        # says surf height. Naming the quantity here is what keeps the two agreeing — and
        # the tag after it says WHICH surf height, the same one the site shows beside it.
        basis = height_basis(latest)
        face_str = (
            f"{face:.1f}ft surf height ({HEIGHT_BASIS_TAG[basis]})"
            if face is not None and basis is not None else "—"
        )
        tp_str = f"{tp:.0f}s" if tp is not None else "—"
        wind_str = (
            f"{wind_mph:.0f} mph {_cardinal(wind_dir)} ({wind_q})"
            if wind_mph is not None else "—"
        )
        face24 = plus24.get("face_ft")
        delta = (face24 - face) if (face is not None and face24 is not None) else None
        delta_str = (
            f" Δ24h {('+' if delta >= 0 else '')}{delta:.1f}ft" if delta is not None else ""
        )
        lines.append(
            f"- {s['name']} ({s.get('state') or '?'}) "
            f"★{stars:.1f} · {face_str} @ {tp_str} from {_cardinal(dp)} · "
            f"wind {wind_str}{delta_str}"
        )
    lines.append("")
    lines.append(
        "Write the report. <100 words. 2-3 sentences. Mention the best spots "
        "with their ratings (use the ★ value rounded to 0.5), call out wind "
        "quality, and forecast the next 2-3 days using the trend signal."
    )
    return "\n".join(lines)


def generate_summary(client_anthropic, region_label: str, trend: str, top: list[dict]) -> str:
    """Call Claude for the region summary. Returns the plain text body."""
    prompt = _build_user_prompt(region_label, trend, top)
    message = client_anthropic.messages.create(
        model=MODEL,
        max_tokens=MAX_TOKENS,
        system=SYSTEM_PROMPT.format(region=region_label),
        messages=[{"role": "user", "content": prompt}],
    )
    text = next((b.text for b in message.content if b.type == "text"), "").strip()
    if not text:
        raise RuntimeError(f"empty response from {MODEL} for region {region_label}")
    return text


def build_region_report(
    region: RegionDef,
    spots: list[dict],
    forecasts: dict[int, dict],
    client_anthropic,
) -> dict | None:
    """Compose one region's report row. Returns None if the region has
    no spots with current forecasts (e.g. a brand-new region with no
    data plumbed yet)."""
    in_region = [s for s in spots if region.matcher(s)]
    if not in_region:
        log.warning("%s: no spots match", region.key)
        return None

    enriched: list[dict] = []
    for s in in_region:
        fc = forecasts.get(s["id"])
        if not fc or not fc.get("latest"):
            continue
        enriched.append({**s, "latest": fc["latest"], "plus24": fc["plus24"]})

    if not enriched:
        log.warning("%s: %d spots but no current forecasts", region.key, len(in_region))
        return None

    # An unrated hour (stars None: no surf height, or nothing to rate direction against) is
    # not a 0-star hour, so it never stands in the top spots as ★0.0; the site leaves such
    # spots out of its own top 10 the same way (#357).
    rated = [s for s in enriched if s["latest"].get("stars") is not None]
    if not rated:
        log.warning("%s: %d spots with forecasts but none rated this hour", region.key, len(enriched))
        return None
    rated.sort(key=lambda s: s["latest"]["stars"], reverse=True)
    top = rated[:TOP_N]
    trend = _compute_trend(top)

    log.info(
        "%s: %d spots, %d with forecasts, top star=%.1f, trend=%s",
        region.key, len(in_region), len(enriched),
        top[0]["latest"].get("stars") or 0, trend,
    )

    summary = generate_summary(client_anthropic, region.label, trend, top)

    # STORED in daily_reports.top_spots and printed on the report cards. height_basis is the
    # one field added to it, and it is ADDITIVE: the five before it are written exactly as they
    # were. It is read off the same `latest` row as face_ft, because the cards can only label
    # the number they print with what that number was when it was stored — the row is gone by
    # the time anyone reads the report. Reports stored before this field have no key at all,
    # and the frontend shows them no tag (heightBasis.storedHeightBasis), never a guess.
    top_spots_payload = [
        {
            "name": s["name"],
            "slug": s["slug"],
            "state": s.get("state"),
            "stars": s["latest"].get("stars"),
            "face_ft": s["latest"].get("face_ft"),
            "height_basis": height_basis(s["latest"]),
        }
        for s in top
    ]

    return {
        "region": region.key,
        "region_label": region.label,
        "report_date": datetime.now(timezone.utc).date().isoformat(),
        "summary": summary,
        "top_spots": top_spots_payload,
        "trend": trend,
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }


def upsert_report(client_supabase, row: dict) -> None:
    """Upsert on (region, report_date). Same-day re-runs overwrite."""
    client_supabase.table("daily_reports").upsert(
        row, on_conflict="region,report_date"
    ).execute()


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Generate daily AI surf reports per region.")
    p.add_argument(
        "--regions",
        type=str,
        default=None,
        help="Comma-separated region keys to run (default: all).",
    )
    p.add_argument(
        "--dry-run",
        action="store_true",
        help="Build reports + call Claude but skip the Supabase upsert.",
    )
    p.add_argument("-v", "--verbose", action="store_true")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    if not os.environ.get("ANTHROPIC_API_KEY"):
        log.error("ANTHROPIC_API_KEY is required")
        return 1

    selected: list[RegionDef]
    if args.regions:
        wanted = {r.strip() for r in args.regions.split(",") if r.strip()}
        unknown = wanted - {r.key for r in REGIONS}
        if unknown:
            log.error("unknown region keys: %s", ", ".join(sorted(unknown)))
            return 2
        selected = [r for r in REGIONS if r.key in wanted]
    else:
        selected = REGIONS

    client_supabase = get_client()
    client_anthropic = anthropic.Anthropic()

    log.info("fetching spots + forecasts")
    spots = fetch_all_spots(client_supabase)
    forecasts = fetch_forecasts_window(client_supabase)
    log.info("loaded %d spots, %d with current forecasts", len(spots), len(forecasts))

    written = 0
    skipped = 0
    failed = 0
    for region in selected:
        try:
            row = build_region_report(region, spots, forecasts, client_anthropic)
        except Exception:  # noqa: BLE001
            log.exception("%s: report generation failed", region.key)
            failed += 1
            continue
        if row is None:
            skipped += 1
            continue
        if args.dry_run:
            log.info("DRY RUN — %s report:\n%s\n%s", region.key, row["summary"],
                     json.dumps(row["top_spots"], indent=2))
        else:
            upsert_report(client_supabase, row)
        written += 1

    log.info("done. wrote=%d, skipped=%d, failed=%d", written, skipped, failed)
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
