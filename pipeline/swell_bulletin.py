"""Swell bulletins: the structured facts behind the homepage's "This week's swell" box and the
outlook at the top of each region page.

WHAT IT WRITES. One row per scope in swell_bulletins (migration 036): the ten daily-report zones
("zone:hawaii", "zone:socal", ...) for the homepage, and every state ("state:New Jersey", ...)
for the region pages. Each row's payload is FACTS ONLY, no sentences: for each of the next five
local days, the best daylight hour across the scope's spots (rating, surf height and its basis,
morning or afternoon, the shown swell train) and the spots that reach it. The site turns those
facts into sentences with fixed templates (frontend/lib/swellBulletin.ts), with the same height
ladder, star labels and basis marks as every other page. Nothing here is written by a model.

SEPARATE FROM THE SPOT DESCRIPTIONS. It reads ratings.json and the roster and writes only
swell_bulletins. pipeline/descriptions.py does not import it, and no spot column changes
(test_swell_bulletin.py holds both).

THE RULES, every one also in test_swell_bulletin.py:
  - Days: the next five local calendar days in each spot's own time zone, from the current hour
    (an hour already past is not "upcoming"). Today counts until 18:00 local; from then the five
    days start tomorrow.
  - Daylight: 06:00 to 18:00 local, both included, as the spot titles count it
    (frontend/lib/seoMeta.ts DAY_FROM / DAY_TO).
  - A spot's day: its best daylight hour, by rating then surf height. An hour with no rating or
    no height is not rated and is skipped.
  - Part of day: "morning" when every hour at that best rating is before noon, "afternoon" when
    every one is from noon, "all day" when there are some of each.
  - A scope's day: its best spot day; the spots that reach that rating, biggest first, up to two,
    never two that are the same place (one's name contains the other's, or within 2 km: the next
    distinct spot is named instead, or only one);
    how many of its spots had a rated hour that day; and the mean of their best heights (the
    site reads a rise of a foot or more as the swell building).
  - The swell train: the best hour's shown train (pipeline/forecast/shown_period.py, as the spot
    page shows it): period, direction, and whether it is swell or wind sea.

EACH SPOT'S DAYS, for the homepage's saved-spot strips. Every state row also carries
"spot_days": for each of its spots, by slug, its best daylight hour on each of the next
STRIP_DAYS local days as [date, stars, face_ft, basis] (the same rule as above: rating, then
height). Six days, one more than the bulletins, so the homepage still has five ahead when a spot's
local day rolls over before the next run. The site serves them as one cached file
(frontend/app/spot-days.json) that a returning visitor's browser reads for its saved spots; no
other table and no migration.

Runs after db_import in the full pipeline. If the table is not there yet (migration 036 not
applied) it logs a warning and exits 0: nothing else depends on it.

    python -m pipeline.swell_bulletin [--dry-run] [--ratings PATH] [--out PATH]
"""
from __future__ import annotations

import argparse
import json
import logging
import math
import re
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from .config import DEFAULT_ENRICHED_OUTPUT, RATINGS_FILE
from .daily_report import REGIONS, height_basis
from .forecast.shown_period import shown_train

log = logging.getLogger("pipeline.swell_bulletin")

TABLE = "swell_bulletins"
SCHEMA = 1
HORIZON_DAYS = 5
STRIP_DAYS = 6                     # the homepage strips: one spare day (EACH SPOT'S DAYS above)
DAY_FROM, DAY_TO = 6, 18          # frontend/lib/seoMeta.ts
NOON = 12
TOP_SPOTS = 2
# A zone's name where the daily report's would mislead in a sentence that names its best spot:
# its "Northern California" includes Oregon, and its "Pacific Northwest" is Washington alone.
ZONE_LABELS = {"norcal": "Northern California and Oregon", "pacific_northwest": "Washington"}


def _parse_time(iso: str) -> datetime:
    return datetime.fromisoformat(iso.replace("Z", "+00:00"))


