"""pipeline/swell_video.py: the days, the words, the colours and the render.

Every expected value is written out by hand. The words, ladders and colours are checked against the
site's own files (frontend/lib/formatting.ts, ratings.ts, design.ts), so the video cannot say a
height, a rating or a wind differently from the spot page.
"""
from __future__ import annotations

import json
import math
import re
import shutil
import subprocess
from datetime import date
from pathlib import Path

import pytest

from pipeline import swell_video as V

ROOT = Path(__file__).resolve().parents[2]
NJ = {"name": "Manasquan Inlet", "slug": "manasquan-inlet", "time_zone": "America/New_York",
      "offshore_wind_deg": 270.0, "region_hint": "New Jersey"}


def _row(utc, stars, face, wd=270.0, ws=4.0):
    return {"valid_time": utc, "stars": stars, "face_ft": face, "wind_dir": wd, "wind_speed": ws}


# --------------------------------------------------------------------------- #
# The site's words and colours                                                 #
# --------------------------------------------------------------------------- #

def test_the_height_ladder_is_the_sites():
    ts = (ROOT / "frontend" / "lib" / "formatting.ts").read_text()
    steps = re.search(r"HEIGHT_STEPS_FT: readonly number\[\] = \[([^\]]+)\]", ts).group(1)
    assert tuple(int(x) for x in steps.split(",")) == V.HEIGHT_STEPS_FT


@pytest.mark.parametrize("ft,text", [
    (0.5, "under 1 ft"), (1.0, "1-2 ft"), (5.99, "5-6 ft"), (6.0, "6-8 ft"), (7.47, "6-8 ft"),
    (14.9, "12-15 ft"), (30.0, "30-35 ft"), (37.0, "35-40 ft"), (None, "no data")])
def test_height_range_reads_as_the_site_prints_it(ft, text):
    assert V.height_range(ft) == text


@pytest.mark.parametrize("stars,word", [
    (None, "No data"), (0, "Flat"), (1.5, "Poor"), (2.0, "Poor to fair"), (2.5, "Fair"),
    (3.5, "Fair to good"), (4.0, "Good"), (4.5, "Good to epic"), (5.0, "Epic")])
def test_rating_words_are_tierFromStars(stars, word):
    assert V.rating_word(stars) == word


def test_the_colours_are_the_design_tokens():
    ts = (ROOT / "frontend" / "lib" / "design.ts").read_text()
    for key, hexv in V.SCALE.items():
        assert re.search(rf"{key}: \{{ hex: '{hexv}'", ts), key
    for name in ("navy", "navyCard", "navySoft", "ground", "white", "text"):
        assert re.search(rf"{name}: '#[0-9A-F]{{6}}'", ts), name
    assert f"navy: '{V.NAVY}'" in ts and f"navyCard: '{V.NAVY_CARD}'" in ts
    arrow = re.search(r"arrow: \{ offshore: '(#\w+)', cross: '(#\w+)', onshore: '(#\w+)'", ts).groups()
    bar = re.search(r"bar: \{ offshore: '(#\w+)', cross: '(#\w+)', onshore: '(#\w+)'", ts).groups()
    assert arrow == tuple(V.WIND_ARROW[k] for k in ("offshore", "cross", "onshore"))
    assert bar == tuple(V.WIND_ON_NAVY[k] for k in ("offshore", "cross", "onshore"))
    # FAIR TO GOOD takes Fair's colour; Good's text is white
    assert V.scale_color(3.5) == ("#6FB3C6", V.TEXT) and V.scale_color(4.0) == ("#1E7F96", V.WHITE)
    assert V.scale_color(None) is None


def test_cardinal_is_degToCardinal():
    assert [V.cardinal(d) for d in (0, 11.2, 11.3, 225.6, 293.1, 348.75, None)] == [
        "N", "N", "NNE", "SW", "WNW", "N", "-"]


def test_the_fonts_are_the_sites_and_licensed():
    layout = (ROOT / "frontend" / "app" / "layout.tsx").read_text()
    assert "Barlow, Barlow_Condensed" in layout
    names = sorted(p.name for p in V.FONT_DIR.iterdir())
    assert names == ["Barlow-Medium.ttf", "Barlow-SemiBold.ttf", "BarlowCondensed-Bold.ttf",
                     "BarlowCondensed-SemiBold.ttf", "OFL.txt"]
    assert "SIL Open Font License" in (V.FONT_DIR / "OFL.txt").read_text()


# --------------------------------------------------------------------------- #
# The days                                                                     #
# --------------------------------------------------------------------------- #

