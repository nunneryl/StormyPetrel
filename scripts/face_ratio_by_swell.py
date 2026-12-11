#!/usr/bin/env python3
"""Does swell direction (then period) explain why the face factors moved from autumn to winter?

READ-ONLY ANALYSIS, nothing adopted. Runs on a GitHub runner (sw1-raycast mode face-swell): it
needs CDIP THREDDS and the Supabase service key, and only SELECTs.

WHAT IT MEASURES. For each California spot the face-factor measurement uses
(scripts/mop_face_validation.py: the same population, the same MOP matching, the same exact-hour
join, the same pre-correction face and the same provenance rule), and for two windows:

    autumn  2026-09-08 .. 2026-10-06   (the window the live factors were fitted on)
    winter  2026-11-13 .. 2026-12-11   (run 100's window)

and the stretch between them (2026-10-06 .. 11-13, so the series is continuous), every joined
hour's ratio of our face to MOP's (ft / ft), keyed by OUR OWN forecast's swell
direction and period on that hour (forecasts.swell_dp and swell_tp, else dp and tp): the inputs a
correction in production would have. MOP's own direction and period are kept beside them as a
diagnostic only; they never enter a face (the measurement discards them for that reason).

THE TEST. A spot's factor is the median ratio over its window. If the season moves it only
because the swell mix moves (autumn mostly south, winter mostly northwest), then the autumn hours,
RE-WEIGHTED to winter's mix of direction and period bands, reproduce the winter median; and within
one band the ratio is about the same in both seasons. Reported per spot:

    median_autumn, median_winter     the two factors, as measured here
    predicted_winter[key]            the autumn hours' weighted median, each hour weighted by
                                     (winter hours in its band) / (autumn hours in its band), for
                                     key = direction, period, and direction+period
    explained[key]                   (predicted - autumn) / (winter - autumn): 1.0 means the band
                                     mix explains the whole move, 0.0 none of it
    coverage[key]                    the share of winter hours in bands autumn also has (at least
                                     MIN_BAND_HOURS); the rest cannot be predicted from autumn
    within_band[key]                 per band with at least STABLE_BAND_HOURS in both seasons: the
                                     two medians and their ratio (winter / autumn)

    segments                         the continuous series split at #249 (2026-10-15) and NWPS
                                     v1.5 (read from 2026-11-10 14Z), two changes on OUR side between the
                                     windows: the median ratio in each, overall and per direction
                                     band, so a step can be put on one of them, or on neither
    daily                            (the seven FOCUS spots) the daily median ratio

Bands: direction in 16 compass sectors of 22.5 degrees; period <10, 10-13, 13-16 and 16+ s.

    python3 scripts/face_ratio_by_swell.py [--spots slug,slug] --out face_ratio_by_swell.json
    python3 scripts/face_ratio_by_swell.py --selftest
"""
from __future__ import annotations

import argparse
import datetime
import gzip
import json
import os
import statistics
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)

import mop_face_validation as MFV  # noqa: E402

WINDOWS = {
    "autumn": ("2026-09-08T00:00:00+00:00", "2026-10-06T00:00:00+00:00"),
    "between": ("2026-10-06T00:00:00+00:00", "2026-11-13T14:44:18+00:00"),
    "winter": ("2026-11-13T14:44:18+00:00", "2026-12-11T14:44:18+00:00"),
}
# Two changes on OUR side, between the windows, could move the face itself. Our face is the
# NWPS node's swh times period_factor(period), and the period is the WW3 partition the swell
# window chose: #249 (merged 2026-10-15 13:11Z) recomputed swell windows, which can change that
# choice; NWPS v1.5 (NWS SCN 26-91) is a new SWAN model from the 2026-11-09 12Z cycle, read by
# the pipeline once #306 merged (2026-11-10 14:04Z). (#260, 2026-10-19, changed only the
# star gain, not the face.) SEGMENTS splits the continuous series at both, so a step in the
# ratio inside one direction band can be put on one of them, or on neither.
SEGMENTS = (("before #249", "2026-09-08T00:00:00+00:00", "2026-10-15T13:11:04+00:00"),
            ("#249 to NWPS v1.5", "2026-10-15T13:11:04+00:00", "2026-11-10T14:04:36+00:00"),
            ("after NWPS v1.5", "2026-11-10T14:04:36+00:00", "2026-12-11T14:44:18+00:00"))
