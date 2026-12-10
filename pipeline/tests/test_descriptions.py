"""Descriptions v3: the facts (pipeline/descriptions.py), the check every text must pass, the writer
(pipeline/description_writer.py) and the store (pipeline/generate_descriptions.py).

Expected facts, signatures and problems are worked by hand. The writer's wording is chosen by a
seed, so its tests check what every text must hold, for a hand-made spot and for all 647.
"""
from __future__ import annotations

import collections
import hashlib
import json
import re
from pathlib import Path

import pytest

from pipeline import descriptions as Dn
from pipeline import description_writer as W
from pipeline import generate_descriptions as G

ROOT = Path(__file__).resolve().parents[2]
ROSTER_FILE = json.loads((ROOT / "pipeline" / "spots_enriched.json").read_text(encoding="utf-8"))
STORE = json.loads((ROOT / "pipeline" / "data" / "spot_descriptions.json").read_text(encoding="utf-8"))


# --------------------------------------------------------------------------- #
# The facts                                                                    #
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("deg, word", [
    (0, "north"), (11.2, "north"), (11.3, "north-northeast"), (90, "east"), (128, "southeast"),
    (225, "southwest"), (308, "northwest"), (348.7, "north-northwest"), (348.8, "north"), (None, None),
])
def test_deg_to_word(deg, word):
    # 16 points of 22.5 degrees: 128/22.5 = 5.69 -> point 6 (southeast); 348.75 is the north edge
    assert Dn.deg_to_word(deg) == word


@pytest.mark.parametrize("evidence, traits", [
    ("15th Street is a left-hand reef in Del Mar.", ("left", None)),
    ("Garbage is a right-hand reef break in San Diego County.", ("right", None)),
    ("a quality righthander over rock", ("right", None)),
    ("Cardiff Reef breaks both left and right.", ("both", None)),
    ("These swells have lefts and rights over sandbars.", ("both", None)),
    ("a left-hand and a right-hand peak", ("both", None)),
    ("Asilomar in Monterey is an exposed beach and reef break.", (None, "exposed")),
    ("Doran is a sheltered, shallow and powerful beach break.", (None, "sheltered")),
    ("exposed to north swell but sheltered from wind", (None, None)),     # both words: neither
    ("a fun wave right next to the pier", (None, None)),                  # 'right' alone: nothing
    ("", (None, None)), (None, (None, None)),
])
def test_evidence_traits(evidence, traits):
    assert Dn.evidence_traits(evidence) == traits


ROSTER = [
    {"name": "Alpha Point, California", "region_hint": "California", "lat": 36.0, "lng": -122.0},
    {"name": "Beta Reef", "region_hint": "California", "lat": 36.01, "lng": -122.0},     # 1.1 km
    {"name": "Gamma Jetty", "region_hint": "California", "lat": 36.05, "lng": -122.0},   # 5.6 km
    {"name": "Delta", "region_hint": "California", "lat": 36.10, "lng": -122.0},         # 11.1 km
    {"name": "Epsilon", "region_hint": "California", "lat": 36.30, "lng": -122.0},       # 33 km
    {"name": "Closed", "region_hint": "California", "lat": 36.001, "lng": -122.0,
     "is_valid_surf_spot": False},
]
CAMS = [{"spot_slug": "alpha-point-california", "cam_name": "Alpha Cam", "attribution": "Alpha Surf Club"}]
NAMES = {"9413745": "Santa Cruz, Monterey Bay"}
BUOYS = {"46042": {"ndbc_name": "MONTEREY - 27NM WNW of Monterey, CA", "name": "Monterey",
                   "type": "3-meter foam buoy w/ seal cage"},
         "41067": {"ndbc_name": "FRP2WAVE", "name": None, "type": "Waverider Buoy"},
         "ljpc1": {"ndbc_name": "La Jolla, CA (073)", "name": "La Jolla", "type": "C-MAN Station"}}
TOWNS = {"alpha-point-california": {"place": "Santa Cruz", "nearest": "Santa Cruz", "km": 1.2},
         "beta-reef": {"place": None, "nearest": "Santa Cruz", "km": 7.0}}
