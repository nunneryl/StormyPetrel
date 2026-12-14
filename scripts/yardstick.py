"""The California yardstick, step 1: two candidate heights for EVERY spot, tested. READ-ONLY.

    python3 scripts/yardstick.py [--out yardstick.json] [--pairs yardstick_pairs.json.gz]
    python3 scripts/yardstick.py --selftest

WHY. The 137 calibrated California spots show our face divided by a per-spot factor fitted to
CDIP MOP's Hs: a significant height before breaking, at 10-15 m depth. Every other spot shows a
breaking-face estimate. So California shows about half the breaking face of everywhere else. The
goal is one yardstick for every spot, with MOP used to find spots that are set up wrongly rather
than to rescale their heights. This builds two candidates from the same stored inputs the live
rater reads, and tests them. Nothing is adopted.

THE CANDIDATES, per spot and hour
  live  the height the site published (face_ft).
  A     today's uncalibrated formula everywhere: California stops dividing by its factor. On an
        NWPS-override hour that is the surf height (forecast/surf_height.py: SURF_K x the
        shoaled breaking height of the hour's Hs, at the shown train's period), elsewhere the
        producer's face (face_ft_raw). Uncalibrated spots are unchanged.
  B     a Komar-Gaughan breaker height per WAVEWATCH III swell partition,
            Hb = 0.39 g^0.2 (T Hs^2)^0.4        (SI: m, s; then feet)
        combined across partitions with the rater's own directional gain, as
        interpret.combine_ww3_partitions combines heights: Hb = sqrt(sum(gain x Hb_i^2)). An hour
        with no partition keeping any gain falls back to the row's own Hs and period, times the
        square root of its stored dir_gain, and is counted.

THE COMPARISONS
  1. NWS Surf Zone Forecasts, a SANITY BAND, not a target: every office's products in the window
     from the Iowa Environmental Mesonet archive (face_compare.fetch_srf), daytime periods, each
     spot joined to its zone (face_compare.nearest_zone). A segment that splits by beach facing
     ("Northwest Facing Beaches - 6 to 9 feet") gives the spot the facing nearest its
     orientation, within FACING_MAX_DEG; Hawaii's table by N/E/S/W, as face_compare reads it.
     Inside / below / above as face_compare.classify, and the median ratio to the range's middle.
  2. Buoys: at spots within BUOY_MAX_KM of their wave buoy, each past hour against a
     Komar-Gaughan height from the buoy's own Hs and dominant period (buoy_observations, the
     reading nearest the hour within PAIR_MINUTES).
  3. Star balance: the share of daylight hours (local DAY_HOURS) at STAR_LINE stars or more, by
     region group, live against A and B, over the published window. Each hour is first replayed
     through the live rater (star_preview.wired_rater) and kept only if it reproduces its
     published stars, so a difference can only come from the height. A rates with no factor;
     B rates with B as the size input and the hour's own wind, tide, chop and period terms.
  4. Setup check, the 137 calibrated spots (plus Caspar and Point Arena if not among them): the
     median ratio of candidate face to MOP's Hs (ft / ft) over the window, exact-hour join, as
     the face-factor measurement joins. The top and bottom OUTLIER_SHARE of spots, each with its
     facing, MOP's shore normal, swell window and NWPS node distance, and flags for what looks
     set up wrongly.

WINDOW. From NWPS v1.5 (read by the pipeline from 2026-11-10 14:04Z, #306) to the end of the
published forecast, so every hour is on one model version.

READ-ONLY: SELECTs spots, forecasts and buoy_observations; reads IEM, api.weather.gov and CDIP.
Writes only --out and --pairs.
"""
from __future__ import annotations

import argparse
import datetime as dt
import gzip
import json
import math
import os
import statistics
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)

G = 9.81
M_TO_FT = 3.281
KG_COEF = 0.39
SINCE = dt.datetime(2026, 11, 10, 14, 4, 36, tzinfo=dt.timezone.utc)   # NWPS v1.5, #306
BUOY_MAX_KM = 10.0
PAIR_MINUTES = 30
STAR_LINE = 3.0
DAY_HOURS = range(6, 18)            # local hours 06:00 to 17:59
OUTLIER_SHARE = 0.10
WATCH = ("caspar", "point-arena")
FACING_MAX_DEG = 67.5
NODE_FAR_M = 3000.0                 # an NWPS node farther than this from the spot is flagged
SHORE_NORMAL_FLAG_DEG = 45.0        # our facing this far from MOP's shore normal is flagged
NARROW_WINDOW_DEG = 45.0            # a swell window narrower than this in total is flagged
CANDIDATES = ("live", "A", "B")

