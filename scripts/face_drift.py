"""Face drift watch for the Monday report: has the ratio of our face to CDIP MOP stepped this week?

    python3 scripts/face_drift.py --end YYYY-MM-DD [--out face_drift.md] [--json face_drift.json]
    python3 scripts/face_drift.py --selftest

WHY. The face factors (pipeline/data/spot_face_factors.json) divide our raw face by the median
ratio of that face to MOP's Hs at each calibrated California spot. They hold only while that
ratio holds. NWPS v1.5 (read from 2026-11-10) moved it at most spots overnight, and the live
factors went on scaling heights against the old model for a month before anyone measured it
(#416, runs 101 and 102). This watch measures the ratio every week and flags a step.

WHAT. For every spot in the live factors file that the face-factor measurement can match to a
MOP point (scripts/mop_face_validation.py: same population, matching, hour join and provenance
rules), the median ratio of our face to MOP's Hs (ft / ft) over the report's week, against the
median over the BASELINE_WEEKS weeks before it. A spot is compared only with at least
MIN_WEEK_HOURS hours in the week and MIN_BASELINE_HOURS in the baseline. FLAGGED when either:
  - the median, across the compared spots, of (week / baseline) moves more than COAST_MOVE; or
  - more than SPOTS_STEPPING spots move by more than SPOT_STEP each.

WHY A 4-WEEK BASELINE, NOT LAST WEEK ALONE. Backtested on run 102's hours (2026-09-08..12-11,
141 spots, 13 report weeks). Against the single week before, a spot's weekly median swings with
the swell: ordinary weeks reached 25 and 27 spots past 30%, against 31 in the NWPS v1.5 week, so
the count rule would have fired on noise or missed the step by one spot. Against the 4 weeks
before, the v1.5 week reads a coast-wide 0.815 (an 18.5% move) with 49 spots past 30%; every
other week stays within 13.4% with at most 14 spots past 30%, apart from the week after v1.5
(still against pre-upgrade weeks: 30 spots, not flagged by the count, which needs more than 30).

READ-ONLY: SELECTs forecasts and reads CDIP MOP. Writes only the files named on the command
line. Any failure exits non-zero; the Monday report then says the watch could not be computed
and carries on.
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)

BASELINE_WEEKS = 4
MIN_WEEK_HOURS = 72
MIN_BASELINE_HOURS = 144
COAST_MOVE = 0.15
SPOT_STEP = 0.30
SPOTS_STEPPING = 30
TOP_K = 10
FACTORS = os.path.join(ROOT, "pipeline", "data", "spot_face_factors.json")


def week_bounds(end: datetime.date):
    """(baseline start, week start, end) as aware UTC datetimes: the report's week is the 7 days
    before *end*, the baseline the BASELINE_WEEKS weeks before that."""
    t_end = datetime.datetime(end.year, end.month, end.day, tzinfo=datetime.timezone.utc)
    t_week = t_end - datetime.timedelta(days=7)
    return t_week - datetime.timedelta(days=7 * BASELINE_WEEKS), t_week, t_end


def _t(v):
    return datetime.datetime.fromisoformat(str(v).replace("Z", "+00:00"))


def spot_change(pairs, t_week, t_end):
    """(week median, baseline median, week hours, baseline hours) of one spot's ratios, or None
    when either side has too few hours. *pairs* hold 'valid_time' and 'ratio'."""
    week, base = [], []
    for p in pairs:
        r = p.get("ratio")
        if r is None:
            continue
        t = _t(p["valid_time"])
        if t_week <= t < t_end:
            week.append(r)
        elif t < t_week:
            base.append(r)
    if len(week) < MIN_WEEK_HOURS or len(base) < MIN_BASELINE_HOURS:
        return None
    return statistics.median(week), statistics.median(base), len(week), len(base)


def verdict(changes):
    """*changes*: {slug: (week median, baseline median, ...)}. The coast-wide move, the spots
    past SPOT_STEP, and whether either rule fires."""
    moves = {s: c[0] / c[1] for s, c in changes.items() if c and c[1] > 0}
    if not moves:
        return {"spots": 0, "coast": None, "stepping": [], "flagged": False, "reasons": []}
    coast = statistics.median(moves.values())
    # Rounded to 6 places so a move of exactly the threshold (0.85 / 1.0 - 1 is
    # -0.15000000000000002 in floating point) does not count as past it.
    stepping = sorted((s for s, m in moves.items() if round(abs(m - 1), 6) > SPOT_STEP),
                      key=lambda s: -abs(moves[s] - 1))
    reasons = []
    if round(abs(coast - 1), 6) > COAST_MOVE:
        reasons.append(f"the coast-wide median moved {100 * (coast - 1):+.1f}% "
                       f"(flag beyond {100 * COAST_MOVE:.0f}%)")
    if len(stepping) > SPOTS_STEPPING:
        reasons.append(f"{len(stepping)} spots moved more than {100 * SPOT_STEP:.0f}% "
                       f"(flag above {SPOTS_STEPPING})")
    return {"spots": len(moves), "coast": coast, "moves": moves, "stepping": stepping,
            "flagged": bool(reasons), "reasons": reasons}


def section(v, changes, t_week, t_end):
    """The Monday report's markdown for verdict *v*."""
    head = ("### Face drift watch: our face against CDIP MOP\n\n"
            f"Calibrated California spots, the week {t_week.date()} to "
            f"{(t_end - datetime.timedelta(days=1)).date()} against the {BASELINE_WEEKS} weeks "
            "before it. ")
    if not v["spots"]:
        return head + "No spot had enough hours on both sides to compare.\n"
    move = f"{100 * (v['coast'] - 1):+.1f}%"
    if v["flagged"]:
        lead = (f"**FLAGGED: {'; '.join(v['reasons'])}.** The face factors may no longer fit the "
                "wave model: re-measure (sw1-raycast mode face-validation, or `/run face-validation` "
                "on a PR) and star-preview the result before adopting it.\n")
    else:
        lead = (f"No drift: coast-wide median {move} over {v['spots']} spots; "
                f"{len(v['stepping'])} spots moved more than {100 * SPOT_STEP:.0f}% "
                f"(flags beyond {100 * COAST_MOVE:.0f}% coast-wide or above {SPOTS_STEPPING} spots).\n")
    top = sorted(v["moves"].items(), key=lambda kv: -abs(kv[1] - 1))[:TOP_K]
    rows = ["| Spot | Week | Baseline | Change | Hours (week / baseline) |",
            "|---|---|---|---|---|"]
    for s, m in top:
        wk, base, nw, nb = changes[s]
        rows.append(f"| {s} | {wk:.2f} | {base:.2f} | {100 * (m - 1):+.0f}% | {nw} / {nb} |")
    return head + lead + f"\nLargest moves:\n\n" + "\n".join(rows) + "\n"


