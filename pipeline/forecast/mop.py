"""CDIP MOP nearshore forecast integration (Stage 2).

For spots tagged ``swell_window_source == "cdip_mop"`` in spots_enriched.json
(set by ``pipeline.apply_mop_assignments`` from the validated rollout), override
the spot's swell rating with its CDIP MOP point nowcast, run through the SAME
break-response chain as the normal path (interpret.py: face_ft × directional_gain
in the nearshore frame, period quality, chop), while KEEPING the per-hour wind
and tide multipliers the normal rater already computed. Spots without a fresh MOP
read this cycle are left exactly as the orientation path produced them.

This is the productionised form of the validated prototypes
(scripts/mop_blacks_slice.py rate_nearshore + scripts/mop_ca_rollout.py
pull/_norm_epoch); the logic is ported here so the pipeline has no dependency on
scripts/. interpret.py is reused directly for the rating primitives.

Design guarantees (additive + reversible):
  * No-op until a spot carries swell_window_source == "cdip_mop".
  * Any failure (no URL, THREDDS hiccup, empty/forecast-only window, bad rows) →
    that spot keeps its orientation-path rating for the cycle. Never errors,
    never blanks a rating.
  * Reuses the proven hour-bucket join + _norm_epoch fill-rejection so a stale
    window or fill tail can't corrupt the rating.

Standalone batch validation (Part C — self-contained, does NOT write prod):
Fetches each batch spot's MOP nowcast AND a minimal NWPS+tides fallback for the
SAME spots (no prior pipeline run / no forecast_data needed), then prints
MOP→stars vs fallback→stars per overlapping hour + a forced-empty fallback test.
    python -m pipeline.forecast.mop --validate            # ~12 spots across zones (side-by-side)
    python -m pipeline.forecast.mop --validate --batch slug1,slug2,...
    python -m pipeline.forecast.mop --validate --mop-only # skip NWPS fetch (MOP sanity only, fast)
"""
from __future__ import annotations

import argparse
import datetime
import json
import logging
import os
import re
from pathlib import Path

import numpy as np

from ..interpret import (
    M_TO_FT, chop_factors, composite_stars, directional_gain,
    period_quality, rule_keywords, wind_multiplier,
)
from urllib.error import HTTPError, URLError

log = logging.getLogger("pipeline.forecast.mop")

# NO RATING_SOURCE HERE ANY MORE. It existed only to select a period_factor curve for
# face_ft, and mop_stars no longer calls either — see the block comment in mop_stars for
# why. nwps_nearshore keeps its own; this module having none is the point, because a
# constant sitting unused is an invitation to wire it back up.
SWELL_MAX_FREQ_HZ = 0.10       # swell band cutoff for the energy-spectrum split
_SLUG_RE = re.compile(r"[^a-z0-9]+")

# Data files live in scripts/ (Mac analysis artifacts) for the validation path;
# the live pipeline reads everything it needs from spots_enriched.json fields.
_HERE = Path(__file__).resolve()
_ROOT = _HERE.parents[2]
SCRIPTS_DIR = _ROOT / "scripts"
ENRICHED = _ROOT / "pipeline" / "spots_enriched.json"


def _fmt_star(stars):
    """A base rating for the log: one decimal, or "—" for an hour interpret could not rate."""
    return "—" if stars is None else f"{stars:.1f}"


def _slug(name):
    return _SLUG_RE.sub("-", (name or "").lower()).strip("-")


def _iso_to_epoch(iso):
    try:
        return datetime.datetime.fromisoformat(str(iso).replace("Z", "+00:00")).timestamp()
    except (TypeError, ValueError):
        return None


def _norm_epoch(t):
    """Epoch SECONDS, or None if implausible. Tolerates ms; rejects fill/garbage
    (e.g. 9.96e36 from a masked waveTime tail). Ported from mop_ca_rollout."""
    if t is None:
        return None
    try:
        t = float(t)
    except (TypeError, ValueError):
        return None
    if t > 1e12:
        t /= 1000.0
    if not (9.5e8 < t < 4.1e9):
        return None
    return t


def nowcast_url(url):
    """Swap a cached MOP url's flavor to nowcast (reaches the live window)."""
    if not url:
        return url
    for fl in ("_hindcast", "_forecast", "_ecmwf_fc"):
        if fl in url:
            return url.replace(fl, "_nowcast")
    return url


