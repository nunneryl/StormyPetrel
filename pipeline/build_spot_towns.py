"""Write pipeline/data/spot_towns.json: each active spot's nearest town, for its description.

    python -m pipeline.build_spot_towns           # rewrite the file
    python -m pipeline.build_spot_towns --check   # exit 1 if it differs from what the roster gives

THE SOURCE. GeoNames' populated places of 1,000 people or more, through the reverse_geocoder package
(already in pipeline/requirements.txt), offline: the nearest place to the spot's coordinates.

THE RULE. A place is used only within TOWN_MAX_KM of the spot, and a description says "near <place>",
which is true at that distance. Farther than that, no town: GeoNames' nearest place can be the wrong
one (Point Arena's is Sea Ranch, 30 km away in the next county), so the description names the state
only. The place's county is never used: it is the place's county, not necessarily the spot's.

Committed, so the pipeline and CI read a file and never call GeoNames (a description's facts must be
the same on every machine: pipeline/descriptions.py).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .descriptions import _km, _slug

TOWN_MAX_KM = 5.0
OUT = Path(__file__).resolve().parent / "data" / "spot_towns.json"
SOURCE = "GeoNames populated places of 1,000 or more (reverse_geocoder 1.5.1, offline)"


def build(roster: list[dict]) -> dict:
    import reverse_geocoder as rg
    spots = [s for s in roster if s.get("is_valid_surf_spot") is not False
             and s.get("lat") is not None and s.get("lng") is not None]
    places = rg.search([(float(s["lat"]), float(s["lng"])) for s in spots], mode=1, verbose=False)
    out = {}
    for s, p in zip(spots, places):
        km = _km(float(s["lat"]), float(s["lng"]), float(p["lat"]), float(p["lon"]))
        out[_slug(s["name"])] = {"place": p["name"] if km <= TOWN_MAX_KM else None,
                                 "nearest": p["name"], "km": round(km, 1)}
    return {"_comment": [
        "Each active spot's town for its description: GeoNames' nearest populated place of 1,000",
        f"or more, used only within {TOWN_MAX_KM:g} km (place: null beyond). Built by",
        "pipeline/build_spot_towns.py; do not hand-edit.", f"Source: {SOURCE}."],
        "spots": dict(sorted(out.items()))}


def render(doc: dict) -> str:
    return json.dumps(doc, indent=1, ensure_ascii=False) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    from .config import DEFAULT_ENRICHED_OUTPUT
    text = render(build(json.loads(Path(DEFAULT_ENRICHED_OUTPUT).read_text(encoding="utf-8"))))
    if a.check:
        same = OUT.exists() and OUT.read_text(encoding="utf-8") == text
        print("spot_towns.json is up to date" if same else "spot_towns.json differs: rerun the script")
        return 0 if same else 1
    OUT.write_text(text, encoding="utf-8")
    d = json.loads(text)["spots"]
    print(f"wrote {len(d)} spots, {sum(1 for v in d.values() if v['place'])} with a town, to {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
