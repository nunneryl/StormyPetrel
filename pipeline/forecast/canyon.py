"""Canyon multipliers: a spot-specific, period-dependent scale on the height at a spot where a
submarine canyon focuses swell that the NWPS grid cannot resolve.

pipeline/data/canyon_multipliers.json holds, per spot slug, a table of period bands and the
multiplier for each. Today it holds one spot, Blacks Beach (San Diego), over the Scripps and La
Jolla canyons. From 2026-11-10 to 12-11 (NWPS v1.5) its height against CDIP MOP's read 0.54 of the
median spot's, and the gap grew with period: canyon refraction focuses long-period swell most
(docs/post_launch_backlog.md, setup fix 6; sw1-raycast run 102's hourly pairs).

WHERE IT ACTS, AND WHY BOTH PLACES.
  * The rating: interpret.rule_keywords multiplies the size credit (size_scale) and the face the
    beach-break ceiling reads (closeout_face_ft) by the hour's multiplier, at the period the hour
    is rated on. Every rater (rate_spot, nwps_stars, mop_stars) goes through rule_keywords.
  * The height shown: apply_canyon multiplies face_ft on every rated hour of the spot, after the
    surf height (forecast/surf_height.py), at the hour's rated period (swell_tp, else tp), and
    marks the row (CANYON_MARK on face_correction_version). face_ft_raw stays the producer's face,
    so every replay that recovers Hs from it is unaffected.
A star and the height beside it therefore move together, as the old MOP factors did (display / F,
size x M / F), but per hour and only here.

The site and the daily report call a marked row's height a model estimate, never 'calibrated'
(frontend/lib/heightBasis.ts, daily_report.height_basis): it is still the model's height, scaled
for terrain the model cannot see.

using(table) swaps the table for a block (star_preview's canyon compare replays every published
hour with none, then with the file's). An hour with no period gets no multiplier (1.0): there is no
band to read, and such hours are counted, not guessed.
"""
from __future__ import annotations

import json
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path

CANYON_FILE = Path(__file__).resolve().parents[1] / "data" / "canyon_multipliers.json"
CANYON_MARK_TAG = "+canyon"

_OVERRIDES: list = []


def _validate(doc, path):
    spots = doc.get("spots")
    if not isinstance(spots, dict):
        raise ValueError(f"{path}: no 'spots' object")
    for slug, rec in spots.items():
        bands = rec.get("bands")
        if not bands or not isinstance(bands, list):
            raise ValueError(f"{path}: {slug} has no bands")
        last = None
        for i, b in enumerate(bands):
            m, below = b.get("multiplier"), b.get("below_s", "missing")
            if not isinstance(m, (int, float)) or not 0.25 <= m <= 4.0:
                raise ValueError(f"{path}: {slug} band {i} multiplier {m!r} outside 0.25-4")
            if below == "missing":
                raise ValueError(f"{path}: {slug} band {i} has no below_s (null for the last)")
            if below is None and i != len(bands) - 1:
                raise ValueError(f"{path}: {slug} band {i}: only the last band is open-ended")
            if below is not None and (last is not None and below <= last):
                raise ValueError(f"{path}: {slug} bands must rise in below_s")
            last = below if below is not None else last
        if bands[-1].get("below_s") is not None:
            raise ValueError(f"{path}: {slug}'s last band must be open-ended (below_s null)")
    if not isinstance(doc.get("version"), int):
        raise ValueError(f"{path}: no integer 'version'")


def load_table(path=None) -> dict:
    """{'version': int, 'spots': {slug: {'bands': [...], ...}}} from *path* (default CANYON_FILE),
    validated; {'version': 0, 'spots': {}} when there is no file. A malformed file raises."""
    p = Path(path) if path is not None else CANYON_FILE
    if not p.exists():
        return {"version": 0, "spots": {}}
    doc = json.loads(p.read_text())
    _validate(doc, p)
    return {"version": doc["version"], "spots": doc["spots"]}


@lru_cache(maxsize=1)
def _file_table():
    return load_table()


def table() -> dict:
    """The table in force: the innermost using() block's, else the committed file's."""
    return _OVERRIDES[-1] if _OVERRIDES else _file_table()


@contextmanager
def using(t):
    """Rate and show with table *t* ({'version', 'spots'}, or {} / None for no multipliers)
    inside the block."""
    _OVERRIDES.append(t if t and t.get("spots") is not None else {"version": 0, "spots": {}})
    try:
        yield
    finally:
        _OVERRIDES.pop()


def _slug(name) -> str:
    import re
    return re.sub(r"[^a-z0-9]+", "-", (name or "").lower()).strip("-")


def band_multiplier(bands, period_s) -> float:
    """The multiplier of the band *period_s* falls in (below_s is exclusive); 1.0 with no period."""
    if period_s is None:
        return 1.0
    for b in bands:
        if b["below_s"] is None or period_s < b["below_s"]:
            return float(b["multiplier"])
    return 1.0


def canyon_multiplier(spot, period_s) -> float:
    """The multiplier for *spot* at *period_s* under the table in force; 1.0 at any other spot."""
    if not spot:
        return 1.0
    rec = table()["spots"].get(_slug(spot.get("name")))
    if rec is None:
        return 1.0
    try:
        p = float(period_s) if period_s is not None else None
    except (TypeError, ValueError):
        p = None
    return band_multiplier(rec["bands"], p)


def mark(version) -> str:
    return f"{CANYON_MARK_TAG}:v{version}"


def is_canyon_row(version) -> bool:
    return isinstance(version, str) and CANYON_MARK_TAG + ":" in version


def rated_period(entry):
    """The period an hour is rated on, as stored: swell_tp, else tp."""
    tp = entry.get("swell_tp")
    tp = tp if tp is not None else entry.get("tp")
    try:
        return float(tp) if tp is not None else None
    except (TypeError, ValueError):
        return None


def apply_canyon(ratings, spots) -> dict:
    """Multiply face_ft by the spot's multiplier at each hour's rated period, in place, on every
    rated hour of every spot in the table, and mark the row. Every new value is computed before any
    row is written. Returns {spots, hours, hours_without_period, version}."""
    t = table()
    stats = {"spots": 0, "hours": 0, "hours_without_period": 0, "version": t["version"]}
    if not t["spots"]:
        return stats
    by_name = {s.get("name"): s for s in spots if s.get("name")}
    todo = []
    for name, entries in ratings.items():
        spot = by_name.get(name)
        rec = t["spots"].get(_slug(name)) if spot is not None else None
        if rec is None:
            continue
        n0 = len(todo)
        for e in entries:
            if e.get("face_ft") is None:
                continue
            p = rated_period(e)
            if p is None:
                stats["hours_without_period"] += 1
                continue
            todo.append((e, round(float(e["face_ft"]) * band_multiplier(rec["bands"], p), 2)))
        stats["spots"] += len(todo) > n0
    m = mark(t["version"])
    for e, f in todo:
        e["face_ft"] = f
        v = e.get("face_correction_version")
        e["face_correction_version"] = f"{v}{m}" if v else m
    stats["hours"] = len(todo)
    return stats