def test_a_spots_day_is_its_best_daylight_hour():
    """15 Dec 2026 in New York is UTC-5: 06:00 local = 11:00Z, 18:00 = 23:00Z, both counted;
    05:00 (10:00Z) and 19:00 (00:00Z on the 16th) are not. Best by stars then height, and the
    first of two equal hours. 4.0 m/s = 8.94776 mph -> 9."""
    rows = [_row("2026-12-15T10:00:00Z", 5.0, 9.0),        # 05:00, before daylight
            _row("2026-12-15T11:00:00Z", 3.0, 3.0),        # 06:00, counted
            _row("2026-12-15T15:00:00Z", 3.5, 4.0, wd=90.0),
            _row("2026-12-15T16:00:00Z", 3.5, 4.0, wd=300.0),   # same rating and height, later
            _row("2026-12-15T23:00:00Z", 3.5, 3.9),        # 18:00, counted, smaller
            _row("2026-12-16T00:00:00Z", 5.0, 9.0),        # 19:00 on the 15th, after daylight
            _row("2026-12-16T12:00:00Z", None, 4.0),       # no rating: skipped
            _row("2026-12-16T13:00:00Z", 2.0, 2.5, wd=100.0, ws=10.0)]
    out = V.spot_best_hours(rows, NJ, ["2026-12-15", "2026-12-16"])
    a, b = out["2026-12-15"], out["2026-12-16"]
    assert (a["stars"], a["face_ft"], a["valid_time"], a["wind_dir"]) == (3.5, 4.0, "2026-12-15T15:00:00Z", 90.0)
    assert a["wind_class"] == "onshore" and a["wind_mph"] == 9     # 90 is 180 off 270
    assert (b["stars"], b["face_ft"], b["wind_mph"], b["wind_class"]) == (2.0, 2.5, 22, "onshore")
    assert V.spot_best_hours(rows, NJ, ["2026-12-17"]) == {}


def test_wind_class_is_against_the_spots_offshore_bearing():
    rows = [_row("2026-12-15T15:00:00Z", 3.0, 3.0, wd=290.0)]            # 20 off 270: offshore
    assert V.spot_best_hours(rows, NJ, ["2026-12-15"])["2026-12-15"]["wind_class"] == "offshore"
    rows = [_row("2026-12-15T15:00:00Z", 3.0, 3.0, wd=180.0)]            # 90 off: cross
    assert V.spot_best_hours(rows, NJ, ["2026-12-15"])["2026-12-15"]["wind_class"] == "cross"
    rows = [_row("2026-12-15T15:00:00Z", 3.0, 3.0, wd=None)]
    assert V.spot_best_hours(rows, NJ, ["2026-12-15"])["2026-12-15"]["wind_class"] == "unknown"


def test_a_states_day_is_its_best_spot_day_and_the_pick_is_the_best_day():
    a = dict(NJ, name="A", slug="a")
    b = dict(NJ, name="B", slug="b")
    da = {"d1": {"stars": 3.0, "face_ft": 4.0}, "d2": {"stars": 4.0, "face_ft": 3.0}}
    db = {"d1": {"stars": 3.0, "face_ft": 5.0}, "d2": {"stars": 4.0, "face_ft": 3.0}}
    days = V.plan([(a, da), (b, db)], ["d1", "d2", "d3"])
    assert days[0]["face_ft"] == 5.0 and days[0]["rated_spots"] == 2       # B: same stars, bigger
    assert days[1]["face_ft"] == 3.0                                       # a tie: slug a first
    assert days[2] is None
    assert V.best_index(days) == 1                                         # 4 stars beats 3
    assert V.best_index([{"stars": 3, "face_ft": 3}, {"stars": 3, "face_ft": 3}]) == 0
    assert V.best_index([None, None]) is None


def test_titles_dates_and_captions():
    assert V.title_for("New Jersey", date(2026, 12, 18)) == ("New Jersey", "this weekend")   # Fri
    assert V.title_for("New Jersey", date(2026, 12, 19)) == ("New Jersey", "this weekend")   # Sat
    assert V.title_for("New Jersey", date(2026, 12, 15)) == ("New Jersey", "this week")      # Tue
    assert V.window_dates(date(2026, 12, 30)) == ["2026-12-30", "2026-12-31", "2027-01-01",
                                                  "2027-01-02", "2027-01-03"]
    assert V.date_line(V.window_dates(date(2026, 12, 15))) == "Tue 15 Dec - Sat 19 Dec"
    day = {"date": "2026-12-19", "stars": 4.5, "face_ft": 7.47, "wind_dir": 225.6, "wind_mph": 13,
           "wind_class": "offshore", "spot": "Harvey Cedars"}
    cap = V.caption("New Jersey", "this weekend", [None, day], 1, "state")
    assert cap == ("New Jersey this weekend: Saturday looks best, 6-8 ft and good to epic, "
                   "wind SW 13 mph, offshore, at Harvey Cedars.")
    assert len(cap) < V.CAPTION_MAX
    assert V.caption("Deal", "this week", [None, None], None, "spot") == (
        "Deal this week: no rated surf in the forecast yet.")


