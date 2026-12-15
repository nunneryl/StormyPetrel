"""Build pipeline/data/video_coastlines.json: the land the swell video's map draws, for each
homepage zone, from the same shoreline the swell-window ray-cast uses. No map tiles.

    python3 scripts/build_video_coastlines.py            # needs pipeline/geodata/GSHHS_f_L1.shp

SOURCE. GSHHG full-resolution L1 land polygons (pipeline/geodata, pipeline/download_geodata.sh),
loaded and repaired by pipeline/enrichment/geodata.load_land_index.

WHAT IT KEEPS, per zone (and, finer, per coastal area of data/video_areas.json: each area's own
map box, simplified to AREA_TOLERANCE_DEG) (pipeline/daily_report.py REGIONS, by swell_bulletin._in_zone):
  - The box every map of that zone can show: the zone's own map, each state's in it and each
    spot's (swell_video.fit_box, as the video frames them), plus MARGIN_DEG.
  - The land clipped to that box, simplified to TOLERANCE_DEG (about 400 m: under 5 pixels on a
    spot's map, under 1 on a zone's), dropping pieces smaller than MIN_AREA_DEG2.
  - Exterior rings only, [lng, lat] rounded to 3 decimals (about 100 m). L1 is land with no
    holes, and a clip of it has none either.

The file is committed, so the video's workflow needs neither the 160 MB shapefile nor shapely.
Each zone's clip box is stored beside its rings ("boxes": [lat0, lat1, lng0, lng1]). Re-run it when
the roster gains a spot whose map falls outside its zone's box (test_swell_video checks every
zone's, state's and spot's map against it).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from pipeline.daily_report import REGIONS  # noqa: E402
from pipeline.swell_bulletin import _in_zone  # noqa: E402
from pipeline.swell_video import COAST_FILE, fit_box, load_areas, scope_spots  # noqa: E402

TOLERANCE_DEG = 0.004
MARGIN_DEG = 0.3
# An area's map is zoomed to about a county (a 1,020 px map over some 20-100 km), so its land is
# kept finer: about 90 m, under 3 pixels on the largest area.
AREA_TOLERANCE_DEG = 0.0008
AREA_MARGIN_DEG = 0.05
MIN_AREA_DEG2 = 2e-5
ROUND = 3


def zone_boxes(roster: list[dict]) -> dict[str, tuple[float, float, float, float]]:
    """{zone key: (lat0, lat1, lng0, lng1)} covering every map of the zone, with MARGIN_DEG."""
    out = {}
    for z in REGIONS:
        _, _, members = scope_spots(roster, None, None, z.key.replace("_", "-"))
        pts = [(s["lat"], s["lng"]) for s in members]
        boxes = [fit_box(pts, min_span=0.8)]
        for state in sorted({s["region_hint"] for s in members}):
            boxes.append(fit_box([(s["lat"], s["lng"]) for s in members if s["region_hint"] == state],
                                 min_span=0.8))
        boxes += [fit_box([p], min_span=0.5) for p in pts]
        out[z.key] = (min(b[0] for b in boxes) - MARGIN_DEG, max(b[1] for b in boxes) + MARGIN_DEG,
                      min(b[2] for b in boxes) - MARGIN_DEG, max(b[3] for b in boxes) + MARGIN_DEG)
    return out


def area_boxes(roster: list[dict]) -> dict[str, tuple[float, float, float, float]]:
    """{area slug: the box its map shows (swell_video's area framing), with AREA_MARGIN_DEG}."""
    out = {}
    for slug in load_areas():
        _, _, members = scope_spots(roster, None, None, None, slug)
        b = fit_box([(s["lat"], s["lng"]) for s in members], pad=0.06, min_span=0.12)
        out[slug] = (b[0] - AREA_MARGIN_DEG, b[1] + AREA_MARGIN_DEG,
                     b[2] - AREA_MARGIN_DEG, b[3] + AREA_MARGIN_DEG)
    return out


def clip(index, box, tol) -> list[list[list[float]]]:
    from shapely.geometry import box as shp_box
    lat0, lat1, lng0, lng1 = box
    window = shp_box(lng0, lat0, lng1, lat1)
    rings = []
    for i in index.polygon_tree.query(window):
        piece = index.polygons[i].intersection(window)
        if piece.is_empty:
            continue
        piece = piece.simplify(tol, preserve_topology=True)
        for poly in getattr(piece, "geoms", [piece]):
            if poly.geom_type != "Polygon" or poly.area < MIN_AREA_DEG2 * (tol / TOLERANCE_DEG) ** 2:
                continue
            ring = [[round(x, ROUND + (1 if tol < TOLERANCE_DEG else 0)),
                     round(y, ROUND + (1 if tol < TOLERANCE_DEG else 0))] for x, y in poly.exterior.coords]
            if len(ring) >= 4:
                rings.append(ring)
    return rings


def main() -> int:
    from pipeline.enrichment.geodata import load_land_index

    index = load_land_index()
    if index is None:
        print("no GSHHG shapefile: run pipeline/download_geodata.sh first", file=sys.stderr)
        return 1
    roster = json.loads((REPO / "pipeline" / "spots_enriched.json").read_text())
    zones, boxes, areas, area_box = {}, {}, {}, {}
    for key, (lat0, lat1, lng0, lng1) in zone_boxes(roster).items():
        boxes[key] = [round(lat0, 3), round(lat1, 3), round(lng0, 3), round(lng1, 3)]
        zones[key] = clip(index, (lat0, lat1, lng0, lng1), TOLERANCE_DEG)
        print(f"{key}: box {lat0:.2f}-{lat1:.2f} N, {lng0:.2f}-{lng1:.2f}; {len(zones[key])} rings, "
              f"{sum(len(r) for r in zones[key])} points")
    for key, b in area_boxes(roster).items():
        area_box[key] = [round(v, 3) for v in b]
        areas[key] = clip(index, b, AREA_TOLERANCE_DEG)
        print(f"area {key}: {len(areas[key])} rings, {sum(len(r) for r in areas[key])} points")
    COAST_FILE.parent.mkdir(parents=True, exist_ok=True)
    COAST_FILE.write_text(json.dumps({
        "source": "GSHHG f L1 (pipeline/geodata/GSHHS_f_L1.shp), as the swell-window ray-cast",
        "built_by": "scripts/build_video_coastlines.py",
        "tolerance_deg": TOLERANCE_DEG, "margin_deg": MARGIN_DEG, "min_area_deg2": MIN_AREA_DEG2,
        "area_tolerance_deg": AREA_TOLERANCE_DEG, "area_margin_deg": AREA_MARGIN_DEG,
        "boxes": boxes, "zones": zones, "area_boxes": area_box, "areas": areas}, separators=(",", ":")) + "\n")
    print(f"wrote {COAST_FILE} ({COAST_FILE.stat().st_size / 1e6:.2f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