DIR_BAND_DEG = 22.5
PERIOD_BANDS = ((0.0, 10.0, "<10 s"), (10.0, 13.0, "10-13 s"), (13.0, 16.0, "13-16 s"),
                (16.0, 99.0, "16+ s"))
SECTORS = ("N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE", "S", "SSW", "SW", "WSW", "W", "WNW",
           "NW", "NNW")
MIN_BAND_HOURS = 6        # an autumn band needs this many hours to weight winter's hours onto
STABLE_BAND_HOURS = 24    # a band compared across seasons needs this many hours in each
KEYS = ("direction", "period", "direction+period")
# The spots that moved most between the two windows: their MOP point files are also probed for a
# transfer-coefficient variable (question 2 of the write-up).
FOCUS = ("steamer-lane", "cowell-s-beach-children-s-surfing-area", "doran-beach", "wind-and-sea",
         "pleasure-point", "point-arena", "caspar")
SELECT = ("spot_id, valid_time, face_ft, face_ft_raw, face_correction_version, "
          "effective_size_ft, swell_source, swell_dp, swell_tp, dp, tp")


def dir_band(d):
    """The compass sector of bearing *d* ('NW'), or None."""
    if d is None:
        return None
    return SECTORS[int(((float(d) % 360.0) + DIR_BAND_DEG / 2) // DIR_BAND_DEG) % 16]


def period_band(t):
    if t is None:
        return None
    for lo, hi, label in PERIOD_BANDS:
        if lo <= float(t) < hi:
            return label
    return None


def band(pair, key):
    d, p = dir_band(pair.get("our_dir")), period_band(pair.get("our_period"))
    if key == "direction":
        return d
    if key == "period":
        return p
    return None if d is None or p is None else f"{d} {p}"


def weighted_median(values, weights):
    """The weighted median: the smallest value at which the cumulative weight reaches half."""
    pairs = sorted((v, w) for v, w in zip(values, weights) if w > 0)
    if not pairs:
        return None
    half = sum(w for _, w in pairs) / 2.0
    acc = 0.0
    for v, w in pairs:
        acc += w
        if acc >= half:
            return v
    return pairs[-1][0]


def season_test(autumn, winter):
    """The per-spot test (see the module docstring) over two lists of pairs, each pair a dict
    with 'ratio', 'our_dir' and 'our_period'."""
    a = [p for p in autumn if p.get("ratio") is not None]
    w = [p for p in winter if p.get("ratio") is not None]
    out = {"hours_autumn": len(a), "hours_winter": len(w),
           "median_autumn": statistics.median([p["ratio"] for p in a]) if a else None,
           "median_winter": statistics.median([p["ratio"] for p in w]) if w else None,
           "predicted_winter": {}, "explained": {}, "coverage": {}, "within_band": {},
           "winter_mix": {}, "autumn_mix": {}}
    if not a or not w:
        return out
    gap = out["median_winter"] - out["median_autumn"]
    for key in KEYS:
        na = Counter(band(p, key) for p in a)
        nw = Counter(band(p, key) for p in w)
        usable = {b for b, n in na.items() if b is not None and n >= MIN_BAND_HOURS}
        covered = sum(n for b, n in nw.items() if b in usable)
        out["coverage"][key] = round(covered / len(w), 3)
        weights = [nw.get(band(p, key), 0) / na[band(p, key)] if band(p, key) in usable else 0.0
                   for p in a]
        pred = weighted_median([p["ratio"] for p in a], weights)
        out["predicted_winter"][key] = pred
        out["explained"][key] = (round((pred - out["median_autumn"]) / gap, 2)
                                 if pred is not None and abs(gap) >= 0.05 else None)
        if key != "direction+period":
            out["autumn_mix"][key] = {b: n for b, n in sorted(na.items(), key=str) if b}
            out["winter_mix"][key] = {b: n for b, n in sorted(nw.items(), key=str) if b}
        rows = {}
        for b in sorted({b for b in na if b} | {b for b in nw if b}, key=str):
            if na.get(b, 0) >= STABLE_BAND_HOURS and nw.get(b, 0) >= STABLE_BAND_HOURS:
                ma = statistics.median([p["ratio"] for p in a if band(p, key) == b])
                mw = statistics.median([p["ratio"] for p in w if band(p, key) == b])
                rows[b] = {"autumn": round(ma, 3), "winter": round(mw, 3),
                           "winter_over_autumn": round(mw / ma, 3) if ma else None,
                           "hours": [na[b], nw[b]]}
        out["within_band"][key] = rows
    return out


def _segment(valid_time):
    t = datetime.datetime.fromisoformat(str(valid_time).replace("Z", "+00:00"))
    for label, t0, t1 in SEGMENTS:
        if datetime.datetime.fromisoformat(t0) <= t < datetime.datetime.fromisoformat(t1):
            return label
    return None


def segment_test(pairs):
    """The median ratio in each segment, overall and inside each direction band with at least
    STABLE_BAND_HOURS in that segment: where along the series the ratio stepped."""
    out = {"overall": {}, "by_direction": {}}
    groups = defaultdict(list)
    for p in pairs:
        if p.get("ratio") is not None:
            groups[_segment(p["valid_time"])].append(p)
    for label, _t0, _t1 in SEGMENTS:
        ps = groups.get(label, [])
        out["overall"][label] = ({"median": round(statistics.median([p["ratio"] for p in ps]), 3),
                                  "hours": len(ps)} if ps else None)
        by = defaultdict(list)
        for p in ps:
            by[band(p, "direction")].append(p["ratio"])
        for b, rs in by.items():
            if b and len(rs) >= STABLE_BAND_HOURS:
                out["by_direction"].setdefault(b, {})[label] = {
                    "median": round(statistics.median(rs), 3), "hours": len(rs)}
    return out


def daily_medians(pairs):
    """{YYYY-MM-DD: median ratio} over a spot's pairs."""
    by = defaultdict(list)
    for p in pairs:
        if p.get("ratio") is not None:
            by[str(p["valid_time"])[:10]].append(p["ratio"])
    return {d: round(statistics.median(v), 3) for d, v in sorted(by.items())}


def pair_hours(mop_rows, forecast_rows):
    """Exact-hour pairs (the measurement's join), each with the ratio of the pre-correction face
    to MOP's Hs, our direction and period, and MOP's (diagnostic only); then the measurement's
    provenance rule (retain_for_measurement)."""
    mop = {}
    for r in mop_rows:
        h = MFV.hour_of(r.get("t"))
        if h is not None and r.get("hs") is not None:
            mop[h] = r
    out = []
    for r in forecast_rows:
        h = MFV.hour_of(r.get("valid_time"))
        m = mop.get(h)
        if m is None:
            continue
        face, face_source = MFV.measured_face(r)
        use_swell = r.get("swell_dp") is not None
        out.append({
            "valid_time": r.get("valid_time"), "face_measured": face, "face_source": face_source,
            "face_correction_version": r.get("face_correction_version"),
            "mop_hs_m": float(m["hs"]),
            "ratio": MFV.ratio(face, float(m["hs"])),
            "our_dir": r.get("swell_dp") if use_swell else r.get("dp"),
            "our_period": r.get("swell_tp") if r.get("swell_tp") is not None else r.get("tp"),
            "dir_from": "swell_dp" if use_swell else "dp",
            "swell_source": r.get("swell_source"),
            "mop_dp": m.get("dp"), "mop_tp": m.get("tp"),
        })
    return MFV.retain_for_measurement(out)


def _fetch(client, ids, t0_iso, t1_iso, page=1000):
    """Every source='nwps' row of *ids* in the window, with the direction and period columns."""
    by_spot = {}
    for chunk in MFV.chunk_ids(ids, MFV.FORECAST_CHUNK_SPOTS):
        frm = 0
        while True:
            resp = (client.table("forecasts").select(SELECT).in_("spot_id", list(chunk))
                    .eq("source", "nwps").gte("valid_time", t0_iso).lte("valid_time", t1_iso)
                    .order("id").range(frm, frm + page - 1).execute())
            rows = resp.data or []
            for r in rows:
                by_spot.setdefault(r["spot_id"], []).append(r)
            if len(rows) < page:
                break
            frm += page
    return by_spot


def probe_variables(url):
    """{variable: [dimensions]} of a MOP point file, and which look like transfer coefficients
    (a name holding 'swl', 'transfer' or 'coef'). Reads metadata only."""
    import netCDF4
    nc = netCDF4.Dataset(url)
    try:
        dims = {n: list(v.dimensions) for n, v in nc.variables.items()}
        return {"variables": dims,
                "transfer_like": sorted(n for n in dims if any(k in n.lower() for k in
                                                               ("swl", "transfer", "coef"))),
                "global_attributes": sorted(nc.ncattrs())}
    finally:
        nc.close()


def _epoch(iso):
    return datetime.datetime.fromisoformat(iso).timestamp()


def run(spots=None, out_path="face_ratio_by_swell.json", pairs_path="face_ratio_pairs.json.gz"):
    cache = MFV.load_cache()
    if cache is None:
        return 2
    roster = json.load(open(MFV.ROSTER))
    pop = [s for s in roster if MFV.is_population(s)]
    if spots:
        want = set(spots)
        pop = [s for s in pop if MFV._slug(s.get("name")) in want]
    matched, rejected = MFV.match_population(pop, cache)
    print(f"matched {len(matched)}, rejected {len(rejected)}", flush=True)
    from pipeline.db_import import _spot_id_map, get_client
    client = get_client()
    ids = _spot_id_map(client)
    fc = {}
    for season, (t0, t1) in WINDOWS.items():
        fc[season] = _fetch(client, [ids[s["name"]] for s, _ in matched if s["name"] in ids], t0, t1)
        print(f"{season}: {sum(len(v) for v in fc[season].values())} forecast rows", flush=True)
    report, all_pairs = {"windows": WINDOWS, "bands": {"direction_deg": DIR_BAND_DEG,
                                                       "period": [b[2] for b in PERIOD_BANDS]},
                         "min_band_hours": MIN_BAND_HOURS, "stable_band_hours": STABLE_BAND_HOURS,
                         "rejected": rejected, "spots": {}}, []
    for i, (s, rec) in enumerate(matched, 1):
        sid = ids.get(s["name"])
        if sid is None:
            continue
        seasons = {}
        for season, (t0, t1) in WINDOWS.items():
            try:
                mop_rows = MFV._pull_with_retry(rec["url"], _epoch(t0), _epoch(t1))
            except Exception as e:  # noqa: BLE001 — one bad point must not end the sweep
                print(f"[{i}] {rec['slug']} {season}: MOP ERROR {type(e).__name__}", flush=True)
                mop_rows = []
            seasons[season] = pair_hours(mop_rows, fc[season].get(sid, []))
            for p in seasons[season]:
                all_pairs.append({"slug": rec["slug"], "season": season, **p})
        test = season_test(seasons["autumn"], seasons["winter"])
        series = seasons["autumn"] + seasons["between"] + seasons["winter"]
        report["spots"][rec["slug"]] = {"mop_point": rec["mop_point"],
                                        "orientation_deg": rec["orientation_deg"], **test,
                                        "segments": segment_test(series)}
        if rec["slug"] in FOCUS:
            report["spots"][rec["slug"]]["daily"] = daily_medians(series)
        print(f"[{i:3d}/{len(matched)}] {rec['slug']:28} autumn {test['median_autumn']} winter "
              f"{test['median_winter']} explained {test['explained']}", flush=True)
    report["mop_variables"] = {}
    for s, rec in matched:
        if rec["slug"] in FOCUS:
            try:
                report["mop_variables"][rec["slug"]] = {"url": rec["url"], **probe_variables(rec["url"])}
            except Exception as e:  # noqa: BLE001
                report["mop_variables"][rec["slug"]] = {"url": rec["url"], "error": repr(e)[:200]}
    with open(out_path, "w") as f:
        json.dump(report, f, indent=1, default=str)
    with gzip.open(pairs_path, "wt") as f:
        json.dump(all_pairs, f, default=str)
    print(f"wrote {out_path} and {pairs_path} ({len(all_pairs)} pairs)")
    return 0


def run_selftest():
    # Bands: 315 is NW (315 + 11.25 = 326.25 / 22.5 = 14.5 -> 14 -> 'NW'); 191.25 is SSW.
    assert dir_band(315) == "NW" and dir_band(348.74) == "NNW" and dir_band(348.75) == "N"
    assert dir_band(191.25) == "SSW" and dir_band(None) is None
    assert period_band(9.99) == "<10 s" and period_band(13.0) == "13-16 s" and period_band(None) is None
    assert weighted_median([1, 2, 3], [1, 1, 1]) == 2 and weighted_median([1, 2, 3], [0, 0, 5]) == 3
    # Two bands with a fixed ratio each: S = 2.0, NW = 1.0. Autumn is 40 S + 24 NW, winter 24 S +
    # 40 NW. The medians are 2.0 and 1.0; re-weighting autumn to winter's mix (S hours x 24/40,
    # NW hours x 40/24: 24 against 40) gives 1.0, so the direction explains the whole move (1.0),
    # and within each band (24 hours or more in both) the ratio did not change.
    mk = lambda d, r, n: [{"our_dir": d, "our_period": 12.0, "ratio": r} for _ in range(n)]
    t = season_test(mk(180, 2.0, 40) + mk(315, 1.0, 24), mk(180, 2.0, 24) + mk(315, 1.0, 40))
    assert (t["median_autumn"], t["median_winter"]) == (2.0, 1.0)
    assert t["predicted_winter"]["direction"] == 1.0 and t["explained"]["direction"] == 1.0
    assert t["coverage"]["direction"] == 1.0
    assert t["within_band"]["direction"]["S"]["winter_over_autumn"] == 1.0
    # The period is the same in both: it explains nothing (prediction = autumn's median).
    assert t["explained"]["period"] == 0.0
    # Segments: the series split at #249 and NWPS v1.5; a NW band with 24+ hours in each.
    seg = segment_test([{"valid_time": "2026-10-01T00:00:00+00:00", "our_dir": 315, "ratio": 3.0}] * 24
                       + [{"valid_time": "2026-11-20T00:00:00+00:00", "our_dir": 315, "ratio": 1.0}] * 24)
    assert seg["overall"]["before #249"] == {"median": 3.0, "hours": 24}
    assert seg["overall"]["#249 to NWPS v1.5"] is None
    assert seg["by_direction"]["NW"]["after NWPS v1.5"] == {"median": 1.0, "hours": 24}
    assert _segment("2026-11-10T14:00:00+00:00") == "#249 to NWPS v1.5"
    assert _segment("2026-11-10T15:00:00+00:00") == "after NWPS v1.5"
    assert _segment("2026-10-15T13:00:00+00:00") == "before #249"
    assert daily_medians([{"valid_time": "2026-10-01T03:00:00+00:00", "ratio": 1.0},
                          {"valid_time": "2026-10-01T04:00:00+00:00", "ratio": 3.0}]) == {"2026-10-01": 2.0}
    # A winter band autumn never saw (W) is not covered.
    t2 = season_test(mk(180, 2.0, 30), mk(180, 2.0, 10) + mk(270, 1.0, 10))
    assert t2["coverage"]["direction"] == 0.5
    print("self-test: ALL PASS")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--spots", default=None, help="comma-separated slugs (default: every matched spot)")
    ap.add_argument("--out", default="face_ratio_by_swell.json")
    ap.add_argument("--pairs", default="face_ratio_pairs.json.gz")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        return run_selftest()
    spots = [x.strip() for x in a.spots.split(",") if x.strip()] if a.spots else None
    return run(spots, a.out, a.pairs)


if __name__ == "__main__":
    sys.exit(main())