def run(end, out_md, out_json):
    import face_ratio_by_swell as FRS
    import mop_face_validation as MFV
    from pipeline.db_import import _spot_id_map, get_client
    t0, t_week, t_end = week_bounds(end)
    cache = MFV.load_cache()
    if cache is None:
        return 2
    calibrated = set(json.load(open(FACTORS))["factors"])
    pop = [s for s in json.load(open(MFV.ROSTER))
           if MFV.is_population(s) and MFV._slug(s.get("name")) in calibrated]
    matched, _rejected = MFV.match_population(pop, cache)
    client = get_client()
    ids = _spot_id_map(client)
    fc = FRS._fetch(client, [ids[s["name"]] for s, _ in matched if s["name"] in ids],
                    t0.isoformat(), t_end.isoformat())
    changes = {}
    for s, rec in matched:
        sid = ids.get(s["name"])
        if sid is None:
            continue
        try:
            mop_rows = MFV._pull_with_retry(rec["url"], t0.timestamp(), t_end.timestamp())
        except Exception as e:  # noqa: BLE001 - one bad point leaves that spot out, no more
            print(f"{rec['slug']}: MOP ERROR {type(e).__name__}", flush=True)
            continue
        changes[rec["slug"]] = spot_change(FRS.pair_hours(mop_rows, fc.get(sid, [])), t_week, t_end)
    changes = {k: c for k, c in changes.items() if c}
    v = verdict(changes)
    md = section(v, changes, t_week, t_end)
    if out_md:
        with open(out_md, "w", encoding="utf-8") as f:
            f.write(md)
    if out_json:
        with open(out_json, "w", encoding="utf-8") as f:
            json.dump({"week": [t_week.isoformat(), t_end.isoformat()], "baseline_from": t0.isoformat(),
                       "matched": len(matched), **{k: v[k] for k in ("spots", "coast", "stepping",
                                                                       "flagged", "reasons")},
                       "changes": changes}, f, indent=1)
    print(md)
    return 0