# Region groups for the star balance, by the spot's NWPS office.
GROUP_OF_OFFICE = {
    **{o: "California" for o in ("sgx", "lox", "mtr", "eka")},
    **{o: "East Coast" for o in ("car", "gyx", "box", "okx", "phi", "akq", "mhx", "ilm", "chs",
                                 "jax", "mlb", "mfl", "key")},
    **{o: "Gulf" for o in ("tbw", "tae", "mob", "lix", "lch", "hgx", "crp", "bro")},
    "hfo": "Hawaii",
    **{o: "Pacific Northwest" for o in ("mfr", "pqr", "sew")},
    "sju": "Puerto Rico",
}


def group_of(spot):
    return GROUP_OF_OFFICE.get((spot.get("nwps_wfo") or "").lower(), "other")


def _num(v):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


# --------------------------------------------------------------------------- #
# The candidates (pure)                                                        #
# --------------------------------------------------------------------------- #
def kg_breaker_m(hs, tp):
    """Komar-Gaughan breaker height (m) for deep-water Hs (m) and period T (s)."""
    return KG_COEF * G ** 0.2 * (tp * hs * hs) ** 0.4


def candidate_b(row, spot):
    """(B in feet, how): 'partitions', 'fallback' or None when the row has neither."""
    from pipeline.interpret import directional_gain
    arcs = spot.get("swell_window_arcs") or []
    energy, used = 0.0, 0
    for p in ("swell_1", "swell_2", "swell_3"):
        hs, tp, dp = (_num(row.get(f"{p}_{k}")) for k in ("hs", "tp", "dp"))
        if hs is None or tp is None or dp is None or hs <= 0 or tp <= 0:
            continue
        gain = directional_gain(dp, arcs, spot.get("optimal_swell_dir"), spot.get("orientation_deg"))
        if gain <= 0:
            continue
        energy += gain * kg_breaker_m(hs, tp) ** 2
        used += 1
    if used:
        return math.sqrt(energy) * M_TO_FT, "partitions"
    hs = _num(row.get("hs"))
    tp = _num(row.get("swell_tp")) or _num(row.get("tp"))
    g = _num(row.get("dir_gain"))
    if hs is None or tp is None or g is None or hs <= 0 or tp <= 0 or g <= 0:
        return None, None
    return kg_breaker_m(hs, tp) * math.sqrt(g) * M_TO_FT, "fallback"


def candidate_a(row, spot, calibrated):
    """A in feet: the published face at an uncalibrated spot; at a calibrated one, the surf height
    on an NWPS-override hour and the producer's face otherwise."""
    from pipeline.forecast.surf_height import NWPS_OVERRIDE_SOURCES, sized_hs, surf_face_ft, surf_period
    if not calibrated:
        return _num(row.get("face_ft"))
    if row.get("swell_source") in NWPS_OVERRIDE_SOURCES:
        hs = sized_hs(row)
        tp, _ws = surf_period(row, spot.get("swell_window_arcs"), spot.get("orientation_deg"))
        if hs is not None and tp:
            return round(float(surf_face_ft([hs], [tp])[0]), 2)
        return None
    raw = _num(row.get("face_ft_raw"))
    return raw if raw is not None else _num(row.get("face_ft"))


# --------------------------------------------------------------------------- #
# Surf Zone Forecasts by beach facing (pure)                                   #
# --------------------------------------------------------------------------- #
FACING_DEG = {"north": 0, "northeast": 45, "east": 90, "southeast": 135, "south": 180,
              "southwest": 225, "west": 270, "northwest": 315}
_FACING = r"(north|south|east|west|northeast|northwest|southeast|southwest)[ -]facing"


def facing_ranges(text):
    """[(facing degrees or None, lo, hi)] from one surf-height value: 'Northwest Facing Beaches -
    6 to 9 feet' gives (315, 6, 9); a plain '3 to 5 feet' gives (None, 3, 5)."""
    import re
    from pipeline.face_compare import surf_range
    m = re.search(_FACING + r"[^-:]*[-:]\s*(.*)$", text.strip(), re.I)
    if m:
        rng = surf_range(m.group(2))
        return [(FACING_DEG[m.group(1).lower()], rng[0], rng[1])] if rng else []
    rng = surf_range(text)
    return [(None, rng[0], rng[1])] if rng else []