def test_a_caption_never_reaches_150_characters_and_carries_no_address():
    long = "A" * 80
    day = {"date": "2026-12-19", "stars": 4.5, "face_ft": 7.47, "wind_dir": 225.6, "wind_mph": 13,
           "wind_class": "offshore", "spot": "B" * 60}
    cap = V.caption(long, "this weekend", [day], 0, "state")
    assert len(cap) < V.CAPTION_MAX
    for c in (cap, V.caption("New Jersey", "this week", [day], 0, "state")):
        assert "http" not in c and ".surf" not in c and "stormypetrel" not in c.lower()


# --------------------------------------------------------------------------- #
# The scope and the render                                                     #
# --------------------------------------------------------------------------- #

def test_a_state_slug_or_a_spot_slug_from_the_roster():
    roster = json.loads((ROOT / "pipeline" / "spots_enriched.json").read_text())
    name, scope, members = V.scope_spots(roster, "new-jersey", None)
    assert (name, scope) == ("New Jersey", "state") and len(members) > 20
    assert all(m["region_hint"] == "New Jersey" for m in members)
    name, scope, members = V.scope_spots(roster, None, "manasquan-inlet")
    assert (name, scope, len(members)) == ("Manasquan Inlet", "spot", 1)
    with pytest.raises(SystemExit):
        V.scope_spots(roster, "atlantis", None)


def test_a_region_is_a_homepage_zone_with_its_homepage_label():
    roster = json.loads((ROOT / "pipeline" / "spots_enriched.json").read_text())
    name, scope, members = V.scope_spots(roster, None, None, "socal")
    assert (name, scope) == ("Southern California", "region") and len(members) > 20
    # south of Point Conception (34.45 N), and only California
    assert all(m["region_hint"] == "California" and m["lat"] < 34.45 for m in members)
    name, _, members = V.scope_spots(roster, None, None, "norcal")
    assert name == "Northern California and Oregon"
    assert {m["region_hint"] for m in members} == {"California", "Oregon"}
    name, _, members = V.scope_spots(roster, None, None, "mid-atlantic")
    assert name == "Mid-Atlantic" and "New Jersey" in {m["region_hint"] for m in members}
    with pytest.raises(SystemExit, match="one of northeast, mid-atlantic"):
        V.scope_spots(roster, None, None, "atlantis")
    # a region's best day names its spot, as a state's does
    days = [{"date": "2026-12-15", "stars": 4, "face_ft": 5.0, "wind_dir": 45.0, "wind_mph": 9,
             "wind_class": "offshore", "spot": "Swamis"}, None, None, None, None]
    assert V.caption("Southern California", "this week", days, 0, "region").endswith(", at Swamis.")


def _days():
    return [{"date": "2026-12-15", "stars": 4.5, "face_ft": 7.5, "wind_dir": 225.0, "wind_mph": 13,
             "wind_class": "offshore", "spot": "Harvey Cedars", "slug": "harvey-cedars",
             "swell_dp": 140.0, "swell_tp": 11.7},
            None,
            {"date": "2026-12-17", "stars": 2.0, "face_ft": 2.2, "wind_dir": 90.0, "wind_mph": 20,
             "wind_class": "onshore", "spot": "Deal", "slug": "deal", "swell_dp": 135.0, "swell_tp": 9.0},
            {"date": "2026-12-18", "stars": 3.0, "face_ft": 3.3, "wind_dir": 180.0, "wind_mph": 9,
             "wind_class": "cross", "spot": "Deal", "slug": "deal", "swell_dp": 95.0, "swell_tp": 8.0},
            {"date": "2026-12-19", "stars": 0, "face_ft": 0.6, "wind_dir": None, "wind_mph": None,
             "wind_class": "unknown", "spot": "Deal", "slug": "deal", "swell_dp": 92.0, "swell_tp": 7.0}]


def _scene(coast=None):
    days = _days()
    dates = V.window_dates(date(2026, 12, 15))
    spots = [(40.1, -74.03, "Deal", {"2026-12-15": (3.0, 3.5), "2026-12-17": (2.0, 2.2)}),
             (39.7, -74.12, "Harvey Cedars", {"2026-12-15": (4.5, 7.5)}),
             (40.25, -73.99, "Sea Bright", {})]
    if coast is None:
        coast = V.load_coast("mid_atlantic")
    vo = V.voiceover("New Jersey", days, 0, "state")
    return V.Scene("New Jersey", "this week", dates, days, 0, "state", spots, coast, vo)


@pytest.mark.parametrize("t", [0.0, 1.0, 2.6, 3.5, 5.0, 9.5, 12.0, 15.5, 17.0, 21.4, 23.9])
def test_every_part_of_the_video_draws(t):
    img = V.frame(_scene(), t)
    assert img.size == (V.W, V.H) and img.mode == "RGB"


