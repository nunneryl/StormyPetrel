"""The swell-window holds (pipeline/data/spot_swell_window_holds.json).

THE SE FLORIDA HOLD.

The R1–R3 island rules judge the Bimini group on its own run instead of borrowing Cuba's,
which on the land data alone opens or reshuffles the south-east gap at SE Florida spots. The
Great Bahama Bank's shallow water shelters them more than its islands do, so they keep the
windows they had: ten from Hillsboro Beach to Hobe Beach (2026-10-19), and eleven more from
South Beach Miami to Bathtub Beach after full run 24 (2026-10-20). Every expected value is
transcribed from main's spots_enriched.json at 7839cc0, not read back from the loader.

THE HAND-SET WINDOWS (2026-11-17). Four spots where the straight-ray cast cannot see swell that
wraps around a headland or coast (sw1-raycast run 80) carry windows from cited surf guides, held
so a full run cannot overwrite them: Kanaha Beach and Hoʻokipa NW to E (315-90), Lovers Point
and Monterey Beach W to N (270-0), each with no pad (span = width). The values are written here
by hand from the guides' compass points, not read back from the loader.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from pipeline import enrich as E
from pipeline.config import DEFAULT_ENRICHED_OUTPUT, SPOT_SWELL_WINDOW_HOLDS_FILE
from pipeline.enrichment.swell_window_holds import apply_hold, load_holds, slug
from pipeline.sw1_raycast import _apply_raycast_result


def _arcs(*triples):
    return [{"min": lo, "max": hi, "span": sp} for lo, hi, sp in triples]


HELD = {
    "hillsboro-beach": ("Hillsboro Beach", _arcs((17, 127, 114), (145, 175, 34)), 96),
    "hillsboro-inlet": ("Hillsboro Inlet", _arcs((21, 119, 102), (141, 179, 42)), 96),
    "deerfield-beach-pier": ("Deerfield Beach Pier", _arcs((17, 127, 114), (145, 175, 34)), 96),
    "pompano-beach-pier": ("Pompano Beach Pier", _arcs((25, 123, 102), (145, 175, 34)), 96),
    "dania-beach-pier": ("Dania Beach Pier", _arcs((13, 123, 114), (141, 175, 38)), 92),
    "delray-beach": ("Delray Beach", _arcs((17, 127, 114), (153, 179, 30)), 96),
    "lake-worth-pier": ("Lake Worth Pier", _arcs((9, 131, 126), (157, 175, 22)), 88),
    "boynton-beach-inlet": ("Boynton Beach Inlet", _arcs((21, 111, 94), (153, 179, 30)), 92),
    "jupiter-inlet": ("Jupiter Inlet", _arcs((145, 159, 18), (353, 111, 122)), 72),
    "hobe-beach": ("Hobe Beach", _arcs((121, 155, 38), (349, 103, 118)), 72),
    # added after full run 24
    # the window as on main 7839cc0; the optimal revised from 80 (3 degrees into the Bahamas gap)
    # to the guides' NE, 45, on 2026-11-29 (test_best_inside_window.py)
    "south-beach-miami": ("South Beach Miami", _arcs((17, 75, 62), (141, 183, 46)), 45),
    "haulover-inlet": ("Haulover Inlet", _arcs((13, 79, 70), (137, 167, 34)), 80),
    "sunny-isles": ("Sunny Isles", _arcs((13, 171, 162)), 92),
    "spoils": ("Spoils", _arcs((13, 83, 74)), 40.0),
    "fort-lauderdale-beach": ("Fort Lauderdale Beach", _arcs((17, 87, 74), (145, 175, 34)), 84),
    "commercial-pier": ("Commercial Pier", _arcs((17, 87, 74), (145, 175, 34)), 84),
    "boca-raton-inlet": ("Boca Raton Inlet", _arcs((13, 91, 82), (145, 179, 38)), 84),
    "palmetto-pavilion": ("Palmetto Pavilion", _arcs((13, 91, 82), (149, 179, 34)), 84),
    "palm-beach": ("Palm Beach", _arcs((9, 107, 102), (153, 175, 26)), 80),
    "ocean-reef-park": ("Ocean Reef Park", _arcs((5, 111, 110), (157, 171, 18)), 80),
    "bathtub-beach": ("Bathtub Beach", _arcs((349, 155, 170)), 72),
}

HAND_SET = {
    "kanaha-beach": ("Kanaha Beach", _arcs((315, 90, 135)), 4),
    "ho-okipa": ("Hoʻokipa", _arcs((315, 90, 135)), 0),
    "lovers-point": ("Lovers Point", _arcs((270, 0, 90)), 315),
    "monterey-beach": ("Monterey Beach", _arcs((270, 0, 90)), 315),
    # 2026-11-29: guides put Rincon's best at W-WNW (socalforecast 260-280); the cast's south arc
    # is kept by its true edges (cast 145-192 pad 2 = 143-194) and the west arc widened to NW.
    "rincon": ("Rincon", _arcs((143, 194, 51), (228, 315, 87)), 275),
    # The other 17 Santa Barbara Channel and Ventura spots the review found pointing into the south
    # opening (docs/swell_window_review_sb_ventura.md): cast arcs by their true edges (each pad 2),
    # the island gaps unchanged, only the west arc extended; the best moved to the guides' W/WNW.
    "el-capitan-state-beach": ("El Capitan State Beach", _arcs((119, 138, 19), (162, 178, 16), (198, 300, 102)), 270),
    "refugio-state-beach": ("Refugio State Beach", _arcs((119, 138, 19), (158, 178, 20), (198, 295, 97)), 260),
    "devereux": ("Devereux", _arcs((123, 146, 23), (178, 194, 16), (214, 295, 81)), 265),
    "campus-point-ucsb": ("Campus Point UCSB", _arcs((123, 154, 31), (182, 198, 16), (218, 295, 77)), 265),
    "mesa-lane": ("Mesa Lane", _arcs((127, 162, 35), (198, 280, 82)), 250),
    "leadbetter-beach": ("Leadbetter Beach", _arcs((127, 166, 39), (202, 290, 88)), 265),
    "sandspit": ("Sandspit", _arcs((127, 166, 39), (202, 290, 88)), 265),
    "hammonds": ("Hammonds", _arcs((131, 174, 43), (206, 290, 84)), 265),
    "miramar": ("Miramar", _arcs((135, 174, 39), (206, 280, 74)), 260),
    "carpinteria-state-beach": ("Carpinteria State Beach", _arcs((139, 186, 47), (222, 295, 73)), 265),
    "mussel-shoals": ("Mussel Shoals", _arcs((143, 198, 55), (230, 300, 70)), 280),
    "pitas-point": ("Pitas Point", _arcs((147, 210, 63), (238, 300, 62)), 280),
    "mondos": ("Mondos", _arcs((147, 210, 63), (238, 295, 57)), 270),
    "ventura-point": ("Ventura Point", _arcs((155, 226, 71), (246, 300, 54)), 275),
    "c-street-ventura": ("C Street Ventura", _arcs((163, 226, 63), (246, 300, 54)), 275),
    "silver-strand": ("Silver Strand", _arcs((131, 250, 119), (258, 300, 42)), 280),
    "port-hueneme": ("Port Hueneme", _arcs((131, 300, 169)), 280),
    # California wrap spots (docs/swell_window_review_california.md): the cast arc by its true
    # edges (pad 2), the south edge unchanged, the W/NW side extended where swell wraps round the
    # headland; the best moved where the guides disagree, kept where they agree.
    "steamer-lane": ("Steamer Lane", _arcs((179, 315, 136)), 270),
    "cowell-s-beach-children-s-surfing-area": ("Cowell's Beach Children's Surfing Area", _arcs((179, 315, 136)), 270),
    "mitchell-s-cove": ("Mitchell's Cove", _arcs((179, 335, 156)), 290),
    "natural-bridges": ("Natural Bridges", _arcs((175, 345, 170)), 315),
    "pleasure-point": ("Pleasure Point", _arcs((187, 315, 128)), 224),
    "sewer-peak": ("Sewer Peak", _arcs((187, 315, 128)), 224),
    "first-peak": ("First Peak", _arcs((187, 315, 128)), 220),
    "second-peak": ("Second Peak", _arcs((187, 315, 128)), 220),
    "38th-avenue": ("38th Avenue", _arcs((187, 315, 128)), 220),
    "the-hook": ("The Hook", _arcs((187, 315, 128)), 220),
    "moss-landing": ("Moss Landing", _arcs((219, 335, 116)), 290),
    "morro-rock": ("Morro Rock", _arcs((199, 330, 131)), 290),   # softened from 315, 2026-11-30
    "pismo-beach-pier": ("Pismo Beach Pier", _arcs((191, 315, 124)), 232),
    "el-porto": ("El Porto", _arcs((187, 310, 123)), 265),   # softened from 290, 2026-11-30
    # 2026-12-14 (the yardstick's setup list): the cast's open bearings 178-220 by their true
    # edges, Bodega Rock no longer read as the spot's own coast, extended to NW where swell wraps
    # round Bodega Head (surfnerd "S-WSW-NW"); the best SW (surf-forecast "from the southwest").
    "doran-beach": ("Doran Beach", _arcs((176, 315, 139)), 225),
    # 2026-12-14 (the island rule, R0): the cast splits it behind Prouts Neck, the mainland headland
    # 1-2 km south-east; both guides say east to south, best south-east.
    "pine-point-beach": ("Pine Point Beach", _arcs((90, 180, 90)), 135),
}

# What R1–R3 would give Hillsboro Beach on run 18's rays: the south-east gap open.
OPENED = _arcs((17, 175, 162))


def test_the_fifty_nine_held_spots_and_their_windows():
    holds = load_holds()
    assert len(holds) == 59
    assert {k: (v["name"], v["swell_window_arcs"], v["optimal_swell_dir"]) for k, v in holds.items()} \
        == {**HELD, **HAND_SET}


def test_every_hand_set_window_cites_its_guides():
    holds = load_holds()
    for key in HAND_SET:
        src = holds[key]["source"]
        guides = [d for d in ("surfnerd.com", "surf-forecast.com", "thesurfatlas.com", "socalforecast",
                              "wikipedia.org", "santabarbaraca.com", "venturacountycoast.com",
                              "worldbeachguide.com", "americansurfmagazine.com", "quiversurf.app",
                              "mustangnews.net", "easyreadernews.com") if d in src]
        assert src.startswith(("Hand-set 2026-11-", "Hand-set 2026-12-")) and len(guides) >= 2, (key, guides)
    assert "PROXY" in holds["monterey-beach"]["source"]
    assert "Del Monte Beach" in holds["monterey-beach"]["source"]
    # the SE Florida entries are copies; South Beach Miami cites the guides for its revised optimal
    assert all("source" not in holds[k] for k in HELD if k != "south-beach-miami")
    src = holds["south-beach-miami"]["source"]
    assert "surf-forecast.com" in src and "surfnerd.com" in src and "2026-11-29" in src


def test_a_hand_set_window_is_the_roster_s_window():
    roster = {slug(s["name"]): s for s in json.loads(Path(DEFAULT_ENRICHED_OUTPUT).read_text())}
    for key, (name, arcs, optimal) in HAND_SET.items():
        s = roster[key]
        assert (s["name"], s["swell_window_arcs"], s["optimal_swell_dir"]) == (name, arcs, optimal), key


def test_the_hand_set_arcs_have_no_pad():
    from pipeline.interpret import arc_pad_deg
    for _name, arcs, _opt in HAND_SET.values():
        assert [arc_pad_deg(a) for a in arcs] == [0.0] * len(arcs)


def test_the_hold_is_main_s_window_today():
    """The hold changes nothing on the day it is set: each entry is the roster's window."""
    roster = {slug(s["name"]): s for s in json.loads(Path(DEFAULT_ENRICHED_OUTPUT).read_text())}
    for key, (name, arcs, optimal) in HELD.items():
        s = roster[key]
        assert (s["name"], s["swell_window_arcs"], s["optimal_swell_dir"]) == (name, arcs, optimal), key


