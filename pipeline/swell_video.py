"""Swell video: a short vertical video (1080x1920 MP4, 24 s, no audio) of a region's, a state's or
a spot's next five days, from the published forecast.

READ-ONLY. It SELECTs spots and forecasts (source 'nwps', the rows the spot pages read) and writes
three files: the MP4, a caption (under 150 characters, X.txt) and a voiceover script to record
over it (40-50 words, timed to the scenes, X.voiceover.txt). Nothing reaches the database or
the site. Run by hand from the swell-video workflow (or `/run swell-video` on a PR).

    python -m pipeline.swell_video --state new-jersey --start 2026-12-19 --out clip.mp4
    python -m pipeline.swell_video --area monmouth-county --start 2026-12-19 --out clip.mp4
    python -m pipeline.swell_video --region socal --start 2026-12-19 --out clip.mp4
    python -m pipeline.swell_video --spot manasquan-inlet --start 2026-12-19 --out clip.mp4
    python -m pipeline.swell_video --state california --start 2026-12-19 --rows rows.json --out clip.mp4

WHAT EACH DAY IS. The swell bulletins' own rules (pipeline/swell_bulletin.py), so a video says what
the region page's outlook says:
  - Areas: about a county of coast each (data/video_areas.json, scripts/build_video_areas.py,
    from our spots and the Census Bureau's county lines): monmouth-county, long-beach-island,
    san-diego-county, ... The map zooms to the area's spots.
  - Regions: the homepage's zones (pipeline/daily_report.py REGIONS, by swell_bulletin's
    _in_zone and ZONE_LABELS): northeast, mid-atlantic, southeast, florida, gulf, socal, norcal,
    pacific-northwest, hawaii, puerto-rico.
  - Days: five local calendar days from --start, each in the spot's own time zone.
  - Daylight: DAY_FROM to DAY_TO local (06:00 to 18:00), both included.
  - A spot's day: its best daylight hour, by rating then surf height (the first such hour).
    An hour with no rating or no height is skipped.
  - A region's or a state's day: its best spot day (rating, then height, then slug), as
    scope_days picks it; but a spot already named on another day gives way to one not yet named
    within half a star of the day's best and reading in the same size range (plan's vary), so one
    spot is not named every day and every bar shows the day's true best size. The week's best
    day always keeps its best spot.
  - The best day: the highest rating, then height, then the earliest (lib/spotWeek.ts' pick).
  - The size: the reading range the site prints for that height (lib/formatting.ts
    fmtHeightRange: 1-2, 2-3, ... 6-8, 8-10 ... ft).
  - The wind: that hour's wind, in mph from the direction it blows from, classed offshore,
    cross-shore or onshore against the spot's offshore bearing (interpret.wind_class).
  - The rating word and the bar's colour: lib/ratings.ts tierFromStars and lib/design.ts SCALE.
  - The swell: the train the spot page shows for that hour (forecast/shown_period.shown_train),
    its direction and period.
  - The map: each spot's dot in the colour of its own best daylight rating that day and sized by
    that hour's surf height on one fixed scale (dot_radius), cross-fading between days over MAP_FADE (0.3 s), on the
    coastline from GSHHG (data/video_coastlines.json, scripts/build_video_coastlines.py; no map
    tiles), with the named spot's swell coming in as an arrow. Above it a day strip (Tue Wed ...)
    with the current day picked out; below it the rating scale (Poor, Fair, Good, Epic) and the
    dot sizes. The area's best-known spots are named for the whole map scene (map_labels; an
    area's own "labels" in data/video_areas.json), placed clear of every dot and of each other.

WHAT IT SHOWS, 24 s at 30 frames a second, on the site's colours (lib/design.ts) and fonts (Barlow
and Barlow Condensed, SIL Open Font License, pipeline/assets/fonts):
   0-2.4 s  the hook: the best day's size and day in big type ("6-8 ft", "Tuesday")
   2.4-3 s  the title ("New Jersey this weekend") and the dates, which stay on top
   3-9.8 s  the map, a day at a time (1.2 s each): dots in that day's ratings and sizes, the
            day strip, the swell arrow, the best-known spots named, the legend
   9.8-15 s the five days' bars rising one by one, each with its size, day and wind arrow
  15-21 s   the best day highlighted: its size range, rating, wind and (for a region or a state)
            the spot
  21-24 s   the site's name, and nothing else (no address, no call to action)
The video works with no voiceover: the map, days and best-day lines are burned in as captions,
the hook says its line in big type, and the end card stays the name alone. The script is an
optional extra for anyone who wants to record over it.

Rendered with Pillow (frames drawn at twice the size and scaled down, for smooth edges) and
stitched with ffmpeg (libx264, yuv420p): free tools only.

--rows FILE reads {spot slug: [forecast rows]} instead of the database (a preview, or a test).
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import subprocess
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from .config import DEFAULT_ENRICHED_OUTPUT
from .interpret import wind_class
from .daily_report import REGIONS
from .forecast.shown_period import shown_train
from .swell_bulletin import DAY_FROM, DAY_TO, ZONE_LABELS, _in_zone

W, H = 1080, 1920
SS = 2                       # drawn at twice the size, scaled down: smooth edges without AA support
FPS = 30
DURATION_S = 24.0
DAYS = 5
CAPTION_MAX = 150
MS_TO_MPH = 2.23694
FONT_DIR = Path(__file__).resolve().parent / "assets" / "fonts"
# The map's land: GSHHG f L1, clipped to each homepage zone and simplified once by
# scripts/build_video_coastlines.py (the swell-window ray-cast's own shoreline, no map tiles).
COAST_FILE = Path(__file__).resolve().parent / "data" / "video_coastlines.json"
# The coastal areas (area=), each about a county of coast (scripts/build_video_areas.py).
AREA_FILE = Path(__file__).resolve().parent / "data" / "video_areas.json"

# lib/design.ts, as values.
NAVY = "#0E2C40"
NAVY_CARD = "#123850"
NAVY_SOFT = "#B9CCD8"
GROUND = "#F3F7F9"
WHITE = "#FFFFFF"
TEXT = "#10212C"
SCALE = {"poor": "#DCE5EA", "poorfair": "#B4D0DB", "fair": "#6FB3C6", "good": "#1E7F96",
         "goodepic": "#FBE1BD", "epic": "#F6BE74"}
SCALE_TEXT = {"good": WHITE}
WIND_ARROW = {"offshore": "#2B684B", "cross": "#A37B41", "onshore": "#D58777", "unknown": "#8B99A3"}
# On the navy ground the arrows use the lighter bar shades, which read against it.
WIND_ON_NAVY = {"offshore": "#4E8166", "cross": "#BC9C67", "onshore": "#F1B8A9", "unknown": "#C9D2D8"}
WIND_WORD = {"offshore": "offshore", "cross": "cross-shore", "onshore": "onshore"}

# lib/formatting.ts HEIGHT_STEPS_FT.
HEIGHT_STEPS_FT = (1, 2, 3, 4, 5, 6, 8, 10, 12, 15, 20, 25, 30)
CARDINAL_16 = ("N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
               "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW")


# --------------------------------------------------------------------------- #
# Words and colours, as the site prints them                                   #
# --------------------------------------------------------------------------- #

def height_range(ft) -> str:
    """lib/formatting.ts fmtHeightRange, with a space before 'ft': '3-4 ft', 'under 1 ft'."""
    if ft is None or (isinstance(ft, float) and math.isnan(ft)):
        return "no data"
    if ft < HEIGHT_STEPS_FT[0]:
        return f"under {HEIGHT_STEPS_FT[0]} ft"
    top = HEIGHT_STEPS_FT[-1]
    if ft >= top:
        lo = top + 5 * math.floor((ft - top) / 5)
        return f"{lo}-{lo + 5} ft"
    i = 0
    while ft >= HEIGHT_STEPS_FT[i + 1]:
        i += 1
    return f"{HEIGHT_STEPS_FT[i]}-{HEIGHT_STEPS_FT[i + 1]} ft"


def rating_word(stars) -> str:
    """lib/ratings.ts tierFromStars, in sentence case."""
    if stars is None:
        return "No data"
    if stars <= 0:
        return "Flat"
    if stars <= 1.5:
        return "Poor"
    if stars < 2.5:
        return "Poor to fair"
    if stars < 3.5:
        return "Fair"
    if stars < 4:
        return "Fair to good"
    if stars < 4.5:
        return "Good"
    if stars < 5:
        return "Good to epic"
    return "Epic"


_SCALE_KEY = {"Flat": "poor", "Poor": "poor", "Poor to fair": "poorfair", "Fair": "fair",
              "Fair to good": "fair", "Good": "good", "Good to epic": "goodepic", "Epic": "epic"}


def scale_color(stars):
    """(fill, text) for the rating, lib/design.ts scaleFor; None with no rating."""
    key = _SCALE_KEY.get(rating_word(stars))
    return None if key is None else (SCALE[key], SCALE_TEXT.get(key, TEXT))


def cardinal(deg) -> str:
    """lib/formatting.ts degToCardinal."""
    if deg is None:
        return "-"
    return CARDINAL_16[round((deg % 360) / 22.5) % 16]


# --------------------------------------------------------------------------- #
# The days                                                                     #
# --------------------------------------------------------------------------- #

def _num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def window_dates(start: date, days: int = DAYS) -> list[str]:
    return [(start + timedelta(days=i)).isoformat() for i in range(days)]


def spot_best_hours(rows: list[dict], spot: dict, dates: list[str]) -> dict[str, dict]:
    """{local date: the spot's best daylight hour} on *dates*: swell_bulletin.spot_days' rule (best
    by rating then height, the first such hour; DAY_FROM-DAY_TO local, both included)."""
    tz = ZoneInfo(spot.get("time_zone") or "UTC")
    wanted = set(dates)
    by_day: dict[str, list[dict]] = {}
    for r in sorted(rows, key=lambda r: r.get("valid_time") or ""):
        stars, face = _num(r.get("stars")), _num(r.get("face_ft"))
        if not r.get("valid_time") or stars is None or face is None:
            continue
        local = datetime.fromisoformat(r["valid_time"].replace("Z", "+00:00")).astimezone(tz)
        d = local.date().isoformat()
        if d in wanted and DAY_FROM <= local.hour <= DAY_TO:
            by_day.setdefault(d, []).append(r)
    out = {}
    off = spot.get("offshore_wind_deg")
    for d, hours in by_day.items():
        best = max(hours, key=lambda r: (r["stars"], r["face_ft"]))
        wd, ws = _num(best.get("wind_dir")), _num(best.get("wind_speed"))
        # the swell the spot page shows for that hour (forecast/shown_period.py)
        tp, dp, _which = shown_train(best, spot.get("swell_window_arcs"), spot.get("orientation_deg"))
        out[d] = {"stars": best["stars"], "face_ft": round(best["face_ft"], 2),
                  "swell_dp": None if dp is None else round(dp, 1),
                  "swell_tp": None if tp is None else round(tp, 1),
                  "valid_time": best["valid_time"], "wind_dir": wd,
                  "wind_mph": None if ws is None else round(ws * MS_TO_MPH),
                  "wind_class": (wind_class(wd, off) if wd is not None and off is not None
                                 else "unknown"),
                  "spot": spot.get("name"), "slug": spot.get("slug")}
    return out


VARIETY_STARS = 0.5


def plan(members: list[tuple[dict, dict[str, dict]]], dates: list[str],
         vary: bool = False) -> list[dict | None]:
    """Each date's day for the scope: its best spot day (rating, height, slug), as
    swell_bulletin.scope_days picks it; None when no spot had a rated daylight hour.

    vary (areas, regions and states): a spot already named on another day gives way to one not
    yet named whose rating is within VARIETY_STARS (half a star) of the day's best AND whose size
    reads in the same range (height_range), so a video does not name one spot every day and
    every bar still shows the day's true best size. The named spot's own day is shown (its size and wind), never a
    mix. The week's best day (best_index on the unvaried days) always keeps its best spot, and
    is counted first, so the pick and the hook are the region's true best."""
    ranked = []
    for d in dates:
        entries = [(s, days[d]) for s, days in members if d in days]
        entries.sort(key=lambda e: (-e[1]["stars"], -e[1]["face_ft"], e[0].get("slug") or ""))
        ranked.append(entries)
    top = [dict(e[0][1], date=d, rated_spots=len(e)) if e else None for d, e in zip(dates, ranked)]
    if not vary:
        return top
    best = best_index(top)
    uses: dict[str, int] = {}
    if best is not None:
        uses[top[best]["slug"]] = 1
    out = list(top)
    for i, entries in enumerate(ranked):
        if not entries or i == best:
            continue
        floor = entries[0][1]["stars"] - VARIETY_STARS
        size = height_range(entries[0][1]["face_ft"])
        cands = [e for e in entries
                 if e[1]["stars"] >= floor and height_range(e[1]["face_ft"]) == size]
        pick = min(cands, key=lambda e: (uses.get(e[1]["slug"], 0), -e[1]["stars"],
                                         -e[1]["face_ft"], e[0].get("slug") or ""))
        uses[pick[1]["slug"]] = uses.get(pick[1]["slug"], 0) + 1
        out[i] = dict(pick[1], date=dates[i], rated_spots=len(entries))
    return out


def best_index(days: list[dict | None]) -> int | None:
    """The pick: the highest rating, then height, then the earliest."""
    cands = [(i, d) for i, d in enumerate(days) if d is not None]
    if not cands:
        return None
    return min(cands, key=lambda c: (-c[1]["stars"], -c[1]["face_ft"], c[0]))[0]


def title_for(name: str, start: date) -> tuple[str, str]:
    """('New Jersey', 'this weekend') when the five days start on a Friday or Saturday, else
    ('New Jersey', 'this week')."""
    return name, "this weekend" if start.weekday() in (4, 5) else "this week"


def date_line(dates: list[str]) -> str:
    a, b = date.fromisoformat(dates[0]), date.fromisoformat(dates[-1])
    fmt = lambda d: f"{d.strftime('%a')} {d.day} {d.strftime('%b')}"
    return f"{fmt(a)} - {fmt(b)}"


def wind_phrase(day: dict) -> str:
    """'W 8 mph, offshore'; 'wind unknown' without one."""
    if day.get("wind_dir") is None or day.get("wind_mph") is None:
        return "wind unknown"
    cls = WIND_WORD.get(day["wind_class"])
    return f"{cardinal(day['wind_dir'])} {day['wind_mph']} mph" + (f", {cls}" if cls else "")


def caption(name: str, when: str, days: list[dict | None], best: int | None, scope: str) -> str:
    """Under CAPTION_MAX characters, no address and no call to action."""
    head = f"{name} {when}"
    if best is None:
        return f"{head}: no rated surf in the forecast yet."[:CAPTION_MAX]
    d = days[best]
    day_name = date.fromisoformat(d["date"]).strftime("%A")
    text = (f"{head}: {day_name} looks best, {height_range(d['face_ft'])} and "
            f"{rating_word(d['stars']).lower()}, wind {wind_phrase(d)}")
    if scope != "spot" and d.get("spot"):
        with_spot = f"{text}, at {d['spot']}."
        if len(with_spot) < CAPTION_MAX:
            return with_spot
    text += "."
    if len(text) >= CAPTION_MAX:
        text = f"{head}: {day_name} looks best, {height_range(d['face_ft'])}."
    return text


# --------------------------------------------------------------------------- #
# The voiceover script (also the burned-in captions)                           #
# --------------------------------------------------------------------------- #

# Each scene's line: (key, from, to) in seconds. The captions show the map, days and best lines;
# the hook says its line in big type already and the end card shows the site's name only.
SEGMENTS = (("hook", 0.0, 2.4), ("map", 2.6, 9.6), ("days", 9.8, 14.9),
            ("best", 15.0, 20.9), ("end", 21.2, 24.0))
CAPTIONED = ("map", "days", "best")
SCENE_WORDS = {"hook": "hook", "map": "map", "days": "days", "best": "best day", "end": "end"}
# At an easy pace (about 2.5 words a second), what each scene has time for.
MAX_WORDS = {"hook": 7, "map": 18, "days": 14, "best": 16, "end": 6}
SCRIPT_WORDS = (40, 50)
DIR_8 = ("north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west")


def dir_word(deg) -> str:
    """The eight-point direction, as a surfer says it: 'south-east'."""
    return DIR_8[int(((deg % 360) + 22.5) // 45) % 8]


def spoken_range(ft) -> str:
    """height_range read aloud: '6 to 8 feet', 'under a foot'."""
    r = height_range(ft)
    if r.startswith("under "):
        return "under a foot" if r == "under 1 ft" else r.replace(" ft", " feet")
    return r.replace("-", " to ").replace(" ft", " feet")


def _weekday(d: dict) -> str:
    return date.fromisoformat(d["date"]).strftime("%A")


def _day_list(names: list[str]) -> str:
    if len(names) == 1:
        return names[0]
    if len(names) == 2:
        return f"{names[0]} and {names[1]}"
    return f"{names[0]} to {names[-1]}"


def script_lines(name: str, days: list[dict | None], best: int | None,
                 scope: str) -> dict[str, tuple[str, ...]]:
    """{scene: (longest, ..., shortest)}: each scene's line two or three ways, from the shown days only. Facts only:
    the sizes, days, swell directions, wind and spot the video shows; no rating words."""
    shown = [d for d in days if d is not None]
    if best is None or not shown:
        return {"hook": (f"No rated surf yet in {name}.", "No rated surf yet."),
                "map": ("The forecast has nothing rated for these five days yet.",
                        "Nothing rated yet."),
                "days": ("Check back once the next run is in.", "Check back soon."),
                "best": ("We'll have a pick when there's something to rate.", "No pick yet."),
                "end": ("That's the week, from Stormy Petrel.", "That's the week.")}
    b = days[best]
    day, rng = _weekday(b), spoken_range(b["face_ft"])
    hook = (f"{rng} on {day}.", f"{day}, {rng}.")

    swell = [(d, dir_word(d["swell_dp"])) for d in shown if d.get("swell_dp") is not None]
    if not swell:
        mapl = ("Here's the week, day by day.", "Here's the week.")
    elif len({w for _, w in swell}) == 1:
        w = swell[0][1]
        mapl = (f"Here's the week. Swell's out of the {w} the whole way through.",
                f"Swell's out of the {w} all week.")
    else:
        first, last = swell[0][1], swell[-1][1]
        k = len(swell) - 1
        while k > 0 and swell[k - 1][1] == last:
            k -= 1
        when = _weekday(swell[k][0])
        if first == last:
            mapl = (f"Here's the week. Swell's mostly out of the {first}, with a shift mid-week.",
                    f"Swell's mostly {first} all week.")
        else:
            mapl = (f"Here's the week. Swell's out of the {first} to start, swinging {last} by {when}.",
                    f"Swell's {first}, swinging {last} by {when}.")

    faces = [d["face_ft"] for d in shown]
    top_r, low_r = height_range(max(faces)), height_range(min(faces))
    top_days = [d for d in shown if height_range(d["face_ft"]) == top_r]
    low_day = [d for d in shown if d["face_ft"] == min(faces)][-1]
    names = [_weekday(d) for d in top_days]
    idx = [days.index(d) for d in top_days]
    if len(names) > 2 and idx != list(range(idx[0], idx[-1] + 1)):
        names = names[:2]
    if top_r == low_r:
        daysl = (f"It holds around {spoken_range(max(faces))} all week.",
                 f"{spoken_range(max(faces))} all week.")
    elif days.index(low_day) > days.index(top_days[0]):
        low = spoken_range(low_day["face_ft"]).replace(" feet", "")
        daysl = (f"Biggest {_day_list(names)}, {spoken_range(max(faces))}, down to {low} by "
                 f"{_weekday(low_day)}.",
                 f"Biggest {_day_list(names)}, easing by {_weekday(low_day)}.")
    else:
        daysl = (f"It builds from {spoken_range(low_day['face_ft'])} on {_weekday(low_day)} to "
                 f"{spoken_range(max(faces))} by {_day_list(names)}.",
                 f"Building to {spoken_range(max(faces))} by {names[0]}.")

    at = f" at {b['spot']}" if scope != "spot" and b.get("spot") else ""
    if b.get("wind_dir") is not None and b.get("wind_mph") is not None:
        cls = WIND_WORD.get(b["wind_class"])
        wdir = dir_word(b["wind_dir"])
        if cls:
            bestl = (f"{day}{at} looks best: {rng}, {b['wind_mph']} mph {cls} from the {wdir}.",
                     f"{day}{at} looks best, {rng}, {cls} wind.",
                     f"{day}{at} looks best, {rng}.")
        else:
            bestl = (f"{day}{at} looks best: {rng}, {b['wind_mph']} mph from the {wdir}.",
                     f"{day}{at} looks best, {rng}.")
    else:
        bestl = (f"{day}{at} looks best, {rng}.", f"{day}{at} looks best.")
    return {"hook": hook, "map": mapl, "days": daysl, "best": bestl,
            "end": ("That's the week, from Stormy Petrel.", "That's the week.")}


def _words(s: str) -> int:
    return len(s.split())


def voiceover(name: str, days: list[dict | None], best: int | None, scope: str) -> list[tuple]:
    """[(scene, from, to, line)]: one line per scene, 40-50 words in all (SCRIPT_WORDS), each
    within its scene's MAX_WORDS. The long form of the best-day line first, then the days, map,
    hook and end lines (each longest first): the first mix that fits; else the mix nearest 45
    words."""
    import itertools
    lines = script_lines(name, days, best, scope)
    order = ("best", "days", "map", "hook", "end")
    chosen, nearest = None, None
    for mix in itertools.product(*(range(len(lines[k])) for k in order)):
        pick = {k: lines[k][m] for k, m in zip(order, mix)}
        if any(_words(pick[k]) > MAX_WORDS[k] for k in pick):
            continue
        n = sum(_words(v) for v in pick.values())
        if SCRIPT_WORDS[0] <= n <= SCRIPT_WORDS[1]:
            chosen = pick
            break
        if nearest is None or abs(n - 45) < abs(nearest[0] - 45):
            nearest = (n, pick)
    if chosen is None:
        chosen = nearest[1] if nearest else {k: lines[k][-1] for k in order}
    return [(k, a, b, chosen[k]) for k, a, b in SEGMENTS]


def voiceover_text(name: str, when: str, dates: list[str], vo: list[tuple]) -> str:
    """The script as a file to read from: each line with its time and scene."""
    n = sum(_words(line) for *_, line in vo)
    mmss = lambda s: f"{round(s) // 60}:{round(s) % 60:02d}"
    out = [f"Voiceover: {name} {when} ({date_line(dates)}). {n} words, {DURATION_S:.0f} s.",
           "Optional: the video's captions carry these lines, so it works without a voiceover.",
           "To record one, read at an easy pace, starting each line as its scene starts.", ""]
    for scene, a, b, line in vo:
        out.append(f"{mmss(a)}-{mmss(b)}  {SCENE_WORDS[scene]:<9} {line}")
    return "\n".join(out) + "\n"


# --------------------------------------------------------------------------- #
# Drawing                                                                      #
# --------------------------------------------------------------------------- #

def _font(name: str, size: int):
    from PIL import ImageFont
    return ImageFont.truetype(str(FONT_DIR / name), size * SS)


def _rgb(hex_: str):
    hex_ = hex_.lstrip("#")
    return tuple(int(hex_[i:i + 2], 16) for i in (0, 2, 4))


def _mix(a: str, b: str, t: float):
    """*a* blended toward *b* by t (0 = a)."""
    ra, rb = _rgb(a), _rgb(b)
    return tuple(round(x + (y - x) * t) for x, y in zip(ra, rb))


def _ease(t: float) -> float:
    t = min(1.0, max(0.0, t))
    return 1 - (1 - t) ** 3


def _seg(t: float, a: float, b: float) -> float:
    """0 before a, 1 after b, eased between."""
    return _ease((t - a) / (b - a)) if b > a else float(t >= b)


# Layout (1x pixels). The map scene fills the screen to y 1590; the bars' panel and the best
# day's card share the same height; the captions sit at one place below both, above the strip
# short-video apps cover at the very bottom.
PANEL = (50, 430, 1030, 1185)
MAP_PANEL = (30, 420, 1050, 1590)
CHART_L, CHART_R = 90, 990
CHART_TOP, CHART_BASE = 545, 960
COL_W = (CHART_R - CHART_L) / DAYS
BAR_W = 128
ARROW_Y, MPH_Y, LEGEND_Y = CHART_BASE + 90, CHART_BASE + 150, CHART_BASE + 200
MAP_RECT = (30, 586, 1050, 1515)            # the map panel's width; the legend below it
MAP_STRIP_Y, MAP_SWELL_Y = 474, 548          # the day strip and the swell, above the map
MAP_LEGEND_Y = 1553
STRIP_STEP = 170
CAPTION_Y = 1668
CARD_Y, CARD_H = 1215, 250
LABELS = 4                                   # at most, the best-known spots named on the map
# A dot's radius, smallest (flat) to largest (the week's biggest height on the map), by scope.
DOT_R = {"area": (6.0, 26.0), "spot": (12.0, 34.0), "default": (4.0, 16.0)}
DOT_FULL_FT = 10.0                           # a dot is at its largest from this surf height up
MAP_FADE = 0.3                               # seconds each day's colours and sizes cross-fade
CAPTION_BG = "#07192A"
LAND = "#2E5C78"
LAND_EDGE = "#4A7892"

# Timeline (seconds): the hook, the title, the map's five days, the bars, the best day, the end.
HOOK_END = 2.4
TITLE_AT = 2.4
MAP_AT = 3.0
MAP_DAY0 = 3.4
MAP_DAY = 1.2
MAP_OUT = MAP_DAY0 + DAYS * MAP_DAY          # 9.4
BAR_START = 9.8
BAR_EVERY = 1.0
BAR_GROW = 0.8
HIGHLIGHT_AT = 15.0
END_AT = 21.0


# --------------------------------------------------------------------------- #
# The map                                                                      #
# --------------------------------------------------------------------------- #

def fit_box(points: list[tuple[float, float]], rect=MAP_RECT, pad: float = 0.15,
            min_span: float = 0.5) -> tuple[float, float, float, float]:
    """(lat0, lat1, lng0, lng1) around *points* (lat, lng), padded by *pad* of the span each
    side, at least *min_span* degrees, and widened to *rect*'s shape on an equirectangular map
    (a degree of longitude is cos(lat) of a degree of latitude)."""
    lats, lngs = [p[0] for p in points], [p[1] for p in points]
    clat, clng = (min(lats) + max(lats)) / 2, (min(lngs) + max(lngs)) / 2
    k = math.cos(math.radians(clat))
    dy = max(max(lats) - min(lats), min_span) * (1 + 2 * pad)
    dx = max((max(lngs) - min(lngs)) * k, min_span) * (1 + 2 * pad)
    rw, rh = rect[2] - rect[0], rect[3] - rect[1]
    if dx / dy > rw / rh:
        dy = dx * rh / rw
    else:
        dx = dy * rw / rh
    return clat - dy / 2, clat + dy / 2, clng - dx / (2 * k), clng + dx / (2 * k)


def projector(box, rect=MAP_RECT):
    """(lat, lng) -> (x, y) in 1x pixels inside *rect*."""
    lat0, lat1, lng0, lng1 = box

    def f(lat, lng):
        return (rect[0] + (lng - lng0) / (lng1 - lng0) * (rect[2] - rect[0]),
                rect[1] + (lat1 - lat) / (lat1 - lat0) * (rect[3] - rect[1]))
    return f


def zone_of(scope: str, region_key: str | None, members: list[dict]) -> str | None:
    """The homepage zone whose coastline the map draws: the region itself, else the zone
    holding the first member (a state or a spot)."""
    if region_key:
        return region_key
    for z in REGIONS:
        if members and _in_zone(z, members[0]):
            return z.key
    return None


def load_coast(key: str | None, path: Path = COAST_FILE, kind: str = "zones") -> list[list[list[float]]]:
    """The zone's (or, kind 'areas', the area's) land rings, [[lng, lat], ...] each; [] when the
    file or key is missing (the map then shows the dots on open water, and says nothing it cannot
    draw)."""
    if not key or not path.exists():
        return []
    return json.loads(path.read_text()).get(kind, {}).get(key, [])


# --------------------------------------------------------------------------- #
# Drawing                                                                      #
# --------------------------------------------------------------------------- #

class Scene:
    """Everything a frame needs, computed once."""

    def __init__(self, name, when, dates, days, best, scope, map_spots=(), coast=(), vo=(),
                 place=None, labels=()):
        self.name, self.when, self.dates, self.days, self.best = name, when, dates, days, best
        self.scope = scope
        self.place = place                    # an area's state, said under its name
        # [(lat, lng, name, {date: (stars, face_ft)})] for each spot on the map
        self.map_spots = list(map_spots)
        self.coast = list(coast)
        self.vo = list(vo)
        faces = [d["face_ft"] for d in days if d is not None]
        self.top_ft = max(6.0, (max(faces) if faces else 0) * 1.25)
        self.f_sub = _font("Barlow-SemiBold.ttf", 54)
        self.f_dates = _font("Barlow-Medium.ttf", 40)
        self.f_size = _font("BarlowCondensed-SemiBold.ttf", 46)
        self.f_day = _font("BarlowCondensed-Bold.ttf", 52)
        self.f_small = _font("Barlow-Medium.ttf", 34)
        self.f_caption = _font("Barlow-SemiBold.ttf", 44)
        self.f_card_big = _font("BarlowCondensed-Bold.ttf", 112)
        self.f_card = _font("Barlow-SemiBold.ttf", 44)
        self.f_brand = _font("BarlowCondensed-Bold.ttf", 120)
        self.f_label = _font("Barlow-SemiBold.ttf", 32)
        self.f_title = _fit_font("BarlowCondensed-Bold.ttf", 118, name.upper(), 1000)
        b = None if best is None else days[best]
        self.hook_size = height_range(b["face_ft"]) if b else "No rated surf yet"
        self.hook_day = date.fromisoformat(b["date"]).strftime("%A") if b else ""
        self.f_hook = _fit_font("BarlowCondensed-Bold.ttf", 280, self.hook_size, 960)
        self.f_hook_day = _font("BarlowCondensed-Bold.ttf", 150)
        pts = [(m[0], m[1]) for m in self.map_spots]
        # an area is zoomed to its spots with a small margin; a region or state shows its coast
        pad, span = {"area": (0.06, 0.12), "spot": (0.15, 0.5)}.get(scope, (0.15, 0.8))
        self.box = fit_box(pts, pad=pad, min_span=span) if pts else None
        self._map = None
        # the best-known spots named on the map, by name, fixed for the whole map scene
        self.labels = list(labels)[:LABELS]
        self._label_boxes = None

    def label_boxes(self):
        if self._label_boxes is None:
            self._label_boxes = place_labels(self)
        return self._label_boxes

    def map_layer(self):
        """The land on the panel's colour, at 2x, drawn once."""
        from PIL import Image, ImageDraw
        if self._map is None:
            x0, y0, x1, y1 = MAP_RECT
            img = Image.new("RGB", ((x1 - x0) * SS, (y1 - y0) * SS), _rgb(NAVY_CARD))
            if self.box is not None:
                d = ImageDraw.Draw(img)
                proj = projector(self.box)
                for ring in self.coast:
                    pts = [((x - x0) * SS, (y - y0) * SS)
                           for x, y in (proj(lat, lng) for lng, lat in ring)]
                    if len(pts) >= 3:
                        d.polygon(pts, fill=_rgb(LAND), outline=_rgb(LAND_EDGE))
            self._map = img
        return self._map

    def map_mask_and_layer(self):
        """(mask, land): the map's mask keeps the panel's rounded foot."""
        from PIL import Image, ImageDraw
        if getattr(self, "_mask", None) is None:
            x0, y0, x1, y1 = MAP_RECT
            m = Image.new("L", ((x1 - x0) * SS, (y1 - y0) * SS), 0)
            md = ImageDraw.Draw(m)
            md.rounded_rectangle([0, 0, m.width - 1, m.height - 1], radius=36 * SS, fill=255)
            md.rectangle([0, 0, m.width - 1, 40 * SS], fill=255)
            self._mask = m
        return self._mask, self.map_layer()


def _fit_font(name: str, size: int, text: str, max_w: int):
    """The largest size up to *size* at which *text* is at most *max_w* 1x pixels wide."""
    f = _font(name, size)
    while size > 40 and f.getlength(text) > max_w * SS:
        size -= 10
        f = _font(name, size)
    return f


def _text(draw, xy, s, font, fill, anchor="mm"):
    draw.text((xy[0] * SS, xy[1] * SS), s, font=font, fill=fill, anchor=anchor)


def _arrow(draw, cx, cy, deg_from, r, fill):
    """A wind arrow centred at (cx, cy), pointing where the wind blows TO (deg_from + 180), as the
    spot page's arrows do (ForecastChart rotates by windDir + 180)."""
    a = math.radians((deg_from + 180) % 360)
    ux, uy = math.sin(a), -math.cos(a)            # screen: y down
    px, py = -uy, ux
    tip = (cx + ux * r, cy + uy * r)
    tail = (cx - ux * r, cy - uy * r)
    head_base = (cx + ux * r * 0.15, cy + uy * r * 0.15)
    w_head, w_shaft = r * 0.62, r * 0.2
    pts = [tip,
           (head_base[0] + px * w_head, head_base[1] + py * w_head),
           (head_base[0] + px * w_shaft, head_base[1] + py * w_shaft),
           (tail[0] + px * w_shaft, tail[1] + py * w_shaft),
           (tail[0] - px * w_shaft, tail[1] - py * w_shaft),
           (head_base[0] - px * w_shaft, head_base[1] - py * w_shaft),
           (head_base[0] - px * w_head, head_base[1] - py * w_head)]
    draw.polygon([(x * SS, y * SS) for x, y in pts], fill=fill)


def _angle_lerp(a: float, b: float, k: float) -> float:
    d = (b - a + 540) % 360 - 180
    return (a + d * k) % 360


def _wrap(font, text: str, max_w: int) -> list[str]:
    lines, cur = [], ""
    for w in text.split():
        nxt = f"{cur} {w}".strip()
        if cur and font.getlength(nxt) > max_w * SS:
            lines.append(cur)
            cur = w
        else:
            cur = nxt
    return lines + ([cur] if cur else [])


def _caption(draw, scene: Scene, t: float, main: float) -> None:
    """The burned-in caption: the scene's voiceover line, white on a dark box."""
    for key, a, b, line in scene.vo:
        if key not in CAPTIONED or not (a <= t < b):
            continue
        k = min(_seg(t, a, a + 0.25), 1 - _seg(t, b - 0.25, b)) * main
        if k <= 0:
            return
        lines = _wrap(scene.f_caption, line, 900)
        lh = 56
        h = lh * len(lines) + 34
        top = CAPTION_Y - h / 2
        draw.rounded_rectangle([60 * SS, top * SS, 1020 * SS, (top + h) * SS], radius=24 * SS,
                               fill=_mix(NAVY, CAPTION_BG, k))
        for n, s in enumerate(lines):
            _text(draw, (W / 2, top + 17 + lh * (n + 0.5)), s, scene.f_caption, _mix(CAPTION_BG, WHITE, k))
        return


def _hook(draw, scene: Scene, k: float) -> None:
    """The first frames: the best day's size and day in big type."""
    _text(draw, (W / 2, 780), scene.hook_size, scene.f_hook, _mix(NAVY, WHITE, k))
    if scene.best is None:
        _text(draw, (W / 2, 1000), scene.name, scene.f_sub, _mix(NAVY, NAVY_SOFT, k))
        return
    b = scene.days[scene.best]
    fill, txt = scale_color(b["stars"])
    _text(draw, (W / 2, 1000), scene.hook_day, scene.f_hook_day, _mix(NAVY, fill, k))
    _text(draw, (W / 2, 1130), scene.name, scene.f_sub, _mix(NAVY, NAVY_SOFT, k))


def dot_radius(face, scope: str) -> float:
    """A dot's radius from that day's surf height, on one fixed scale for every video so a small
    dot always means small surf: DOT_R's smallest at flat, rising in step with the height to its
    largest at DOT_FULL_FT (10 ft) and above. No height: the smallest."""
    rmin, rmax = DOT_R.get(scope, DOT_R["default"])
    if face is None:
        return rmin
    return rmin + (rmax - rmin) * min(max(face, 0.0) / DOT_FULL_FT, 1.0)


def _dot_state(scene: Scene, by_day: dict, d: str | None):
    """(colour, radius) of a dot on date *d*: the rating's colour and the height's size; a faint
    small dot with nothing rated."""
    v = by_day.get(d) if d else None
    if v is None or v[0] is None:
        return _rgb(_mix_hex(NAVY_CARD, NAVY_SOFT, 0.35)), DOT_R.get(scene.scope, DOT_R["default"])[0] * 0.8
    return _rgb(scale_color(v[0])[0]), dot_radius(v[1], scene.scope)


def _mix_hex(a: str, b: str, t: float) -> str:
    return "#" + "".join(f"{c:02X}" for c in _mix(a, b, t))


def place_labels(scene: Scene) -> list[tuple]:
    """[(name, dot x, dot y, dot radius, tag box)] for the scene's fixed labels, placed once for the
    whole map scene: beside the dot where that is clear, else stepped up or down (with a leader),
    never over another tag, any dot at its largest that week, or the map's edge."""
    if scene.box is None:
        return []
    x0, y0, x1, y1 = MAP_RECT
    proj = projector(scene.box)
    dots = []
    for lat, lng, name, by_day in scene.map_spots:
        x, y = proj(lat, lng)
        r = max([_dot_state(scene, by_day, d)[1] for d in scene.dates] or [0])
        dots.append((name, x, y, r))
    obstacles = [(x - r - 4, y - r - 4, x + r + 4, y + r + 4) for _, x, y, r in dots]
    placed = []
    h = 50
    for want in scene.labels:
        hit = next((d for d in dots if d[0] == want), None)
        if hit is None:
            continue
        name, x, y, r = hit
        w = scene.f_label.getlength(name) / SS + 28
        sides = (-1, 1) if x > (x0 + x1) / 2 else (1, -1)
        cands = []
        for dy in (0, -64, 64, -128, 128, -192, 192, -256, 256):
            for side in sides:
                lx = x + r + 14 if side > 0 else x - r - 14 - w
                cands.append((lx, y - h / 2 + dy))
        box = None
        for lx, ly in cands:
            c = (lx, ly, lx + w, ly + h)
            inside = x0 + 10 <= c[0] and c[2] <= x1 - 10 and y0 + 10 <= c[1] and c[3] <= y1 - 10
            clear = all(c[2] < b[0] or c[0] > b[2] or c[3] < b[1] or c[1] > b[3]
                        for b in obstacles + [p[4] for p in placed])
            if inside and clear:
                box = c
                break
        if box is not None:
            placed.append((name, x, y, r, box))
    return placed


def _map(img, draw, scene: Scene, t: float, k: float) -> None:
    """The coastline; each spot's dot, its colour the day's rating and its size the day's surf
    height, cross-fading between days; the fixed labels; the day strip, the swell and the
    legend."""
    from PIL import Image
    x0, y0, x1, y1 = MAP_RECT
    region = img.crop((x0 * SS, y0 * SS, x1 * SS, y1 * SS))
    img.paste(Image.blend(region, scene.map_mask_and_layer()[1], k), (x0 * SS, y0 * SS),
              scene.map_mask_and_layer()[0])
    p = min(max((t - MAP_DAY0) / MAP_DAY, 0.0), DAYS - 1e-6)
    i = int(p)
    f = _seg((p - i) * MAP_DAY, 0, MAP_FADE) if i > 0 else 1.0     # each day's cross-fade
    date_i, date_p = scene.dates[i], scene.dates[max(i - 1, 0)]
    _day_strip(draw, scene, i, f, k)
    if scene.box is not None:
        proj = projector(scene.box)
        dots = []
        for lat, lng, name, by_day in scene.map_spots:
            c1, r1 = _dot_state(scene, by_day, date_i)
            c0, r0 = _dot_state(scene, by_day, date_p) if i > 0 else (c1, r1)
            col = tuple(round(a + (b - a) * f) for a, b in zip(c0, c1))
            r = r0 + (r1 - r0) * f
            x, y = proj(lat, lng)
            dots.append((r, x, y, col))
        ring = _mix(NAVY_CARD, NAVY, k)
        for r, x, y, col in sorted(dots, key=lambda e: e[0]):            # the big ones on top
            draw.ellipse([(x - r - 3) * SS, (y - r - 3) * SS, (x + r + 3) * SS, (y + r + 3) * SS], fill=ring)
            c = tuple(round(a + (b - a) * k) for a, b in zip(_rgb(NAVY_CARD), col))
            draw.ellipse([(x - r) * SS, (y - r) * SS, (x + r) * SS, (y + r) * SS], fill=c)
        for name, x, y, r, box in scene.label_boxes():
            # the leader, when the tag sits above or below the dot, then the tag
            cy = (box[1] + box[3]) / 2
            if abs(cy - y) > 1:
                ex = box[0] if box[0] > x else box[2]
                draw.line([x * SS, y * SS, ex * SS, cy * SS], fill=_mix(NAVY_CARD, WHITE, 0.8 * k),
                          width=2 * SS)
            draw.rounded_rectangle([box[0] * SS, box[1] * SS, box[2] * SS, box[3] * SS], radius=14 * SS,
                                   fill=_mix(NAVY_CARD, CAPTION_BG, k))
            _text(draw, ((box[0] + box[2]) / 2, cy), name, scene.f_label, _mix(CAPTION_BG, WHITE, k))
    dps = [d["swell_dp"] if d and d.get("swell_dp") is not None else None for d in scene.days]
    day = scene.days[i]
    if dps[i] is not None:
        prev = dps[i - 1] if i > 0 and dps[i - 1] is not None else dps[i]
        ang = _angle_lerp(prev, dps[i], f)
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        reach = 0.38 * min(x1 - x0, y1 - y0)
        a = math.radians(ang)
        ax, ay = cx + math.sin(a) * reach, cy - math.cos(a) * reach
        _arrow(draw, ax, ay, ang, 64, _mix(NAVY_CARD, WHITE, k))
        tp = day.get("swell_tp") if day else None
        label = f"{cardinal(dps[i])} swell" + (f", {tp:.0f} s" if tp is not None else "")
        _text(draw, (W / 2, MAP_SWELL_Y), label, scene.f_small, _mix(NAVY_CARD, NAVY_SOFT, k))
    _map_legend(draw, scene, k)


def _day_strip(draw, scene: Scene, i: int, f: float, k: float) -> None:
    """'Tue Wed Thu Fri Sat' above the map, a white pill sliding onto the current day."""
    xs = [W / 2 + (j - (DAYS - 1) / 2) * STRIP_STEP for j in range(DAYS)]
    px = xs[i] if i == 0 else xs[i - 1] + (xs[i] - xs[i - 1]) * f
    draw.rounded_rectangle([(px - 66) * SS, (MAP_STRIP_Y - 30) * SS, (px + 66) * SS, (MAP_STRIP_Y + 30) * SS],
                           radius=30 * SS, fill=_mix(NAVY_CARD, WHITE, k))
    for j, d in enumerate(scene.dates):
        on = max(0.0, 1 - abs(xs[j] - px) / STRIP_STEP)          # how far the pill covers it
        ink = _mix(NAVY_SOFT, NAVY, on)
        col = tuple(round(a + (b - a) * k) for a, b in zip(_rgb(NAVY_CARD), ink))
        _text(draw, (xs[j], MAP_STRIP_Y), date.fromisoformat(d).strftime("%a"), scene.f_day, col)


def _map_legend(draw, scene: Scene, k: float) -> None:
    """Under the map: the rating scale's swatches, then what a dot's size means."""
    items = [("Poor", SCALE["poor"]), ("Fair", SCALE["fair"]), ("Good", SCALE["good"]),
             ("Epic", SCALE["epic"])]
    f = scene.f_small
    widths = [28 + 10 + f.getlength(w) / SS for w, _ in items]
    size_w = 14 + 8 + 28 + 10 + f.getlength("bigger dot, bigger surf") / SS
    gap = 30
    total = sum(widths) + gap * (len(items) - 1) + 50 + size_w
    x = W / 2 - total / 2
    y = MAP_LEGEND_Y
    soft = _mix(NAVY_CARD, NAVY_SOFT, k)
    for (word, colour), w in zip(items, widths):
        draw.ellipse([x * SS, (y - 14) * SS, (x + 28) * SS, (y + 14) * SS], fill=_mix(NAVY_CARD, colour, k))
        _text(draw, (x + 38, y), word, f, soft, anchor="lm")
        x += w + gap
    x += 50 - gap
    for r in (7, 14):
        draw.ellipse([x * SS, (y - r) * SS, (x + 2 * r) * SS, (y + r) * SS], fill=soft)
        x += 2 * r + 8
    _text(draw, (x + 2, y), "bigger dot, bigger surf", f, soft, anchor="lm")


def _bars(draw, scene: Scene, t: float, main: float) -> float:
    """The five days' bars rising, then the best one picked out. Returns the highlight (0-1)."""
    hl = _seg(t, HIGHLIGHT_AT, HIGHLIGHT_AT + 0.8)
    draw.line([(CHART_L - 10) * SS, CHART_BASE * SS, (CHART_R + 10) * SS, CHART_BASE * SS],
              fill=_mix(NAVY_CARD, NAVY_SOFT, 0.5 * _seg(t, BAR_START - 0.3, BAR_START) * main),
              width=3 * SS)
    for i, day in enumerate(scene.days):
        cx = CHART_L + COL_W * (i + 0.5)
        grow = _seg(t, BAR_START + i * BAR_EVERY, BAR_START + i * BAR_EVERY + BAR_GROW)
        if grow <= 0:
            continue                         # each day appears with its bar, not before
        dim = 1.0 if scene.best is None or i == scene.best else 1 - 0.6 * hl
        k = grow * main * dim
        label = date.fromisoformat(scene.dates[i]).strftime("%a")
        if day is None:
            draw.rounded_rectangle([(cx - BAR_W / 2) * SS, (CHART_BASE - 60) * SS, (cx + BAR_W / 2) * SS,
                                    CHART_BASE * SS], radius=14 * SS,
                                   outline=_mix(NAVY_CARD, NAVY_SOFT, k), width=3 * SS)
            _text(draw, (cx, CHART_BASE - 100), "no data", scene.f_small, _mix(NAVY_CARD, NAVY_SOFT, k))
            _text(draw, (cx, CHART_BASE + 36), label, scene.f_day, _mix(NAVY_CARD, WHITE, k))
            continue
        fill, _txt = scale_color(day["stars"])
        full = (CHART_BASE - CHART_TOP) * min(1.0, day["face_ft"] / scene.top_ft)
        h = max(10.0, full * grow)
        top = CHART_BASE - h
        draw.rounded_rectangle([(cx - BAR_W / 2) * SS, top * SS, (cx + BAR_W / 2) * SS, CHART_BASE * SS],
                               radius=14 * SS, fill=_mix(NAVY_CARD, fill, k))
        _text(draw, (cx, top - 36), height_range(day["face_ft"]).replace(" ft", ""), scene.f_size,
              _mix(NAVY_CARD, WHITE, k))
        _text(draw, (cx, CHART_BASE + 36), label, scene.f_day, _mix(NAVY_CARD, WHITE, k))
        if day.get("wind_dir") is not None:
            col = WIND_ON_NAVY.get(day["wind_class"], WIND_ON_NAVY["unknown"])
            _arrow(draw, cx, ARROW_Y, day["wind_dir"], 30, _mix(NAVY_CARD, col, k))
            _text(draw, (cx, MPH_Y), f"{day['wind_mph']} mph", scene.f_small,
                  _mix(NAVY_CARD, NAVY_SOFT, k))
    la = _seg(t, BAR_START + 0.5, BAR_START + 1.5) * main * (1 - 0.6 * hl)
    lx = W / 2 - 330
    for word, key in (("offshore", "offshore"), ("cross-shore", "cross"), ("onshore", "onshore")):
        draw.ellipse([(lx - 12) * SS, (LEGEND_Y - 12) * SS, (lx + 12) * SS, (LEGEND_Y + 12) * SS],
                     fill=_mix(NAVY_CARD, WIND_ON_NAVY[key], la))
        _text(draw, (lx + 24, LEGEND_Y), word, scene.f_small, _mix(NAVY_CARD, NAVY_SOFT, la), anchor="lm")
        lx += 240
    if scene.best is not None and hl > 0:
        b = scene.days[scene.best]
        cx = CHART_L + COL_W * (scene.best + 0.5)
        full = (CHART_BASE - CHART_TOP) * min(1.0, b["face_ft"] / scene.top_ft)
        draw.rounded_rectangle([(cx - BAR_W / 2 - 10) * SS, (CHART_BASE - full - 10) * SS,
                                (cx + BAR_W / 2 + 10) * SS, (CHART_BASE + 8) * SS],
                               radius=20 * SS, outline=_mix(NAVY_CARD, WHITE, hl * main), width=5 * SS)
    return hl


def _card(draw, scene: Scene, hl: float, main: float) -> None:
    """The best day's card under the bars: day, rating, size, spot and wind."""
    b = scene.days[scene.best]
    fill, txt = scale_color(b["stars"])
    cy0 = CARD_Y + 40 * (1 - hl)
    ca = hl * main
    draw.rounded_rectangle([90 * SS, cy0 * SS, 990 * SS, (cy0 + CARD_H) * SS], radius=36 * SS,
                           fill=_mix(NAVY, GROUND, ca))
    _text(draw, (150, cy0 + 50), f"Best: {_weekday(b)}", scene.f_card, _mix(GROUND, TEXT, ca), anchor="lm")
    draw.rounded_rectangle([700 * SS, (cy0 + 22) * SS, 940 * SS, (cy0 + 80) * SS], radius=29 * SS,
                           fill=_mix(GROUND, fill, ca))
    _text(draw, (820, cy0 + 51), rating_word(b["stars"]), scene.f_small, _mix(GROUND, txt, ca))
    _text(draw, (150, cy0 + 138), height_range(b["face_ft"]), scene.f_card_big,
          _mix(GROUND, TEXT, ca), anchor="lm")
    line = wind_phrase(b) if b.get("wind_dir") is not None else "wind unknown"
    line = f"{b['spot']} · wind {line}" if scene.scope != "spot" and b.get("spot") else f"wind {line}"
    _text(draw, (150, cy0 + 214), line, scene.f_small, _mix(GROUND, TEXT, ca), anchor="lm")


def frame(scene: Scene, t: float):
    from PIL import Image, ImageDraw
    img = Image.new("RGB", (W * SS, H * SS), _rgb(NAVY))
    d = ImageDraw.Draw(img)
    hook = 1 - _seg(t, HOOK_END - 0.5, HOOK_END)
    if hook > 0:
        _hook(d, scene, hook)
    end = _seg(t, END_AT, END_AT + 0.8)
    main = _seg(t, TITLE_AT, TITLE_AT + 0.8) * (1 - end)
    if main > 0:
        _text(d, (W / 2, 200), scene.name.upper(), scene.f_title, _mix(NAVY, WHITE, main))
        sub = f"{scene.place} · {scene.when}" if scene.place else scene.when
        _text(d, (W / 2, 300), sub, scene.f_sub, _mix(NAVY, NAVY_SOFT, main))
        _text(d, (W / 2, 362), date_line(scene.dates), scene.f_dates, _mix(NAVY, NAVY_SOFT, main))
        # the map's tall panel, then the bars' panel once it has gone
        out = _seg(t, MAP_OUT, MAP_OUT + 0.35)
        pm = _seg(t, MAP_AT - 0.4, MAP_AT + 0.2) * (1 - out) * (1 - end)
        if pm > 0:
            d.rounded_rectangle([MAP_PANEL[0] * SS, MAP_PANEL[1] * SS, MAP_PANEL[2] * SS,
                                 MAP_PANEL[3] * SS], radius=36 * SS, fill=_mix(NAVY, NAVY_CARD, pm))
        pb = _seg(t, MAP_OUT + 0.35, MAP_OUT + 0.55) * (1 - end)
        if pb > 0:
            d.rounded_rectangle([PANEL[0] * SS, PANEL[1] * SS, PANEL[2] * SS, PANEL[3] * SS],
                                radius=36 * SS, fill=_mix(NAVY, NAVY_CARD, pb))
        mk = _seg(t, MAP_AT, MAP_AT + 0.5) * (1 - out) * (1 - end)
        if mk > 0:
            _map(img, d, scene, t, mk)
        hl = 0.0
        if t >= BAR_START - 0.3:
            hl = _bars(d, scene, t, main)
        if scene.best is not None and hl > 0:
            _card(d, scene, hl, main)
        _caption(d, scene, t, 1 - end)
    if end > 0:
        _text(d, (W / 2, H / 2), "Stormy Petrel", scene.f_brand, _mix(NAVY, WHITE, end))
    return img.resize((W, H), resample=1)          # 1 = Image.LANCZOS


def render(scene: Scene, out: Path, fps: int = FPS, duration: float = DURATION_S) -> None:
    """Pipe every frame to ffmpeg: H.264, yuv420p, no audio, fast start."""
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(fps), "-i", "-", "-an", "-c:v", "libx264",
           "-pix_fmt", "yuv420p", "-crf", "20", "-preset", "medium", "-movflags", "+faststart",
           str(out)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        for n in range(int(round(fps * duration))):
            proc.stdin.write(frame(scene, n / fps).tobytes())
    finally:
        proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg failed")


# --------------------------------------------------------------------------- #
# Inputs                                                                       #
# --------------------------------------------------------------------------- #

def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (name or "").lower()).strip("-")


def load_areas(path: Path = AREA_FILE) -> dict[str, dict]:
    return json.loads(path.read_text())["areas"]


def scope_spots(roster: list[dict], state: str | None, spot: str | None,
                region: str | None = None, area: str | None = None) -> tuple[str, str, list[dict]]:
    """(display name, 'area', 'region', 'state' or 'spot', the rated roster spots) for the input
    slug. A region is a homepage zone by its key with hyphens (socal, mid-atlantic), as
    swell_bulletin builds it: the roster's region_hint read as the spots table's state. An area
    is one of data/video_areas.json's, about a county of coast."""
    rated = [dict(s, slug=_slug(s["name"]), state=s.get("region_hint")) for s in roster
             if s.get("is_valid_surf_spot") is not False and s.get("name")]
    if area:
        areas = load_areas()
        if area not in areas:
            raise SystemExit(f"no area {area!r}; see pipeline/data/video_areas.json")
        want = set(areas[area]["spots"])
        members = [s for s in rated if s["slug"] in want]
        if not members:
            raise SystemExit(f"no rated spots in area {area!r}")
        return areas[area]["name"], "area", members
    if region:
        zone = next((z for z in REGIONS if _slug(z.key) == region), None)
        if zone is None:
            raise SystemExit(f"no region {region!r}; one of "
                             + ", ".join(_slug(z.key) for z in REGIONS))
        members = [s for s in rated if _in_zone(zone, s)]
        if not members:
            raise SystemExit(f"no rated spots in region {region!r}")
        return ZONE_LABELS.get(zone.key, zone.label), "region", members
    if spot:
        hit = [s for s in rated if s["slug"] == spot]
        if not hit:
            raise SystemExit(f"no rated spot with slug {spot!r}")
        return hit[0]["name"], "spot", hit
    members = [s for s in rated if _slug(s.get("region_hint") or "") == state]
    if not members:
        raise SystemExit(f"no rated spots in state {state!r}")
    return members[0]["region_hint"], "state", members


# The rating and wind, and the swell the page shows (forecast/shown_period.shown_train reads the
# rated partition and the wind sea).
FORECAST_COLS = ("spot_id, valid_time, stars, face_ft, wind_dir, wind_speed, swell_source, tp, dp, "
                 "swell_tp, swell_dp, swell_1_hs, swell_1_tp, swell_1_dp, swell_2_hs, swell_2_tp, "
                 "swell_2_dp, swell_3_hs, swell_3_tp, swell_3_dp, wind_wave_hs, wind_wave_tp, wind_wave_dp")


def fetch_rows(client, spots: list[dict], dates: list[str]) -> dict[str, list[dict]]:
    """{slug: rows} of the published forecast (source 'nwps') covering *dates* in every spot's
    time zone. SELECT only."""
    names = {}
    frm = 0
    while True:
        page = client.table("spots").select("id, name").order("id").range(frm, frm + 999).execute().data or []
        for r in page:
            names[r["name"]] = r["id"]
        if len(page) < 1000:
            break
        frm += 1000
    t0 = (datetime.fromisoformat(dates[0]) - timedelta(days=1)).isoformat() + "Z"
    t1 = (datetime.fromisoformat(dates[-1]) + timedelta(days=2)).isoformat() + "Z"
    out = {}
    for s in spots:
        sid = names.get(s["name"])
        if sid is None:
            continue
        rows, frm = [], 0
        while True:
            page = (client.table("forecasts").select(FORECAST_COLS).eq("spot_id", sid)
                    .eq("source", "nwps").gte("valid_time", t0).lte("valid_time", t1)
                    .order("valid_time").range(frm, frm + 999).execute().data or [])
            rows.extend(page)
            if len(page) < 1000:
                break
            frm += 1000
        out[s["slug"]] = rows
    return out


def build(roster, rows_by_slug, state, spot, start: date, region=None, area=None,
          coast_file: Path = COAST_FILE):
    """(Scene, caption, voiceover lines) for the scope."""
    name, scope, members = scope_spots(roster, state, spot, region, area)
    dates = window_dates(start)
    pairs = [(s, spot_best_hours(rows_by_slug.get(s["slug"], []), s, dates)) for s in members]
    days = plan(pairs, dates, vary=scope != "spot")
    best = best_index(days)
    _, when = title_for(name, start)
    map_spots = [(s["lat"], s["lng"], s["name"], {d: (v["stars"], v["face_ft"]) for d, v in sd.items()})
                 for s, sd in pairs if s.get("lat") is not None and s.get("lng") is not None]
    if scope == "area":
        place = members[0].get("region_hint")
        coast = load_coast(area, coast_file, kind="areas")
    else:
        place = None
        coast = load_coast(zone_of(scope, _zone_key(region), members), coast_file)
    said = f"{name}, {place}" if place else name          # the caption names the state too
    vo = voiceover(name, days, best, scope)
    labels = map_labels(scope, area, members)
    scene = Scene(name, when, dates, days, best, scope, map_spots, coast, vo, place=place,
                  labels=labels)
    return scene, caption(said, when, days, best, scope), vo


def map_labels(scope: str, area: str | None, members: list[dict]) -> list[str]:
    """The names the map shows, fixed for its scene: an area's own best-known spots
    (data/video_areas.json "labels"); for a state or region, the best-known spot of each area in
    it, LABELS of them spread as far apart as they go (each next the one farthest from those
    already chosen, from the first area's); for a spot, itself."""
    by_slug = {m["slug"]: m for m in members}
    if scope == "spot":
        return [members[0]["name"]] if members else []
    areas = load_areas()
    if scope == "area":
        return [by_slug[s]["name"] for s in areas[area].get("labels", []) if s in by_slug][:LABELS]
    firsts = [by_slug[a["labels"][0]] for a in areas.values()
              if a.get("labels") and a["labels"][0] in by_slug]
    if not firsts:
        return []
    chosen = [firsts[0]]
    dist = lambda a, b: math.hypot(a["lat"] - b["lat"],
                                   (a["lng"] - b["lng"]) * math.cos(math.radians(a["lat"])))
    while len(chosen) < min(LABELS, len(firsts)):
        rest = [c for c in firsts if c not in chosen]
        chosen.append(max(rest, key=lambda c: min(dist(c, x) for x in chosen)))
    return [c["name"] for c in chosen]


def _zone_key(region: str | None) -> str | None:
    return next((z.key for z in REGIONS if region and _slug(z.key) == region), None)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--area", help="a coastal area, about a county (monmouth-county, san-diego-county; "
                                  "pipeline/data/video_areas.json)")
    g.add_argument("--region", help="a homepage region (socal, norcal, mid-atlantic, ...)")
    g.add_argument("--state", help="a state slug, as in /region/<slug> (new-jersey)")
    g.add_argument("--spot", help="a spot slug, as in /spot/<slug>")
    p.add_argument("--start", required=True, help="the first local day, YYYY-MM-DD")
    p.add_argument("--out", required=True, help="the MP4 to write; the caption goes beside it (.txt)")
    p.add_argument("--rows", default=None, help="{spot slug: forecast rows} JSON instead of the database")
    p.add_argument("--roster", default=str(DEFAULT_ENRICHED_OUTPUT))
    a = p.parse_args(argv)
    start = date.fromisoformat(a.start)
    roster = json.loads(Path(a.roster).read_text())
    _, _, members = scope_spots(roster, a.state, a.spot, a.region, a.area)
    if a.rows:
        rows = json.loads(Path(a.rows).read_text())
    else:
        from supabase import create_client
        client = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_KEY"])
        rows = fetch_rows(client, members, window_dates(start))
    scene, cap, vo = build(roster, rows, a.state, a.spot, start, a.region, a.area)
    out = Path(a.out)
    render(scene, out)
    out.with_suffix(".txt").write_text(cap + "\n")
    script = voiceover_text(scene.name, scene.when, scene.dates, vo)
    out.with_suffix(".voiceover.txt").write_text(script)
    print(f"wrote {out} ({DURATION_S:.0f} s, {W}x{H}); caption ({len(cap)} chars): {cap}")
    print(script)
    for d in scene.days:
        print("  ", d and {k: d[k] for k in ("date", "stars", "face_ft", "wind_dir", "wind_mph",
                                             "wind_class", "swell_dp", "swell_tp", "spot")})
    return 0


if __name__ == "__main__":
    sys.exit(main())