CTX = Dn.Context(ROSTER, CAMS, NAMES, BUOYS, TOWNS)
ALPHA = {"name": "Alpha Point, California", "state": "California", "lat": 36.0, "lng": -122.0,
         "break_type": "point", "break_type_source": "reviewed",
         "break_type_evidence": "An exposed right-hand point.",
         "bottom": "rock", "bottom_source": "researched",
         "tide_preference": "low_mid", "tide_preference_source": "researched",
         "nearest_buoy_id": "46042", "nearest_buoy_dist_km": 29.5,
         "nearest_tide_station_id": "9413745", "nearest_tide_station_dist_km": 1.4,
         "orientation_deg": 225, "swell_window_arcs": [{"min": 180, "max": 295}],
         "optimal_swell_dir": 270, "offshore_wind_deg": 45}
P = {"name": "Alpha Point", "state": "California", "town": "Santa Cruz", "break_type": "point",
     "hand": "right", "exposure": "exposed", "bottom": "rock", "tide_preference": "low_mid",
     "buoy": ["46042", "Monterey", 30, "buoy"],
     "tide_station": ["9413745", "Santa Cruz, Monterey Bay", 1, False],
     "cam": "Alpha Surf Club", "nearby": [["Beta Reef", 1], ["Gamma Jetty", 6], ["Delta", 11]],
     "facing": "southwest", "window": [["south", "west-northwest"]],
     "best_swell": "west", "offshore_wind": "northeast"}


def test_the_full_payload():
    # 295/22.5 = 13.1 -> west-northwest; 45 -> northeast; the town within 5 km; Epsilon at 33 km and
    # Closed (invalid) are nobody's neighbours
    assert Dn.description_payload(ALPHA, CTX) == P


def test_unstated_sources_state_nothing():
    rec = dict(ALPHA, break_type_source="model_recall", bottom_source="unknown",
               tide_preference_source="model_recall")
    p = Dn.description_payload(rec, CTX)
    for k in ("break_type", "hand", "exposure", "bottom", "tide_preference"):
        assert k not in p, k


def test_a_town_already_in_the_name_is_left_out():
    ctx = Dn.Context(ROSTER, towns={"alpha-point-california": {"place": "Alpha Point"}})
    assert "town" not in Dn.description_payload(ALPHA, ctx)
    ctx = Dn.Context(ROSTER, towns={"alpha-point-california": {"place": "Alpha"}})
    assert "town" not in Dn.description_payload(ALPHA, ctx)          # "Alpha" is a word of the name


def test_a_window_in_two_parts_is_in_compass_order():
    rec = dict(ALPHA, swell_window_arcs=[{"min": 200, "max": 230}, {"min": 0, "max": 160}])
    assert Dn.description_payload(rec, CTX)["window"] == [["north", "south-southeast"],
                                                          ["south-southwest", "southwest"]]


@pytest.mark.parametrize("bid, buoy", [
    ("41067", ["41067", None, 30, "buoy"]),          # NDBC gives no name
    ("46999", ["46999", None, 30, "buoy"]),          # not in the names file
    ("ljpc1", ["ljpc1", "La Jolla", 30, "station"]),  # NDBC does not call it a buoy
])
def test_the_buoy(bid, buoy):
    assert Dn.description_payload(dict(ALPHA, nearest_buoy_id=bid), CTX)["buoy"] == buoy


def test_a_buoy_beyond_150_km_is_not_named():
    assert "buoy" not in Dn.description_payload(dict(ALPHA, nearest_buoy_dist_km=150.6), CTX)
    assert Dn.description_payload(dict(ALPHA, nearest_buoy_dist_km=150.0), CTX)["buoy"][2] == 150


@pytest.mark.parametrize("name, state, shown", [
    ("Dana Point, California", "California", "Dana Point"),
    ("Sunset Beach Hawaii", "Hawaii", "Sunset Beach"),
    ("Virginia Beach Oceanfront", "Virginia", "Virginia Beach Oceanfront"),
    ("Hawaii", "Hawaii", "Hawaii"),
])
def test_the_shown_name(name, state, shown):
    assert Dn.display_name(name, state) == shown


