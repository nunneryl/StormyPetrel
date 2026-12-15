"""Swell video: a short vertical video (1080x1920 MP4, 20 s, no audio) of a region's, a state's or
a spot's next five days, from the published forecast.

READ-ONLY. It SELECTs spots and forecasts (source 'nwps', the rows the spot pages read) and writes
two files: the MP4 and a caption (under 150 characters) beside it. Nothing reaches the database or
the site. Run by hand from the swell-video workflow (or `/run swell-video` on a PR).

    python -m pipeline.swell_video --state new-jersey --start 2026-12-19 --out clip.mp4
    python -m pipeline.swell_video --region socal --start 2026-12-19 --out clip.mp4
    python -m pipeline.swell_video --spot manasquan-inlet --start 2026-12-19 --out clip.mp4
    python -m pipeline.swell_video --state california --start 2026-12-19 --rows rows.json --out clip.mp4

WHAT EACH DAY IS. The swell bulletins' own rules (pipeline/swell_bulletin.py), so a video says what
the region page's outlook says:
  - Regions: the homepage's zones (pipeline/daily_report.py REGIONS, by swell_bulletin's
    _in_zone and ZONE_LABELS): northeast, mid-atlantic, southeast, florida, gulf, socal, norcal,
    pacific-northwest, hawaii, puerto-rico.
  - Days: five local calendar days from --start, each in the spot's own time zone.
  - Daylight: DAY_FROM to DAY_TO local (06:00 to 18:00), both included.
  - A spot's day: its best daylight hour, by rating then surf height (the first such hour).
    An hour with no rating or no height is skipped.
  - A region's or a state's day: its best spot day (rating, then height, then slug), as scope_days picks it.
  - The best day: the highest rating, then height, then the earliest (lib/spotWeek.ts' pick).
  - The size: the reading range the site prints for that height (lib/formatting.ts
    fmtHeightRange: 1-2, 2-3, ... 6-8, 8-10 ... ft).
  - The wind: that hour's wind, in mph from the direction it blows from, classed offshore,
    cross-shore or onshore against the spot's offshore bearing (interpret.wind_class).
  - The rating word and the bar's colour: lib/ratings.ts tierFromStars and lib/design.ts SCALE.

WHAT IT SHOWS, 20 s at 30 frames a second, on the site's colours (lib/design.ts) and fonts (Barlow
and Barlow Condensed, SIL Open Font License, pipeline/assets/fonts):
   0-2 s   the title ("New Jersey this weekend") and the dates
   2-10 s  the five days' bars rising one by one, each with its size, day and wind arrow
  10-16 s  the best day highlighted: its size range, rating, wind and (for a region or a state)
           the spot
  16-20 s  the site's name, and nothing else (no address, no call to action)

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
from .swell_bulletin import DAY_FROM, DAY_TO, ZONE_LABELS, _in_zone

W, H = 1080, 1920
SS = 2                       # drawn at twice the size, scaled down: smooth edges without AA support
FPS = 30
DURATION_S = 20.0
DAYS = 5
CAPTION_MAX = 150
MS_TO_MPH = 2.23694
FONT_DIR = Path(__file__).resolve().parent / "assets" / "fonts"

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
        out[d] = {"stars": best["stars"], "face_ft": round(best["face_ft"], 2),
                  "valid_time": best["valid_time"], "wind_dir": wd,
                  "wind_mph": None if ws is None else round(ws * MS_TO_MPH),
                  "wind_class": (wind_class(wd, off) if wd is not None and off is not None
                                 else "unknown"),
                  "spot": spot.get("name"), "slug": spot.get("slug")}
    return out


def plan(members: list[tuple[dict, dict[str, dict]]], dates: list[str]) -> list[dict | None]:
    """Each date's day for the scope: its best spot day (rating, height, slug), as
    swell_bulletin.scope_days picks it; None when no spot had a rated daylight hour."""
    out = []
    for d in dates:
        entries = [(s, days[d]) for s, days in members if d in days]
        if not entries:
            out.append(None)
            continue
        entries.sort(key=lambda e: (-e[1]["stars"], -e[1]["face_ft"], e[0].get("slug") or ""))
        out.append(dict(entries[0][1], date=d, rated_spots=len(entries)))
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


class Scene:
    """Everything a frame needs, computed once."""

    def __init__(self, name, when, dates, days, best, scope):
        self.name, self.when, self.dates, self.days, self.best = name, when, dates, days, best
        self.scope = scope
        faces = [d["face_ft"] for d in days if d is not None]
        self.top_ft = max(6.0, (max(faces) if faces else 0) * 1.25)
        self.f_title = _font("BarlowCondensed-Bold.ttf", 118)
        self.f_sub = _font("Barlow-SemiBold.ttf", 54)
        self.f_dates = _font("Barlow-Medium.ttf", 40)
        self.f_size = _font("BarlowCondensed-SemiBold.ttf", 46)
        self.f_day = _font("BarlowCondensed-Bold.ttf", 52)
        self.f_small = _font("Barlow-Medium.ttf", 34)
        self.f_card_big = _font("BarlowCondensed-Bold.ttf", 140)
        self.f_card = _font("Barlow-SemiBold.ttf", 46)
        self.f_brand = _font("BarlowCondensed-Bold.ttf", 120)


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


# Layout (1x pixels).
CHART_L, CHART_R = 90, 990
CHART_TOP, CHART_BASE = 520, 1180
COL_W = (CHART_R - CHART_L) / DAYS
BAR_W = 128
BAR_START = 2.0
BAR_EVERY = 1.25
BAR_GROW = 0.9
HIGHLIGHT_AT = 10.0
END_AT = 16.0


def frame(scene: Scene, t: float):
    from PIL import Image, ImageDraw
    img = Image.new("RGB", (W * SS, H * SS), _rgb(NAVY))
    d = ImageDraw.Draw(img)
    end = _seg(t, END_AT, END_AT + 0.8)
    if end < 1:
        main = 1 - end
        ink = _mix(NAVY, WHITE, main)
        soft = _mix(NAVY, NAVY_SOFT, main)
        # the title
        ti = _seg(t, 0.2, 1.2)
        _text(d, (W / 2, 210 + 30 * (1 - ti)), scene.name.upper(), scene.f_title,
              _mix(NAVY, WHITE, ti * main))
        _text(d, (W / 2, 315), scene.when, scene.f_sub, _mix(NAVY, NAVY_SOFT, _seg(t, 0.6, 1.6) * main))
        _text(d, (W / 2, 385), date_line(scene.dates), scene.f_dates,
              _mix(NAVY, NAVY_SOFT, _seg(t, 0.9, 1.9) * main))
        # the chart's panel
        pa = _seg(t, 1.4, 2.2) * main
        d.rounded_rectangle([(CHART_L - 40) * SS, (CHART_TOP - 70) * SS, (CHART_R + 40) * SS,
                             (CHART_BASE + 250) * SS], radius=36 * SS, fill=_mix(NAVY, NAVY_CARD, pa))
        d.line([(CHART_L - 10) * SS, CHART_BASE * SS, (CHART_R + 10) * SS, CHART_BASE * SS],
               fill=_mix(NAVY, NAVY_SOFT, 0.5 * pa), width=3 * SS)
        hl = _seg(t, HIGHLIGHT_AT, HIGHLIGHT_AT + 0.8)
        for i, day in enumerate(scene.days):
            cx = CHART_L + COL_W * (i + 0.5)
            grow = _seg(t, BAR_START + i * BAR_EVERY, BAR_START + i * BAR_EVERY + BAR_GROW)
            if grow <= 0:
                continue                     # each day appears with its bar, not before
            dim = 1.0 if scene.best is None or i == scene.best else 1 - 0.6 * hl
            k = grow * main * dim
            dd = date.fromisoformat(scene.dates[i])
            label = dd.strftime("%a")
            _text(d, (cx, CHART_BASE + 50), label, scene.f_day, _mix(NAVY_CARD, WHITE, k))
            if day is None:
                d.rounded_rectangle([(cx - BAR_W / 2) * SS, (CHART_BASE - 60) * SS, (cx + BAR_W / 2) * SS,
                                     CHART_BASE * SS], radius=14 * SS,
                                    outline=_mix(NAVY_CARD, NAVY_SOFT, k), width=3 * SS)
                _text(d, (cx, CHART_BASE - 100), "no data", scene.f_small, _mix(NAVY_CARD, NAVY_SOFT, k))
                continue
            fill, _txt = scale_color(day["stars"])
            full = (CHART_BASE - CHART_TOP) * min(1.0, day["face_ft"] / scene.top_ft)
            h = max(10.0, full * grow)
            top = CHART_BASE - h
            d.rounded_rectangle([(cx - BAR_W / 2) * SS, top * SS, (cx + BAR_W / 2) * SS, CHART_BASE * SS],
                                radius=14 * SS, fill=_mix(NAVY_CARD, fill, k))
            _text(d, (cx, top - 40), height_range(day["face_ft"]).replace(" ft", ""), scene.f_size,
                  _mix(NAVY_CARD, WHITE, k))
            # the wind arrow under the day
            if day.get("wind_dir") is not None:
                col = WIND_ON_NAVY.get(day["wind_class"], WIND_ON_NAVY["unknown"])
                _arrow(d, cx, CHART_BASE + 135, day["wind_dir"], 36, _mix(NAVY_CARD, col, k))
                _text(d, (cx, CHART_BASE + 200), f"{day['wind_mph']} mph", scene.f_small,
                      _mix(NAVY_CARD, NAVY_SOFT, k))
        # the legend
        la = _seg(t, BAR_START + 0.5, BAR_START + 1.5) * main * (1 - 0.6 * hl)
        lx = W / 2 - 330
        for word, key in (("offshore", "offshore"), ("cross-shore", "cross"), ("onshore", "onshore")):
            d.ellipse([(lx - 12) * SS, (CHART_BASE + 278 - 12) * SS, (lx + 12) * SS, (CHART_BASE + 278 + 12) * SS],
                      fill=_mix(NAVY, WIND_ON_NAVY[key], la))
            _text(d, (lx + 24, CHART_BASE + 278), word, scene.f_small, _mix(NAVY, NAVY_SOFT, la), anchor="lm")
            lx += 240
        # the best day's card
        if scene.best is not None and hl > 0:
            b = scene.days[scene.best]
            cx = CHART_L + COL_W * (scene.best + 0.5)
            fill, txt = scale_color(b["stars"])
            ring = _mix(NAVY_CARD, WHITE, hl * main)
            full = (CHART_BASE - CHART_TOP) * min(1.0, b["face_ft"] / scene.top_ft)
            d.rounded_rectangle([(cx - BAR_W / 2 - 10) * SS, (CHART_BASE - full - 10) * SS,
                                 (cx + BAR_W / 2 + 10) * SS, (CHART_BASE + 8) * SS],
                                radius=20 * SS, outline=ring, width=5 * SS)
            cy0 = 1530 + 40 * (1 - hl)
            ca = hl * main
            d.rounded_rectangle([90 * SS, cy0 * SS, 990 * SS, (cy0 + 300) * SS], radius=36 * SS,
                                fill=_mix(NAVY, GROUND, ca))
            day_name = date.fromisoformat(b["date"]).strftime("%A")
            _text(d, (150, cy0 + 62), f"Best: {day_name}", scene.f_card, _mix(GROUND, TEXT, ca), anchor="lm")
            d.rounded_rectangle([700 * SS, (cy0 + 32) * SS, 940 * SS, (cy0 + 92) * SS], radius=30 * SS,
                                fill=_mix(GROUND, fill, ca))
            _text(d, (820, cy0 + 62), rating_word(b["stars"]), scene.f_small, _mix(GROUND, txt, ca))
            _text(d, (150, cy0 + 165), height_range(b["face_ft"]), scene.f_card_big,
                  _mix(GROUND, TEXT, ca), anchor="lm")
            line = wind_phrase(b) if b.get("wind_dir") is not None else "wind unknown"
            if scene.scope != "spot" and b.get("spot"):
                line = f"{b['spot']} · wind {line}"
            else:
                line = f"wind {line}"
            _text(d, (150, cy0 + 255), line, scene.f_small, _mix(GROUND, TEXT, ca), anchor="lm")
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


def scope_spots(roster: list[dict], state: str | None, spot: str | None,
                region: str | None = None) -> tuple[str, str, list[dict]]:
    """(display name, 'region', 'state' or 'spot', the rated roster spots) for the input slug.
    A region is a homepage zone by its key with hyphens (socal, mid-atlantic), as swell_bulletin
    builds it: the roster's region_hint read as the spots table's state."""
    rated = [dict(s, slug=_slug(s["name"]), state=s.get("region_hint")) for s in roster
             if s.get("is_valid_surf_spot") is not False and s.get("name")]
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


FORECAST_COLS = "spot_id, valid_time, stars, face_ft, wind_dir, wind_speed, swell_source"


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


def build(roster, rows_by_slug, state, spot, start: date, region=None):
    name, scope, members = scope_spots(roster, state, spot, region)
    dates = window_dates(start)
    pairs = [(s, spot_best_hours(rows_by_slug.get(s["slug"], []), s, dates)) for s in members]
    days = plan(pairs, dates)
    best = best_index(days)
    _, when = title_for(name, start)
    return Scene(name, when, dates, days, best, scope), caption(name, when, days, best, scope)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    g = p.add_mutually_exclusive_group(required=True)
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
    _, _, members = scope_spots(roster, a.state, a.spot, a.region)
    if a.rows:
        rows = json.loads(Path(a.rows).read_text())
    else:
        from supabase import create_client
        client = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_KEY"])
        rows = fetch_rows(client, members, window_dates(start))
    scene, cap = build(roster, rows, a.state, a.spot, start, a.region)
    out = Path(a.out)
    render(scene, out)
    out.with_suffix(".txt").write_text(cap + "\n")
    print(f"wrote {out} ({DURATION_S:.0f} s, {W}x{H}); caption ({len(cap)} chars): {cap}")
    for d in scene.days:
        print("  ", d and {k: d[k] for k in ("date", "stars", "face_ft", "wind_dir", "wind_mph",
                                             "wind_class", "spot")})
    return 0


if __name__ == "__main__":
    sys.exit(main())
