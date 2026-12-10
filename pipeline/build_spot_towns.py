"""Write pipeline/data/spot_towns.json: each active spot's town, for its description.

    python -m pipeline.build_spot_towns                      # rewrite the file
    python -m pipeline.build_spot_towns --check              # exit 1 if it differs
    python -m pipeline.build_spot_towns --census GAZ.txt     # also rebuild census_places.json

THE SOURCES.
  * GeoNames' populated places of 1,000 people or more, through the reverse_geocoder package
    (pipeline/requirements.txt), offline: the nearest place to the spot's coordinates.
  * The US Census Bureau's 2024 Gazetteer of places (incorporated places and census-designated
    places), plus, in New England only, its county subdivisions that are towns or cities with a
    government of their own (Rye, Scarborough, Eastham: there the town is the local government and
    the places list does not hold it). Cut to the places near our spots and committed as
    pipeline/data/census_places.json (--census and --cousubs rebuild it from the national files).

THE RULES (Lukas, 2026-12-10), in order:
  1. The spot's own name holds a Census place of its state, one that is near the spot (Oak Island
     Pier, Rehoboth Beach): that is the spot's place. The name already says it, so the description
     names no other town (GeoNames gave Oak Island Pier "Long Beach", a town merged into Oak Island
     in 1999).
  2. Otherwise GeoNames' nearest place, within TOWN_MAX_KM, when it is a current Census place of the
     spot's state near the spot: the description says "near <town>".
  3. Otherwise no town: the description names the state only. GeoNames' nearest place can be the
     wrong one (Point Arena's is Sea Ranch, 30 km away) or no longer a place of its own.

Committed, so the pipeline and CI read files and never call GeoNames or the Census (a description's
facts must be the same on every machine: pipeline/descriptions.py).
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
import unicodedata
from pathlib import Path

from .descriptions import _km, _slug, display_name

TOWN_MAX_KM = 5.0
CENSUS_NEAR_KM = 25.0      # a Census place of the same name counts when its centre is this close
NAME_PLACE_PAD_KM = 10.0   # a place in the name counts within its own radius plus this
CENSUS_KEEP_KM = 40.0      # census_places.json keeps the places this close to some spot
OUT = Path(__file__).resolve().parent / "data" / "spot_towns.json"
CENSUS = Path(__file__).resolve().parent / "data" / "census_places.json"
SOURCE = "GeoNames populated places of 1,000 or more (reverse_geocoder 1.5.1, offline)"
CENSUS_SOURCE = ("US Census Bureau, 2024 Gazetteer Files: places (incorporated places and CDPs), "
                 "and New England's town and city county subdivisions")

STATES = {"AL": "Alabama", "CA": "California", "CT": "Connecticut", "DE": "Delaware",
          "FL": "Florida", "GA": "Georgia", "HI": "Hawaii", "LA": "Louisiana", "MA": "Massachusetts",
          "MD": "Maryland", "ME": "Maine", "MS": "Mississippi", "NC": "North Carolina",
          "NH": "New Hampshire", "NJ": "New Jersey", "NY": "New York", "OR": "Oregon",
          "PR": "Puerto Rico", "RI": "Rhode Island", "SC": "South Carolina", "TX": "Texas",
          "VA": "Virginia", "WA": "Washington"}
_LSAD = re.compile(r"\s+(?:city and borough|zona urbana|comunidad|city|town|township|village|borough|"
                   r"CDP|municipality|plantation|corporation|(?:consolidated|metropolitan|metro|unified) "
                   r"government)(?:\s*\(balance\))?$")


def norm(name):
    """Lower case, no accents, okina or apostrophes, 'St.' as 'saint', single spaces."""
    t = unicodedata.normalize("NFKD", name or "")
    t = "".join(c for c in t if not unicodedata.combining(c))
    t = re.sub(r"[ʻ'’`]", "", t).lower()
    t = re.sub(r"\bst\.?\s", "saint ", t)
    t = re.sub(r"\bft\.?\s", "fort ", t)
    return " ".join(re.sub(r"[^a-z0-9]+", " ", t).split())


def _active(roster):
    return [s for s in roster if s.get("is_valid_surf_spot") is not False
            and s.get("lat") is not None and s.get("lng") is not None and s.get("name")]


NEW_ENGLAND = ("CT", "MA", "ME", "NH", "RI")
_TOWN_GOVT = re.compile(r"\s(?:town|city|Town city)$")


def _rows(path):
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    head = [h.strip() for h in lines[0].split("\t")]
    for line in lines[1:]:
        yield dict(zip(head, (c.strip() for c in line.split("\t"))))


def census_from_gazetteer(path, roster, cousubs=None):
    """{"_comment": [...], "places": [[name, state, lat, lng, radius_km], ...]} from the national
    Gazetteer place file (and, for New England, the county subdivision file): the places of our
    states within CENSUS_KEEP_KM of some active spot, the legal description ('town', 'CDP', 'zona
    urbana') cut off the name."""
    spots = _active(roster)
    places = []
    rows = list(_rows(path))
    if cousubs:
        rows += [r for r in _rows(cousubs) if r.get("USPS") in NEW_ENGLAND
                 and r.get("FUNCSTAT") in ("A", "F") and _TOWN_GOVT.search(r.get("NAME", ""))]
    for row in rows:
        state = STATES.get(row.get("USPS"))
        if not state:
            continue
        lat, lng = float(row["INTPTLAT"]), float(row["INTPTLONG"])
        if not any(_km(lat, lng, float(s["lat"]), float(s["lng"])) <= CENSUS_KEEP_KM
                   for s in spots if s.get("region_hint") == state):
            continue
        name = re.sub(r"\sTown$", "", _LSAD.sub("", row["NAME"]))
        radius = math.sqrt(float(row["ALAND"]) / math.pi) / 1000
        places.append([name, state, round(lat, 5), round(lng, 5), round(radius, 2)])
    places = sorted({tuple(p) for p in places}, key=lambda p: (p[1], p[0], p[2]))
    return {"_comment": [f"Source: {CENSUS_SOURCE}.", "Places of our states within "
                         f"{CENSUS_KEEP_KM:g} km of an active spot: [name, state, lat, lng, "
                         "radius_km of its land area]. Built by pipeline/build_spot_towns.py --census --cousubs."],
            "places": [list(p) for p in places]}


def _variants(name):
    """The names a Census place goes by: 'Urban Honolulu' is also 'Honolulu', and 'San Buenaventura
    (Ventura)' is both."""
    out = {norm(name)}
    alias = re.match(r"(.+?)\s*\((.+)\)$", name)     # "San Buenaventura (Ventura)"
    if alias:
        out = {norm(alias.group(1)), norm(alias.group(2))}
    if name.startswith("Urban "):
        out.add(norm(name[len("Urban "):]))
    return out


def build(roster, census):
    import reverse_geocoder as rg
    spots = _active(roster)
    by_state = {}
    for name, state, lat, lng, radius in census["places"]:
        by_state.setdefault(state, []).append((name, lat, lng, radius))
    found = rg.search([(float(s["lat"]), float(s["lng"])) for s in spots], mode=1, verbose=False)
    out = {}
    for s, g in zip(spots, found):
        lat, lng, state = float(s["lat"]), float(s["lng"]), s.get("region_hint")
        km = _km(lat, lng, float(g["lat"]), float(g["lon"]))
        shown = " " + norm(display_name(s["name"], state)) + " "
        near = [(n, _km(lat, lng, la, lo), r) for n, la, lo, r in by_state.get(state, [])]
        in_name = sorted((n for n, d, r in near if d <= r + NAME_PLACE_PAD_KM
                          and any(f" {v} " in shown for v in _variants(n))), key=len, reverse=True)
        census_ok = any(norm(g["name"]) in _variants(n) for n, d, _r in near if d <= CENSUS_NEAR_KM)
        if census_ok and not in_name and f" {norm(g['name'])} " in shown:
            in_name = [g["name"]]                   # GeoNames' place, a Census place, is in the name
        if in_name:
            place, why = None, "the name holds a Census place"
        elif km > TOWN_MAX_KM:
            place, why = None, f"GeoNames' nearest place is over {TOWN_MAX_KM:g} km away"
        elif not census_ok:
            place, why = None, "GeoNames' nearest place is not a current Census place near the spot"
        else:
            place, why = g["name"], "GeoNames' nearest place, a Census place"
        out[_slug(s["name"])] = {"place": place, "name_place": in_name[0] if in_name else None,
                                 "geonames": g["name"], "km": round(km, 1), "why": why}
    return {"_comment": [
        "Each active spot's town for its description (pipeline/build_spot_towns.py; do not hand-edit).",
        "place: the town the description names, or null. name_place: the Census place the spot's",
        "own name holds. geonames/km: GeoNames' nearest place and how far.",
        f"Sources: {SOURCE}; {CENSUS_SOURCE}."],
        "spots": dict(sorted(out.items()))}


def render(doc):
    return json.dumps(doc, indent=1, ensure_ascii=False) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--census", type=Path, help="the national Gazetteer place file, to rebuild "
                    "census_places.json from")
    ap.add_argument("--cousubs", type=Path, help="the national Gazetteer county subdivision file "
                    "(New England's towns), with --census")
    a = ap.parse_args(argv)
    from .config import DEFAULT_ENRICHED_OUTPUT
    roster = json.loads(Path(DEFAULT_ENRICHED_OUTPUT).read_text(encoding="utf-8"))
    if a.census:
        CENSUS.write_text(render(census_from_gazetteer(a.census, roster, a.cousubs)), encoding="utf-8")
    census = json.loads(CENSUS.read_text(encoding="utf-8"))
    text = render(build(roster, census))
    if a.check:
        same = OUT.exists() and OUT.read_text(encoding="utf-8") == text
        print("spot_towns.json is up to date" if same else "spot_towns.json differs: rerun the script")
        return 0 if same else 1
    OUT.write_text(text, encoding="utf-8")
    d = json.loads(text)["spots"]
    print(f"wrote {len(d)} spots, {sum(1 for v in d.values() if v['place'])} with a town, "
          f"{sum(1 for v in d.values() if v['name_place'])} whose name holds one, to {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