def test_the_signature_is_the_hash_of_the_facts_version_and_the_facts():
    facts = json.dumps(P, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    assert Dn.description_signature(P) == "v3:" + hashlib.sha1(("f1\n" + facts).encode()).hexdigest()[:16]
    assert Dn.description_signature(dict(reversed(list(P.items())))) == Dn.description_signature(P)
    assert Dn.description_signature(dict(P, best_swell="west-southwest")) != Dn.description_signature(P)


def test_is_current_and_is_full():
    assert Dn.is_current("v3:0123456789abcdef") and not Dn.is_current("v2:0123456789abcdef")
    assert not Dn.is_current(None)
    assert Dn.is_full(P)
    assert Dn.is_full({"break_type": "beach", "bottom": "sand"})
    assert Dn.is_full({"break_type": "beach", "exposure": "exposed"})
    assert not Dn.is_full({"break_type": "beach"}) and not Dn.is_full({"bottom": "sand"})


def test_the_nearby_line_keeps_the_shape_the_page_links():
    """frontend/lib/spotDescription.ts parses this line; the shape is a contract."""
    assert Dn.nearby_line(P) == "Nearby spots: Beta Reef (1 km), Gamma Jetty (6 km) and Delta (11 km)."
    assert Dn.nearby_line({"nearby": [["Beta Reef", 1]]}) == "Nearby spots: Beta Reef (1 km)."
    assert Dn.nearby_line({}) is None


# --------------------------------------------------------------------------- #
# The check                                                                    #
# --------------------------------------------------------------------------- #
NEAR = "Nearby spots: Beta Reef (1 km), Gamma Jetty (6 km) and Delta (11 km)."
GOOD = ("Alpha Point is an exposed right-hand point break over rock near Santa Cruz, California. "
        "It faces southwest, with a swell window from south to west-northwest.\n\n"
        "It works best on a west swell, with wind from the northeast, which blows offshore here. "
        "Aim for low to mid tide. A live cam from Alpha Surf Club shows the water, and the nearest "
        "buoy is the Monterey buoy.\n\n" + NEAR)


def test_a_good_description_passes():
    assert Dn.check_text(GOOD, P) == []


@pytest.mark.parametrize("old, new, problem", [
    ("a west swell", "a north swell", "a direction not in its facts: north"),
    ("from the northeast", "from the easterly quarter", "a direction not in its facts: easterly"),
    ("Monterey buoy.", "Monterey buoy, 30 km away.", "a number not in its facts: 30"),
    ("It faces southwest", "It faces 225°", "a degree"),
    ("near Santa Cruz", "near Malibu", "a name not in its facts: Malibu"),
    ("Aim for low", "Our model says low", "an internal term: model"),
    ("Aim for low", "The NWPS run says low", "an internal term: NWPS"),
    ("is an exposed", "is a hidden", "a marketing word: hidden"),
    ("Aim for low", "Watch the rip currents. Aim for low", "a claim no fact holds: rip currents"),
    ("Aim for low", "It gets crowded. Aim for low", "a claim no fact holds: crowded"),
    ("Aim for low", "It works best in winter. Aim for low", "a claim no fact holds: winter"),
    ("over rock", "over rock beside the pier", "a claim no fact holds: pier"),
    ("point break", "reef break", "a break type not in its facts: reef"),
    ("over rock", "over sand", "a bottom not in its facts: sand"),
    ("over rock", "over boulders", "a bottom no fact holds"),
    ("right-hand", "left-hand", "a left not in its facts"),
    ("exposed", "sheltered", "'sheltered' not in its facts"),
    ("Aim for low to mid tide.", "Aim for high tide.", "a tide not in its facts: high"),
    ("Aim for low to mid tide.", "Any tide will do.", "a tide not in its facts: all"),
    ("west-northwest.\n\nIt works", "west-northwest. It works",
     "1 paragraphs before the nearby line, not 2"),
    ("It faces southwest", "Alpha Point faces southwest", "the spot's name appears 2 times, not once"),
    ("Alpha Point is", "It is", "the spot's name appears 0 times, not once"),
    ("\n\n" + NEAR, "", "the last line is not the 'Nearby spots' line its facts give"),
    (NEAR, NEAR.replace("Delta (11 km)", "Delta (12 km)"),
     "the last line is not the 'Nearby spots' line its facts give"),
])
def test_each_rule_on_its_own(old, new, problem):
    assert old in GOOD
    problems = Dn.check_text(GOOD.replace(old, new, 1), P)
    assert problem in problems, problems


@pytest.mark.parametrize("drop, problem", [
    ("cam", "a cam not in its facts"),
    ("buoy", "a buoy not in its facts"),
    ("tide_preference", "a tide not in its facts: low, mid"),
    ("town", "a name not in its facts: Santa"),
])
def test_a_fact_the_spot_lacks_may_not_be_said(drop, problem):
    p = {k: v for k, v in P.items() if k != drop}
    assert problem in Dn.check_text(GOOD, p)


def test_no_break_word_without_a_sourced_break_type():
    p = {k: v for k, v in P.items() if k not in ("break_type", "hand", "exposure", "bottom")}
    text = GOOD.replace("an exposed right-hand point break over rock", "a fine break")
    assert "calls it a break of some kind with no sourced break type" in Dn.check_text(text, p)


def test_the_buoy_distance_only_when_far_or_its_own():
    far = dict(P, buoy=["46042", "Monterey", 61, "buoy"])
    own = dict(P, buoy=["46042", "Monterey", 2, "buoy"])
    assert Dn.check_text(GOOD.replace("Monterey buoy.", "Monterey buoy, 61 km away."), far) == []
    assert Dn.check_text(GOOD.replace("Monterey buoy.", "Monterey buoy, just 2 km away."), own) == []
    assert Dn.check_text(GOOD.replace("Monterey buoy.", "Monterey buoy, 50 km away."),
                         dict(P, buoy=["46042", "Monterey", 50, "buoy"])) == [
        "a number not in its facts: 50"]


def test_a_buoy_is_never_named_by_its_number():
    p = dict(P, buoy=["41067", None, 30, "buoy"])
    assert Dn.check_text(GOOD.replace("the Monterey buoy", "NDBC buoy 41067"), p) == [
        "a number not in its facts: 41067.", "a name not in its facts: NDBC"]
    assert Dn.check_text(GOOD.replace("the Monterey buoy", "the nearest offshore buoy"), p) == []


def test_names_inside_names_are_names():
    """'Pier' in a name is not a claim the spot is a pier, and a name inside a longer fact name (a
    cam owner, a buoy) does not count as the spot's name said twice."""
    p = dict(P, name="Gold Pier", cam="Gold Pier Surf Club", buoy=["1", "Gold Pier", 2, "buoy"])
    text = (GOOD.replace("Alpha Point", "Gold Pier").replace("Alpha Surf Club", "Gold Pier Surf Club")
            .replace("the Monterey buoy.", "the Gold Pier buoy, just 2 km away."))
    assert Dn.check_text(text, p) == []


def test_the_word_limits():
    base = Dn.word_count(GOOD.split("\n\n" + NEAR)[0])

    def padded(n):
        return GOOD.replace("It works best", "It works" + " really" * n + " best")
    assert Dn.check_text(padded(Dn.FULL_MAX_WORDS - base), P) == []
    assert Dn.check_text(padded(Dn.FULL_MAX_WORDS - base + 1), P) == [
        f"{Dn.FULL_MAX_WORDS + 1} words, over {Dn.FULL_MAX_WORDS}"]
    short = {k: v for k, v in P.items() if k not in ("hand", "exposure", "bottom")}
    # "an exposed right-hand point break over rock" is 7 words, "a point break" 3: 4 fewer
    text = padded(Dn.SHORT_MAX_WORDS - base + 4).replace("an exposed right-hand point break over rock",
                                                          "a point break")
    assert Dn.check_text(text, short) == []
    assert Dn.check_text(text.replace("It works", "It really works"), short) == [
        f"{Dn.SHORT_MAX_WORDS + 1} words, over {Dn.SHORT_MAX_WORDS}"]


# --------------------------------------------------------------------------- #
# The writer                                                                   #
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("km, said", [(30, "the Monterey buoy"), (50, "the Monterey buoy"),
                                      (51, "the Monterey buoy, 51 km away"),
                                      (5, "the Monterey buoy, just 5 km away"),
                                      (6, "the Monterey buoy")])
def test_the_buoy_is_named_with_its_distance_only_when_it_matters(km, said):
    assert W._buoy(dict(P, buoy=["46042", "Monterey", km, "buoy"])) == said


def test_an_unnamed_buoy_is_the_nearest_offshore_buoy():
    assert W._buoy(dict(P, buoy=["41067", None, 30, "buoy"])) == "the nearest offshore buoy"
    assert W._buoy(dict(P, buoy=["42032", None, 102, "buoy"])) == "the nearest offshore buoy, 102 km away"
    text = W.write(dict(P, buoy=["41067", None, 30, "buoy"]), "alpha-point-california")
    assert "the nearest offshore buoy" in text and "41067" not in text and "NDBC" not in text


@pytest.mark.parametrize("cam, line", [
    ("Alpha Surf Club", "There's a live cam from Alpha Surf Club"),
    ("Alpha Point", "There's a live cam,"),          # the owner is named after the spot
])
def test_the_cam_line_is_plain(cam, line):
    text = W.write(dict(P, cam=cam), "alpha-point-california")
    assert line in text and "For a look" not in text, text


def test_the_hand_made_spot():
    text = W.write(P, "alpha-point-california")
    assert Dn.check_text(text, P) == []
    assert text == W.write(P, "alpha-point-california")         # the same facts, the same text
    body = text.split("\n\n")
    assert len(body) == 3 and body[2] == NEAR
    for said in ("exposed right-hand point break", "Santa Cruz", "southwest", "south", "west-northwest",
                 "northeast", "Alpha Surf Club", "Monterey buoy"):
        assert said in text, said
    assert re.search(r"\bwest swell\b|\bfrom the west\b", text), text
    assert re.search(r"[Ll]ow to mid tide", text), text
    assert "Santa Cruz, Monterey Bay" not in text and "km away" not in body[1]   # 30 km: no distance


def test_a_spot_with_nothing_sourced_says_where_it_is_and_what_it_takes():
    thin = {"name": "Lonely", "state": "Texas", "facing": "southeast",
            "window": [["east", "south"]], "best_swell": "southeast", "offshore_wind": "northwest"}
    text = W.write(thin, "lonely")
    assert Dn.check_text(text, thin) == []
    assert "Texas" in text and "break" not in text and "Nearby" not in text


# --------------------------------------------------------------------------- #
# The committed store                                                          #
# --------------------------------------------------------------------------- #
def _plan():
    return G.plan(ROSTER_FILE, STORE)


def test_every_stored_text_is_the_writers_and_passes_its_check():
    items = _plan()
    assert len(items) >= 640
    for slug, payload, sig, action, reason in items:
        assert action == G.KEEP, (slug, reason)
        entry = STORE[slug]
        assert entry["facts"] == payload and entry["signature"] == sig, slug
        assert entry["description"] == W.write(payload, slug), slug
        assert Dn.check_text(entry["description"], payload) == [], slug


def test_db_import_writes_every_stored_text():
    from pipeline import db_import
    Dn.default_context.cache_clear()
    for slug, spot in G.roster_spots(ROSTER_FILE).items():
        text, sig, problems = db_import.description_columns(db_import._spot_record(spot))
        assert problems == [] and text == STORE[slug]["description"], slug


def test_no_research_quote_is_copied():
    """No run of seven words of a spot's research quote (often a surf site's own sentence) is in its
    description, the spot's name standing as one word in both. What is shared is at most the bare
    fact, six words at most ("<name> is a left-hand reef break"): the sentence around it is ours."""
    for s in G.roster_spots(ROSTER_FILE).values():
        ev = s.get("break_type_evidence") or ""
        slug = G._slugify(s["name"])

        def words(t):
            for n in sorted({s["name"], STORE[slug]["facts"]["name"]}, key=len, reverse=True):
                t = re.sub(re.escape(n), " NAME ", t, flags=re.I)
            return re.findall(r"[a-z0-9'-]+", t.lower())
        text, quote = " ".join(words(STORE[slug]["description"])), words(ev)
        for i in range(len(quote) - 6):
            assert " ".join(quote[i:i + 7]) not in text, (slug, quote[i:i + 7])


def test_no_two_spots_read_alike():
    """The wording varies: no paragraph-1 or paragraph-2 shape (names and directions taken out) is
    used by more than a quarter of the spots, and no two spots have the same text."""
    def shape(t, p):
        for n in Dn.allowed_names(p) + sorted(Dn.allowed_directions(p), key=len, reverse=True):
            t = re.sub(r"(?<!\w)" + re.escape(n) + r"(?!\w)", "X", t)
        return re.sub(r"\ban X\b", "a X", t)
    for i in (0, 1):
        shapes = collections.Counter(shape(e["description"].split("\n\n")[i].split(". ")[0], e["facts"])
                                     for e in STORE.values())
        assert shapes.most_common(1)[0][1] <= len(STORE) / 4, shapes.most_common(3)
    assert len({e["description"] for e in STORE.values()}) == len(STORE)


def test_every_roster_tide_station_has_its_name():
    names = json.loads((ROOT / "pipeline" / "data" / "tide_station_names.json").read_text())["stations"]
    used = {s["nearest_tide_station_id"] for s in ROSTER_FILE if s.get("nearest_tide_station_id")}
    assert used - set(names) == set(), sorted(used - set(names))


def test_every_roster_buoy_within_150_km_has_its_ndbc_entry():
    buoys = json.loads((ROOT / "pipeline" / "data" / "buoy_names.json").read_text())["stations"]
    used = {s["nearest_buoy_id"].lower() for s in ROSTER_FILE
            if s.get("is_valid_surf_spot") is not False and s.get("nearest_buoy_id")
            and s.get("nearest_buoy_dist_km") is not None
            and s["nearest_buoy_dist_km"] <= Dn.BUOY_MAX_KM}
    assert used - set(buoys) == set(), sorted(used - set(buoys))
    for bid, b in buoys.items():
        assert b["name"] is None or not re.search(r"\(\d+\)|, [A-Z]{2}$| NM | - ", b["name"]), b


def test_the_towns_file_is_what_geonames_and_the_census_give():
    from pipeline import build_spot_towns as T
    census = json.loads((ROOT / "pipeline" / "data" / "census_places.json").read_text(encoding="utf-8"))
    doc = T.build(ROSTER_FILE, census)
    assert T.render(doc) == (ROOT / "pipeline" / "data" / "spot_towns.json").read_text(encoding="utf-8")
    for slug, t in doc["spots"].items():           # km is rounded to 0.1, so 5.0 can be either side
        assert t["place"] is None or t["km"] <= T.TOWN_MAX_KM, slug
        assert not (t["place"] and t["name_place"]), slug
    towns = doc["spots"]
    # 1. the name holds a Census place: that is the place, and no other town is named. GeoNames
    #    gives Oak Island Pier "Long Beach", merged into the town of Oak Island in 1999.
    assert (towns["oak-island-pier"]["geonames"], towns["oak-island-pier"]["name_place"],
            towns["oak-island-pier"]["place"]) == ("Long Beach", "Oak Island", None)
    assert towns["rehoboth-beach"]["name_place"] == "Rehoboth Beach"
    assert towns["c-street-ventura"]["name_place"] == "San Buenaventura (Ventura)"
    # 2. GeoNames' place, a Census place near the spot: named
    assert towns["gordon-pond"]["place"] == "Rehoboth Beach"
    assert towns["emma-wood-state-beach"]["place"] == "Ventura"          # by its Census alias
    assert towns["costellos"]["place"] == "North Hampton"                 # a New England town
    # 3. not a current Census place: no town. La Jolla is part of San Diego; Opal Cliffs is not
    #    a Census place
    assert (towns["windansea-beach"]["geonames"], towns["windansea-beach"]["place"]) == ("La Jolla", None)
    assert (towns["the-hook"]["geonames"], towns["the-hook"]["place"]) == ("Opal Cliffs", None)
    for slug in ("oak-island-pier", "windansea-beach", "the-hook"):
        assert "town" not in STORE[slug]["facts"], slug
        assert " near " not in STORE[slug]["description"], slug


@pytest.mark.parametrize("name, normed", [("Hale'iwa", "haleiwa"), ("St. Augustine Beach", "saint augustine beach"),
                                          ("Manatí", "manati"), ("Ft. Pierce", "fort pierce"),
                                          ("Avon-by-the-Sea", "avon by the sea")])
def test_town_names_compare_without_accents_okina_or_abbreviations(name, normed):
    from pipeline import build_spot_towns as T
    assert T.norm(name) == normed


def test_a_census_place_goes_by_its_alias_too():
    from pipeline import build_spot_towns as T
    assert T._variants("San Buenaventura (Ventura)") == {"san buenaventura", "ventura"}
    assert T._variants("Urban Honolulu") == {"urban honolulu", "honolulu"}


def test_the_default_context_reads_the_committed_files():
    Dn.default_context.cache_clear()
    ctx = Dn.default_context()
    assert len(ctx.spots) >= 600 and "daytona-beach" in ctx.cams and ctx.station_names["1612340"] == "Honolulu"
    assert ctx.buoy_names["51201"]["name"] == "Waimea Bay"
    assert ctx.towns["gordon-pond"]["place"] == "Rehoboth Beach"


# --------------------------------------------------------------------------- #
# The generator                                                                #
# --------------------------------------------------------------------------- #
@pytest.fixture
def small(monkeypatch, tmp_path):
    monkeypatch.setattr(G, "_excluded_slugs", lambda: set())
    roster = [dict(s, orientation_deg=270, swell_window_arcs=[{"min": 180, "max": 330}],
                   optimal_swell_dir=270, offshore_wind_deg=90) for s in ROSTER]
    return roster, tmp_path / "store.json"


def test_the_plan(small):
    roster, _ = small
    items = {slug: (action, reason) for slug, _p, _s, action, reason in G.plan(roster, {})}
    assert set(items) == {"alpha-point-california", "beta-reef", "gamma-jetty", "delta", "epsilon"}
    assert set(items.values()) == {(G.WRITE, "no description yet")}


def test_write_then_check_then_a_changed_fact(small, capsys):
    roster, path = small
    assert G.run_write(roster, path, "2026-12-10") == 0
    store = json.loads(path.read_text())
    assert len(store) == 5 and store["delta"]["written"] == "2026-12-10"
    assert G.run_check(roster, path) == 0
    assert G.stale(roster, store) == [] and G.failing(roster, store) == []
    # 90 is 'east'; 135 is 'southeast'
    moved = [dict(s, offshore_wind_deg=135) if s["name"] == "Delta" else s for s in roster]
    assert G.stale(moved, store) == [("delta", "a fact it was written from has changed")]
    assert G.run_check(moved, path) == 1
    assert G.run_write(moved, path, "2026-12-11") == 0
    after = json.loads(path.read_text())
    assert after["delta"]["written"] == "2026-12-11" and after["beta-reef"] == store["beta-reef"]


def test_a_moved_spot_changes_its_neighbours_facts(small):
    roster, path = small
    G.run_write(roster, path, "2026-12-10")
    store = json.loads(path.read_text())
    moved = [dict(s, lat=s["lat"] + 0.5) if s["name"] == "Gamma Jetty" else s for s in roster]
    assert {slug for slug, _r in G.stale(moved, store)} == {
        "gamma-jetty", "alpha-point-california", "beta-reef", "delta"}


def test_a_template_era_entry_is_rewritten(small):
    roster, path = small
    store = {"delta": {"description": "Delta is a surf spot.", "signature": "v2:0123456789abcdef"}}
    assert ("delta", "written before v3") in G.stale(roster, store)


def test_a_text_failing_the_check_is_never_stored(small, monkeypatch, capsys):
    roster, path = small
    path.write_text(json.dumps({"delta": {"description": "kept", "signature": "v3:old"}}))
    monkeypatch.setattr(G, "write", lambda p, slug: "A gem.\n\nNothing.")
    assert G.run_write(roster, path, "2026-12-10") == 1
    assert json.loads(path.read_text())["delta"]["description"] == "kept"
    assert "REJECTED delta" in capsys.readouterr().out


def test_a_stored_text_that_fails_its_check_is_caught(small):
    roster, path = small
    G.run_write(roster, path, "2026-12-10")
    store = json.loads(path.read_text())
    store["delta"]["description"] = store["delta"]["description"].replace("Delta", "Delta Pier")
    path.write_text(json.dumps(store))
    assert [slug for slug, _p in G.failing(roster, store)] == ["delta"]
    assert G.run_check(roster, path) == 1


def test_orphans_are_pruned(small):
    roster, path = small
    path.write_text(json.dumps({"gone-spot": {"description": "x", "signature": "v3:x"}}))
    assert G.orphans(roster, {"gone-spot": {}, "closed": {}}) == ["gone-spot"]   # 'closed' is listed
    G.run_write(roster, path, "2026-12-10")
    assert "gone-spot" not in json.loads(path.read_text())
