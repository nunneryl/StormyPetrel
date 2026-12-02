"""Map every roster spot to the NWS zones its alerts are issued for: frontend/data/nws_zones.json.

WHY. NWS issues High Surf Warnings and Advisories and Rip Current Statements to public forecast
zones (UGC "CAZ043") and sometimes counties ("CAC073"), listed in each alert's affectedZones and
geocode.UGC. The site matches active alerts to spots through this file, so it never calls NWS per
spot. One api.weather.gov /points/{lat},{lon} request per spot gives its forecastZone and county.

A PIN JUST OFFSHORE. /points answers a point on the water with a MARINE zone (PZZ740) and no
county, and surf and rip current alerts are not issued to marine zones. Such a pin is stepped
toward land, against the spot's facing (orientation_deg + 180), 250 m at a time up to 3 km, until
NWS gives a land zone and a county; the step used is recorded.

A PIN AT AN INLET. Landward from a jetty is up the inlet into a bay (Sebastian Inlet's north
jetty, Shinnecock Inlet, Port Aransas), all marine zones. When the landward line finds no land, the
point is searched in rings, 250 m to 3 km out, trying the bearings nearest landward first (45, 90,
135 and 180 degrees off it, either side); the bearing used is recorded. A spot that still never
resolves is listed under "unresolved" and gets no alerts (logged, never silently dropped).

Re-run when spots are added or moved:
    python scripts/nws_spot_zones.py            # all spots; about 40 minutes (most pins sit just
                                                #   offshore and take a step or more)
    python scripts/nws_spot_zones.py --only slug-a,slug-b    # update just these, keep the rest
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from pipeline.db_import import _slugify  # noqa: E402

ROSTER = ROOT / "pipeline" / "spots_enriched.json"
OUT = ROOT / "frontend" / "data" / "nws_zones.json"
API = "https://api.weather.gov/points/{lat:.4f},{lng:.4f}"
UA = "nws-zone-mapper/1.0 (surf forecast data generation)"
STEP_M, MAX_M = 250, 3000
# NWS marine zone prefixes (coastal and offshore waters, the Great Lakes, Hawaii, Alaska, Guam).
MARINE = re.compile(r"^(?:AM|AN|GM|PZ|PH|PK|PM|PS|LM|LE|LH|LO|LS|SL)Z\d{3}$")
PAUSE_S = 0.25


def _get(url: str) -> dict | None:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/geo+json"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            time.sleep(2 * (attempt + 1))
        except (urllib.error.URLError, TimeoutError):
            time.sleep(2 * (attempt + 1))
    return None


def _offset(lat: float, lng: float, bearing_deg: float, metres: float) -> tuple[float, float]:
    d = metres / 6_371_000
    b = math.radians(bearing_deg)
    la1, lo1 = math.radians(lat), math.radians(lng)
    la2 = math.asin(math.sin(la1) * math.cos(d) + math.cos(la1) * math.sin(d) * math.cos(b))
    lo2 = lo1 + math.atan2(math.sin(b) * math.sin(d) * math.cos(la1), math.cos(d) - math.sin(la1) * math.sin(la2))
    return math.degrees(la2), math.degrees(lo2)


def _land_zones(lat: float, lng: float) -> list[str] | None:
    """[forecast zone, county] when NWS answers this point with a land zone and a county."""
    data = _get(API.format(lat=lat, lng=lng))
    if PAUSE_S:
        time.sleep(PAUSE_S)
    if not data:
        return None
    p = data.get("properties") or {}
    zone = (p.get("forecastZone") or "").rstrip("/").rsplit("/", 1)[-1]
    county = (p.get("county") or "").rstrip("/").rsplit("/", 1)[-1]
    # A point on the water answers with a MARINE zone and no county; surf and rip current
    # alerts go to the land zone, so keep looking until both come back.
    return [zone, county] if zone and county and not MARINE.match(zone) else None


# The ring search's bearings, as offsets from landward: nearest landward first.
RING_OFFSETS = (45, -45, 90, -90, 135, -135, 180)


def zones_for(spot: dict) -> tuple[list[str], int, float | None] | None:
    """([forecast zone, county], metres moved, bearing if off the landward line) or None."""
    landward = ((spot.get("orientation_deg") or 0.0) + 180.0) % 360.0
    for m in range(0, MAX_M + 1, STEP_M):
        lat, lng = (spot["lat"], spot["lng"]) if m == 0 else _offset(spot["lat"], spot["lng"], landward, m)
        got = _land_zones(lat, lng)
        if got:
            return got, m, None
    for m in range(STEP_M, MAX_M + 1, STEP_M):
        for off in RING_OFFSETS:
            bearing = (landward + off) % 360.0
            got = _land_zones(*_offset(spot["lat"], spot["lng"], bearing, m))
            if got:
                return got, m, bearing
    return None


def run_selftest() -> int:
    """The zone rules and the landward step, with NWS faked: no network."""
    global _get
    for z in ("PZZ740", "ANZ450", "GMZ656", "PHZ110", "LMZ543", "AMZ250"):
        assert MARINE.match(z), z
    for z in ("CAZ043", "HIZ007", "NJZ024", "PRZ010", "AKZ101", "CAC073"):
        assert not MARINE.match(z), z
    lat, lng = _offset(33.0, -117.3, 0.0, 1000)            # 1 km due north
    assert abs(lat - 33.008993) < 1e-5 and abs(lng + 117.3) < 1e-9, (lat, lng)
    lat, lng = _offset(33.0, -117.3, 90.0, 1000)           # 1 km due east
    assert abs(lat - 33.0) < 1e-4 and abs(lng + 117.289276) < 1e-5, (lat, lng)
    asked: list[str] = []

    def fake(url: str) -> dict | None:
        asked.append(url)
        # Water (marine zone, no county) until the third point; the second answers 404.
        n = len(asked)
        if n == 1:
            return {"properties": {"forecastZone": "https://api.weather.gov/zones/forecast/PZZ750", "county": None}}
        if n == 2:
            return None
        return {"properties": {"forecastZone": "https://api.weather.gov/zones/forecast/CAZ043/",
                               "county": "https://api.weather.gov/zones/county/CAC073"}}

    real, pause = _get, globals()["PAUSE_S"]
    _get, globals()["PAUSE_S"] = fake, 0
    try:
        got = zones_for({"lat": 33.0, "lng": -117.3, "orientation_deg": 270.0})   # faces west: step east
        assert got == (["CAZ043", "CAC073"], 500, None), got
        assert asked[0] == API.format(lat=33.0, lng=-117.3)
        assert float(asked[2].rsplit(",", 1)[1]) > -117.3, asked[2]            # moved east, landward
        asked.clear()
        _get = lambda url: (asked.append(url), None)[1]                       # noqa: E731 never resolves
        assert zones_for({"lat": 33.0, "lng": -117.3, "orientation_deg": 270.0}) is None
        n_line, n_ring = MAX_M // STEP_M + 1, (MAX_M // STEP_M) * len(RING_OFFSETS)
        assert len(asked) == n_line + n_ring, len(asked)                   # the line, then every ring
        # An inlet: water all along the landward line (east, up the inlet); land 500 m out at
        # landward - 45 degrees (north-east), and nowhere nearer.
        def inlet(url: str) -> dict | None:
            asked.append(url)
            la, lo = (float(x) for x in url.rsplit("/", 1)[1].split(","))
            land = la > 33.003 and lo > -117.297 and abs(la - 33.0) < 0.0035   # NE, about 500 m out
            return ({"properties": {"forecastZone": "x/CAZ552", "county": "x/CAC059"}} if land
                    else {"properties": {"forecastZone": "x/PZZ750", "county": None}})
        asked.clear()
        _get = inlet
        got = zones_for({"lat": 33.0, "lng": -117.3, "orientation_deg": 270.0})
        assert got == (["CAZ552", "CAC059"], 500, 45.0), got
        assert len(asked) == n_line + len(RING_OFFSETS) + 2, len(asked)   # ring 250 m all water; 500 m: +45 (SE) water, -45 land
    finally:
        _get, globals()["PAUSE_S"] = real, pause
    print("nws_spot_zones selftest: ok")
    return 0


def main(argv: list[str] | None = None) -> int:
    a = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    a.add_argument("--only", default="", help="comma-separated slugs to (re)map; the rest are kept")
    a.add_argument("--selftest", action="store_true", help="check the zone rules offline and exit")
    args = a.parse_args(argv)
    if args.selftest:
        return run_selftest()
    roster = [s for s in json.loads(ROSTER.read_text()) if s.get("is_valid_surf_spot") is not False]
    only = {x for x in args.only.split(",") if x}
    prev = json.loads(OUT.read_text()) if OUT.exists() else {"spots": {}}
    spots: dict[str, dict] = {} if not only else dict(prev.get("spots", {}))
    unresolved: list[str] = []
    for i, s in enumerate(roster):
        slug = _slugify(s["name"])
        if only and slug not in only:
            continue
        got = zones_for(s)
        if got is None:
            unresolved.append(slug)
            print(f"[{i + 1}/{len(roster)}] {slug}: UNRESOLVED", flush=True)
            continue
        codes, stepped, bearing = got
        spots[slug] = {"state": s.get("region_hint"), "zones": codes, **({"stepped_m": stepped} if stepped else {}),
                       **({"bearing_deg": round(bearing)} if bearing is not None else {})}
        how = f" (stepped {stepped} m{f' at {round(bearing)} deg' if bearing is not None else ''})" if stepped else ""
        print(f"[{i + 1}/{len(roster)}] {slug}: {codes}{how}", flush=True)
    valid = {_slugify(s["name"]) for s in roster}
    spots = {k: v for k, v in sorted(spots.items()) if k in valid}
    out = {
        "generated": date.today().isoformat(),
        "source": "api.weather.gov /points (scripts/nws_spot_zones.py)",
        "spots": spots,
        "unresolved": sorted(set(unresolved) | ((set(prev.get("unresolved", [])) & valid) - only if only else set())),
    }
    OUT.write_text(json.dumps(out, indent=1, sort_keys=True) + "\n")
    print(f"wrote {OUT}: {len(spots)} spots, {len(out['unresolved'])} unresolved")
    return 0


if __name__ == "__main__":
    sys.exit(main())