def _lit(img, ground=(0x0E, 0x2C, 0x40)):
    import numpy as np
    a = np.asarray(img)
    return np.argwhere((a != np.array(ground)).any(axis=2))


def test_the_first_frame_is_the_hook_and_the_end_card_is_the_name_alone():
    """Frame 0 shows the best day's size and day, mid-screen, and no title above it; the last
    shows the site's name alone, one line mid-screen."""
    first = _lit(V.frame(_scene(), 0.0))
    assert first[:, 0].min() > 600 and first[:, 0].max() < 1200     # the hook block only
    sc = _scene()
    assert (sc.hook_size, sc.hook_day) == ("6-8 ft", "Tuesday")
    end = _lit(V.frame(_scene(), 23.9))
    assert 800 < end[:, 0].min() and end[:, 0].max() < 1120


def test_the_timeline_fits_and_the_scenes_follow_each_other():
    assert 20 <= V.DURATION_S <= 25
    assert V.HOOK_END <= V.TITLE_AT < V.MAP_AT < V.MAP_OUT < V.BAR_START
    assert V.BAR_START + (V.DAYS - 1) * V.BAR_EVERY + V.BAR_GROW <= V.HIGHLIGHT_AT < V.END_AT
    assert V.END_AT + 0.8 < V.DURATION_S
    keys = [k for k, *_ in V.SEGMENTS]
    assert keys == ["hook", "map", "days", "best", "end"]
    for (_, a, b), (_, c, _d) in zip(V.SEGMENTS, V.SEGMENTS[1:]):
        assert a < b <= c                                               # no two lines at once
    assert V.SEGMENTS[-1][2] <= V.DURATION_S


def test_captions_are_burned_in_during_the_map_days_and_best_lines_only():
    import numpy as np
    sc = _scene()
    bg = np.array(V._rgb(V.CAPTION_BG))
    def box(t):
        a = np.asarray(V.frame(sc, t))
        return (a[V.CAPTION_Y - 30:V.CAPTION_Y + 30, 70:90] == bg).all(axis=2).mean()
    assert box(1.0) == 0 and box(23.0) == 0                             # hook and end: none
    for t in (6.0, 12.5, 18.0):
        assert box(t) > 0.9, t


# --------------------------------------------------------------------------- #
# The map                                                                      #
# --------------------------------------------------------------------------- #

def test_the_map_box_keeps_the_maps_shape_and_projects_its_corners():
    """Two points 1 degree apart in latitude at 40 N: padded 15% a side (1.3 deg tall), then
    widened to the rect's shape on an equirectangular map."""
    rect = (0, 0, 1000, 500)
    lat0, lat1, lng0, lng1 = V.fit_box([(39.5, -74.0), (40.5, -74.0)], rect=rect, pad=0.15, min_span=0.5)
    assert lat1 - lat0 == pytest.approx(1.3)
    k = math.cos(math.radians(40.0))
    assert (lng1 - lng0) * k == pytest.approx(2.6)                    # twice as wide as tall
    proj = V.projector((lat0, lat1, lng0, lng1), rect)
    assert proj(lat1, lng0) == pytest.approx((0, 0)) and proj(lat0, lng1) == pytest.approx((1000, 500))
    assert proj(40.0, -74.0) == pytest.approx((500, 250))


def test_the_coastline_file_is_gshhg_and_covers_every_map():
    data = json.loads(V.COAST_FILE.read_text())
    assert data["source"].startswith("GSHHG") and V.COAST_FILE.stat().st_size < 1_500_000
    roster = json.loads((ROOT / "pipeline" / "spots_enriched.json").read_text())
    from pipeline.daily_report import REGIONS
    for z in REGIONS:
        assert data["zones"][z.key], z.key
        c0, c1, c2, c3 = data["boxes"][z.key]
        inside = lambda bx: c0 <= bx[0] and bx[1] <= c1 and c2 <= bx[2] and bx[3] <= c3
        _, _, members = V.scope_spots(roster, None, None, z.key.replace("_", "-"))
        pts = [(s["lat"], s["lng"]) for s in members]
        assert inside(V.fit_box(pts, min_span=0.8)), z.key                 # the zone's map
        for st in {s["region_hint"] for s in members}:                       # each state's
            sp = [(s["lat"], s["lng"]) for s in members if s["region_hint"] == st]
            assert inside(V.fit_box(sp, min_span=0.8)), (z.key, st)
        for s in members:                                                    # each spot's
            assert inside(V.fit_box([(s["lat"], s["lng"])], min_span=0.5)), (z.key, s["name"])
        # and its rings lie in the box
        assert all(c2 - 1e-3 <= x <= c3 + 1e-3 and c0 - 1e-3 <= y <= c1 + 1e-3
                   for r in data["zones"][z.key] for x, y in r), z.key
    assert V.zone_of("state", None, [{"state": "New Jersey"}]) == "mid_atlantic"
    assert V.zone_of("spot", None, [{"state": "Georgia"}]) == "southeast"
    assert V.zone_of("region", "socal", []) == "socal"
    assert V.load_coast(None) == [] and V.load_coast("atlantis") == []