def _num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def spot_days(rows: list[dict], spot: dict, now: datetime, horizon: int = HORIZON_DAYS) -> dict[str, dict]:
    """{local date: the spot's best daylight hour that day} for the next *horizon* days."""
    tz = ZoneInfo(spot.get("time_zone") or "UTC")
    local_now = now.astimezone(tz)
    # A day whose daylight is over is not one of the five: from 18:00 the window starts tomorrow
    # (frontend/lib/swellBulletin.ts firstDay is the same rule).
    today = local_now.date() + timedelta(days=1 if local_now.hour >= DAY_TO else 0)
    last = today + timedelta(days=horizon - 1)
    from_hour = now.replace(minute=0, second=0, microsecond=0)
    by_day: dict[str, list[tuple[datetime, dict]]] = defaultdict(list)
    for r in rows:
        vt = r.get("valid_time")
        stars, face = _num(r.get("stars")), _num(r.get("face_ft"))
        if not vt or stars is None or face is None:
            continue
        t = _parse_time(vt)
        if t < from_hour:
            continue
        local = t.astimezone(tz)
        if not (today <= local.date() <= last) or not (DAY_FROM <= local.hour <= DAY_TO):
            continue
        by_day[local.date().isoformat()].append((local, r))
    out: dict[str, dict] = {}
    for day, hours in sorted(by_day.items()):
        best_local, best = max(hours, key=lambda h: (h[1]["stars"], h[1]["face_ft"]))
        at_best = [lt for lt, r in hours if r["stars"] == best["stars"]]
        am, pm = any(lt.hour < NOON for lt in at_best), any(lt.hour >= NOON for lt in at_best)
        tp, dp, which = shown_train(best, spot.get("swell_window_arcs"), spot.get("orientation_deg"))
        out[day] = {
            "stars": best["stars"],
            "face_ft": round(best["face_ft"], 2),
            "basis": height_basis(best),
            "part": "all day" if am and pm else "morning" if am else "afternoon",
            "tp": None if tp is None else round(tp, 1),
            "dp": None if dp is None else round(dp),
            "train": which,
        }
    return out


def scope_days(members: list[tuple[dict, dict[str, dict]]]) -> list[dict]:
    """The scope's day-by-day facts from its spots' days: [(spot, spot_days(...)), ...]."""
    dates = sorted({d for _, days in members for d in days})
    out = []
    for d in dates:
        entries = [(spot, days[d]) for spot, days in members if d in days]
        entries.sort(key=lambda e: (-e[1]["stars"], -e[1]["face_ft"], e[0]["slug"]))
        top_spot, top = entries[0]
        reaching = _distinct([s for s, e in entries if e["stars"] == top["stars"]])
        out.append({
            "date": d,
            "stars": top["stars"],
            "face_ft": top["face_ft"],
            "basis": top["basis"],
            "part": top["part"],
            "tp": top["tp"],
            "dp": top["dp"],
            "train": top["train"],
            "spots": [{"slug": s["slug"], "name": s["name"], "state": s.get("region_hint")}
                      for s in reaching],
            "rated_spots": len(entries),
            "mean_face_ft": round(sum(e[1]["face_ft"] for e in entries) / len(entries), 2),
        })
    return out


SAME_PLACE_KM = 2.0


def strip(days: dict[str, dict]) -> list[list]:
    """A spot's days as the homepage strip reads them: [[date, stars, face_ft, basis], ...]."""
    return [[d, v["stars"], v["face_ft"], v["basis"]] for d, v in sorted(days.items())]


def _bare_name(spot: dict) -> str:
    """The spot's name as the site shows it (its state suffix dropped, frontend/lib/spotName.ts),
    lower case, letters and digits only: "Imperial Beach, California" -> "imperial beach"."""
    name, state = spot.get("name") or "", spot.get("region_hint") or ""
    if state:
        name = re.sub(rf"(?:,\s*|\s+){re.escape(state)}$", "", name, flags=re.I).strip() or name
    return re.sub(r"[^a-z0-9]+", " ", name.lower()).strip()