def run_selftest():
    end = datetime.date(2026, 11, 16)
    t0, tw, te = week_bounds(end)
    assert (t0.isoformat(), tw.isoformat(), te.isoformat()) == (
        "2026-10-12T00:00:00+00:00", "2026-11-09T00:00:00+00:00", "2026-11-16T00:00:00+00:00")

    def hours(start, n, ratio):
        return [{"valid_time": (start + datetime.timedelta(hours=i)).isoformat(), "ratio": ratio}
                for i in range(n)]
    # 144 baseline hours at 3.0, 72 week hours at 1.2: (1.2, 3.0, 72, 144). One short -> None.
    c = spot_change(hours(t0, 144, 3.0) + hours(tw, 72, 1.2) + hours(te, 5, 9.0), tw, te)
    assert c == (1.2, 3.0, 72, 144), c
    assert spot_change(hours(t0, 144, 3.0) + hours(tw, 71, 1.2), tw, te) is None
    assert spot_change(hours(t0, 143, 3.0) + hours(tw, 72, 1.2), tw, te) is None
    # Count rule: 31 spots at -40% and 30 flat. Coast median is the 31st of 61 sorted moves:
    # 0.6 -> -40%, which also fires the coast rule.
    ch = {f"a{i}": (0.6, 1.0, 72, 144) for i in range(31)}
    ch.update({f"b{i}": (1.0, 1.0, 72, 144) for i in range(30)})
    v = verdict(ch)
    assert v["flagged"] and len(v["stepping"]) == 31 and len(v["reasons"]) == 2, v["reasons"]
    # Exactly 30 stepping, coast flat (30 of 61 at -40%): neither rule fires.
    ch = {f"a{i}": (0.6, 1.0, 72, 144) for i in range(30)}
    ch.update({f"b{i}": (1.0, 1.0, 72, 144) for i in range(31)})
    v = verdict(ch)
    assert not v["flagged"] and len(v["stepping"]) == 30 and v["coast"] == 1.0
    # Coast rule alone: every spot down 16% (none past 30%) fires; down 15% exactly does not.
    v = verdict({f"s{i}": (0.84, 1.0, 72, 144) for i in range(10)})
    assert v["flagged"] and v["stepping"] == [] and len(v["reasons"]) == 1
    v = verdict({f"s{i}": (0.85, 1.0, 72, 144) for i in range(10)})
    assert not v["flagged"]
    # A move of exactly 30% is not a step; 30.1% is.
    assert verdict({"x": (1.3, 1.0, 72, 144)})["stepping"] == []
    assert verdict({"x": (0.7, 1.0, 72, 144)})["stepping"] == []
    assert verdict({"x": (0.699, 1.0, 72, 144)})["stepping"] == ["x"]
    md = section(verdict(ch), ch, tw, te)
    assert "No drift: coast-wide median +0.0% over 61 spots; 30 spots moved" in md, md
    assert "| a0 | 0.60 | 1.00 | -40% | 72 / 144 |" in md
    assert "FLAGGED" in section(verdict({f"s{i}": (0.84, 1.0, 72, 144) for i in range(3)}),
                                {f"s{i}": (0.84, 1.0, 72, 144) for i in range(3)}, tw, te)
    assert "No spot had enough hours" in section(verdict({}), {}, tw, te)
    print("self-test: ALL PASS")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--end", type=datetime.date.fromisoformat, default=None,
                    help="the report's end date (exclusive), default today UTC")
    ap.add_argument("--out", default=None, help="the markdown section")
    ap.add_argument("--json", default=None, help="the figures behind it")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        return run_selftest()
    end = a.end or datetime.datetime.now(datetime.timezone.utc).date()
    return run(end, a.out, a.json)


if __name__ == "__main__":
    sys.exit(main())