def test_a_spots_day_carries_the_swell_the_page_shows():
    """shown_train: the rated swell partition's direction and period (swell_dp / swell_tp)."""
    row = dict(_row("2026-12-15T15:00:00Z", 3.0, 3.0), swell_dp=141.26, swell_tp=11.74, dp=100.0, tp=6.0)
    day = V.spot_best_hours([row], NJ, ["2026-12-15"])["2026-12-15"]
    assert (day["swell_dp"], day["swell_tp"]) == (141.3, 11.7)
    row = dict(_row("2026-12-15T15:00:00Z", 3.0, 3.0), dp=100.0, tp=6.0)      # no partition: the row's
    day = V.spot_best_hours([row], NJ, ["2026-12-15"])["2026-12-15"]
    assert (day["swell_dp"], day["swell_tp"]) == (100.0, 6.0)
    for col in ("swell_dp", "swell_tp", "wind_wave_hs", "wind_wave_tp", "wind_wave_dp", "swell_1_hs"):
        assert col in V.FORECAST_COLS


# --------------------------------------------------------------------------- #
# Spot variety                                                                 #
# --------------------------------------------------------------------------- #

def _spot(slug):
    return dict(NJ, name=slug.upper(), slug=slug)


def _d(stars, face, slug):
    return {"stars": stars, "face_ft": face, "slug": slug, "spot": slug.upper()}


def test_variety_names_another_spot_within_half_a_star_and_keeps_the_best_day():
    """A tops every day. d2 is the week's best (A, 5 stars): A keeps it and counts as named.
    d1: B (4.5, 5.5 ft) ties A (4.5, 5.9 ft), reads the same 5-6 ft and is not yet named -> B,
    with B's own height. d3: C (3.5) is a star under A (4.5): too far. B (4.0, 5.2 ft, 5-6) is
    within half a star but A and B have each been named once, so the rating decides -> A.
    Without vary, A every day."""
    a, b, c = _spot("a"), _spot("b"), _spot("c")
    dates = ["d1", "d2", "d3"]
    da = {"d1": _d(4.5, 5.9, "a"), "d2": _d(5.0, 8.0, "a"), "d3": _d(4.5, 5.0, "a")}
    db = {"d1": _d(4.5, 5.5, "b"), "d2": _d(4.5, 7.0, "b"), "d3": _d(4.0, 5.2, "b")}
    dc = {"d1": _d(3.0, 3.0, "c"), "d2": _d(3.0, 3.0, "c"), "d3": _d(3.5, 3.0, "c")}
    members = [(a, da), (b, db), (c, dc)]
    plain = V.plan(members, dates)
    assert [d["slug"] for d in plain] == ["a", "a", "a"]
    varied = V.plan(members, dates, vary=True)
    assert [d["slug"] for d in varied] == ["b", "a", "a"]
    assert varied[0]["face_ft"] == 5.5                     # B's own day, not A's height
    assert V.best_index(varied) == V.best_index(plain) == 1
    # a spot more than half a star under is never named
    dc2 = {"d3": _d(3.5, 9.0, "c")}
    assert V.plan([(a, {"d3": _d(4.5, 5.0, "a")}), (c, dc2)], ["d3"], vary=True)[0]["slug"] == "a"


def test_variety_never_shrinks_a_bar():
    """d1: B is within half a star of A (4.0 against 4.5) and not yet named, but reads 4-5 ft
    where A reads 6-8: no swap, so the bar keeps the day's best size. d2 is the best day (A)."""
    a, b = _spot("a"), _spot("b")
    da = {"d1": _d(4.5, 6.5, "a"), "d2": _d(5.0, 8.0, "a")}
    db = {"d1": _d(4.0, 4.5, "b"), "d2": _d(3.0, 3.0, "b")}
    days = V.plan([(a, da), (b, db)], ["d1", "d2"], vary=True)
    assert [d["slug"] for d in days] == ["a", "a"]
    assert [V.height_range(d["face_ft"]) for d in days] == ["6-8 ft", "8-10 ft"]


# --------------------------------------------------------------------------- #
# The voiceover script                                                         #
# --------------------------------------------------------------------------- #

def test_spoken_sizes_and_directions():
    assert V.spoken_range(7.47) == "6 to 8 feet" and V.spoken_range(0.5) == "under a foot"
    assert V.spoken_range(31.0) == "30 to 35 feet"
    assert [V.dir_word(d) for d in (0, 22.4, 22.5, 140.0, 111.3, 225.6, 337.6)] == [
        "north", "north", "north-east", "south-east", "east", "south-west", "north"]