def test_the_note_says_why():
    doc = json.loads(SPOT_SWELL_WINDOW_HOLDS_FILE.read_text())
    assert "Great Bahama Bank" in doc["_comment"] and "TO RELEASE A SPOT" in doc["_comment"]
    assert doc["note"] == ("SE Florida, South Beach Miami to Bathtub Beach: the Great Bahama "
                           "Bank's shallow water shelters more than the land data shows. Kanaha "
                           "Beach, Hoʻokipa, Lovers Point and Monterey Beach: hand-set windows "
                           "from cited guides (2026-11-17). Rincon and 17 Santa Barbara Channel "
                           "and Ventura spots: hand-set windows and optimals from cited guides "
                           "(2026-11-29). South Beach Miami's optimal: revised to 45 from cited "
                           "guides (2026-11-29), its window unchanged. Thirteen California wrap "
                           "spots (Santa Cruz, Moss Landing, Morro Rock, Pismo) and El Porto: "
                           "hand-set windows and optimals from cited guides (2026-11-29). Doran Beach: "
                           "hand-set window, optimal and facing from cited guides (2026-12-14). Pine "
                           "Point Beach: hand-set window and optimal from cited guides (2026-12-14).")
    assert "Eleven more were held on 2026-10-20 after full run 24" in doc["_comment"]
    assert "HAND-SET from cited surf guides" in doc["_comment"]
    assert "copied verbatim, not authored" in doc["_comment"]