def _km(a: dict, b: dict) -> float:
    la1, lo1, la2, lo2 = (math.radians(v) for v in (a["lat"], a["lng"], b["lat"], b["lng"]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371.0 * math.asin(math.sqrt(h))


def same_place(a: dict, b: dict) -> bool:
    """Two spots a bulletin should not name together: one's name contains the other's
    ("Imperial Beach" and "Imperial Beach Pier"), or they are within SAME_PLACE_KM."""
    na, nb = _bare_name(a), _bare_name(b)
    if na and nb and (na in nb or nb in na):
        return True
    if None not in (a.get("lat"), a.get("lng"), b.get("lat"), b.get("lng")):
        return _km(a, b) <= SAME_PLACE_KM
    return False


def _distinct(spots: list[dict]) -> list[dict]:
    """Up to TOP_SPOTS of *spots*, in order, skipping any that is the same place as one already
    named: the next distinct spot takes its place, or only one is named."""
    out: list[dict] = []
    for s in spots:
        if all(not same_place(s, o) for o in out):
            out.append(s)
        if len(out) == TOP_SPOTS:
            break
    return out


def _slug(name: str) -> str:
    from .db_import import _slugify
    return _slugify(name)


def build(ratings: dict[str, list[dict]], roster: list[dict], now: datetime) -> dict[str, dict]:
    """{scope: payload} for every zone and every state in the roster."""
    # "state" as the spots table names it: the zone matchers (pipeline/daily_report.py REGIONS)
    # read spots-table rows, and the roster calls the same value region_hint.
    spots = [dict(s, slug=_slug(s["name"]), state=s.get("region_hint")) for s in roster
             if s.get("is_valid_surf_spot") is not False and s.get("name")]
    days = {s["name"]: spot_days(ratings.get(s["name"]) or [], s, now) for s in spots}
    strips = {s["name"]: strip(spot_days(ratings.get(s["name"]) or [], s, now, STRIP_DAYS)) for s in spots}
    generated = now.astimezone(timezone.utc).isoformat()

    def payload(key: str, label: str, members: list[dict]) -> dict:
        zones = defaultdict(int)
        for s in members:
            zones[s.get("time_zone") or "UTC"] += 1
        tz = max(zones.items(), key=lambda kv: (kv[1], kv[0]))[0] if zones else "UTC"
        return {
            "schema": SCHEMA, "key": key, "label": label, "time_zone": tz,
            "generated_at": generated, "horizon_days": HORIZON_DAYS,
            "spots": len(members),
            "rated_spots": sum(1 for s in members if days[s["name"]]),
            "days": scope_days([(s, days[s["name"]]) for s in members]),
        }

    out: dict[str, dict] = {}
    for z in REGIONS:
        members = [s for s in spots if _in_zone(z, s)]
        out[f"zone:{z.key}"] = payload(z.key, ZONE_LABELS.get(z.key, z.label), members)
    for state in sorted({s.get("region_hint") for s in spots if s.get("region_hint")}):
        members = [s for s in spots if s.get("region_hint") == state]
        out[f"state:{state}"] = dict(payload(state, state, members), strip_days=STRIP_DAYS,
                                     spot_days={s["slug"]: strips[s["name"]] for s in members})
    return out


def _in_zone(zone, spot: dict) -> bool:
    """The daily report's zones, with Georgia counted in the Southeast. REGIONS leaves Georgia's
    spots out of every zone (its Southeast is North and South Carolina), which would keep them
    off the homepage box; the daily reports themselves are not changed here."""
    return zone.matcher(spot) or (zone.key == "southeast" and spot.get("state") == "Georgia")


def write(client, bulletins: dict[str, dict]) -> int:
    rows = [{"scope": k, "generated_at": v["generated_at"], "payload": v} for k, v in bulletins.items()]
    client.table(TABLE).upsert(rows, on_conflict="scope").execute()
    return len(rows)


def _table_missing(err: Exception) -> bool:
    text = str(err)
    return "PGRST205" in text or "42P01" in text or f"'{TABLE}'" in text and "not find" in text


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    p.add_argument("--ratings", type=Path, default=RATINGS_FILE)
    p.add_argument("--roster", type=Path, default=DEFAULT_ENRICHED_OUTPUT)
    p.add_argument("--out", type=Path, help="also write the payloads to this JSON file")
    p.add_argument("--dry-run", action="store_true", help="build, do not write to Supabase")
    p.add_argument("-v", "--verbose", action="store_true")
    a = p.parse_args(argv)
    logging.basicConfig(level=logging.DEBUG if a.verbose else logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    if not a.ratings.exists():
        log.warning("no %s: nothing to build", a.ratings)
        return 0
    ratings = json.loads(a.ratings.read_text(encoding="utf-8"))
    roster = json.loads(a.roster.read_text(encoding="utf-8"))
    bulletins = build(ratings, roster, datetime.now(timezone.utc))
    log.info("built %d bulletins (%d zones, %d states)", len(bulletins),
             sum(k.startswith("zone:") for k in bulletins), sum(k.startswith("state:") for k in bulletins))
    if a.out:
        a.out.write_text(json.dumps(bulletins, indent=1, sort_keys=True), encoding="utf-8")
    if a.dry_run:
        return 0
    from .db_import import get_client
    try:
        n = write(get_client(), bulletins)
    except Exception as e:  # noqa: BLE001 — a missing table must not fail the run
        if _table_missing(e):
            log.warning("%s is not in the database yet (apply pipeline/migrations/036): skipped", TABLE)
            return 0
        raise
    log.info("upserted %d rows into %s", n, TABLE)
    return 0


if __name__ == "__main__":
    sys.exit(main())
