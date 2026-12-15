"""pipeline/swell_video.py: the days, the words, the colours and the render.

Every expected value is written out by hand. The words, ladders and colours are checked against the
site's own files (frontend/lib/formatting.ts, ratings.ts, design.ts), so the video cannot say a
height, a rating or a wind differently from the spot page.
"""
from __future__ import annotations

import json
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


def _scene():
    days = [{"date": "2026-12-15", "stars": 4.5, "face_ft": 7.5, "wind_dir": 225.0, "wind_mph": 13,
             "wind_class": "offshore", "spot": "Harvey Cedars"},
            None,
            {"date": "2026-12-17", "stars": 2.0, "face_ft": 2.2, "wind_dir": 90.0, "wind_mph": 20,
             "wind_class": "onshore", "spot": "Deal"},
            {"date": "2026-12-18", "stars": 3.0, "face_ft": 3.3, "wind_dir": 180.0, "wind_mph": 9,
             "wind_class": "cross", "spot": "Deal"},
            {"date": "2026-12-19", "stars": 0, "face_ft": 0.6, "wind_dir": None, "wind_mph": None,
             "wind_class": "unknown", "spot": "Deal"}]
    return V.Scene("New Jersey", "this week", V.window_dates(date(2026, 12, 15)), days, 0, "state")


@pytest.mark.parametrize("t", [0.0, 1.0, 5.0, 12.0, 17.0, 19.9])
def test_every_part_of_the_video_draws(t):
    img = V.frame(_scene(), t)
    assert img.size == (V.W, V.H) and img.mode == "RGB"


def test_the_end_card_is_the_name_alone_and_the_start_is_empty():
    import numpy as np
    first = np.asarray(V.frame(_scene(), 0.0))
    assert (first == np.array([0x0E, 0x2C, 0x40])).all()          # nothing but the navy ground
    end = np.asarray(V.frame(_scene(), 19.9))
    lit = np.argwhere((end != np.array([0x0E, 0x2C, 0x40])).any(axis=2))
    top, bottom = lit[:, 0].min(), lit[:, 0].max()
    assert 800 < top and bottom < 1120                              # one line of text, mid-screen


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