HYPE = ("epic", "pumping", "firing", "insane", "massive", "huge", "perfect", "amazing",
        "incredible", "don't miss", "world-class", "stoked", "must", "!")


def test_the_script_is_40_to_50_words_timed_to_the_scenes_and_plain():
    vo = V.voiceover("New Jersey", _days(), 0, "state")
    assert [k for k, *_ in vo] == ["hook", "map", "days", "best", "end"]
    words = sum(len(line.split()) for *_, line in vo)
    assert 40 <= words <= 50
    lines = {k: line for k, _a, _b, line in vo}
    for k, line in lines.items():
        assert len(line.split()) <= V.MAX_WORDS[k], (k, line)
        assert not any(h in line.lower() for h in HYPE), line
        assert "http" not in line and ".surf" not in line
    assert lines["hook"] == "6 to 8 feet on Tuesday."
    # the swell: south-east on Tue and Thu (140, 135), east from Fri (95, 92)
    assert "south-east" in lines["map"] and "east by Friday" in lines["map"]
    # the size: biggest Tuesday, smallest Saturday (0.6 ft)
    assert lines["days"].startswith("Biggest Tuesday") and "Saturday" in lines["days"]
    assert lines["best"].startswith("Tuesday at Harvey Cedars looks best")
    text = V.voiceover_text("New Jersey", "this week", V.window_dates(date(2026, 12, 15)), vo)
    assert text.splitlines()[0] == f"Voiceover: New Jersey this week (Tue 15 Dec - Sat 19 Dec). {words} words, 24 s."
    assert "0:00-0:02  hook" in text and "0:15-0:21  best day" in text


@pytest.mark.parametrize("scope,name", [("state", "Southern California"), ("spot", "Manasquan Inlet"),
                                        ("region", "Northern California and Oregon")])
def test_the_script_fits_for_long_names_and_every_scope(scope, name):
    days = _days()
    days[0] = dict(days[0], spot="San Diego Blacks Beach")
    vo = V.voiceover(name, days, 0, scope)
    words = sum(len(line.split()) for *_, line in vo)
    assert 40 <= words <= 50, [line for *_, line in vo]
    best = vo[3][3]
    assert ("San Diego Blacks Beach" in best) == (scope != "spot")


def test_the_script_says_what_it_does_not_know():
    vo = V.voiceover("Deal", [None] * 5, None, "spot")
    assert vo[0][3] == "No rated surf yet in Deal." and len(vo) == 5
    days = _days()
    for d in days:
        if d:
            d["swell_dp"] = None
    lines = {k: line for k, _a, _b, line in V.voiceover("New Jersey", days, 0, "state")}
    assert "Swell" not in lines["map"]                    # no direction: none claimed


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="no ffmpeg")
def test_the_render_is_a_1080x1920_h264_mp4_with_no_audio(tmp_path):
    out = tmp_path / "clip.mp4"
    V.render(_scene(), out, fps=2, duration=2.0)
    probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                            "stream=codec_type,codec_name,width,height,pix_fmt", "-of", "json",
                            str(out)], capture_output=True, text=True, check=True)
    streams = json.loads(probe.stdout)["streams"]
    assert streams == [{"codec_name": "h264", "codec_type": "video", "width": 1080,
                        "height": 1920, "pix_fmt": "yuv420p"}]


def test_it_only_reads():
    src = (ROOT / "pipeline" / "swell_video.py").read_text()
    calls = re.findall(r'\.table\("(\w+)"\)\.(\w+)\(', src)
    assert calls and all(method == "select" for _table, method in calls), calls
    assert ".insert(" not in src and ".upsert(" not in src and ".update(" not in src


# --------------------------------------------------------------------------- #
# Areas and the map's labels                                                   #
# --------------------------------------------------------------------------- #

def _roster():
    return json.loads((ROOT / "pipeline" / "spots_enriched.json").read_text())


def test_the_areas_are_rated_spots_each_in_one_area_from_the_census_counties():
    data = json.loads(V.AREA_FILE.read_text())
    assert data["source"].startswith("US Census Bureau")
    rated = {V._slug(s["name"]) for s in _roster() if s.get("is_valid_surf_spot") is not False}
    seen = {}
    for slug, a in data["areas"].items():
        assert slug == V._slug(slug) and len(a["spots"]) >= data["min_spots"] >= 3, slug
        assert a["counties"] and a["state"] and a["name"]
        for sp in a["spots"]:
            assert sp in rated, (slug, sp)
            assert sp not in seen, (sp, seen.get(sp), slug)
            seen[sp] = slug
    # the samples' areas, and the hand-split ones
    areas = data["areas"]
    assert areas["monmouth-county"]["counties"] == ["Monmouth County"]
    assert "manasquan-inlet" in areas["monmouth-county"]["spots"]
    assert "san-onofre" in areas["san-diego-county"]["spots"] and "trestles" in areas["san-diego-county"]["spots"]
    assert "barnegat-light" in areas["long-beach-island"]["spots"]
    assert "island-beach-state-park" in areas["ocean-county-north"]["spots"]
    assert "montauk-point" in areas["hamptons-and-montauk"]["spots"] and "gilgo-beach" in areas["fire-island"]["spots"]
    assert "duck-pier" in areas["northern-outer-banks"]["spots"] and "rodanthe" in areas["hatteras-and-ocracoke"]["spots"]
    # every rated spot is in an area or listed as left out
    assert len(seen) + len(data["not_in_an_area"]) == len(rated)