def srf_periods_faced(product):
    """face_compare.srf_periods, reading a value split by beach facing over continuation lines."""
    import re
    from pipeline.face_compare import _UGC_LINE, _ugc_codes
    out, zones, period, in_surf = [], None, None, False
    for raw in product.splitlines():
        line = raw.rstrip()
        m = _UGC_LINE.match(line.strip())
        if m:
            zones, period, in_surf = _ugc_codes(m.group(1) + "-000000-"), None, False
            continue
        if zones is None:
            continue
        if line.strip() == "$$":
            zones, period, in_surf = None, None, False
            continue
        pm = re.match(r"^\.([A-Z][A-Z ]+?)\.\.\.", line)
        if pm:
            period, in_surf = pm.group(1).strip(), False
            rest = line[pm.end():]
            if re.search(r"surf height", rest, re.I):
                for f, lo, hi in facing_ranges(re.split(r"surf heights?", rest, flags=re.I)[1]):
                    out.append({"zones": zones, "period": period, "facing": f, "lo": lo, "hi": hi,
                                "ampm": None})
                period = None
            continue
        if period and re.match(r"^\s*Surf Height", line, re.I):
            value = re.sub(r"^\s*Surf Height[s]?\.*\s*", "", line, flags=re.I)
            got = facing_ranges(value)
            for f, lo, hi in got:
                out.append({"zones": zones, "period": period, "facing": f, "lo": lo, "hi": hi,
                            "ampm": None})
            in_surf = bool(got) and got[0][0] is not None
            continue
        if period and in_surf and line.startswith(" ") and not re.search(r"\.{3,}", line):
            got = facing_ranges(line)
            if got and got[0][0] is not None:
                for f, lo, hi in got:
                    out.append({"zones": zones, "period": period, "facing": f, "lo": lo,
                                "hi": hi, "ampm": None})
                continue
        if re.search(r"\.{3,}", line):
            in_surf = False
    return out


def srf_hours_faced(products, office):
    """{(zone, facing degrees or HFO letter or None, UTC epoch): (lo, hi, office)} for every
    daytime hour, from the newest product issued before it (face_compare.srf_hours' rule)."""
    from pipeline.face_compare import (AM_HOURS, DAY_HOURS as SRF_DAY, PM_HOURS, hfo_periods,
                                       issued, period_date)
    dated = sorted(((iss[0], iss[1], p) for p in products for iss in [issued(p)] if iss),
                   key=lambda x: x[0])
    out = {}
    for t_iss, off, p in dated:
        rows = hfo_periods(p) if office.lower() == "hfo" else srf_periods_faced(p)
        local_issue = (t_iss + dt.timedelta(hours=off)).date()
        for r in rows:
            day = period_date(r["period"], local_issue)
            if day is None:
                continue
            for hh in {"AM": AM_HOURS, "PM": PM_HOURS}.get(r["ampm"], SRF_DAY):
                t = dt.datetime(day.year, day.month, day.day, hh, tzinfo=dt.timezone.utc) \
                    - dt.timedelta(hours=off)
                if t < t_iss:
                    continue
                for z in r["zones"]:
                    out[(z, r["facing"], int(t.timestamp()))] = (r["lo"], r["hi"], office)
    return out


def _angle(a, b):
    return abs((a - b + 180.0) % 360.0 - 180.0)


def pick_range(srf, zone, orientation, hfo_letter, hour, labels):
    """(lo, hi, office, facing) for a spot's hour: in Hawaii by its N/E/S/W letter; elsewhere the
    facing label nearest its orientation (within FACING_MAX_DEG) when the zone splits by facing
    that hour, else the zone's single range. *labels* is {(zone, hour): [facing degrees]}."""
    if hfo_letter is not None:
        got = srf.get((zone, hfo_letter, hour))
        return (*got, hfo_letter) if got else None
    faced = labels.get((zone, hour)) or []
    if faced and orientation is not None:
        best = min(faced, key=lambda f: _angle(f, orientation))
        if _angle(best, orientation) <= FACING_MAX_DEG:
            got = srf.get((zone, best, hour))
            return (*got, best) if got else None
        return None
    got = srf.get((zone, None, hour))
    return (*got, None) if got else None


# --------------------------------------------------------------------------- #
# Tables (pure)                                                                #
# --------------------------------------------------------------------------- #
def classify(face, lo, hi):
    from pipeline.face_compare import classify as fc
    return fc(face, lo, hi)


def srf_table(pairs):
    """{group: {candidate: {n, inside, below, above, median_ratio}}}: shares of hours inside,
    below and above the NWS range, and the median ratio to the range's middle."""
    out = {}
    by = defaultdict(list)
    for p in pairs:
        by[p["group"]].append(p)
        by["all"].append(p)
    for g, ps in by.items():
        out[g] = {}
        for c in CANDIDATES:
            sides = Counter(classify(p[c], p["lo"], p["hi"]) for p in ps if p.get(c) is not None)
            n = sum(sides.values())
            ratios = [p[c] / ((p["lo"] + p["hi"]) / 2) for p in ps
                      if p.get(c) is not None and p["lo"] + p["hi"] > 0]
            out[g][c] = {"n": n, **{k: round(sides[k] / n, 3) if n else None
                                    for k in ("inside", "below", "above")},
                         "median_ratio": round(statistics.median(ratios), 3) if ratios else None}
    return out