def test_a_full_raycast_does_not_write_a_held_spot():
    spot = {"name": "Hillsboro Beach", "swell_window_source": "nwps",
            "swell_window_arcs": _arcs((17, 127, 114), (145, 175, 34)), "optimal_swell_dir": 96}
    r = {"swell_window_arcs": OPENED, "optimal_swell_dir": 96, "swell_window_source": "raycast"}
    assert _apply_raycast_result(spot, r, load_holds()) == "held"
    assert spot["swell_window_arcs"] == _arcs((17, 127, 114), (145, 175, 34))
    assert (spot["optimal_swell_dir"], spot["swell_window_source"]) == (96, "nwps")


def test_a_full_raycast_still_writes_a_spot_not_held():
    # Bolinas: not held (Steamer Lane served here until its window was hand-set on 2026-11-29)
    spot = {"name": "Bolinas", "swell_window_source": "nwps",
            "swell_window_arcs": _arcs((181, 251, 74)), "optimal_swell_dir": 244}
    r = {"swell_window_arcs": _arcs((175, 255, 84)), "optimal_swell_dir": 230}
    assert _apply_raycast_result(spot, r, load_holds()) == "raycast"
    assert (spot["swell_window_arcs"], spot["optimal_swell_dir"]) == (_arcs((175, 255, 84)), 230)