def test_an_area_scope_its_title_caption_and_coastline():
    name, scope, members = V.scope_spots(_roster(), None, None, None, "monmouth-county")
    assert (name, scope) == ("Monmouth County", "area") and len(members) == 14
    with pytest.raises(SystemExit, match="no area"):
        V.scope_spots(_roster(), None, None, None, "atlantis")
    rows = {m["slug"]: [dict(_row("2026-12-15T15:00:00Z", 4.0, 5.5), swell_dp=140.0, swell_tp=11.0)]
            for m in members}
    scene, cap, vo = V.build(_roster(), rows, None, None, date(2026, 12, 15), area="monmouth-county")
    assert scene.place == "New Jersey" and scene.scope == "area"
    assert cap.startswith("Monmouth County, New Jersey this week: Tuesday looks best, 5-6 ft")
    assert scene.coast and len(scene.map_spots) == 14
    # the map is zoomed to the area: its box is a few tenths of a degree, not the state's
    lat0, lat1, lng0, lng1 = scene.box
    assert lat1 - lat0 < 0.6
    data = json.loads(V.COAST_FILE.read_text())
    for slug in V.load_areas():                 # every area's map lies inside its clipped land
        _, _, ms = V.scope_spots(_roster(), None, None, None, slug)
        b = V.fit_box([(m["lat"], m["lng"]) for m in ms], pad=0.06, min_span=0.12)
        c = data["area_boxes"][slug]
        assert c[0] <= b[0] and b[1] <= c[1] and c[2] <= b[2] and b[3] <= c[3], slug
        assert data["areas"][slug], slug
    assert data["area_tolerance_deg"] < data["tolerance_deg"]


def test_dot_size_follows_the_days_surf_height_on_one_scale():
    """Area dots run 6 to 26 px: flat 6, 5 ft halfway (16), 10 ft and over 26; no height 6.
    The scale is fixed, so a small dot always means small surf."""
    assert V.dot_radius(0.0, "area") == 6.0
    assert V.dot_radius(5.0, "area") == pytest.approx(16.0)
    assert V.dot_radius(10.0, "area") == V.dot_radius(14.0, "area") == 26.0
    assert V.dot_radius(None, "area") == 6.0
    assert V.dot_radius(5.0, "state") == pytest.approx(10.0)          # 4 + 12 * 0.5


def _area_scene(area, face_by_day=None):
    roster = _roster()
    _, _, members = V.scope_spots(roster, None, None, None, area)
    face_by_day = face_by_day or {"2026-12-15": 2.0, "2026-12-16": 9.0}
    rows = {m["slug"]: [dict(_row(f"{d}T20:00:00Z", 3.0, f),
                             swell_dp=200.0, swell_tp=12.0) for d, f in face_by_day.items()]
            for m in members}
    return V.build(roster, rows, None, None, date(2026, 12, 15), area=area)[0]


