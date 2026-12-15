"""Build pipeline/data/video_areas.json: the swell video's coastal areas (`area=`), each roughly a
county's worth of coast, from our spots and the US Census Bureau's county lines.

    python3 scripts/build_video_areas.py [--counties PATH/cb_2023_us_county_500k.shp]

SOURCE. US Census Bureau cartographic boundary file, counties, 2023, 1:500,000
(https://www2.census.gov/geo/tiger/GENZ2023/shp/cb_2023_us_county_500k.zip). Each rated spot goes
to the county that contains it, or the nearest one when its pin sits just offshore (none is more
than 3 km out).

THE AREAS (AREAS below). One county, or neighbouring counties that each hold only a few spots,
or a county split where its coast runs long and breaks naturally: Ocean County, NJ at Barnegat
Inlet; Suffolk County, NY between Fire Island and the Hamptons (72.6 W); Dare County, NC at
35.7 N, between Pea Island and Rodanthe. Names are the county's or the plain place name. An area
needs three rated spots or more; the few spots left in counties too thin to make one are listed
in the file ("not_in_an_area"), and a video can still be made for their state or region. Most
areas cover 15-80 km of coast; a few thin stretches run longer (Humboldt and Del Norte, the south
Oregon coast), because their counties hold one or two spots each.

THE LABELS. Each area also names 3 or 4 of its best-known breaks ("labels"), shown on its map
for the whole map scene: AREA_LABELS, picked by hand, or with --impressions FILE (a Search Console
"Pages" export) the area's most-searched spot pages. "labels_basis" says which.

The file lists each area's spots by slug, so the video needs no county data at run time. Re-run
when spots are added (test_swell_video checks that every area's spots are rated roster spots and
that no spot is in two areas).
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from pipeline.swell_video import AREA_FILE, _slug  # noqa: E402

DEFAULT_COUNTIES = REPO / "pipeline" / "geodata" / "cb_2023_us_county_500k.shp"
SOURCE = ("US Census Bureau cartographic boundary file, counties, 2023, 1:500,000 "
          "(cb_2023_us_county_500k)")

# (slug, name, state, [counties], split rule or None, split note)
NORTH_OF_BARNEGAT = (lambda s: s["lat"] >= 39.8, "north of Barnegat Inlet (39.8 N)")
SOUTH_OF_BARNEGAT = (lambda s: s["lat"] < 39.8, "south of Barnegat Inlet (39.8 N)")
WEST_SUFFOLK = (lambda s: s["lng"] < -72.6, "west of Shinnecock Bay (72.6 W)")
EAST_SUFFOLK = (lambda s: s["lng"] >= -72.6, "east of 72.6 W, from Shinnecock Bay")
NORTH_DARE = (lambda s: s["lat"] >= 35.7, "north of 35.7 N (Pea Island and north)")
SOUTH_DARE = (lambda s: s["lat"] < 35.7, "south of 35.7 N (Hatteras Island)")

AREAS = [
    # New Jersey
    ("monmouth-county", "Monmouth County", "New Jersey", ["Monmouth County"], None),
    ("ocean-county-north", "Ocean County North", "New Jersey", ["Ocean County"], NORTH_OF_BARNEGAT),
    ("long-beach-island", "Long Beach Island", "New Jersey", ["Ocean County"], SOUTH_OF_BARNEGAT),
    ("atlantic-county", "Atlantic County", "New Jersey", ["Atlantic County"], None),
    ("cape-may-county", "Cape May County", "New Jersey", ["Cape May County"], None),
    # New York
    ("western-long-island", "Western Long Island", "New York", ["Queens County", "Nassau County"], None),
    ("fire-island", "Fire Island and the South Shore", "New York", ["Suffolk County"], WEST_SUFFOLK),
    ("hamptons-and-montauk", "The Hamptons and Montauk", "New York", ["Suffolk County"], EAST_SUFFOLK),
    # New England
    ("york-county", "York County", "Maine", ["York County"], None),
    ("cumberland-and-sagadahoc", "Cumberland and Sagadahoc", "Maine",
     ["Cumberland County", "Sagadahoc County"], None),
    ("rockingham-county", "Rockingham County", "New Hampshire", ["Rockingham County"], None),
    ("essex-county", "Essex County", "Massachusetts", ["Essex County"], None),
    ("boston-and-plymouth", "Boston and Plymouth County", "Massachusetts",
     ["Suffolk County", "Plymouth County"], None),
    ("cape-cod", "Cape Cod", "Massachusetts", ["Barnstable County"], None),
    ("marthas-vineyard", "Martha's Vineyard", "Massachusetts", ["Dukes County"], None),
    ("nantucket", "Nantucket", "Massachusetts", ["Nantucket County"], None),
    ("washington-county-ri", "Washington County", "Rhode Island", ["Washington County"], None),
    ("newport-county", "Newport County", "Rhode Island", ["Newport County"], None),
    # Mid-Atlantic
    ("sussex-county", "Sussex County", "Delaware", ["Sussex County"], None),
    ("ocean-city-md", "Ocean City and Assateague", "Maryland", ["Worcester County"], None),
    ("virginia-beach", "Virginia Beach", "Virginia", ["Virginia Beach city"], None),
    # North Carolina
    ("northern-outer-banks", "Northern Outer Banks", "North Carolina",
     ["Dare County", "Currituck County"], NORTH_DARE),
    ("hatteras-and-ocracoke", "Hatteras Island and Ocracoke", "North Carolina",
     ["Dare County", "Hyde County"], SOUTH_DARE),
    ("carteret-and-onslow", "Carteret and Onslow", "North Carolina",
     ["Carteret County", "Onslow County"], None),
    ("wilmington-and-topsail", "Wilmington and Topsail", "North Carolina",
     ["Pender County", "New Hanover County"], None),
    ("brunswick-county", "Brunswick County", "North Carolina", ["Brunswick County"], None),
    # South Carolina and Georgia
    ("grand-strand", "Grand Strand", "South Carolina", ["Horry County", "Georgetown County"], None),
    ("charleston-county", "Charleston County", "South Carolina", ["Charleston County"], None),
    ("beaufort-and-edisto", "Beaufort and Edisto", "South Carolina",
     ["Beaufort County", "Colleton County"], None),
    ("glynn-county", "Glynn County", "Georgia", ["Glynn County"], None),
    # Florida, Atlantic
    ("northeast-florida", "Northeast Florida", "Florida",
     ["Nassau County", "Duval County", "St. Johns County"], None),
    ("flagler-and-volusia", "Flagler and Volusia", "Florida", ["Flagler County", "Volusia County"], None),
    ("brevard-county", "Brevard County", "Florida", ["Brevard County"], None),
    ("treasure-coast", "Treasure Coast", "Florida",
     ["Indian River County", "St. Lucie County", "Martin County"], None),
    ("palm-beach-county", "Palm Beach County", "Florida", ["Palm Beach County"], None),
    ("broward-and-miami-dade", "Broward and Miami-Dade", "Florida",
     ["Broward County", "Miami-Dade County"], None),
    # Florida, Gulf
    ("pinellas-county", "Pinellas County", "Florida", ["Pinellas County"], None),
    ("manatee-and-sarasota", "Manatee and Sarasota", "Florida", ["Manatee County", "Sarasota County"], None),
    ("pensacola-to-destin", "Pensacola to Destin", "Florida",
     ["Escambia County", "Santa Rosa County", "Okaloosa County"], None),
    ("bay-and-gulf-counties", "Bay and Gulf Counties", "Florida", ["Bay County", "Gulf County"], None),
    # Texas
    ("galveston", "Galveston", "Texas", ["Galveston County", "Brazoria County"], None),
    ("corpus-christi", "Corpus Christi and Port Aransas", "Texas", ["Nueces County"], None),
    # California
    ("humboldt-and-del-norte", "Humboldt and Del Norte", "California",
     ["Humboldt County", "Del Norte County"], None),
    ("mendocino-county", "Mendocino County", "California", ["Mendocino County"], None),
    ("sonoma-and-marin", "Sonoma and Marin", "California", ["Sonoma County", "Marin County"], None),
    ("san-francisco-and-san-mateo", "San Francisco and San Mateo", "California",
     ["San Francisco County", "San Mateo County"], None),
    ("santa-cruz-county", "Santa Cruz County", "California", ["Santa Cruz County"], None),
    ("monterey-county", "Monterey County", "California", ["Monterey County"], None),
    ("san-luis-obispo-county", "San Luis Obispo County", "California", ["San Luis Obispo County"], None),
    ("santa-barbara-county", "Santa Barbara County", "California", ["Santa Barbara County"], None),
    ("ventura-county", "Ventura County", "California", ["Ventura County"], None),
    ("los-angeles-county", "Los Angeles County", "California", ["Los Angeles County"], None),
    ("orange-county", "Orange County", "California", ["Orange County"], None),
    ("san-diego-county", "San Diego County", "California", ["San Diego County"], None),
    # Oregon and Washington
    ("north-oregon-coast", "North Oregon Coast", "Oregon", ["Clatsop County", "Tillamook County"], None),
    ("central-oregon-coast", "Central Oregon Coast", "Oregon", ["Lincoln County", "Lane County"], None),
    ("south-oregon-coast", "South Oregon Coast", "Oregon", ["Coos County", "Curry County"], None),
    ("olympic-coast", "Olympic Coast", "Washington", ["Clallam County", "Jefferson County"], None),
    ("grays-harbor-and-pacific", "Grays Harbor and Pacific", "Washington",
     ["Grays Harbor County", "Pacific County"], None),
    # Hawaii
    ("kauai", "Kauai", "Hawaii", ["Kauai County"], None),
    ("oahu", "Oahu", "Hawaii", ["Honolulu County"], None),
    ("maui", "Maui", "Hawaii", ["Maui County"], None),
    ("hawaii-island", "Hawaii Island", "Hawaii", ["Hawaii County"], None),
    # Puerto Rico
    ("northwest-puerto-rico", "Northwest Puerto Rico", "Puerto Rico",
     ["Rincón Municipio", "Aguadilla Municipio", "Isabela Municipio", "Quebradillas Municipio"], None),
    ("san-juan-and-north-coast", "San Juan and the North Coast", "Puerto Rico",
     ["Manatí Municipio", "Dorado Municipio", "San Juan Municipio", "Loíza Municipio",
      "Carolina Municipio", "Luquillo Municipio"], None),
]
MIN_SPOTS = 3

# THE MAP'S LABELS: each area's best-known breaks, named on its map for the whole map scene.
# Chosen by hand from the breaks surf guides lead with for the area, 3 or 4 each, spread along
# its coast where the area allows. A Search Console "Pages" export (--impressions) replaces them
# with each area's most-searched spot pages, where the export holds 3 or more of its spots.
AREA_LABELS = {
    "monmouth-county": ["manasquan-inlet", "asbury-park", "belmar", "sea-bright"],
    "ocean-county-north": ["point-pleasant-beach", "seaside-heights", "island-beach-state-park"],
    "long-beach-island": ["barnegat-light", "ship-bottom", "holyoke", "beach-haven"],
    "atlantic-county": ["brigantine", "atlantic-city", "ventnor-pier", "margate"],
    "cape-may-county": ["ocean-city-nj", "sea-isle-city", "wildwood", "poverty-beach"],
    "western-long-island": ["rockaway-90th-street", "long-beach-ny", "lido-beach", "jones-beach"],
    "fire-island": ["gilgo-beach", "robert-moses-state-park", "smith-point-beach"],
    "hamptons-and-montauk": ["ditch-plains", "main-beach-east-hampton", "shinnecock-inlet", "montauk-point"],
    "york-county": ["long-sands-beach", "ogunquit", "gooch-s-beach", "old-orchard-beach"],
    "cumberland-and-sagadahoc": ["higgins-beach", "scarborough-beach", "popham-beach"],
    "rockingham-county": ["the-wall-hampton", "jenness-beach", "hampton-beach"],
    "essex-county": ["good-harbor-beach", "nahant-beach", "plum-island"],
    "boston-and-plymouth": ["nantasket-beach", "scituate", "green-harbor"],
    "cape-cod": ["coast-guard-beach", "nauset-beach", "marconi-beach"],
    "marthas-vineyard": ["south-beach-state-park", "squibnocket", "lucy-vincent"],
    "nantucket": ["cisco-beach", "nobadeer", "madaket"],
    "washington-county-ri": ["narragansett-beach", "point-judith", "matunuck", "misquamicut-state-beach"],
    "newport-county": ["second-beach-newport", "ruggles", "first-beach"],
    "sussex-county": ["indian-river-inlet", "rehoboth-beach", "dewey-beach", "bethany-beach"],
    "ocean-city-md": ["ocean-city-md-inlet", "ocean-city-md-28th-street", "assateague-island-md"],
    "virginia-beach": ["first-street-jetty-vb", "croatan-beach", "sandbridge-beach"],
    "northern-outer-banks": ["corolla-beach", "kitty-hawk-pier", "jennettes-pier", "nags-head-pier"],
    "hatteras-and-ocracoke": ["s-turns", "rodanthe", "cape-hatteras-lighthouse", "ocracoke-beach"],
    "carteret-and-onslow": ["atlantic-beach-nc", "emerald-isle", "seaview-pier"],
    "wilmington-and-topsail": ["surf-city-nc", "wrightsville-beach", "carolina-beach", "kure-beach"],
    "brunswick-county": ["oak-island-pier", "holden-beach", "ocean-isle-beach"],
    "grand-strand": ["cherry-grove-pier", "garden-city-pier", "pawleys-island"],
    "charleston-county": ["isle-of-palms", "folly-beach-washout", "folly-beach-pier"],
    "beaufort-and-edisto": ["edisto-beach", "hunting-island", "hilton-head-island"],
    "glynn-county": ["sea-island", "st-simons-island", "jekyll-island"],
    "northeast-florida": ["mayport-poles", "jacksonville-beach-pier", "vilano-beach", "st-augustine-beach-pier"],
    "flagler-and-volusia": ["flagler-beach-pier", "daytona-beach", "ponce-inlet", "new-smyrna-beach-inlet"],
    "brevard-county": ["playalinda-beach", "cocoa-beach-pier", "spessard", "sebastian-inlet"],
    "treasure-coast": ["vero-pier", "fort-pierce-inlet", "jensen-beach"],
    "palm-beach-county": ["jupiter-inlet", "juno-beach-pier", "lake-worth-pier", "boynton-beach-inlet"],
    "broward-and-miami-dade": ["pompano-beach-pier", "fort-lauderdale-beach", "haulover-inlet", "south-beach-miami"],
    "pinellas-county": ["indian-rocks-beach", "madeira-beach", "st-pete-beach"],
    "manatee-and-sarasota": ["twin-piers", "siesta-key", "venice-beach-fl"],
    "pensacola-to-destin": ["pensacola-beach", "navarre-beach", "destin-jetty"],
    "bay-and-gulf-counties": ["panama-city-beach-pier", "st-andrews-park", "cape-san-blas"],
    "galveston": ["galveston-seawall", "61st-street-galveston", "surfside-beach-tx"],
    "corpus-christi": ["port-aransas-jetty", "horace-caldwell-pier", "bob-hall-pier"],
    "humboldt-and-del-norte": ["trinidad-state-beach", "humboldt-bay-jetty", "shelter-cove"],
    "mendocino-county": ["ten-mile-beach", "caspar", "point-arena"],
    "sonoma-and-marin": ["salmon-creek-beach", "dillon-beach", "bolinas", "stinson-beach"],
    "san-francisco-and-san-mateo": ["fort-point", "ocean-beach-sf", "pacifica-linda-mar", "mavericks-california"],
    "santa-cruz-county": ["steamer-lane", "cowell-s-beach-children-s-surfing-area", "the-hook", "pleasure-point"],
    "monterey-county": ["moss-landing", "lovers-point", "asilomar-state-beach", "carmel-beach"],
    "san-luis-obispo-county": ["cayucos-pier", "morro-rock", "shell-beach", "pismo-beach-pier"],
    "santa-barbara-county": ["jalama-beach", "sandspit", "leadbetter-beach", "rincon"],
    "ventura-county": ["mondos", "c-street-ventura", "silver-strand", "county-line"],
    "los-angeles-county": ["zuma-beach", "malibu-surfrider-beach", "venice-beach-breakwater", "el-porto"],
    "orange-county": ["huntington-beach-pier", "the-wedge", "salt-creek", "t-street-beach"],
    "san-diego-county": ["trestles", "oceanside-pier", "swamis", "san-diego-blacks-beach"],
    "north-oregon-coast": ["seaside-cove", "cannon-beach", "short-sands-beach-oswald-west", "pacific-city-beach"],
    "central-oregon-coast": ["lincoln-city-beach", "otter-rock", "agate-beach-newport", "florence-south-jetty"],
    "south-oregon-coast": ["bastendorff-beach", "bandon-beach", "gold-beach", "brookings-beach"],
    "olympic-coast": ["hobuck-beach", "la-push-first-beach", "kalaloch-beach"],
    "grays-harbor-and-pacific": ["ocean-shores", "westport-jetty", "long-beach-wa", "cape-disappointment"],
    "kauai": ["hanalei-bay", "tunnels-beach", "polihale-beach", "poipu-beach"],
    "oahu": ["banzai-pipeline", "sunset-beach-hawaii", "makaha", "queens-waikiki"],
    "maui": ["honolua-bay", "peahi-jaws", "ho-okipa", "lahaina-breakwall"],
    "hawaii-island": ["pine-trees-hawaii", "banyans", "honoli-i", "hapuna-beach"],
    "northwest-puerto-rico": ["jobos-beach-isabela", "wilderness", "rincon-domes", "tres-palmas"],
    "san-juan-and-north-coast": ["pine-grove-beach", "aviones", "la-pared-luquillo"],
}
MAX_LABELS = 4


def impressions_by_slug(path: Path) -> dict[str, int]:
    """{spot slug: impressions} from a Search Console "Pages" CSV export (Top pages, Clicks,
    Impressions, ...): every /spot/<slug> page."""
    import csv
    import re
    out = {}
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            page = row.get("Top pages") or row.get("Page") or ""
            m = re.search(r"/spot/([a-z0-9-]+)/?$", page)
            if m:
                n = int(str(row.get("Impressions", "0")).replace(",", "") or 0)
                out[m.group(1)] = out.get(m.group(1), 0) + n
    return out


def labels_for(slug: str, spots: list[str], impressions: dict[str, int] | None) -> tuple[list[str], str]:
    """(the area's map labels, their basis): the most-searched spot pages where the export holds 3
    or more of the area's spots, else AREA_LABELS."""
    if impressions:
        seen = sorted((s for s in spots if impressions.get(s)), key=lambda s: (-impressions[s], s))
        if len(seen) >= 3:
            return seen[:MAX_LABELS], "search console impressions"
    picks = AREA_LABELS[slug]
    bad = [s for s in picks if s not in spots]
    if bad:
        raise SystemExit(f"{slug}: labels not in the area: {bad}")
    return picks[:MAX_LABELS], "editorial"


def span_km(spots: list[dict]) -> float:
    """The longest distance between two of the spots, in km: the coast the area covers."""
    best = 0.0
    for a in spots:
        for b in spots:
            dy = (a["lat"] - b["lat"]) * 111.2
            dx = (a["lng"] - b["lng"]) * 111.2 * math.cos(math.radians((a["lat"] + b["lat"]) / 2))
            best = max(best, math.hypot(dx, dy))
    return best


def counties_of(spots: list[dict], shp: Path) -> dict[str, tuple[str, str]]:
    """{spot slug: (state, county)}: the county containing the spot, else the nearest."""
    import fiona
    from shapely.geometry import Point, shape
    from shapely.strtree import STRtree
    geoms, meta = [], []
    with fiona.open(shp) as src:
        for f in src:
            geoms.append(shape(f["geometry"]))
            meta.append((f["properties"]["STATE_NAME"], f["properties"]["NAMELSAD"]))
    tree = STRtree(geoms)
    out = {}
    for s in spots:
        p = Point(s["lng"], s["lat"])
        i = tree.nearest(p)
        if geoms[i].distance(p) * 111.2 > 3.0:
            raise SystemExit(f"{s['name']} is {geoms[i].distance(p) * 111.2:.1f} km from any county")
        out[s["slug"]] = meta[i]
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--counties", default=str(DEFAULT_COUNTIES))
    ap.add_argument("--impressions", default=None,
                    help="a Search Console Pages export (CSV); labels each area's most-searched spots")
    a = ap.parse_args(argv)
    impressions = impressions_by_slug(Path(a.impressions)) if a.impressions else None
    roster = json.loads((REPO / "pipeline" / "spots_enriched.json").read_text())
    rated = [dict(s, slug=_slug(s["name"])) for s in roster
             if s.get("is_valid_surf_spot") is not False and s.get("name")]
    county = counties_of(rated, Path(a.counties))
    areas, used = {}, {}
    for slug, name, state, counties, rule in AREAS:
        keep, note = (rule if rule else (lambda s: True, None))
        spots = [s for s in rated if county[s["slug"]][0] == state
                 and county[s["slug"]][1] in counties and keep(s)]
        if len(spots) < MIN_SPOTS:
            raise SystemExit(f"{slug}: {len(spots)} spots, under {MIN_SPOTS}")
        for s in spots:
            if s["slug"] in used:
                raise SystemExit(f"{s['slug']} is in {used[s['slug']]} and {slug}")
            used[s["slug"]] = slug
        spots.sort(key=lambda s: (-s["lat"], s["lng"]))
        labels, basis = labels_for(slug, [s["slug"] for s in spots], impressions)
        areas[slug] = {"name": name, "state": state, "counties": counties,
                       **({"split": note} if note else {}),
                       "span_km": round(span_km(spots)), "spots": [s["slug"] for s in spots],
                       "labels": labels, "labels_basis": basis}
        print(f"{slug:30s} {state:15s} {len(spots):3d} spots {areas[slug]['span_km']:4d} km")
    left = [f"{s['name']} ({county[s['slug']][1]}, {county[s['slug']][0]})" for s in rated
            if s["slug"] not in used]
    print(f"{len(areas)} areas, {len(used)} spots; not in an area ({len(left)}): " + "; ".join(left))
    AREA_FILE.parent.mkdir(parents=True, exist_ok=True)
    AREA_FILE.write_text(json.dumps({
        "source": SOURCE, "built_by": "scripts/build_video_areas.py", "min_spots": MIN_SPOTS,
        "not_in_an_area": left, "areas": areas}, indent=1, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