def _split_swell_hs(energy_row, freq):
    """(total_Hs, swell_Hs) from a 1-D energy-density spectrum. Ported verbatim."""
    df = np.gradient(freq)
    m0_total = float(np.nansum(energy_row * df))
    band = freq <= SWELL_MAX_FREQ_HZ
    m0_swell = float(np.nansum(energy_row[band] * df[band]))
    return 4.0 * (max(m0_total, 0) ** 0.5), 4.0 * (max(m0_swell, 0) ** 0.5)


def pull_mop_window(url, t0, t1):
    """MOP rows [{t,hs,tp,dp,swell_hs}] with waveTime in [t0,t1] (epoch sec).
    Real data only — forecast beyond t1 and fill values excluded. Reads only the
    windowed slice over OPeNDAP. Ported from the validated mop_ca_rollout pull."""
    import netCDF4
    nc = netCDF4.Dataset(url)
    try:
        times = np.asarray(nc.variables["waveTime"][:])
        lo = int(np.searchsorted(times, t0))
        hi = int(np.searchsorted(times, t1, side="right"))
        if hi <= lo:
            return []
        freq = np.asarray(nc.variables["waveFrequency"][:]) if "waveFrequency" in nc.variables else None

        def v(n):
            return np.asarray(nc.variables[n][lo:hi]) if n in nc.variables else None

        hs, tp, dp = v("waveHs"), v("waveTp"), v("waveDp")
        ed = v("waveEnergyDensity")
        tsl = times[lo:hi]
        rows = []
        for k in range(hi - lo):
            t = _norm_epoch(tsl[k])
            if t is None or not (t0 <= t <= t1):
                continue
            s_hs = _split_swell_hs(ed[k], freq)[1] if (ed is not None and freq is not None) else None
            rows.append(dict(
                t=t,
                hs=float(hs[k]) if hs is not None else None,
                tp=float(tp[k]) if tp is not None else None,
                dp=float(dp[k]) if dp is not None else None,
                swell_hs=s_hs,
            ))
        return rows
    finally:
        nc.close()


def mop_optimal(spot):
    """The best direction an MOP hour is rated against: ``mop_optimal_swell_dir`` where the spot
    has one, else ``optimal_swell_dir``.

    WHY A SECOND FIELD. MOP's direction is measured at the 10-15 m contour, after the swell has
    bent toward the shore; the surf guides' best direction, which ``optimal_swell_dir`` holds,
    is the open-ocean one the global model (WW3) and NWPS hours are rated in. At a spot whose
    swell bends a lot the two frames differ: last winter's groundswell from 46214 (Point Reyes)
    arrived at Mavericks' MOP point 40 degrees nearer its shore normal (WNW-NW, 290-320,
    became 252-254). One field cannot serve both. Spots without the field are unchanged."""
    v = spot.get("mop_optimal_swell_dir")
    return v if v is not None else spot.get("optimal_swell_dir")