def test_the_map_names_the_areas_best_known_spots_for_the_whole_scene():
    data = json.loads(V.AREA_FILE.read_text())["areas"]
    for slug, a in data.items():
        assert 3 <= len(a["labels"]) <= V.LABELS and set(a["labels"]) <= set(a["spots"]), slug
        assert a["labels_basis"] in ("editorial", "search console impressions"), slug
    assert data["monmouth-county"]["labels"] == ["manasquan-inlet", "asbury-park", "belmar", "sea-bright"]
    assert data["san-diego-county"]["labels"] == ["trestles", "oceanside-pier", "swamis",
                                                 "san-diego-blacks-beach"]
    for area in ("monmouth-county", "san-diego-county", "oahu", "los-angeles-county"):
        sc = _area_scene(area)
        boxes = sc.label_boxes()
        names = {V._slug(m[2]): m[2] for m in sc.map_spots}
        assert sc.labels == [names[x] for x in data[area]["labels"]], area     # the file's picks
        assert [b[0] for b in boxes] == sc.labels, area        # every label placed, in order
        x0, y0, x1, y1 = V.MAP_RECT
        proj = V.projector(sc.box)
        dots = []
        for lat, lng, _n, by_day in sc.map_spots:
            x, y = proj(lat, lng)
            r = max(V._dot_state(sc, by_day, d)[1] for d in sc.dates)
            dots.append((x - r, y - r, x + r, y + r))
        for i, (_n, _x, _y, _r, b) in enumerate(boxes):
            assert x0 <= b[0] and b[2] <= x1 and y0 <= b[1] and b[3] <= y1, area
            for d in dots:                                     # never over a dot at its largest
                assert b[2] < d[0] or b[0] > d[2] or b[3] < d[1] or b[1] > d[3], (area, _n)
            for _m, _p, _q, _s, c in boxes[i + 1:]:            # nor over another tag
                assert b[2] < c[0] or b[0] > c[2] or b[3] < c[1] or b[1] > c[3], (area, _n, _m)
    # a state names the best-known spot of each of its areas, at most LABELS, spread out
    nj = V.map_labels("state", None, V.scope_spots(_roster(), "new-jersey", None)[2])
    assert len(nj) == 4 and nj[0] == "Manasquan Inlet"
    assert set(nj) <= {"Manasquan Inlet", "Point Pleasant Beach", "Barnegat Light", "Brigantine",
                       "Ocean City NJ"}
    assert V.map_labels("spot", None, [{"name": "Deal", "slug": "deal"}]) == ["Deal"]


def test_the_day_strip_moves_and_the_dots_cross_fade():
    """The pill sits on Tuesday, then slides to Wednesday over MAP_FADE. Every spot reads 3 stars
    (Fair) at 2 ft on Tuesday and 9 ft on Wednesday: a dot is 10 px (6 + 20 x 0.2) on Tuesday and
    24 px (6 + 20 x 0.9) once the fade is done, and in between during it."""
    import numpy as np
    sc = _area_scene("monmouth-county")
    xs = [V.W / 2 + (j - 2) * V.STRIP_STEP for j in range(V.DAYS)]
    white = np.array([255, 255, 255])
    def pill_at(t):
        a = np.asarray(V.frame(sc, t))
        row = a[V.MAP_STRIP_Y - 26]                            # the pill's top edge, under no text
        return [x for x in xs if (row[int(x)] == white).all()]
    assert pill_at(V.MAP_DAY0 + 0.6) == [xs[0]]
    assert pill_at(V.MAP_DAY0 + V.MAP_DAY + V.MAP_FADE + 0.2) == [xs[1]]
    assert 0.2 <= V.MAP_FADE <= 0.4
    m = sc.map_spots[0][3]
    r0, r1 = V._dot_state(sc, m, "2026-12-15")[1], V._dot_state(sc, m, "2026-12-16")[1]
    assert (r0, r1) == (pytest.approx(10.0), pytest.approx(24.0))
    # measure the loneliest dot's width in Fair's colour, across its centre
    proj = V.projector(sc.box)
    pts = [proj(m[0], m[1]) for m in sc.map_spots]
    x, y = max(pts, key=lambda p: min(math.dist(p, q) for q in pts if q is not p))
    fair = np.array(V._rgb(V.SCALE["fair"]))
    def width(t):
        row = np.asarray(V.frame(sc, t))[round(y), round(x) - 40:round(x) + 41]
        return int((np.abs(row.astype(int) - fair).sum(axis=1) < 12).sum())
    w0 = width(V.MAP_DAY0 + 0.6)
    w_mid = width(V.MAP_DAY0 + V.MAP_DAY + V.MAP_FADE / 4)     # eased: 58% of the way
    w1 = width(V.MAP_DAY0 + V.MAP_DAY + V.MAP_FADE + 0.2)
    assert abs(w0 - 20) <= 2 and abs(w1 - 48) <= 2, (w0, w1)
    assert w0 + 4 < w_mid < w1 - 4, (w0, w_mid, w1)


def test_the_legend_shows_the_sites_rating_scale():
    import numpy as np
    sc = _area_scene("monmouth-county")
    a = np.asarray(V.frame(sc, V.MAP_DAY0 + 0.6))
    row = a[V.MAP_LEGEND_Y - 4:V.MAP_LEGEND_Y + 5].reshape(-1, 3)
    for key in ("poor", "fair", "good", "epic"):
        assert (row == np.array(V._rgb(V.SCALE[key]))).all(axis=1).any(), key


def test_the_video_works_without_a_voiceover():
    """Every scene after the hook carries its line on screen until the end card; the script
    says it is optional."""
    keys = [k for k, *_ in V.SEGMENTS]
    assert set(V.CAPTIONED) == set(keys) - {"hook", "end"}
    vo = V.voiceover("New Jersey", _days(), 0, "state")
    text = V.voiceover_text("New Jersey", "this week", V.window_dates(date(2026, 12, 15)), vo)
    assert "Optional" in text.splitlines()[1] and "without a voiceover" in text.splitlines()[1]