def ratio_table(pairs, ref="kg_buoy"):
    """{group: {candidate: {n, median, p25, p75}}} of candidate / *ref* per pair."""
    out = {}
    by = defaultdict(list)
    for p in pairs:
        by[p["group"]].append(p)
        by["all"].append(p)
    for g, ps in by.items():
        out[g] = {}
        for c in CANDIDATES:
            r = sorted(p[c] / p[ref] for p in ps if p.get(c) is not None and p.get(ref))
            out[g][c] = ({"n": len(r), "median": round(statistics.median(r), 3),
                          "p25": round(r[len(r) // 4], 3), "p75": round(r[(3 * len(r)) // 4], 3)}
                         if r else {"n": 0})
    return out


def star_shares(hours):
    """{group: {candidate: share at STAR_LINE or more, n}} over daylight hours."""
    by = defaultdict(lambda: defaultdict(list))
    for h in hours:
        for c in CANDIDATES:
            if h.get(c) is not None:
                by[h["group"]][c].append(h[c] >= STAR_LINE)
    return {g: {c: {"n": len(v), "share": round(sum(v) / len(v), 3) if v else None}
                for c, v in cs.items()} for g, cs in by.items()}


def outliers(per_spot, key, share=OUTLIER_SHARE, watch=WATCH):
    """(median of *key* over spots, the bottom and top *share* of spots by *key*, and the
    watched spots), each spot once, tagged 'low', 'high' or 'watch'."""
    vals = sorted((s for s in per_spot if s.get(key) is not None), key=lambda s: s[key])
    if not vals:
        return None, []
    k = max(1, int(round(len(vals) * share)))
    med = statistics.median(s[key] for s in vals)
    picked = {s["slug"]: ("low", s) for s in vals[:k]}
    picked.update({s["slug"]: ("high", s) for s in vals[-k:]})
    for s in vals:
        if s["slug"] in watch and s["slug"] not in picked:
            picked[s["slug"]] = ("watch", s)
    return med, [{**s, "tag": t} for t, s in picked.values()]


def arcs_summary(arcs):
    """(count, total span in degrees, 'lo-hi' of each) of a swell window."""
    arcs = arcs or []
    return len(arcs), round(sum(float(a.get("span") or 0) for a in arcs), 1), \
        ", ".join(f"{a.get('min'):.0f}-{a.get('max'):.0f}" for a in arcs
                  if a.get("min") is not None and a.get("max") is not None)


def setup_flags(spot_info):
    """Why a spot's setup looks wrong, from its own geometry: our facing far from MOP's shore
    normal, an NWPS node far from the spot, a narrow or empty swell window, or a best swell
    direction outside its own window."""
    from pipeline.interpret import directional_gain
    why = []
    d = spot_info.get("shore_normal_delta")
    if d is not None and d > SHORE_NORMAL_FLAG_DEG:
        why.append(f"facing {d:.0f} deg from MOP's shore normal")
    nd = spot_info.get("node_m")
    if nd is not None and nd > NODE_FAR_M:
        why.append(f"NWPS node {nd / 1000:.1f} km away")
    n, span, _ = arcs_summary(spot_info.get("arcs"))
    if n == 0:
        why.append("no swell window")
    elif span < NARROW_WINDOW_DEG:
        why.append(f"swell window only {span:.0f} deg")
    opt = spot_info.get("optimal")
    if opt is not None and n and directional_gain(float(opt), spot_info.get("arcs"), opt,
                                                  spot_info.get("orientation")) < 1.0:
        why.append("best swell direction outside its own window")
    return why


# --------------------------------------------------------------------------- #
# The run (reads the database and the outside sources)                         #
# --------------------------------------------------------------------------- #
FORECAST_EXTRA = ", face_correction_version"


def _local_hour(valid_time, tz):
    from zoneinfo import ZoneInfo
    t = dt.datetime.fromisoformat(str(valid_time).replace("Z", "+00:00"))
    return t.astimezone(ZoneInfo(tz or "UTC")).hour


def _epoch(v):
    return int(dt.datetime.fromisoformat(str(v).replace("Z", "+00:00")).timestamp())


def run(out_path, pairs_path):
    import mop_face_validation as MFV
    from pipeline import face_compare as FC
    from pipeline import star_preview as SP
    from pipeline.db_import import get_client
    from pipeline.enrich import _slug_for
    from pipeline.forecast.face_correction import load_face_factors, median_face_factor, spot_factor
    from pipeline.interpret import composite_stars, rule_keywords

    now = dt.datetime.now(dt.timezone.utc).replace(minute=0, second=0, microsecond=0)
    roster = json.load(open(os.path.join(ROOT, "pipeline", "spots_enriched.json")))
    by_name = {s["name"]: s for s in roster}
    factors = load_face_factors()
    m_live = median_face_factor(factors)
    client = get_client()
    spots = FC.fetch_spots(client)
    errors = {}

    # 1. Surf Zone Forecasts, every office, and their zones
    offices = sorted({(s.get("nwps_wfo") or "").upper() for s in roster if s.get("nwps_wfo")}
                     | set(FC.EXTRA_SRF_OFFICES))
    srf, srf_products = {}, {}
    for o in offices:
        try:
            prods = FC.fetch_srf(o, SINCE, now + dt.timedelta(days=2))
        except Exception as e:  # noqa: BLE001 - report, never raise
            errors[f"srf {o}"] = f"{type(e).__name__}: {e}"[:200]
            continue
        srf_products[o] = len(prods)
        srf.update(srf_hours_faced(prods, o))
    labels = defaultdict(list)
    for (z, f, t) in srf:
        if isinstance(f, (int, float)):
            labels[(z, t)].append(f)
    geoms = {}
    for z in sorted({z for z, _f, _t in srf}):
        office = next(v[2] for k, v in srf.items() if k[0] == z)
        try:
            geoms[z] = (office, FC.fetch_zone(z))
        except Exception as e:  # noqa: BLE001
            errors[f"zone {z}"] = f"{type(e).__name__}: {e}"[:200]
    zones = FC.prepare_zones(geoms)

    # 4. (set up first) the MOP-matched calibrated spots and their MOP hours
    cache = MFV.load_cache()
    cal_spots = [s for s in roster if spot_factor(s, factors, _slug_for) is not None
                 or MFV._slug(s.get("name")) in WATCH]
    matched, rejected = MFV.match_population([s for s in cal_spots if MFV.is_population(s)], cache) \
        if cache else ([], [])
    mop_rec = {s["name"]: rec for s, rec in matched}

    # buoys for 2.
    near_buoy = {s["name"]: str(s["nearest_buoy_id"]) for s in roster
                 if s.get("nearest_buoy_id") and _num(s.get("nearest_buoy_dist_km")) is not None
                 and float(s["nearest_buoy_dist_km"]) <= BUOY_MAX_KM}
    obs = defaultdict(list)
    for bid in sorted(set(near_buoy.values())):
        try:
            frm = 0
            while True:
                rows = (client.table("buoy_observations").select("observed_at, hs, tp")
                        .eq("buoy_id", bid).gte("observed_at", SINCE.isoformat())
                        .order("observed_at").range(frm, frm + 999).execute().data or [])
                obs[bid] += [(_epoch(r["observed_at"]), _num(r["hs"]), _num(r["tp"])) for r in rows
                             if _num(r.get("hs")) and _num(r.get("tp"))]
                if len(rows) < 1000:
                    break
                frm += 1000
        except Exception as e:  # noqa: BLE001
            errors[f"buoy {bid}"] = f"{type(e).__name__}: {e}"[:200]

    srf_pairs, buoy_pairs, star_hours, mop_pairs = [], [], [], defaultdict(list)
    b_how, replay = Counter(), Counter()
    for i, sp in enumerate(spots, 1):
        spot = by_name.get(sp["name"])
        if spot is None:
            continue
        slug = MFV._slug(spot["name"])
        grp = group_of(spot)
        factor = spot_factor(spot, factors, _slug_for)
        calibrated = factor is not None
        best = FC.nearest_zone(spot["lat"], spot["lng"], zones)
        hfo_letter = FC.facing(spot.get("orientation_deg")) if (spot.get("nwps_wfo") or "").lower() == "hfo" else None
        try:
            rows = []
            frm = 0
            while True:
                got = (client.table("forecasts").select(SP.FORECAST_COLS + FORECAST_EXTRA)
                       .eq("spot_id", sp["id"]).eq("source", "nwps")
                       .gte("valid_time", SINCE.isoformat()).order("valid_time")
                       .range(frm, frm + 999).execute().data or [])
                rows += got
                if len(got) < 1000:
                    break
                frm += 1000
        except Exception as e:  # noqa: BLE001
            errors[f"forecasts {sp['name']}"] = f"{type(e).__name__}: {e}"[:200]
            continue
        mop_by_hour = {}
        rec = mop_rec.get(spot["name"])
        if rec is not None:
            try:
                for m in MFV._pull_with_retry(rec["url"], SINCE.timestamp(), now.timestamp()):
                    h = MFV.hour_of(m.get("t"))
                    if h is not None and m.get("hs") is not None:
                        mop_by_hour[h] = float(m["hs"])
            except Exception as e:  # noqa: BLE001
                errors[f"mop {slug}"] = f"{type(e).__name__}: {e}"[:200]
        for r in rows:
            t = _epoch(r["valid_time"])
            b, how = candidate_b(r, spot)
            b_how[how] += 1
            faces = {"live": _num(r.get("face_ft")), "A": candidate_a(r, spot, calibrated), "B": b}
            base = {"slug": slug, "group": grp, "hour": t, **faces}
            # 1. the NWS band
            if best is not None:
                got = pick_range(srf, best[0], spot.get("orientation_deg"), hfo_letter, t, labels)
                if got:
                    lo, hi, office, fac = got
                    srf_pairs.append({**base, "lo": lo, "hi": hi, "office": office, "facing": fac,
                                      "calibrated": calibrated})
            # 2. buoys, past hours
            bid = near_buoy.get(spot["name"])
            if bid and t <= now.timestamp() and obs.get(bid):
                o = min(obs[bid], key=lambda x: abs(x[0] - t))
                if abs(o[0] - t) <= PAIR_MINUTES * 60:
                    buoy_pairs.append({**base, "buoy": bid, "buoy_hs": o[1], "buoy_tp": o[2],
                                       "kg_buoy": kg_breaker_m(o[1], o[2]) * M_TO_FT})
            # 4. MOP, past hours
            h = MFV.hour_of(r.get("valid_time"))
            if h in mop_by_hour and mop_by_hour[h] > 0:
                ft = mop_by_hour[h] * M_TO_FT
                mop_pairs[spot["name"]].append({c: (faces[c] / ft if faces[c] is not None else None)
                                                for c in CANDIDATES})
            # 3. stars, the published window's daylight hours
            if t >= now.timestamp() and r.get("stars") is not None \
                    and _local_hour(r["valid_time"], spot.get("time_zone")) in DAY_HOURS:
                rb = SP.rescore(r, spot)
                if rb.get("stars") is None:
                    replay["not replayable"] += 1
                    continue
                if SP.wired_rater(r, spot, rb, factor, m_live) != float(r["stars"]):
                    replay["not reproduced"] += 1
                    continue
                replay["reproduced"] += 1
                wm, tm, cm = SP._mults(r)
                wd, ws = _num(r.get("wind_dir")), _num(r.get("wind_speed"))
                a_stars = SP.wired_rater(r, spot, rb, None, None)
                b_stars = None
                if b is not None and rb.get("pq") is not None:
                    b_stars = composite_stars(b, wm, tm, cm, rb["pq"],
                                              **rule_keywords(spot, wd, ws, rb.get("tp"), b, None, None))
                star_hours.append({"slug": slug, "group": grp, "live": float(r["stars"]),
                                   "A": a_stars, "B": b_stars})
        if i % 50 == 0:
            print(f"[{i}/{len(spots)}] srf {len(srf_pairs)} buoy {len(buoy_pairs)} "
                  f"stars {len(star_hours)} mop {sum(len(v) for v in mop_pairs.values())}", flush=True)

    # 4. per spot
    per_spot = []
    for name, ps in mop_pairs.items():
        spot = by_name[name]
        rec = mop_rec[name]
        med = {c: (round(statistics.median(v), 3) if (v := [p[c] for p in ps if p[c] is not None])
                   else None) for c in CANDIDATES}
        info = {"slug": rec["slug"], "name": name, "hours": len(ps),
                "orientation": spot.get("orientation_deg"), "shore_normal": rec.get("shore_normal"),
                "shore_normal_delta": rec.get("shore_normal_delta"),
                "optimal": spot.get("optimal_swell_dir"), "arcs": spot.get("swell_window_arcs"),
                "node_m": _num(spot.get("nwps_node_distance_m")),
                "factor": (factors.get(rec["slug"]) or {}).get("factor"),
                **{f"{c}_over_mop": med[c] for c in CANDIDATES}}
        info["window"] = arcs_summary(info["arcs"])
        info["flags"] = setup_flags(info)
        per_spot.append(info)
    setup = {}
    for c in ("A", "B"):
        med, lst = outliers(per_spot, f"{c}_over_mop")
        setup[c] = {"median": med, "spots": sorted(
            [{k: v for k, v in s.items() if k != "arcs"} for s in lst],
            key=lambda s: s[f"{c}_over_mop"])}

    report = {
        "window": [SINCE.isoformat(), now.isoformat()],
        "definitions": {"kg": "Hb = 0.39 g^0.2 (T Hs^2)^0.4", "star_line": STAR_LINE,
                        "day_hours_local": [DAY_HOURS.start, DAY_HOURS.stop - 1],
                        "buoy_max_km": BUOY_MAX_KM, "facing_max_deg": FACING_MAX_DEG,
                        "median_factor_live": m_live},
        "errors": errors, "srf_products": srf_products,
        "b_how": dict(b_how), "replay": dict(replay),
        "mop_matched": len(matched), "mop_rejected": len(rejected),
        "srf": srf_table(srf_pairs),
        "srf_calibrated_only": srf_table([p for p in srf_pairs if p["calibrated"]]),
        "buoys": ratio_table(buoy_pairs),
        "stars": star_shares(star_hours),
        "setup": setup,
        "setup_all": sorted(({k: v for k, v in s.items() if k != "arcs"} for s in per_spot),
                            key=lambda s: s["slug"]),
    }
    with open(out_path, "w") as f:
        json.dump(report, f, indent=1, default=str)
    with gzip.open(pairs_path, "wt") as f:
        json.dump({"srf": srf_pairs, "buoys": buoy_pairs, "stars": star_hours}, f, default=str)
    print(json.dumps({k: report[k] for k in ("srf", "buoys", "stars", "replay", "b_how")}, indent=1))
    return 0


# --------------------------------------------------------------------------- #
# Self-test (hand-worked)                                                      #
# --------------------------------------------------------------------------- #
def run_selftest():
    # Komar-Gaughan: Hs 1 m, T 10 s: 0.39 x 9.81^0.2 x 10^0.4. 9.81^0.2 = exp(0.2 ln 9.81) =
    # exp(0.2 x 2.28340) = exp(0.45668) = 1.57882; 10^0.4 = 2.511886. 0.39 x 1.57882 =
    # 0.615740; x 2.511886 = 1.54667 m.
    assert abs(kg_breaker_m(1.0, 10.0) - 1.54667) < 1e-4, kg_breaker_m(1.0, 10.0)
    # Hs 2 m, T 15 s: (15 x 4)^0.4 = 60^0.4 = exp(0.4 x 4.094345) = exp(1.637738) = 5.143520;
    # 0.39 x 1.57882 x 5.143520 = 3.16708 m.
    assert abs(kg_breaker_m(2.0, 15.0) - 3.16708) < 1e-4, kg_breaker_m(2.0, 15.0)
    # B at a spot facing 270 whose window is one arc, 225 to 315: a partition from 270 (in the
    # window, on its optimal) has gain 1; one from 90, 135 outside the arc's near edge, has
    # gain 0 (directional_gain's outside ladder ends at 90). B = Hb(1 m, 10 s) only = 1.54667 m
    # = 5.07462 ft. (With no arcs at all the gain never drops below its 0.25 floor.)
    spot = {"swell_window_arcs": [{"min": 225, "max": 315, "span": 94}],
            "optimal_swell_dir": 270, "orientation_deg": 270}
    row = {"swell_1_hs": 1.0, "swell_1_tp": 10.0, "swell_1_dp": 270,
           "swell_2_hs": 2.0, "swell_2_tp": 15.0, "swell_2_dp": 90}
    b, how = candidate_b(row, spot)
    assert how == "partitions" and abs(b - 5.07462) < 1e-3, (b, how)
    # Two partitions both from 270: sqrt(1.54667^2 + 3.16708^2) = sqrt(2.392188 + 10.030396) =
    # sqrt(12.422584) = 3.52457 m.
    row2 = {**row, "swell_2_dp": 270}
    b2, _ = candidate_b(row2, spot)
    assert abs(b2 - 3.52457 * M_TO_FT) < 1e-3, b2
    # No partitions: the row's Hs 1 m, swell_tp 10 s, dir_gain 0.25 -> 1.54667 x 0.5 =
    # 0.773335 m = 2.53731 ft.
    b3, how3 = candidate_b({"hs": 1.0, "swell_tp": 10.0, "dir_gain": 0.25}, spot)
    assert how3 == "fallback" and abs(b3 - 2.53731) < 1e-3, (b3, how3)
    assert candidate_b({}, spot) == (None, None)
    # A: an uncalibrated spot keeps its published face; a calibrated non-NWPS hour takes the raw.
    assert candidate_a({"face_ft": 2.0, "face_ft_raw": 5.0}, spot, False) == 2.0
    assert candidate_a({"face_ft": 2.0, "face_ft_raw": 5.0, "swell_source": "ww3"}, spot, True) == 5.0
    # Facing lines.
    assert facing_ranges("Northwest Facing Beaches - 6 to 9 feet.") == [(315, 6.0, 9.0)]
    assert facing_ranges("Southwest Facing Beaches - 3 to 5 feet.") == [(225, 3.0, 5.0)]
    assert facing_ranges("2 to 4 feet.") == [(None, 2.0, 4.0)]
    product = ("CAZ529-140200-\nSANTA CRUZ COUNTY COASTAL AREAS-\n\n.TODAY...\n"
               "Surf Height...................Northwest Facing Beaches - 7 to 11 feet.\n"
               "                              Southwest Facing Beaches - 3 to 6 feet.\n"
               "Weather.......................Mostly sunny.\n$$\n"
               "CAZ530-140200-\nMONTEREY-\n\n.TODAY...\nSurf Height...................4 to 7 feet.\n$$\n")
    got = [(r["zones"], r["facing"], r["lo"], r["hi"]) for r in srf_periods_faced(product)]
    assert got == [(["CAZ529"], 315, 7.0, 11.0), (["CAZ529"], 225, 3.0, 6.0),
                   (["CAZ530"], None, 4.0, 7.0)], got
    # pick_range: Steamer Lane faces 128: SW (225) is 97 deg off, NW (315) 173 off; neither is
    # within 67.5, so no range. Pleasure Point faces 175: SW is 50 off: (3, 6).
    srf = {("Z", 315, 0): (7.0, 11.0, "MTR"), ("Z", 225, 0): (3.0, 6.0, "MTR"),
           ("Y", None, 0): (4.0, 7.0, "MTR")}
    labels = {("Z", 0): [315, 225]}
    assert pick_range(srf, "Z", 128, None, 0, labels) is None
    assert pick_range(srf, "Z", 175, None, 0, labels) == (3.0, 6.0, "MTR", 225)
    assert pick_range(srf, "Y", 175, None, 0, labels) == (4.0, 7.0, "MTR", None)
    # Tables.
    pairs = [{"group": "California", "lo": 3, "hi": 6, "live": 2.0, "A": 4.0, "B": 7.0},
             {"group": "California", "lo": 3, "hi": 6, "live": 1.0, "A": 3.0, "B": None}]
    t = srf_table(pairs)["California"]
    # live 2.0 < 2.5 below, 1.0 below; A 4.0 inside, 3.0 inside; B 7.0 inside (< 6.5? no: 7.0 >=
    # 6.5 is above). Ratios to the middle 4.5: live 2/4.5 = 0.444, 1/4.5 = 0.222 -> median 0.333.
    assert t["live"] == {"n": 2, "inside": 0.0, "below": 1.0, "above": 0.0, "median_ratio": 0.333}, t
    assert t["A"]["inside"] == 1.0 and t["B"] == {"n": 1, "inside": 0.0, "below": 0.0,
                                                    "above": 1.0, "median_ratio": 1.556}, t
    s = star_shares([{"group": "Gulf", "live": 3.0, "A": 2.5, "B": None},
                     {"group": "Gulf", "live": 1.0, "A": 3.5, "B": 4.0}])
    assert s["Gulf"]["live"] == {"n": 2, "share": 0.5} and s["Gulf"]["B"] == {"n": 1, "share": 1.0}
    # Outliers: ten spots 1..10, share 0.1 -> one low (1), one high (10), and Caspar watched.
    ps = [{"slug": f"s{i}", "A_over_mop": float(i)} for i in range(1, 11)] + \
         [{"slug": "caspar", "A_over_mop": 5.5}]
    med, lst = outliers(ps, "A_over_mop")
    assert med == 5.5 and sorted((x["slug"], x["tag"]) for x in lst) == \
        [("caspar", "watch"), ("s1", "low"), ("s10", "high")], lst
    # Flags.
    f = setup_flags({"shore_normal_delta": 60.0, "node_m": 4200.0, "arcs": [],
                     "optimal": 270, "orientation": 270})
    assert f == ["facing 60 deg from MOP's shore normal", "NWPS node 4.2 km away",
                 "no swell window"], f
    print("self-test: ALL PASS")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default="yardstick.json")
    ap.add_argument("--pairs", default="yardstick_pairs.json.gz")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        return run_selftest()
    return run(a.out, a.pairs)


if __name__ == "__main__":
    sys.exit(main())