def mop_stars(hs, tp, dp, swell_hs, shore_normal, wind_mult=1.0, tide_mult=1.0,
              arcs=None, optimal=None, chop=None, *, spot=None, wind_dir=None,
              wind_speed=None, median_factor=None):
    """Nearshore-frame star rating for one MOP hour, reusing interpret.py exactly
    (face_ft × directional_gain(dp vs shore-normal), chop from the MOP spectrum,
    period quality), with the per-hour wind/tide multipliers injected from the
    normal rater. Returns (stars, face_ft, dir_gain, chop_mult, period_quality)
    or (None, …) if inputs are unusable.

    With *spot*, the strong-wind cap and the beach-break ceiling apply (interpret.rule_keywords)
    from the hour's *wind_dir* / *wind_speed* (m/s) at period *tp*. The face here is MOP's own
    height, so it counts as calibrated with factor 1.0: the ceiling reads it as it is, and with
    *median_factor* M the size credit reads it at x M, the yardstick every calibrated spot is
    sized on."""
    if hs is None or tp is None or dp is None or shore_normal is None:
        return None, None, None, None, None
    # SAME GEOMETRIC FRAME as the selection, matching nwps_stars. This used to pass
    # `[], shore_normal, shore_normal` — empty arcs with the shore normal in the
    # optimal_swell_dir slot — which made directional_gain's arc branch unreachable.
    # arcs/optimal default to the old behaviour for callers with no spot geometry.
    dg = directional_gain(dp, arcs or [],
                          optimal if optimal is not None else shore_normal,
                          shore_normal)
    # NO period_factor ON THIS PATH, DELIBERATELY. DO NOT RE-ADD IT.
    #
    # This used to be `face_ft(hs, tp, RATING_SOURCE)`, i.e. hs * period_factor(tp) *
    # M_TO_FT, and that made the 48 MOP-tier spots publish ~16% more than the 132
    # MOP-corrected spots at the same MOP height — 21.6% of their hours at 3+ stars
    # against 9.1%. The two tiers were reading off the same MOP number and disagreeing
    # about what it meant.
    #
    # WHY REMOVED RATHER THAN CORRECTED LIKE THE OTHER 132. The correction is measured as
    # median(face_ft / (MOP Hs x M_TO_FT)) over a spot's hours. On this path face_ft IS
    # MOP Hs x period_factor(tp) x M_TO_FT, so MOP Hs cancels identically and the measured
    # factor reduces to median(period_factor(tp)) — nothing about the spot, only what
    # periods happened to arrive during the measurement window. Confirmed empirically: the
    # measured 12.6 s ratio of 1.16 against period_factor(12.6, "ww3") = 1.165 over 6,336
    # spot-hours. Measuring it would spend a THREDDS sweep to recover a number this file
    # can compute, and would then freeze it: a constant divisor applied at an hour whose Tp
    # differs from the window median carries a -14% / +11% period-dependent error, where
    # removing the term outright is exact at every Tp.
    #
    # WHAT THIS TIER NOW PUBLISHES is MOP nearshore significant wave height in feet, which
    # is what the 132 corrected spots converge on too. That is why the label is SWELL
    # HEIGHT and not face: CDIP publishes this at the 10-15 m contour, generally outside
    # the surf zone. Re-adding period_factor here would silently reintroduce the tier gap
    # AND make the label wrong again.
    face = hs * M_TO_FT
    eff = face * dg
    # ONE computation yielding both the ratio and the multiplier, matching nwps_stars.
    # *chop* lets the caller pass the pair it already computed; when None this derives the
    # same pair from the same inputs via the same function, so the two cannot diverge.
    # The old `swell_hs if swell_hs else hs` idiom could not distinguish None from 0.0 and
    # scored a present-but-zero swell_hs as mult 1.00 where rate_spot gave 0.30.
    cr, cm = chop if chop is not None else chop_factors(hs, swell_hs)
    pq = period_quality(tp)
    # FACTOR 1.0: this face is MOP's own height, the reference every factor was measured
    # against, so on the calibrated yardstick it is sized at x M (rule_keywords).
    rules = ({} if spot is None
             else rule_keywords(spot, wind_dir, wind_speed, tp, eff, 1.0, median_factor))
    stars = composite_stars(eff, wind_mult, tide_mult, cm, pq, **rules)
    return stars, face, dg, cm, pq