def test_enrich_keeps_a_held_spot_over_carried_forward_arcs():
    """Algo 2a: enrich --skip-raycast carries the review branch's arcs forward; a held spot
    takes the hold instead."""
    spot = {"name": "Jupiter Inlet", "lat": 26.9437, "lng": -80.0712, "orientation_deg": 75.0,
            "swell_window_source": "nwps", "swell_window_arcs": OPENED, "optimal_swell_dir": 80}
    prior = {"Jupiter Inlet": {"swell_window_arcs": OPENED, "optimal_swell_dir": 80,
                               "swell_window_source": "nwps", "swell_window_confidence": 0.5}}
    out = E._enrich_one(spot, skip_raycast=True, prior_arcs=prior)
    assert out["swell_window_arcs"] == _arcs((145, 159, 18), (353, 111, 122))
    assert out["optimal_swell_dir"] == 72


def test_the_hold_returns_a_copy():
    holds = load_holds()
    spot = {"name": "Hobe Beach"}
    assert apply_hold(spot, holds)
    spot["swell_window_arcs"][0]["min"] = 0
    assert holds["hobe-beach"]["swell_window_arcs"][0]["min"] == 121


def test_no_file_is_no_holds(tmp_path):
    assert load_holds(tmp_path / "absent.json") == {}


def test_a_file_that_cannot_be_read_stops_the_run(tmp_path):
    bad = tmp_path / "holds.json"
    bad.write_text("{not json")
    with pytest.raises(ValueError, match="cannot be applied"):
        load_holds(bad)
    bad.write_text(json.dumps({"holds": {"x": {"optimal_swell_dir": 90}}}))
    with pytest.raises(ValueError, match="'x'"):
        load_holds(bad)
    bad.write_text(json.dumps({"holds": {"x": {"swell_window_arcs": _arcs((1, 9, 12))}}}))
    with pytest.raises(ValueError, match="'x'"):
        load_holds(bad)


def test_spoils_keeps_its_hand_set_optimal_through_enrich():
    """Spoils is held AND has an optimal override (spot_swell_windows.json, 40). Algo 2a writes
    the held [13-83] and 40; Algo 2d writes 40 and prunes arcs further than 90° from it:
    [13-83] reaches 13 - 2 (pad) = 11°, 29° from 40, so it is kept. Carried forward here are
    run 24's arcs for Spoils, [13-72, 92-175]."""
    spot = {"name": "Spoils", "lat": 26.0956, "lng": -80.1, "orientation_deg": 95.0,
            "swell_window_source": "nwps", "swell_window_arcs": _arcs((13, 72, 63), (92, 175, 87)),
            "optimal_swell_dir": 40.0}
    prior = {"Spoils": {"swell_window_arcs": _arcs((13, 72, 63), (92, 175, 87)),
                        "optimal_swell_dir": 40.0, "swell_window_source": "nwps",
                        "swell_window_confidence": 0.5}}
    out = E._enrich_one(spot, skip_raycast=True, prior_arcs=prior)
    assert (out["swell_window_arcs"], out["optimal_swell_dir"]) == (_arcs((13, 83, 74)), 40.0)