def mop_swell_by_hour(spot, days_back=2, days_fwd=8):
    """{hour_bucket: (hs,tp,dp,swell_hs)} from the spot's MOP nowcast around now,
    or None on any failure / no usable rows. hour_bucket = floor(epoch/3600)."""
    url = spot.get("mop_nowcast_url") or nowcast_url(spot.get("mop_point_url"))
    if not url:
        return None
    now = datetime.datetime.now(datetime.timezone.utc).timestamp()
    rows = pull_mop_window(url, now - days_back * 86400, now + days_fwd * 86400)
    out = {}
    for r in rows:
        if r["tp"] and r["dp"] is not None and r["hs"] is not None:
            out[int(r["t"] // 3600)] = (r["hs"], r["tp"], r["dp"], r["swell_hs"])
    return out or None


def apply_mop_overrides(ratings, spots, *, dry_run=False, only=None, _fetch=mop_swell_by_hour,
                        median_factor=None):
    """Override the swell rating of every cdip_mop spot with its MOP nowcast, for
    the hours MOP covers, keeping each hour's wind/tide. Mutates *ratings* in
    place unless dry_run. *only* = a set of slugs to restrict to (batch). *_fetch*
    is injectable for tests. Returns stats {fed, fell_back, errored, details}."""
    fed = fell_back = errored = 0
    details = []
    for s in spots:
        if s.get("swell_window_source") != "cdip_mop":
            continue
        name = s.get("name")
        slug = _slug(name)
        if only is not None and slug not in only:
            continue
        entries = ratings.get(name)
        if not entries:
            details.append((slug, "no base ratings (skip)", 0))
            continue
        sn = s.get("mop_shore_normal")
        if sn is None:
            sn = s.get("orientation_deg")
        try:
            mop = _fetch(s)
        except (HTTPError, URLError, OSError, KeyError, ValueError) as e:  # never let MOP break a spot
            errored += 1
            details.append((slug, f"error: {type(e).__name__} → fallback", 0))
            continue
        if not mop:
            fell_back += 1
            details.append((slug, "no fresh MOP data → fallback", 0))
            continue
        n_over = 0
        for e in entries:
            t = _norm_epoch(_iso_to_epoch(e.get("valid_time")))
            if t is None:
                continue
            k = int(t // 3600)
            m = mop.get(k) or mop.get(k - 1) or mop.get(k + 1)
            if not m:
                continue
            hs, tp, dp, swh = m
            # Chop computed ONCE and both halves persisted — this override replaces the
            # height the rating is built from, so rate_spot's chop_ratio no longer
            # describes this row. On this path the divergence was wider still: the ratio
            # came from NWPS shts while the multiplier came from a CDIP spectral integral.
            cr, cm_pair = chop_factors(hs, swh)
            # Re-judge the wind cap against this row's actual chop — see the twin comment
            # in apply_nwps_overrides. Kept untouched when wind or offshore bearing is
            # absent rather than guessed at.
            wdir, wspd = e.get("wind_dir"), e.get("wind_speed")
            offshore = s.get("offshore_wind_deg")
            wm_eff = e.get("wind_mult", 1.0)
            if wdir is not None and wspd is not None and offshore is not None:
                wm_eff = wind_multiplier(float(wdir), float(wspd), offshore, cr)
            st, face, dg, cm, pq = mop_stars(hs, tp, dp, swh, sn,
                                             wm_eff, e.get("tide_mult", 1.0),
                                             arcs=s.get("swell_window_arcs"),
                                             optimal=mop_optimal(s),
                                             chop=(cr, cm_pair), spot=s,
                                             wind_dir=wdir, wind_speed=wspd,
                                             median_factor=median_factor)
            if st is None:
                continue
            if not dry_run:
                e.update(
                    face_ft=round(face, 2), dir_gain=round(dg, 3),
                    chop_ratio=cr, chop_mult=round(cm, 3),
                    wind_mult=round(wm_eff, 3),
                    period_quality=round(pq, 3), effective_size_ft=round(face * dg, 2),
                    stars=st, swell_dp=round(dp, 3), swell_tp=round(tp, 3),
                    swell_hs=round(swh, 3) if swh is not None else None,
                    swell_source="cdip_mop",
                )
            n_over += 1
        if n_over:
            fed += 1
            details.append((slug, f"{n_over} hrs MOP-fed", n_over))
        else:
            fell_back += 1
            details.append((slug, "MOP had no overlapping hour → fallback", 0))
    return {"fed": fed, "fell_back": fell_back, "errored": errored, "details": details}


# --------------------------------------------------------------------------- #
# Part C — batch validation (dry/staging; prints MOP vs fallback, no prod write)#
# --------------------------------------------------------------------------- #
def _load_consume_spots():
    """FULL enriched spot dicts for every CONSUME spot (so the fallback rater has
    nwps_wfo / arcs / optimal / tide-station), with the MOP fields injected so the
    batch is validated WITHOUT applying Part A first. Carries _zone for display."""
    vpath, mpath = SCRIPTS_DIR / "mop_ca_verdicts.json", SCRIPTS_DIR / "mop_points.json"
    if not vpath.exists() or not mpath.exists():
        return None, f"need {vpath.name} + {mpath.name} in scripts/ (Mac artifacts from the rollout)"
    verdicts = json.loads(vpath.read_text()).get("spots", [])
    points = json.loads(mpath.read_text())
    roster = {_slug(s["name"]): s for s in json.loads(ENRICHED.read_text())}
    out = []
    for r in verdicts:
        if not r.get("consume"):
            continue
        rs = roster.get(r["slug"])
        pt = points.get(str(r.get("mop_point")))
        if not rs or not pt or not nowcast_url(pt.get("url")):
            continue
        s = dict(rs)  # full enriched spot (nwps_wfo, arcs, optimal, tide station, …)
        s.update(swell_window_source="cdip_mop", mop_point_id=r.get("mop_point"),
                 mop_shore_normal=r.get("shore_normal"),
                 mop_nowcast_url=nowcast_url(pt.get("url")), _zone=r.get("zone"))
        out.append(s)
    return out, None


def _fetch_fallback(chosen):
    """Fallback baseline = NWPS + tides for ONLY these spots' WFOs (WW3/buoys
    skipped → interpret's NWPS path). Lazy import (needs cfgrib); input_path stays
    None so spots_enriched.json is NOT written. Returns ratings dict or None."""
    from ..interpret import compute_ratings
    from . import nwps as nwps_mod, tides as tides_mod
    wfos = sorted({s.get("nwps_wfo") for s in chosen if s.get("nwps_wfo")})
    print(f"fetching NWPS ({len(wfos)} WFOs: {','.join(wfos) or '—'}) + tides for the batch "
          f"(fallback baseline; writes only transient forecast_data/, not prod)…", flush=True)
    nwps = nwps_mod.fetch(chosen)        # input_path=None → no spots_enriched.json write
    tides = tides_mod.fetch(chosen)
    fb = compute_ratings(chosen, nwps, tides, {}, {})
    print(f"  fallback ready: {len(fb)} spots rated via the NWPS path\n", flush=True)
    return fb


def _overlap_hours(mop, entries):
    """(first (t, mop_tuple, entry) that overlaps, total overlap count)."""
    first, n = None, 0
    for e in entries:
        t = _norm_epoch(_iso_to_epoch(e.get("valid_time")))
        if t is None:
            continue
        k = int(t // 3600)
        m = mop.get(k) or mop.get(k - 1) or mop.get(k + 1)
        if m:
            n += 1
            if first is None:
                first = (t, m, e)
    return first, n


def validate_batch(batch=None, n_per_zone=3, with_fallback=True):
    """Part C — self-contained batch validation. Fetches each spot's MOP nowcast
    and (unless --mop-only) a minimal NWPS+tides fallback for the SAME spots, then
    prints MOP→stars vs fallback→stars per overlapping hour, plus a forced-empty
    fallback test. No prior pipeline run, no prod write."""
    spots, err = _load_consume_spots()
    if spots is None:
        print(err)
        return 3
    if batch:
        want = set(batch)
        chosen = [s for s in spots if _slug(s["name"]) in want]
    else:
        chosen, seen = [], {}
        for s in sorted(spots, key=lambda s: (s.get("_zone") or "Z", _slug(s["name"]))):
            z = s.get("_zone") or "UNKNOWN"
            if seen.get(z, 0) < n_per_zone:
                chosen.append(s); seen[z] = seen.get(z, 0) + 1
    if not chosen:
        print("no matching CONSUME spots in mop_ca_verdicts.json")
        return 2
    print(f"Part C batch validation — {len(chosen)} cdip_mop spots, self-contained (no prior run, no prod write)\n")

    mop_maps = {}
    for s in chosen:
        try:
            mop_maps[s["name"]] = mop_swell_by_hour(s)
        except (HTTPError, URLError, OSError) as e:
            mop_maps[s["name"]] = None
            print(f"  {_slug(s['name'])}: MOP fetch error {type(e).__name__}", flush=True)

    fb = None
    if with_fallback:
        try:
            fb = _fetch_fallback(chosen)
        except Exception as e:  # noqa: BLE001  cfgrib/NOMADS/etc → degrade to MOP-only
            print(f"  ⚠ fallback fetch unavailable ({type(e).__name__}: {e}) — "
                  f"MOP-only sanity; the side-by-side comparison needs a CI run.\n")
    else:
        print("(--mop-only: skipping the NWPS fetch — MOP sanity only)\n")

    if fb is not None:
        print(f"  {'slug':24}{'zone':8}{'pt':>6}  {'when (UTC)':16}{'Hs':>5}{'Tp':>4}{'Dp':>5}"
              f"{'MOP★':>6}{'fb★':>6}{'ovlp':>5}  note")
    else:
        print(f"  {'slug':24}{'zone':8}{'pt':>6}  {'when (UTC)':16}{'Hs':>5}{'Tp':>4}{'Dp':>5}"
              f"{'MOP★':>6}{'★range':>10}  sanity")

    fed = fell = 0
    for s in chosen:
        name, slug, zone, pid = s["name"], _slug(s["name"]), (s.get("_zone") or "—"), s.get("mop_point_id")
        sn = s.get("mop_shore_normal") if s.get("mop_shore_normal") is not None else s.get("orientation_deg")
        mop = mop_maps.get(name)
        blank = f"{'':16}{'':5}{'':4}{'':5}{'':6}"
        if not mop:
            extra = f"{'':6}{'':5}  no MOP this cycle → fallback" if fb is not None else f"{'':10}  no MOP this cycle"
            print(f"  {slug:24}{zone:8}{str(pid):>6}  {blank}{extra}")
            fell += 1
            continue
        if fb is not None:
            first, n_ovlp = _overlap_hours(mop, fb.get(name) or [])
            if first:
                t, (hs, tp, dp, swh), e = first
                st, *_ = mop_stars(hs, tp, dp, swh, sn, e.get("wind_mult", 1.0), e.get("tide_mult", 1.0),
                                   arcs=s.get("swell_window_arcs"), optimal=mop_optimal(s))
                when = datetime.datetime.utcfromtimestamp(t).strftime("%Y-%m-%d %H:%M")
                print(f"  {slug:24}{zone:8}{str(pid):>6}  {when:16}{hs:5.2f}{tp:4.0f}{dp:5.0f}"
                      f"{_fmt_star(st):>6}{_fmt_star(e.get('stars')):>6}{n_ovlp:5d}  MOP-fed")
                fed += 1
            else:
                k = max(mop); hs, tp, dp, swh = mop[k]
                st, *_ = mop_stars(hs, tp, dp, swh, sn,
                                   arcs=s.get("swell_window_arcs"), optimal=mop_optimal(s))
                when = datetime.datetime.utcfromtimestamp(k * 3600).strftime("%Y-%m-%d %H:%M")
                print(f"  {slug:24}{zone:8}{str(pid):>6}  {when:16}{hs:5.2f}{tp:4.0f}{dp:5.0f}"
                      f"{st:6.1f}{'   -- ':>6}{0:5d}  MOP data but no forecast-hour overlap (horizon) → fallback")
                fell += 1
        else:
            vals = list(mop.values())
            stars = [x for x in (mop_stars(h, tp, dp, swh, sn,
                                           arcs=s.get("swell_window_arcs"),
                                           optimal=mop_optimal(s))[0]
                                 for (h, tp, dp, swh) in vals) if x is not None]
            k = max(mop); hs, tp, dp, swh = mop[k]
            st0 = mop_stars(hs, tp, dp, swh, sn,
                            arcs=s.get("swell_window_arcs"), optimal=mop_optimal(s))[0]
            phys = (all(0 <= h <= 12 for h, _, _, _ in vals) and all(2 <= tp <= 30 for _, tp, _, _ in vals)
                    and all(0 <= dp <= 360 for _, _, dp, _ in vals) and all(1 <= x <= 5 for x in stars))
            when = datetime.datetime.utcfromtimestamp(k * 3600).strftime("%Y-%m-%d %H:%M")
            rng = f"{min(stars):.1f}-{max(stars):.1f}" if stars else "n/a"
            print(f"  {slug:24}{zone:8}{str(pid):>6}  {when:16}{hs:5.2f}{tp:4.0f}{dp:5.0f}"
                  f"{st0 if st0 is not None else 0:6.1f}{rng:>10}  {'OK' if phys else '⚠ non-physical'}")
            fed += 1

    # forced-empty test — the per-cycle fallback must engage, never error or blank
    print("\nforced-empty MOP test (fallback must engage, no error/blank):")
    tname = chosen[0]["name"]
    test = {tname: [dict(valid_time="2026-06-27T12:00:00Z", stars=2.5, wind_mult=1.0, tide_mult=1.0)]}
    st = apply_mop_overrides(test, [dict(chosen[0], swell_window_source="cdip_mop")], _fetch=lambda _s: None)
    ok = st["fell_back"] == 1 and st["errored"] == 0 and test[tname][0]["stars"] == 2.5
    print(f"  empty MOP → fed={st['fed']} fell_back={st['fell_back']} errored={st['errored']}; "
          f"base stars preserved: {'YES' if ok else 'NO'}")

    note = "" if fb is not None else "  (side-by-side fallback needs a CI run — NWPS not fetchable here)"
    print(f"\nbatch: {fed} MOP-fed/sane, {fell} fall back, of {len(chosen)} shown "
          f"(total CONSUME: {sum(1 for s in spots)}). Review before flipping. No prod written.{note}")
    print("note: MOP nowcast covers recent→now, so side-by-side overlap is the near-now hours; the "
          "forecast horizon stays NWPS/WW3. mop_stars monotonicity is proven in --selftest.")
    return 0


def _selftest():
    ok = True

    def check(n, c):
        nonlocal ok; ok = ok and c; print(f"  {'PASS' if c else 'FAIL'}  {n}")

    check("nowcast_url swap", nowcast_url("x/D0045_hindcast.nc") == "x/D0045_nowcast.nc")
    check("norm_epoch ms->s", _norm_epoch(1767225600000) == 1767225600)
    check("norm_epoch rejects fill", _norm_epoch(9.969e36) is None)
    check("iso->epoch", abs(_iso_to_epoch("2026-01-01T00:00:00Z") - 1767225600) < 1)

    st, face, dg, cm, pq = mop_stars(2.0, 15, 270, 1.9, 270, 1.0, 1.0)
    st_off, *_ = mop_stars(2.0, 15, 180, 1.9, 270, 1.0, 1.0)   # 90° off-axis
    check(f"mop_stars on-axis > off-axis ({st} > {st_off})", st > st_off)
    check("mop_stars unusable -> None", mop_stars(None, 15, 270, 1.9, 270)[0] is None)
    # wind/tide injected: a wind penalty lowers stars vs neutral
    st_neutral, *_ = mop_stars(2.0, 15, 270, 1.9, 270, 1.0, 1.0)
    st_windy, *_ = mop_stars(2.0, 15, 270, 1.9, 270, 0.5, 1.0)
    check(f"wind_mult injected ({st_windy} < {st_neutral})", st_windy < st_neutral)

    # apply_mop_overrides: MOP-fed for overlapping hour, fallback otherwise, all reversible
    base = 1767225600
    spots = [{"name": "Test Spot", "swell_window_source": "cdip_mop",
              "mop_shore_normal": 270, "orientation_deg": 270, "mop_nowcast_url": "x"}]
    ratings = {"Test Spot": [
        {"valid_time": "2026-01-01T00:00:00Z", "stars": 1.0, "wind_mult": 1.0, "tide_mult": 1.0},
        {"valid_time": "2030-01-01T00:00:00Z", "stars": 1.0, "wind_mult": 1.0, "tide_mult": 1.0},  # no MOP
    ]}
    fake = {int(base // 3600): (2.0, 16, 270, 1.9)}   # only the first hour has MOP
    stats = apply_mop_overrides(ratings, spots, _fetch=lambda _s: fake)
    e0, e1 = ratings["Test Spot"]
    check(f"override: 1 spot fed ({stats['fed']})", stats["fed"] == 1)
    check("override hour got cdip_mop swell_source", e0["swell_source"] == "cdip_mop" and e0["stars"] != 1.0)
    check("non-overlapping hour untouched (reversible)", "swell_source" not in e1 and e1["stars"] == 1.0)
    nstats = apply_mop_overrides({"Test Spot": [dict(e0)]}, spots, _fetch=lambda _s: None)
    check("no MOP -> fell_back, no error", nstats["fell_back"] == 1 and nstats["errored"] == 0)
    estats = apply_mop_overrides({"Test Spot": [dict(e0)]}, spots,
                                 _fetch=lambda _s: (_ for _ in ()).throw(OSError("thredds")))
    check("MOP error -> errored, never raises", estats["errored"] == 1)
    # non-cdip_mop spot is ignored entirely
    plain = apply_mop_overrides({"P": [{"valid_time": "2026-01-01T00:00:00Z", "stars": 3.0}]},
                                [{"name": "P", "swell_window_source": "orientation_derived"}],
                                _fetch=lambda _s: fake)
    check("non-cdip_mop spot ignored", plain["fed"] == 0 and plain["fell_back"] == 0)

    print("\nself-test:", "ALL PASS — MOP rating + additive/reversible override sound." if ok else "FAILURES")
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--validate", action="store_true", help="Part C batch validation (no prod write)")
    ap.add_argument("--batch", default=None, help="comma-separated slugs to validate (default: ~3/zone)")
    ap.add_argument("--mop-only", action="store_true",
                    help="skip the NWPS fallback fetch — MOP sanity only (fast; no side-by-side)")
    a = ap.parse_args(argv)
    if a.selftest:
        return _selftest()
    if a.validate:
        return validate_batch(a.batch.split(",") if a.batch else None, with_fallback=not a.mop_only)
    ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
