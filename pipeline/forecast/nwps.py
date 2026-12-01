"""NWPS (Nearshore Wave Prediction System) forecast fetcher.

NOAA's operational SWAN wave model produces forecaster-triggered runs at each
coastal Weather Forecast Office (WFO). WFOs are grouped under an NWS region
(er/sr/wr/pr/ar) on NOMADS, so the download path is
``{region}.{YYYYMMDD}/{wfo}/{HH}/CG1/nwps.t{HH}z.cg1.{wfo}.grib2`` (NWPS v1.5's name, from
2026-11-09 12Z; see _grib_filename).

Downloads flow through NOMADS's grib_filter CGI (``filter_{region}nwps.pl``)
so we pull only a handful of variables — HTSGW, PERPW, DIRPW, SWELL, SWPER,
SWDIR, WIND, WDIR — which shrinks a per-WFO run from 100–300 MB to 30–50 MB.

For every spot we:

1. Resolve the WFO by state + lat/lng and persist ``nwps_wfo`` to
   spots_enriched.json.
2. Group spots by WFO, fetch the region's grib_filter listing once, take the
   newest (date, HH) tuple that lists this WFO, download the subsetted GRIB,
   and cache it.
3. Open the GRIB2 with xarray + cfgrib, merge all param groups, and extract
   the nearest grid point's full time series per spot.
4. Write ``pipeline/forecast_data/nwps.json`` keyed by spot name.

WHICH COPY WAS READ. An office can post a cycle twice, and NOMADS then serves either copy from
the same URL for a day or more (MFR 2026-11-07 12Z: 55,879,399 bytes last modified 19:07:09Z,
and 43,017,313 bytes last modified 20:01:05Z). Each filter download is therefore recorded:
the subset's size and SHA-256 (what was read, whichever server answered), the filter
response's headers, and a HEAD on the full CG1 file just after (Last-Modified and size; it may
reach another server, so it is context, not proof). One ``NWPSREAD {json}`` log line per read,
and ``pipeline/forecast_data/nwps_reads.json`` for db_import's nwps_cycle_reads (migration 028).

HOW FRESH. One ``NWPSFRESH {json}`` line per office: the newest cycle listed, the cycle read,
hours behind, its age, and the newer cycles that failed and why. Any office behind, without a
cycle, or reading a cycle 24 h old or more gets a log warning, and the run prints one
``::warning::`` line naming them all (see freshness / report_freshness).

Requires the eccodes system lib (``apt install libeccodes0`` on Debian/Ubuntu;
``brew install eccodes`` on macOS).
"""
from __future__ import annotations

import hashlib
import json
import logging
import math
import os
import re
import time
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import NamedTuple

import requests

from ..config import (
    NWPS_CACHE_DIR,
    NWPS_CYCLE_LOOKBACK,
    NWPS_FORECAST_FILE,
    NWPS_FRESHNESS_FILE,
    NWPS_GRIB_FILTER_BASE,
    NWPS_GRIB_VARS,
    NWPS_NOMADS_BASE,
    NWPS_READS_FILE,
    WFO_TO_REGION,
)
from ..http import session

log = logging.getLogger(__name__)

# Sample points moved on purpose, measured against a buoy (apply_nwps_assignments writes them
# into spots_enriched.json). A baked node listed here is sampled beyond the far cap by design,
# so the fetcher logs it at INFO instead of warning on every run.
NWPS_NODE_OVERRIDES = Path(__file__).resolve().parents[1] / "data" / "nwps_node_overrides.json"
_SLUG_RE = re.compile(r"[^a-z0-9]+")


def deliberate_nodes(path: Path | None = None) -> dict[str, tuple[float, float]]:
    """{slug: (node lat, node lng)} of the moves in nwps_node_overrides.json, or {} when the
    file is absent."""
    path = NWPS_NODE_OVERRIDES if path is None else path
    if not path.exists():
        return {}
    overrides = json.loads(path.read_text()).get("overrides") or {}
    return {slug: (float(o["nwps_node_lat"]), float(o["nwps_node_lng"]))
            for slug, o in overrides.items()}


def _spot_slug(name: str | None) -> str:
    return _SLUG_RE.sub("-", (name or "").lower()).strip("-")


# ---------------------------------------------------------------------------
# WFO assignment
# ---------------------------------------------------------------------------

# Known NWPS-capable WFO codes (subset relevant to US surfing coast).
KNOWN_WFOS = frozenset({
    "sgx", "lox", "mtr", "eka",
    "mfr", "pqr", "sew",
    "hfo",
    "mfl", "tbw", "jax", "mlb",
    "mhx", "ilm", "chs",
    "akq", "phi", "okx", "box", "gyx", "car",
    "bro", "crp", "hgx",
    "sju",
})


def assign_wfo(state: str | None, lat: float, lng: float) -> str | None:
    """Return the NWPS WFO code for a coastal spot, or None if unmapped.

    Splits are lat/lng-based since several states span multiple WFOs.
    """
    s = (state or "").strip()

    if s == "Hawaii":
        return "hfo"
    if s == "Puerto Rico":
        return "sju"

    if s == "California":
        # SGX: San Diego county (≤ ~33.5°N)
        # LOX: Orange / LA / Ventura / Santa Barbara (≤ ~34.9°N)
        # MTR: Monterey / Bay Area / northern coast (≤ ~39.0°N)
        # EKA: Eureka and north
        if lat < 33.55:
            return "sgx"
        if lat < 34.9:
            return "lox"
        if lat < 39.0:
            return "mtr"
        return "eka"

    if s == "Oregon":
        # MFR: southern OR (≤ ~43.5°N), PQR: northern OR / SW WA
        return "mfr" if lat < 43.5 else "pqr"

    if s == "Washington":
        # PQR covers the southern WA outer coast; SEW covers the outer coast
        # north of ~46.7°N plus the inner Puget Sound waters.
        if lng > -123.5:
            return "sew"
        return "pqr" if lat < 46.7 else "sew"

    if s == "Florida":
        # Florida Keys (south of ~25.5°N) — mfl regardless of longitude.
        if lat < 25.5:
            return "mfl"
        # Peninsular west vs east split: the geographic median of the
        # peninsula sits around lng = -81.7. West of that is Gulf (tbw);
        # east is Atlantic (mfl/mlb/jax by latitude).
        if lng < -81.7:
            return "tbw"
        if lat < 27.1:
            return "mfl"   # Miami / Palm Beach south
        if lat < 28.7:
            return "mlb"   # Melbourne (covers Sebastian → Daytona)
        return "jax"       # Jacksonville

    if s == "North Carolina":
        # MHX covers Outer Banks / Hatteras / northern NC coast.
        # ILM covers Wilmington / Topsail / southern NC coast.
        return "mhx" if lat >= 35.0 else "ilm"

    if s in ("South Carolina", "Georgia"):
        return "chs"

    if s in ("Virginia", "Maryland"):
        return "akq"

    if s in ("Delaware", "New Jersey", "Pennsylvania"):
        return "phi"

    if s in ("New York", "Connecticut"):
        return "okx"

    if s in ("Rhode Island", "Massachusetts"):
        return "box"

    if s == "New Hampshire":
        return "gyx"   # Gray/Portland ME WFO covers the NH coast

    if s == "Maine":
        # GYX: southern Maine. CAR: Caribou / far northern Maine (rare for surf).
        return "car" if lat > 45.5 else "gyx"

    if s == "Texas":
        if lat < 27.0:
            return "bro"   # Brownsville
        if lat < 28.5:
            return "crp"   # Corpus Christi
        return "hgx"       # Houston / Galveston

    return None


def apply_wfos(spots: list[dict]) -> dict[str, int]:
    """Populate `nwps_wfo` on each spot in place. Returns per-WFO spot counts."""
    counts: dict[str, int] = {}
    unmapped = 0
    for s in spots:
        if "nwps_wfo" in s and s["nwps_wfo"]:
            w = s["nwps_wfo"]
        else:
            w = assign_wfo(s.get("region_hint"), s.get("lat"), s.get("lng"))
            s["nwps_wfo"] = w
        if w is None:
            unmapped += 1
        else:
            counts[w] = counts.get(w, 0) + 1
    if unmapped:
        log.info("nwps: %d spots have no WFO (unmapped region) — they will be skipped", unmapped)
    return counts


# ---------------------------------------------------------------------------
# Cycle selection + GRIB download
# ---------------------------------------------------------------------------

def _grib_filename(wfo: str, date_ymd: str, hh: str) -> str:
    """The CG1 file's name inside its cycle folder (the folder carries the date).

    NWPS v1.5 (NWS SCN 26-91, from the 2026-11-09 12Z run) renamed every output file, and
    NOMADS renamed the cycles it still holds to match. The old name,
    ``{wfo}_nwps_CG1_{YYYYMMDD}_{HH}00.grib2``, now gets a 404 from the file server and a 500
    from grib_filter ("Filename does not match legal pattern"); every run from 2026-11-09
    23:23Z fell back to older cycles or got none because of it.
    """
    return f"nwps.t{hh}z.cg1.{wfo}.grib2"


def _grib_dir_path(region: str, wfo: str, date_ymd: str, hh: str) -> str:
    """The ``dir`` query-param value the grib_filter CGI expects."""
    return f"/{region}.{date_ymd}/{wfo}/{hh}/CG1"


def _grib_path(wfo: str, date_ymd: str, hh: str) -> Path:
    return NWPS_CACHE_DIR / f"{wfo}_{date_ymd}_{hh}.grib2"


def _direct_grib_url(region: str, wfo: str, date_ymd: str, hh: str) -> str:
    """Full-file URL on NOMADS (useful for manual verification / debugging)."""
    return (
        f"{NWPS_NOMADS_BASE}/{region}.{date_ymd}/{wfo}/{hh}/CG1/"
        f"{_grib_filename(wfo, date_ymd, hh)}"
    )


def _filter_url(region: str) -> str:
    return f"{NWPS_GRIB_FILTER_BASE}/filter_{region}nwps.pl"


def _filter_download_params(region: str, wfo: str, date_ymd: str, hh: str) -> dict:
    """Query params for the grib_filter download with variable + level subsetting."""
    params = {
        "file": _grib_filename(wfo, date_ymd, hh),
        "dir": _grib_dir_path(region, wfo, date_ymd, hh),
    }
    for var in NWPS_GRIB_VARS:
        params[f"var_{var}"] = "on"
    # NWPS wave/wind variables live at surface.
    params["lev_surface"] = "on"
    return params


# ---------------------------------------------------------------------------
# Cycle discovery via the NOMADS Apache directory listing
# ---------------------------------------------------------------------------
#
# The grib_filter CGI page is populated by JavaScript (its initial HTML
# doesn't contain the directory options), so scraping it returns nothing.
# The /pub/data/nccf/com/nwps/prod/ tree, by contrast, is a plain Apache
# autoindex — the HTML has <a href="name/"> links we can parse with a regex.

_DATE_HREF_RE = re.compile(r'href="([a-z]{2})\.(\d{8})/"', re.IGNORECASE)
_HH_HREF_RE = re.compile(r'href="(\d{2})/"')


# THREE ANSWERS, NOT TWO. A listing request can tell us the folder holds these cycles, tell
# us the folder is not there, or tell us nothing — and the old code folded the last two
# together. _get_text returned None for a failure, _list_wfo_cycles turned that None into []
# ("this office has not run today"), lru_cache kept the [] for the rest of the run, and
# candidate_cycles fell back to yesterday. Yesterday's older cycle then overwrote newer rows:
# sju four times in the 7 days to 2026-09-23, each a 60 s read timeout on the first NOMADS
# request after sgx's seven-minute extraction.
#
#   LISTED   200. The folder exists and its links are what it holds (which may be nothing).
#   ABSENT   403 or 404. The folder is not there. NOMADS answers 403, not 404, for a path that
#            does not exist (every afc folder on every date), so on either answer, falling back
#            to the previous day is CORRECT.
#   UNKNOWN  a timeout, a connection error, a 5xx — or any other status, since only 200, 403
#            and 404 carry a meaning here. We learned nothing, so nothing may be concluded:
#            retried on a FRESH connection, never cached, and if still unknown the office is
#            skipped for the run, its rows left as they are, rather than fed an older cycle.
LISTED, ABSENT, UNKNOWN = "listed", "absent", "unknown"
LISTING_ATTEMPTS = 3
LISTING_RETRY_WAIT_S = (5.0, 15.0)     # before the 2nd and the 3rd attempt
_sleep = time.sleep                    # a seam, so the tests do not wait


class Listing(NamedTuple):
    state: str          # LISTED | ABSENT | UNKNOWN
    text: str = ""      # the index HTML, LISTED only
    detail: str = ""    # what the server said, for the log


def _listing_once(sess, url: str, timeout) -> Listing:
    try:
        resp = sess.get(url, timeout=timeout, allow_redirects=True)
    except Exception as e:  # noqa: BLE001 — every transport failure is UNKNOWN
        return Listing(UNKNOWN, detail=f"{type(e).__name__}: {e}")
    if resp.status_code == 200:
        return Listing(LISTED, resp.text)
    if resp.status_code in (403, 404):
        return Listing(ABSENT, detail=f"HTTP {resp.status_code}")
    return Listing(UNKNOWN, detail=f"HTTP {resp.status_code}")


def _fetch_listing(url: str) -> Listing:
    """GET a NOMADS index and classify the answer. UNKNOWN is retried on a new connection.

    The first attempt uses the shared session. A retry never does: the sju timeouts were all
    the first request after a seven-minute idle, which fits a pooled connection that died while
    idle, so a retry on the same pool could hand back the same dead socket.
    """
    got = _listing_once(session(), url, timeout=60)
    attempts = 1
    while got.state == UNKNOWN and attempts < LISTING_ATTEMPTS:
        log.warning("nwps: listing %s unknown (%s) — retrying on a fresh connection",
                    url, got.detail)
        _sleep(LISTING_RETRY_WAIT_S[attempts - 1])
        with requests.Session() as fresh:
            fresh.headers.update(session().headers)
            got = _listing_once(fresh, url, timeout=(10, 60))
        attempts += 1
    if got.state == UNKNOWN:
        log.warning("nwps: listing %s still unknown after %d attempts (%s)",
                    url, attempts, got.detail)
    return got


# Only a LISTED answer is cached, and only for this process. A failure is never remembered:
# remembering one is how a single timeout became a whole run's fallback to yesterday.
_root_dates_cache: dict[str, list[str]] | None = None
_wfo_cycles_cache: dict[tuple[str, str, str], "CycleListing"] = {}


def _clear_listing_caches() -> None:
    global _root_dates_cache
    _root_dates_cache = None
    _wfo_cycles_cache.clear()


def _list_root_dates() -> dict[str, list[str]] | None:
    """{region_code: [YYYYMMDD newest-first]} from the NOMADS root index at
    /pub/data/nccf/com/nwps/prod/, or None when that index could not be read. A root that
    answers 403 or 404 is None too: the tree is always there, so its absence says the URL is
    wrong, not that there is nothing to fetch.
    """
    global _root_dates_cache
    if _root_dates_cache is not None:
        return _root_dates_cache
    got = _fetch_listing(f"{NWPS_NOMADS_BASE}/")
    if got.state != LISTED:
        log.warning("nwps: NOMADS root index not read (%s %s)", got.state, got.detail)
        return None
    out: dict[str, list[str]] = {}
    for region, date in _DATE_HREF_RE.findall(got.text):
        out.setdefault(region.lower(), []).append(date)
    for dates in out.values():
        dates.sort(reverse=True)  # newest first
    log.info(
        "nwps: NOMADS root lists dates for %d regions — %s",
        len(out), ", ".join(f"{r}:{len(d)}" for r, d in sorted(out.items())),
    )
    if not out:
        snippet = got.text[:400].replace("\n", " ")
        log.info("nwps: root listing yielded nothing; first 400 chars: %s", snippet)
    _root_dates_cache = out
    return out


class CycleListing(NamedTuple):
    state: str                    # LISTED | ABSENT | UNKNOWN
    cycles: tuple[str, ...] = ()  # HH newest-first; empty unless LISTED
    detail: str = ""


def _list_wfo_cycles(region: str, date_ymd: str, wfo: str) -> CycleListing:
    """What {region}.{date}/{wfo}/ holds. Each NWPS run is a numeric subdirectory (00/, 06/,
    12/, 18/). LISTED with no cycles and ABSENT both mean "nothing here"; UNKNOWN means the
    question went unanswered.
    """
    key = (region, date_ymd, wfo)
    if key in _wfo_cycles_cache:
        return _wfo_cycles_cache[key]
    got = _fetch_listing(f"{NWPS_NOMADS_BASE}/{region}.{date_ymd}/{wfo}/")
    if got.state != LISTED:
        return CycleListing(got.state, detail=got.detail)
    hhs = tuple(sorted(set(_HH_HREF_RE.findall(got.text)), reverse=True))
    listing = CycleListing(LISTED, hhs)
    _wfo_cycles_cache[key] = listing
    return listing


def candidate_cycles(wfo: str) -> list[tuple[str, str]] | None:
    """Up to NWPS_CYCLE_LOOKBACK (date, HH) candidates for *wfo*, newest-first, from the
    NOMADS directory listing.

    None, NOT [], when a listing that decides which cycle is newest went unanswered: the root
    index, or an office folder dated after every cycle found so far. The caller must then
    skip the office for this run. [] means NOMADS positively holds no cycle for it.
    """
    region = WFO_TO_REGION.get(wfo)
    if region is None:
        return []
    root = _list_root_dates()
    if root is None:
        log.warning("nwps: %s — NOMADS root index unknown; skipping this office for the run "
                    "rather than guessing a cycle", wfo)
        return None
    result: list[tuple[str, str]] = []
    # Only the three most recent date dirs — cycles don't persist longer than that on NOMADS,
    # and each date lookup is one extra HTTP request per WFO.
    for date_ymd in root.get(region, [])[:3]:
        listing = _list_wfo_cycles(region, date_ymd, wfo)
        if listing.state == UNKNOWN:
            if not result:
                log.warning(
                    "nwps: %s — listing of %s.%s/%s/ still unknown (%s); skipping this office "
                    "for the run instead of falling back to an older day. Its rows stay as "
                    "they are.", wfo, region, date_ymd, wfo, listing.detail)
                return None
            break   # newer candidates are in hand; an older day only ever fed a fallback
        for hh in listing.cycles:   # ABSENT, or LISTED-but-empty: the day before is right
            result.append((date_ymd, hh))
            if len(result) >= NWPS_CYCLE_LOOKBACK:
                return result
    return result


def cycle_timestamp(date_ymd: str, hh: str) -> str:
    """The cycle's nominal time as the nwps_cycle value every extracted hour carries."""
    return f"{date_ymd[:4]}-{date_ymd[4:6]}-{date_ymd[6:]}T{hh}:00:00Z"


# The cycles read this run, one record each, in the order read (see WHICH COPY WAS READ).
# fetch() clears it at the start and writes it to NWPS_READS_FILE at the end.
_READS: list[dict] = []


def _utc_iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _http_date(value) -> str | None:
    """An HTTP date header as ISO UTC to the second, or None when absent or unreadable."""
    if not value:
        return None
    try:
        dt = parsedate_to_datetime(value)
    except (TypeError, ValueError):
        return None
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return _utc_iso(dt)


def _full_file_head(s, region: str, wfo: str, date_ymd: str, hh: str) -> dict:
    """{file_last_modified, file_bytes, head_error} from a HEAD on the full CG1 file. Never
    raises: a failure is recorded in head_error and the read stands."""
    out = {"file_last_modified": None, "file_bytes": None, "head_error": None}
    try:
        r = s.head(_direct_grib_url(region, wfo, date_ymd, hh), timeout=60, allow_redirects=True)
    except Exception as e:  # noqa: BLE001  context only; never a reason to drop the read
        out["head_error"] = f"{type(e).__name__}: {e}"
        return out
    if r.status_code != 200:
        out["head_error"] = f"HTTP {r.status_code}"
        return out
    length = r.headers.get("Content-Length")
    out["file_last_modified"] = _http_date(r.headers.get("Last-Modified"))
    out["file_bytes"] = int(length) if length and str(length).isdigit() else None
    return out


def _record_read(s, region, wfo, date_ymd, hh, read_at, headers, size, digest) -> dict:
    """Record one filter download (see WHICH COPY WAS READ), log it, and keep it for fetch()."""
    rec = {"wfo": wfo, "nwps_cycle": cycle_timestamp(date_ymd, hh), "read_at": read_at,
           "run_id": os.environ.get("GITHUB_RUN_ID") or None,
           "subset_bytes": size, "subset_sha256": digest,
           "filter_headers": {k: v for k, v in dict(headers or {}).items()
                              if k.lower() != "set-cookie"}}
    rec.update(_full_file_head(s, region, wfo, date_ymd, hh))
    log.info("NWPSREAD %s", json.dumps(rec, sort_keys=True))
    _READS.append(rec)
    return rec


def write_reads(path: Path | None = None) -> int:
    """Write this run's read records for db_import (NWPS_READS_FILE); the number written."""
    path = Path(path) if path is not None else NWPS_READS_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(_READS, indent=1, sort_keys=True))
    return len(_READS)


# --------------------------------------------------------------------------- #
# HOW FRESH EACH OFFICE'S CYCLE IS. A stale publish must never be silent: from #
# 2026-11-09 23:23Z every run fell back to cycles up to 30 h old (NWPS v1.5     #
# renamed the files) and nothing but per-attempt "returned 500" lines said so.  #
# fetch() logs one NWPSFRESH line per office and one ::warning:: for the run.   #
# --------------------------------------------------------------------------- #
NWPS_STALE_AGE_H = 24.0   # a cycle this old at fetch time warns even when it is NOMADS's newest.
                          # Normal runs read cycles 8 to 20.3 h old (2026-10-25 to 11-09 17:41Z).
_CANDIDATES: dict[str, list[tuple[str, str]] | None] = {}   # wfo -> candidate_cycles' answer
_FAILURES: dict[str, list[tuple[str, str, str]]] = {}       # wfo -> [(date, hh, reason)]
_CACHE_HITS: set[str] = set()


def _note_failure(wfo: str, date_ymd: str, hh: str, reason: str) -> None:
    _FAILURES.setdefault(wfo, []).append((date_ymd, hh, reason))


def _short_body(resp) -> str:
    """An error body's text, tags stripped, on one line, to 200 characters; "" if none. Never
    raises. grib_filter's 500 says why here ("Filename does not match legal pattern: ...")."""
    try:
        return " ".join(re.sub(r"<[^>]*>", " ", resp.text or "").split())[:200]
    except Exception:  # noqa: BLE001  diagnosis only
        return ""


def _cycle_dt(date_ymd: str, hh: str) -> datetime:
    return datetime(int(date_ymd[:4]), int(date_ymd[4:6]), int(date_ymd[6:]), int(hh),
                    tzinfo=timezone.utc)


def freshness(wfo: str, candidates, used, failures, now: datetime, cached: bool = False) -> dict:
    """One office's freshness this run.

    candidates: candidate_cycles' answer (newest first; None = a listing went unanswered).
    used: the (date, hh) read, or None. failures: [(date, hh, reason)] for failed downloads.
    hours_behind is the newest listed cycle minus the one read; age_h is fetch time minus the
    cycle read. failed lists only the cycles NEWER than the one read (all of them when none was).
    """
    newest = candidates[0] if candidates else None
    rec = {"wfo": wfo,
           "listing": "unanswered" if candidates is None else ("empty" if not candidates else "ok"),
           "newest_listed": cycle_timestamp(*newest) if newest else None,
           "cycle_used": cycle_timestamp(*used) if used else None,
           "source": None if used is None else ("cache" if cached else "download"),
           "hours_behind": None, "age_h": None, "failed": []}
    if used is not None:
        rec["age_h"] = round((now - _cycle_dt(*used)).total_seconds() / 3600, 1)
        if newest is not None:
            rec["hours_behind"] = round((_cycle_dt(*newest) - _cycle_dt(*used)).total_seconds()
                                        / 3600, 1)
    cutoff = _cycle_dt(*used) if used is not None else None
    rec["failed"] = [{"cycle": cycle_timestamp(d, h), "reason": r} for d, h, r in failures or []
                     if cutoff is None or _cycle_dt(d, h) > cutoff]
    return rec


def stale_reason(rec: dict) -> str | None:
    """Why this office's NWPS is stale this run, in a few words, or None when it is fresh."""
    reasons = sorted({f["reason"] for f in rec["failed"]})
    why = f" ({len(rec['failed'])} failed: {', '.join(reasons)})" if reasons else ""
    if rec["cycle_used"] is None:
        if rec["listing"] == "unanswered":
            return "no cycle read — NOMADS listing unanswered"
        if rec["listing"] == "empty":
            return "no cycle read — none listed"
        return f"no cycle read, newest listed {rec['newest_listed']}{why}"
    if rec["hours_behind"]:
        return f"{rec['hours_behind']:g} h behind the newest listed{why}"
    if rec["age_h"] is not None and rec["age_h"] >= NWPS_STALE_AGE_H:
        return f"newest listed cycle is {rec['age_h']:g} h old"
    return None


def report_freshness(records: list[dict]) -> str | None:
    """Log one NWPSFRESH line per office and return the run's single ::warning:: line (None
    when every office read a fresh cycle). The caller prints it to stdout for Actions."""
    stale = []
    for rec in records:
        log.info("NWPSFRESH %s", json.dumps(rec, sort_keys=True))
        why = stale_reason(rec)
        if why:
            log.warning("nwps: %s NWPS is stale this run: %s", rec["wfo"], why)
            stale.append(f"{rec['wfo']} {why}")
    if not stale:
        return None
    return (f"::warning::NWPS stale this run for {len(stale)} of {len(records)} offices "
            f"(forecast rows keep older cycles): " + "; ".join(stale))


def freshness_rows(records: list[dict], fetched_at: str, run_id: str | None,
                   spots_by_wfo: dict[str, int], written_by_wfo: dict[str, int]) -> list[dict]:
    """This run's nwps_office_freshness rows (migration 029): one per office fetch() tried,
    whether or not it read a cycle. fetched_at (the fetch's start) is the same on every row of
    a run, so (wfo, fetched_at) is one office in one run. spots is how many spots the office
    serves; spots_written how many of them got a forecast series this run."""
    return [{"fetched_at": fetched_at, "wfo": r["wfo"], "run_id": run_id,
             "listing": r["listing"], "newest_listed": r["newest_listed"],
             "cycle_used": r["cycle_used"], "source": r["source"],
             "hours_behind": r["hours_behind"], "age_h": r["age_h"], "failed": r["failed"],
             "stale_reason": stale_reason(r), "spots": spots_by_wfo.get(r["wfo"], 0),
             "spots_written": written_by_wfo.get(r["wfo"], 0)} for r in records]


def write_freshness(rows: list[dict], path: Path | None = None) -> int:
    """Write this run's freshness rows for db_import (NWPS_FRESHNESS_FILE); the number written."""
    path = Path(path) if path is not None else NWPS_FRESHNESS_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(rows, indent=1, sort_keys=True))
    return len(rows)


def _download_filtered(region: str, wfo: str, date_ymd: str, hh: str, dest: Path) -> bool:
    """Stream-download the subsetted GRIB via grib_filter to *dest*, and record the read."""
    url = _filter_url(region)
    params = _filter_download_params(region, wfo, date_ymd, hh)
    try:
        s = session()
        with s.get(url, params=params, stream=True, timeout=300) as resp:
            if resp.status_code != 200:
                body = _short_body(resp)
                log.warning(
                    "nwps: grib_filter %s/%s/%s%sZ returned %d%s",
                    region, wfo, date_ymd, hh, resp.status_code, f": {body}" if body else "",
                )
                _note_failure(wfo, date_ymd, hh, f"HTTP {resp.status_code}")
                return False
            read_at = _utc_iso(datetime.now(timezone.utc))
            dest.parent.mkdir(parents=True, exist_ok=True)
            tmp = dest.with_suffix(dest.suffix + ".partial")
            bytes_written = 0
            digest = hashlib.sha256()
            with tmp.open("wb") as f:
                for chunk in resp.iter_content(chunk_size=1 << 20):
                    if chunk:
                        f.write(chunk)
                        digest.update(chunk)
                        bytes_written += len(chunk)
            if bytes_written < 1024:
                # A 0-variable filter or an error-page render returns a tiny body.
                log.warning(
                    "nwps: grib_filter returned suspiciously small body (%d bytes) for %s/%s/%s%sZ — discarding",
                    bytes_written, region, wfo, date_ymd, hh,
                )
                tmp.unlink(missing_ok=True)
                _note_failure(wfo, date_ymd, hh, f"{bytes_written}-byte body")
                return False
            tmp.replace(dest)
            try:
                _record_read(s, region, wfo, date_ymd, hh, read_at, resp.headers,
                             bytes_written, digest.hexdigest())
            except Exception as e:  # noqa: BLE001  a record must never cost the read itself
                log.warning("nwps: could not record the read of %s/%s %sZ: %s",
                            wfo, date_ymd, hh, e)
        return True
    except Exception as e:  # noqa: BLE001
        log.warning("nwps: grib_filter download %s/%s/%s%sZ failed: %s",
                    region, wfo, date_ymd, hh, e)
        _note_failure(wfo, date_ymd, hh, type(e).__name__)
        return False


def _locate_cycle(wfo: str, use_cache: bool) -> tuple[Path, str, str] | None:
    """Find a usable GRIB2 file for this WFO — cached or via cycle fallback.

    Returns (local_path, date_ymd, hh), or None when no cycle is available or a listing that
    decides the newest one went unanswered (candidate_cycles returned None). Either way the
    office gets no new rows this run and keeps the ones it has.
    """
    region = WFO_TO_REGION.get(wfo)
    if region is None:
        log.warning("nwps: WFO %s has no region mapping", wfo)
        return None

    cycles = candidate_cycles(wfo)
    _CANDIDATES[wfo] = cycles
    if cycles is None:
        return None      # a listing went unanswered — logged; the office sits this run out
    if not cycles:
        dates = (_list_root_dates() or {}).get(region, [])
        latest_dir = (
            f"{NWPS_NOMADS_BASE}/{region}.{dates[0]}/{wfo}/"
            if dates else f"{NWPS_NOMADS_BASE}/"
        )
        log.info(
            "nwps: %s — no cycles listed in NOMADS index. Check: %s",
            wfo, latest_dir,
        )
        return None

    # Cache-first check against every candidate.
    for date_ymd, hh in cycles:
        path = _grib_path(wfo, date_ymd, hh)
        if path.exists() and path.stat().st_size > 0 and use_cache:
            log.info("nwps: %s/%s %sZ — cache hit (%s)", wfo, date_ymd, hh, path.name)
            _CACHE_HITS.add(wfo)
            return path, date_ymd, hh

    # Download the newest cycle that exists. A download that fails falls through to the next
    # older candidate — the ilm 404s were listed cycles whose file was not up yet. That can
    # only ever fill hours the newer cycle does not hold: migration 019's trigger refuses, row
    # by row, to let an older nwps_cycle overwrite a newer one, whatever this loop picks.
    for date_ymd, hh in cycles:
        path = _grib_path(wfo, date_ymd, hh)
        log.info(
            "nwps: %s/%s %sZ — downloading subset (%s) via %s",
            wfo, date_ymd, hh, ",".join(NWPS_GRIB_VARS), _filter_url(region),
        )
        if _download_filtered(region, wfo, date_ymd, hh, path):
            return path, date_ymd, hh

    log.info(
        "nwps: %s — %d cycles listed but none downloaded successfully. Sample file URL: %s",
        wfo, len(cycles), _direct_grib_url(region, wfo, *cycles[0]),
    )
    return None


# ---------------------------------------------------------------------------
# GRIB parsing
# ---------------------------------------------------------------------------

# Map cfgrib shortName (lowercase) to output key.
_VAR_MAP = {
    "swh":   "hs",
    "htsgw": "hs",
    "perpw": "tp",
    "dirpw": "dp",
    "mwp":   "tp",           # NWPS sometimes publishes mean period
    "mwd":   "dp",
    # swell_hs comes ONLY from shts ("Significant height of total swell") so it is
    # deterministic. shww is "Significant height of WIND WAVES" (windsea) — NOT swell —
    # so it maps to its own key and must never land in swell_hs. `swell`/`swh_swell`
    # were nondeterministic substitutes for shts (first-wins on cfgrib dataset order)
    # and are DROPPED: if a grid lacks shts, swell_hs stays None rather than silently
    # borrowing a different field.
    "shts":  "swell_hs",         # eccodes "Significant height of total swell"
    "shww":  "windsea_hs",       # eccodes "Significant height of wind waves" (windsea, not swell)
    "swper": "swell_tp",
    "swdir": "swell_dp",
    "si10":  "wind_speed",
    "ws":    "wind_speed",       # NWPS GRIB uses `ws`
    "wind":  "wind_speed",
    "10u":   "wind_u_ms",
    "10v":   "wind_v_ms",
    "wdir10": "wind_dir",
    "wdir":  "wind_dir",
}


def _open_grib_datasets(path: Path) -> list:
    """Open a GRIB2 file and return the list of cfgrib-grouped datasets."""
    import cfgrib  # lazy — eccodes may not be installed on dev machines
    return cfgrib.open_datasets(str(path))


def _normalize_longitude(ds, lng: float) -> float:
    """Pick the right lng convention for the dataset (0-360 vs -180/180)."""
    try:
        lon_min = float(ds["longitude"].min())
    except (KeyError, ValueError):
        return lng
    if lon_min >= 0 and lng < 0:
        return lng + 360.0
    return lng


def _describe_dataset(ds, idx: int) -> str:
    """One-line summary of an xarray Dataset for diagnostic logging."""
    dims = dict(ds.sizes)
    coords = list(ds.coords)
    vars_ = list(ds.data_vars)
    return f"ds[{idx}] dims={dims} coords={coords} vars={vars_}"


def _resolve_time_axis(obj):
    """Return a 1-D numpy array of valid_time values for *obj* (Dataset or DataArray).

    NWPS GRIBs expose `time` as the forecast reference (cycle run) and `step`
    as offsets; cfgrib also derives `valid_time` as a coordinate. Any of the
    three can arrive as a 0-d scalar when there's a single step.
    """
    import numpy as np

    if "valid_time" in obj.coords:
        vt = np.asarray(obj["valid_time"].values)
    elif "step" in obj.coords and "time" in obj.coords:
        base = np.asarray(obj["time"].values)
        step = np.asarray(obj["step"].values)
        if base.ndim == 0:
            vt = base + np.atleast_1d(step)
        else:
            vt = (base.reshape(-1, 1) + step.reshape(1, -1)).ravel()
    elif "time" in obj.coords:
        vt = np.asarray(obj["time"].values)
    else:
        return None
    return np.atleast_1d(vt).ravel()


def _extract_time_series_from_datasets(datasets: list, lat: float, lng: float) -> list[dict]:
    """Nearest-grid-point time series, combined across cfgrib param groups.

    NWPS GRIBs are opened by cfgrib as multiple datasets (one per param group:
    wave surface, wind at 10m, swell components, ...), each with its own
    `step` grid. Merging them collapses the time dimension when step grids
    differ, so we extract per-dataset and union records by valid_time.
    """
    import numpy as np
    import pandas as pd

    records: dict[str, dict] = {}

    for ds in datasets:
        lng_adj = _normalize_longitude(ds, lng)
        try:
            point = ds.sel(latitude=lat, longitude=lng_adj, method="nearest")
        except Exception as e:  # noqa: BLE001
            log.debug("nwps: .sel failed on a dataset for (%.4f, %.4f): %s", lat, lng, e)
            continue

        vt = _resolve_time_axis(point)
        if vt is None or vt.size == 0:
            continue
        times = pd.DatetimeIndex(pd.to_datetime(vt, utc=True))

        for var_name in point.data_vars:
            out_key = _VAR_MAP.get(str(var_name).lower())
            if out_key is None:
                continue
            vals = np.atleast_1d(np.asarray(point[var_name].values)).ravel()
            n = min(len(times), len(vals))
            for i in range(n):
                try:
                    val = float(vals[i])
                except (TypeError, ValueError):
                    continue
                if math.isnan(val):
                    continue
                t_iso = times[i].isoformat().replace("+00:00", "Z")
                entry = records.setdefault(t_iso, {"valid_time": t_iso})
                # First source wins per output key (respects _VAR_MAP priority).
                entry.setdefault(out_key, round(val, 3))

    return [records[t] for t in sorted(records.keys())]


# Wave variables we test against to detect a land cell. NWPS land cells return
# all-NaN for every wave field, so any of these going non-NaN means we hit
# water. Order doesn't matter — we use the first one that exists in a dataset.
_WAVE_VARS_FOR_LAND_CHECK = ("swh", "htsgw", "shts", "shww", "swell")

# How far from the nominal nearest-cell to search before giving up, in CELLS. A CG1 cell
# is roughly 1.0–2.5 km across (measured: phi≈1.0, okx≈1.80, akq≈1.80, box≈1.99, mtr≈2.48,
# gyx≈2.49 — see nwps_nearshore.grid_spacing_km's docstring), so 5 cells reaches about
# 5 km on the finest nest and 12.5 km on the coarsest — enough to walk past most jetties /
# breakwaters / barrier islands without straying into a different surf zone.
# (This comment used to say "5 cells on the NWPS CG1 grid is roughly 2–3 km". That is the
# size of about ONE cell, not five, and it understated the walk's reach four-fold.)
_LAND_SEARCH_MAX_RADIUS = 5

# Slack allowed when testing a node against a grid's edge, in degrees. Float-noise
# absorption ONLY: a node that is an exact cell centre of this grid must compare as inside
# after a JSON round-trip, where the last bit or two can move. 1e-6 deg is ~0.1 m — four
# orders finer than the tightest NWPS CG1 nest (~0.01 deg), so it can never admit a node
# that is genuinely off the grid, not even by a fraction of a cell.
_DOMAIN_EDGE_EPS_DEG = 1e-6


def _find_wave_dataset(datasets: list):
    """Return (dataset, var_name) of the first wave-bearing dataset, else (None, None)."""
    for ds in datasets:
        for v in ds.data_vars:
            if str(v).lower() in _WAVE_VARS_FOR_LAND_CHECK:
                return ds, str(v)
    return None, None


def _cell_is_water(datasets: list, li: int, lj: int) -> bool:
    """Is grid cell (li, lj) a wet cell? Water iff ANY wave variable in ANY dataset
    carries ANY finite value there; land only when every one of them is entirely NaN.

    THE ONE land test. Both callers route through it — _baked_node_is_water and
    _find_offshore_point's `_is_water` closure — so the two paths cannot drift apart
    and reach different cells for the same reason. Do not add a second copy.

    WHY THE UNION, AND WHY IT MUST NOT BE "OPTIMISED" BACK TO FIRST-MATCH.
    This used to take one (dataset, variable) pair from _find_wave_dataset — the FIRST
    match, in cfgrib grouping order — and test only that. Measured against the real
    gyx 2026-08-24 18Z CG1 cycle, cfgrib splits that file into two datasets carrying the
    SAME six variables: ds[0] is the analysis hour f000 with no step dimension (scalar
    step 0), ds[1] is steps 1..144. _find_wave_dataset returned ds[0], so the docstring's
    old claim that land is "all-NaN across the step axis" was false here — there is no
    step axis on ds[0], and the array evaluated had shape (1,). The whole land verdict
    rested on ONE forecast hour.

    That is not a rare edge. On the gyx grid 108 of 13287 cells (0.81%) are NaN at step 0
    and finite at some later step. 95% of them have at least one wet neighbour at step 0
    (mean 3.37, against 0.19 for stable-land cells): they are the wet/dry boundary, which
    is exactly where surf spots sit. Short Sands Beach York's baked node is cell
    (li=34, lj=38) — NaN at step 0, so production called it LAND, while carrying 69
    finite values across ds[1] ranging 0.3401 to 0.7895 m. A rejected node with two
    thirds of a forecast behind it.

    Step 0 is not anomalously sparse — 6629 finite cells against a forecast-step range of
    6605 to 6736. ANY single step is a coin flip for a boundary cell; that is the defect,
    not something special about the analysis hour.

    AND IT IS NOT ONE-DIRECTIONAL, which is why "just read the multi-step dataset" is
    also wrong. On the same grid, cell (51, 15) — 43.5501N, 288.7070E — is finite at
    step 0 (swh 0.0480) and all-NaN across every one of the 144 forecast steps. Reading
    all steps is NOT a strict superset of reading step 0. Only the union over every
    dataset and every wave variable is correct in both directions.

    A total absence of wave variables returns WATER, not land: with nothing to read we
    cannot tell them apart, so we trust the input rather than discard the spot. That is
    the same posture _find_offshore_point and _baked_node_is_water take when
    _find_wave_dataset comes back empty.

    A read that RAISES is not evidence of land — it is the absence of evidence — so it
    skips to the next variable instead of returning False. With a single wave variable
    that fails, the loop still ends in the all-NaN branch and returns land, exactly as
    the old try/except did.
    """
    import numpy as np

    # Indices are grid-relative: the callers derive li/lj from _find_wave_dataset's
    # dataset, so only datasets on THAT grid describe the same cell. A dataset with a
    # different shape would silently answer for a different location, so it is skipped
    # rather than trusted. On NWPS CG1 every group shares the nest, so this is a no-op.
    ref_shape = None
    seen_a_wave_var = False

    for ds in datasets:
        try:
            names = [str(v) for v in ds.data_vars]
        except Exception:  # noqa: BLE001
            continue
        wave_names = [v for v in names if v.lower() in _WAVE_VARS_FOR_LAND_CHECK]
        if not wave_names:
            continue

        try:
            shape = (int(ds.sizes["latitude"]), int(ds.sizes["longitude"]))
        except Exception:  # noqa: BLE001
            shape = None
        if ref_shape is None:
            ref_shape = shape
        elif shape is not None and shape != ref_shape:
            continue

        for v in wave_names:
            seen_a_wave_var = True
            try:
                sample = ds[v].isel(latitude=li, longitude=lj)
                arr = np.atleast_1d(np.asarray(sample.values)).ravel()
                if not np.all(np.isnan(arr)):
                    return True
            except Exception:  # noqa: BLE001
                continue

    # Every wave variable we could read was entirely NaN -> land. No wave variable at
    # all -> water (trust the input).
    return not seen_a_wave_var


def _baked_node_is_water(datasets: list, lat: float, lng: float) -> bool:
    """Does the baked seaward node land on a wet cell in this cycle's grid?

    A baked nwps_node_lat/lng is a NODE CENTRE that select_node already resolved on a
    wet cell, so this should always be True. It is checked anyway because the roster is
    baked once and the grid is re-fetched every cycle: a mask change, a regridded nest,
    or a stale assignment would otherwise sample land silently and return all-null.
    A False here is a DATA problem worth surfacing, not a condition to swallow.
    """
    wave_ds, _wave_var = _find_wave_dataset(datasets)
    if wave_ds is None:
        # No wave variable in this run — can't tell land from water. Same posture as
        # _find_offshore_point takes in this case: trust the input.
        return True

    import numpy as np

    # _find_wave_dataset still picks the REFERENCE GRID here — the axes li/lj are
    # resolved against. The land verdict itself is the union over every dataset; see
    # _cell_is_water for why one dataset's answer is not enough.
    lng_adj = _normalize_longitude(wave_ds, lng)
    lats = np.asarray(wave_ds["latitude"].values)
    lngs = np.asarray(wave_ds["longitude"].values)
    li = int(np.argmin(np.abs(lats - lat)))
    lj = int(np.argmin(np.abs(lngs - lng_adj)))
    return _cell_is_water(datasets, li, lj)


def _seaward_diag(spot: dict, point_lat: float, point_lng: float):
    """(bearing, off_normal_deg, is_seaward) from *spot* to the chosen cell, or None.

    DIAGNOSTIC ONLY — nothing here selects a node. It exists because the fallback log
    line reported distance and never direction, so a walk into the sound behind a
    barrier island and a walk out to sea printed identically as "fell back at N cells
    away". 47 spots were doing the former silently.

    "Seaward" is the same half-plane select_node uses to CHOOSE nodes: within ±90° of
    orientation_deg. The bearing maths is imported from nwps_nearshore rather than
    re-derived here so the two cannot drift — the import is function-local to keep this
    fetcher's import-time dependencies unchanged. Returns None when the spot carries no
    orientation_deg, since then there is no normal to measure against.
    """
    orientation = spot.get("orientation_deg")
    if orientation is None:
        return None
    from .nwps_nearshore import _ang_within, _bearing   # local: no import-time coupling

    brg = _bearing(float(spot["lat"]), float(spot["lng"]), point_lat, point_lng)
    off = abs(((brg - float(orientation) + 180.0) % 360.0) - 180.0)
    return brg, off, _ang_within(brg, float(orientation), 90.0)


def _sampled_distance_km(spot_lat: float, spot_lng: float,
                         point_lat: float, point_lng: float) -> float:
    """Great-circle km from the spot to the cell actually sampled.

    DIAGNOSTIC ONLY — nothing here selects or rejects a cell. This fetcher computed no
    metric distance at all: the fallback line reported a CELL COUNT ("fell back at 1
    cells away") and, later, a bearing, but never a distance. The Wedge sampled a cell
    305 km away for two months behind a stale nwps_wfo and no log said so.

    The maths is imported from nwps_nearshore rather than re-derived so the fetcher and
    the placement pass cannot disagree about what a distance is; the import is
    function-local to keep this module's import-time dependencies unchanged, the same
    way _seaward_diag borrows _bearing / _ang_within.
    """
    from .nwps_nearshore import _haversine_km   # local: no import-time coupling

    return _haversine_km(spot_lat, spot_lng, point_lat, point_lng)


def _grid_domain_miss(datasets: list, lat: float, lng: float):
    """Does (lat, lng) fall OUTSIDE the loaded grid's own domain — and if so, where does
    the lookup land instead?

    Returns None when the point is inside, INCLUSIVE of the boundary: a node sitting on an
    edge cell centre is a legitimate placement, not a miss (avila-beach's original node sat
    exactly on mtr's -120.7400 edge column and must not warn; it is on lox since 2026-12-01). Otherwise returns
    (lat_min, lat_max, lng_min, lng_max, res_lat, res_lng) — the axis bounds it fell
    outside, and the cell centre argmin actually resolves it to. Bounds and resolved
    longitude come back in the CALLER's longitude convention, so they can be printed next
    to the node without re-normalising.

    WHY THIS EXISTS. Every coordinate lookup in this module is an argmin: here, in
    _baked_node_is_water, and inside xarray's .sel(method="nearest") in
    _extract_time_series_from_datasets. An argmin never errors and never reports — handed a
    coordinate past the end of an axis it returns the last index, so an off-grid node
    silently reads the edge column and the forecast publishes from there. Cherry Grove Pier
    carried an ilm-nest node under nwps_wfo='chs' and published from chs's 33.5800 boundary,
    27.8 km from the spot, for months. Nothing caught it: nwps_node_distance_m recorded the
    2077 m to the node, which is correct and well inside the cap, and the far-cap check
    measures to that same REQUESTED node. This asks the different question — is the node on
    this grid at all.

    Judged against _find_wave_dataset's REFERENCE GRID: the same axes _baked_node_is_water
    resolves li/lj against, so the domain reported is the domain the lookup actually used.
    """
    import numpy as np

    wave_ds, _var = _find_wave_dataset(datasets)
    if wave_ds is None:
        # No wave grid to judge against. Same trust-the-input posture _baked_node_is_water
        # and _find_offshore_point take when they cannot tell land from water.
        return None
    try:
        lats = np.asarray(wave_ds["latitude"].values).ravel()
        lngs = np.asarray(wave_ds["longitude"].values).ravel()
    except (KeyError, ValueError):
        return None
    if lats.size == 0 or lngs.size == 0:
        return None

    lng_adj = _normalize_longitude(wave_ds, lng)
    lat_min, lat_max = float(lats.min()), float(lats.max())
    lng_min, lng_max = float(lngs.min()), float(lngs.max())
    eps = _DOMAIN_EDGE_EPS_DEG
    if (lat_min - eps) <= lat <= (lat_max + eps) and (lng_min - eps) <= lng_adj <= (lng_max + eps):
        return None

    res_lat = float(lats[int(np.argmin(np.abs(lats - lat)))])
    res_lng = float(lngs[int(np.argmin(np.abs(lngs - lng_adj)))])
    # Undo any 0-360 normalisation so the bounds print in the same frame as the node.
    shift = lng - lng_adj
    return (lat_min, lat_max, lng_min + shift, lng_max + shift, res_lat, res_lng + shift)


def _grid_spacing_and_cap_km(datasets: list) -> tuple[float, float]:
    """(node spacing km, far cap km) for this cycle's grid. (0.0, floor) if undeterminable.

    Mirrors nwps_nearshore.grid_spacing_km / grid_far_cap_km — the MEDIAN adjacent-node
    step on each axis, converted to km at the grid's MEDIAN latitude and averaged, then
    capped as max(FAR_CAP_FLOOR_KM, FAR_CAP_MULT * spacing). The constants are imported
    rather than restated so the fetcher's cap and the placement pass's cap are the same
    number by construction.

    ONE DELIBERATE DIFFERENCE FROM THE SIBLING. grid_spacing_km takes a `cycle` whose
    lats/lons are 2-D meshgrids and guards on `ndim != 2`, slicing the axes back out as
    lats[:, 0] / lons[0, :]. cfgrib hands THIS module the 1-D axes directly, so that
    guard does not transfer and is not reproduced: the axes are used as they arrive. A
    degenerate axis (fewer than two points) contributes no step, and a grid that yields
    no step at all falls back to the floor.

    Computed once per WFO — the grid does not vary across the spots of one cycle.
    """
    import numpy as np

    from .nwps_nearshore import FAR_CAP_FLOOR_KM, FAR_CAP_MULT, _haversine_km

    wave_ds, _var = _find_wave_dataset(datasets)
    if wave_ds is None:
        return 0.0, FAR_CAP_FLOOR_KM
    try:
        lat1d = np.asarray(wave_ds["latitude"].values).ravel()
        lng1d = np.asarray(wave_ds["longitude"].values).ravel()
    except Exception:  # noqa: BLE001
        return 0.0, FAR_CAP_FLOOR_KM

    mid_lat = float(np.median(lat1d)) if lat1d.size else 0.0
    steps = []
    if lat1d.size > 1:
        dlat = float(np.median(np.abs(np.diff(lat1d))))
        if dlat > 0:
            steps.append(_haversine_km(mid_lat, 0.0, mid_lat + dlat, 0.0))
    if lng1d.size > 1:
        dlng = float(np.median(np.abs(np.diff(lng1d))))
        if dlng > 0:
            steps.append(_haversine_km(mid_lat, 0.0, mid_lat, dlng))
    spacing = sum(steps) / len(steps) if steps else 0.0
    cap = max(FAR_CAP_FLOOR_KM, FAR_CAP_MULT * spacing) if spacing > 0 else FAR_CAP_FLOOR_KM
    return spacing, cap


def _warn_impossible_swell_pairs(series: list[dict], spot_name: str) -> int:
    """Count and log records where swell_hs > hs. Returns the count; MUTATES NOTHING.

    Significant swell height is a COMPONENT of total significant height, so
    swell_hs > hs is physically impossible — it cannot be a real sea state, only a
    sampling or parsing fault. The values are deliberately left exactly as read:
    clamping or dropping them would hide the fault while still corrupting the rating
    downstream. Making it loud is the point.
    """
    bad = 0
    for rec in series:
        hs, swell_hs = rec.get("hs"), rec.get("swell_hs")
        if hs is None or swell_hs is None:
            continue
        if swell_hs > hs:
            bad += 1
            log.warning(
                "nwps: %s %s — IMPOSSIBLE swell_hs %.3f m > hs %.3f m "
                "(swell is a component of total; values left unmodified)",
                spot_name, rec.get("valid_time"), swell_hs, hs,
            )
    return bad


def _find_offshore_point(
    datasets: list,
    lat: float,
    lng: float,
    max_radius: int = _LAND_SEARCH_MAX_RADIUS,
    orientation: float | None = None,
) -> tuple[float, float, int, bool] | None:
    """Nearest SEAWARD ocean grid cell to (lat, lng).

    The NWPS wave model masks land cells as NaN. For spots tucked behind
    jetties, sand spits, or whose lat/lng resolves to a coastline cell on
    the model grid, the naive "nearest neighbor" lookup lands on land and
    every wave variable comes back null.

    Returns ``(corrected_lat, corrected_lng, fallback_cells, seaward_ok)``, where
    ``fallback_cells`` is the chosen cell's ring distance — 0 when the nominal nearest
    cell was taken — or ``None`` when every cell within *max_radius* is land.

    THE DIRECTION IS PART OF THE SELECTION, NOT A NOTE ADDED AFTERWARDS.
    This used to walk outward in expanding rings and accept the FIRST wet cell it
    touched, with no directional constraint at all. `_seaward_diag` then measured which
    way it had gone and wrote the answer into a log line — after the cell was already
    committed. On a barrier-island or point coast the first cell examined at radius 1 is
    a landward diagonal, so the walk sampled the water BEHIND the break: measured on the
    2026-08-24 cycles, Mole Point sampled 3.80 km away at 117° off its own shore normal
    and Mavericks 1.27 km at 100° off, both reported and neither corrected.

    THE RULE IS select_node's, NOT A SECOND ONE. Filter the candidates to the ±90°
    half-plane around *orientation* FIRST, then take the nearest survivor — the same
    order nwps_nearshore.select_node applies to the 600 baked nodes, using the same
    imported `_ang_within` / `_bearing`. `_ang_within` compares with `<=`, so exactly
    90.0° off normal counts as INSIDE the half-plane; that boundary is inherited, not
    restated.

    THIS CHANGES TWO THINGS AT ONCE, AND THE SECOND IS THE BIGGER ONE. The half-plane
    filter is the stated fix, but adopting select_node's `min(sea, key=dist)` also
    replaces the traversal: the old walk took the first wet cell in CHEBYSHEV RING order
    with index-order tie-breaking, and this one takes the nearest survivor by GREAT
    CIRCLE. Those two metrics disagree constantly — a ring-1 diagonal is reached before a
    ring-2 edge cell but is not necessarily nearer, and within one ring the visit order is
    an artefact of index arithmetic, not geometry.

    Measured against THIS implementation on the sgx 2026-08-24 12Z, mtr 2026-08-24 00Z,
    lox 2026-08-24 06Z and eka 2026-08-22 12Z cycles, 31 of the 48 ring-walk spots change
    cell — sgx 20 of 31, mtr 6 of 10, lox 4 of 6, eka 1 of 1. Only three of those were
    sampling landward. The other 28 move because of the metric change, not the filter.

    29 of the 31 move CLOSER, several substantially:
        The Wedge        6.09 km -> 2.75 km
        Lunada Bay       6.70 km -> 3.82 km
        Pescadero        4.38 km -> 1.62 km
        Stinson Beach    3.90 km -> 1.77 km
    That improvement is a CONSEQUENCE of matching select_node's min-by-distance, not a
    separate optimisation bolted on. Do not treat it as a tunable knob: it is whatever
    picking the nearest survivor happens to give.

    Only two move farther, and both were sampling landward — the trade the filter exists
    to make:
        Mavericks, California  1.27 km at 100° off -> 1.98 km at  7° off
        Humboldt Bay Jetty     1.80 km at 131° off -> 2.23 km at 54° off
    Mole Point, the third landward spot, gets both: 3.80 km at 117° -> 1.79 km at 66°.

    DISTANCE DECIDES AMONG SURVIVORS, so a spot can take a WORSE off-normal angle while
    getting closer — T Street Beach 3° -> 69°, Swamis 1° -> 63°. Every one of them is
    still inside the half-plane, which is the only guarantee the rule makes. That is
    select_node's trade-off and it is inherited deliberately; a variant that minimised
    off-normal angle instead would be a different rule from the one placing the 600 baked
    nodes, and the two would drift.

    IT MUST NEVER REFUSE A SPOT. If the half-plane admits no wet cell inside
    *max_radius* the pick falls back to the nearest wet cell regardless of direction and
    ``seaward_ok`` comes back False, so the caller can name it. A skipped spot produces
    NO forecast rows at all and blanks its page — see the block at the sampled-distance
    check below. Measured over all 48 ring-walk spots on the four cycles above, the
    fallback fired ZERO times; it is loud precisely because it should stay that way.

    ``seaward_ok`` is True when the pick satisfies the half-plane, and also True when no
    *orientation* was supplied — there is no constraint to fail.

    WITHOUT an *orientation* the original ring walk runs UNCHANGED, first-wet-in-ring-
    order and all. That is deliberate rather than tidy: with no shore normal there is no
    basis on which to prefer one direction, and the two traversals disagree far more
    often than on ties alone — 28 of the 48 spots above move on the metric change with no
    landward problem to fix. Switching unoriented spots to great-circle-nearest would
    move their cells too, for a reason nothing in their record states. All 48 ring-walk
    spots carry an orientation_deg today, so this branch is unreached in production; it
    exists so that a future spot without one behaves exactly as it always has.
    """
    import numpy as np

    wave_ds, _wave_var = _find_wave_dataset(datasets)
    if wave_ds is None:
        # No wave variable in this run — can't tell land from water; trust
        # the input. (Wind-only runs etc.)
        return lat, lng, 0, True

    # As in _baked_node_is_water: this picks the REFERENCE GRID for the indices, while
    # the land verdict is the union over every dataset — see _cell_is_water.
    lng_adj = _normalize_longitude(wave_ds, lng)
    lats = np.asarray(wave_ds["latitude"].values)
    lngs = np.asarray(wave_ds["longitude"].values)

    lat_idx = int(np.argmin(np.abs(lats - lat)))
    lng_idx = int(np.argmin(np.abs(lngs - lng_adj)))

    def _to_input_convention(ds_lng: float) -> float:
        # Reverse _normalize_longitude: if the dataset uses 0–360 and the
        # input was a negative (-180/180) lng, return to the negative form.
        if lng < 0 and ds_lng > 180:
            return ds_lng - 360.0
        return ds_lng

    n_lat = len(lats)
    n_lng = len(lngs)

    def _is_water(li: int, lj: int) -> bool:
        return _cell_is_water(datasets, li, lj)

    if orientation is None:
        # THE ORIGINAL RING WALK, unchanged — see the docstring for why it is kept
        # rather than folded into the oriented path.
        if _is_water(lat_idx, lng_idx):
            return (float(lats[lat_idx]),
                    _to_input_convention(float(lngs[lng_idx])), 0, True)
        for radius in range(1, max_radius + 1):
            for di in range(-radius, radius + 1):
                for dj in range(-radius, radius + 1):
                    # Only walk the outer ring at this radius — the interior was
                    # checked on previous iterations.
                    if max(abs(di), abs(dj)) != radius:
                        continue
                    ni = lat_idx + di
                    nj = lng_idx + dj
                    if 0 <= ni < n_lat and 0 <= nj < n_lng and _is_water(ni, nj):
                        return (float(lats[ni]),
                                _to_input_convention(float(lngs[nj])), radius, True)
        return None

    # Same maths select_node uses, imported rather than re-derived so the placement pass
    # and the walk cannot drift. Function-local, like _seaward_diag's, to keep this
    # module's import-time dependencies unchanged.
    from .nwps_nearshore import _ang_within, _bearing, _haversine_km

    # Every wet cell in the (2*max_radius+1)^2 box, each with its ring distance and its
    # true great-circle distance. The whole box is collected BEFORE anything is chosen,
    # because "nearest survivor of the filtered set" cannot be decided ring by ring —
    # the candidate set has to exist before the filter runs, exactly as in select_node.
    wet: list[tuple[float, float, int, float]] = []
    for di in range(-max_radius, max_radius + 1):
        for dj in range(-max_radius, max_radius + 1):
            ni = lat_idx + di
            nj = lng_idx + dj
            if not (0 <= ni < n_lat and 0 <= nj < n_lng):
                continue
            if not _is_water(ni, nj):
                continue
            clat = float(lats[ni])
            clng = _to_input_convention(float(lngs[nj]))
            wet.append((clat, clng, max(abs(di), abs(dj)),
                        _haversine_km(lat, lng, clat, clng)))

    if not wet:
        return None

    sea = [c for c in wet
           if _ang_within(_bearing(lat, lng, c[0], c[1]), float(orientation), 90)]
    if sea:
        c = min(sea, key=lambda c: c[3])
        return c[0], c[1], c[2], True

    # No seaward wet cell in range. Publish the nearest wet cell anyway and flag it —
    # a landward sample beats no forecast at all. select_node's own fallback is the
    # same `min(wet, key=dist)`.
    c = min(wet, key=lambda c: c[3])
    return c[0], c[1], c[2], False


# ---------------------------------------------------------------------------
# Public entrypoint
# ---------------------------------------------------------------------------

def fetch(
    spots: list[dict],
    use_cache: bool = True,
    wfo_filter: list[str] | None = None,
    input_path: Path | None = None,
) -> dict[str, list[dict]]:
    """Populate nwps_wfo on every spot, then fetch NWPS forecasts for every
    requested WFO and extract per-spot hourly time series.

    Writes pipeline/forecast_data/nwps.json and (if *input_path* is given)
    the updated spots back to that path so nwps_wfo persists.

    Parameters
    ----------
    spots : list of enriched-spot dicts (mutated to add nwps_wfo).
    use_cache : reuse previously-downloaded GRIB2 files when present.
    wfo_filter : limit to this list of WFOs (lowercase codes).
    input_path : if set, re-serialize the spots list here after WFO
        assignment so nwps_wfo persists to disk.
    """
    wfo_counts = apply_wfos(spots)
    log.info("nwps: WFO distribution — %s", dict(sorted(wfo_counts.items())))

    # Persist nwps_wfo to spots_enriched.json (only if something changed).
    if input_path is not None:
        try:
            input_path.write_text(json.dumps(spots, indent=2, ensure_ascii=False))
            log.info("nwps: wrote %d spots with nwps_wfo back to %s", len(spots), input_path)
        except Exception as e:  # noqa: BLE001
            log.warning("nwps: failed to persist nwps_wfo to %s: %s", input_path, e)

    if wfo_filter:
        wfos_to_fetch = [w for w in wfo_counts if w in set(wfo_filter)]
        log.info("nwps: --wfo filter narrowed to %s (from %d WFOs)",
                 wfos_to_fetch, len(wfo_counts))
    else:
        wfos_to_fetch = sorted(wfo_counts.keys())
    if not wfos_to_fetch:
        log.warning("nwps: no WFOs to fetch — exiting")
        return {}

    NWPS_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    _READS.clear()
    _CANDIDATES.clear()
    _FAILURES.clear()
    _CACHE_HITS.clear()
    fresh: list[dict] = []
    fetched_at = _utc_iso(datetime.now(timezone.utc))
    out: dict[str, list[dict]] = {}
    wfos_ok = 0
    wfos_missing = 0
    wfos_parse_failed = 0
    spots_with_data = 0
    spots_offshore_ok = 0      # nominal nearest cell was already water
    spots_fallback = 0         # found water within search radius
    spots_skipped_land = 0     # no water cell within search radius
    # HOW the node was chosen, and — for the walk path — which WAY it went. The two
    # axes are orthogonal to the three counters above, which only count ring hops:
    # a 0-ring "nominal nearest cell" can still sit landward of the spot.
    nodes_baked = 0            # baked seaward node used (the good path)
    nodes_baked_land = 0       # baked node present but tested as land -> fell to the walk
    walk_seaward = 0           # ring walk ended within ±90° of orientation_deg
    walk_landward = 0          # ring walk ended OUTSIDE that half-plane — the defect
    walk_no_orientation = 0    # no orientation_deg, so direction is not assessable
    walk_no_seaward = 0        # ±90° filter found nothing in range -> landward by necessity
    baked_land_names: list[str] = []
    walk_landward_names: list[str] = []
    walk_no_seaward_names: list[str] = []
    impossible_pairs = 0       # records where swell_hs > hs (physically impossible)
    impossible_pair_spots: list[str] = []
    far_sampled = 0            # sampled cell beyond this grid's far cap — reported, NEVER refused
    far_sampled_names: list[str] = []
    far_deliberate = 0         # ...at a baked node moved on purpose (nwps_node_overrides.json)
    deliberate = deliberate_nodes()
    out_of_domain = 0          # node not on the loaded grid at all — reported, NEVER refused
    out_of_domain_names: list[str] = []

    try:
        from tqdm import tqdm
        iterator = tqdm(wfos_to_fetch, desc="nwps wfos", unit="wfo")
    except ImportError:
        iterator = wfos_to_fetch

    for wfo in iterator:
        located = _locate_cycle(wfo, use_cache)
        if wfo in _CANDIDATES:   # absent only when a test stubs _locate_cycle
            fresh.append(freshness(wfo, _CANDIDATES[wfo], located[1:] if located else None,
                                   _FAILURES.get(wfo), datetime.now(timezone.utc),
                                   cached=wfo in _CACHE_HITS))
        if located is None:
            wfos_missing += 1
            log.warning("nwps: no cycle used for WFO %s this run — its existing rows stay "
                        "as they are (the reason is logged above)", wfo)
            continue
        grib_path, cycle_date, cycle_hh = located
        # Every hour this cycle yields carries it, through interpret to db_import, so the
        # database can refuse to let an older cycle overwrite a newer one (migration 019).
        nwps_cycle = cycle_timestamp(cycle_date, cycle_hh)

        try:
            datasets = _open_grib_datasets(grib_path)
        except Exception as e:  # noqa: BLE001
            wfos_parse_failed += 1
            log.exception("nwps: GRIB parse failed for %s (%s): %s", wfo, grib_path, e)
            continue
        if not datasets:
            wfos_parse_failed += 1
            log.warning("nwps: cfgrib produced no datasets for %s", wfo)
            continue

        # Log dims/coords/vars for each cfgrib-grouped dataset — essential for
        # diagnosing step-axis or variable-name mismatches.
        for i, ds in enumerate(datasets):
            log.info("nwps: %s %s", wfo, _describe_dataset(ds, i))

        wfos_ok += 1
        # ONE grid per cycle, so derive the spacing and the far cap ONCE per WFO rather
        # than per spot. Same formula the placement pass uses — see _grid_spacing_and_cap_km.
        grid_spacing_km_v, far_cap_km = _grid_spacing_and_cap_km(datasets)
        log.info("nwps: %s grid spacing %.2f km -> sampled-distance cap %.2f km",
                 wfo, grid_spacing_km_v, far_cap_km)
        wfo_spots = [s for s in spots if s.get("nwps_wfo") == wfo]
        log.info("nwps: %s (%sZ %s) — extracting %d spots from %s",
                 wfo, cycle_hh, cycle_date, len(wfo_spots), grib_path.name)
        for spot in wfo_spots:
            spot_lat = float(spot["lat"])
            spot_lng = float(spot["lng"])
            # PREFER THE BAKED SEAWARD NODE. spots_enriched.json carries
            # nwps_node_lat/lng for most of the roster — the node select_node already
            # chose WITH the ±90° seaward half-plane rule and the placement far-cap.
            # This fetcher used to ignore it and re-derive a point from the raw spot
            # coordinate with _find_offshore_point, whose ring walk has no directional
            # constraint and accepts the first wet cell it touches. On a barrier-island
            # coast the first cell examined at radius 1 is a landward diagonal, so the
            # walk sampled the sound behind the island — where shts reads exactly 0.0
            # while swh carries local ripple. That is the source of swell_hs > hs.
            nlat, nlng = spot.get("nwps_node_lat"), spot.get("nwps_node_lng")
            corr_lat = corr_lng = None
            from_baked = False
            if nlat is not None and nlng is not None:
                if _baked_node_is_water(datasets, float(nlat), float(nlng)):
                    corr_lat, corr_lng = float(nlat), float(nlng)
                    from_baked = True
                    nodes_baked += 1
                    log.info(
                        "nwps: %s: using baked seaward node (%.4f, %.4f) — %.2f km away",
                        spot["name"], corr_lat, corr_lng,
                        _sampled_distance_km(spot_lat, spot_lng, corr_lat, corr_lng),
                    )
                else:
                    # Stale assignment or a regridded nest — surface it, don't swallow it.
                    nodes_baked_land += 1
                    baked_land_names.append(spot["name"])
                    log.warning(
                        "nwps: %s — BAKED NODE (%.4f, %.4f) tests as LAND in this cycle's "
                        "grid; falling back to the ring walk. The assignment is stale or "
                        "the nest was regridded.",
                        spot["name"], float(nlat), float(nlng),
                    )

            if corr_lat is None:
                # The spot's own shore normal drives the walk now — the ±90° half-plane
                # is applied DURING selection, not measured after it. See
                # _find_offshore_point.
                found = _find_offshore_point(
                    datasets, spot_lat, spot_lng,
                    orientation=spot.get("orientation_deg"),
                )
                if found is None:
                    spots_skipped_land += 1
                    log.warning(
                        "nwps: %s — no ocean grid cell within %d cells of (%.4f, %.4f); skipping",
                        spot["name"], _LAND_SEARCH_MAX_RADIUS, spot_lat, spot_lng,
                    )
                    continue
                corr_lat, corr_lng, fallback_cells, seaward_ok = found
                if not seaward_ok:
                    # The half-plane admitted nothing in range, so the pick is landward
                    # by necessity rather than by accident. Measured zero times across
                    # all 48 ring-walk spots on sgx / mtr / lox / eka; if it ever fires,
                    # the spot is sampling behind its own break and someone has to look.
                    walk_no_seaward += 1
                    walk_no_seaward_names.append(spot["name"])
                    log.warning(
                        "nwps: %s — NO SEAWARD wet cell within %d cells of (%.4f, %.4f); "
                        "fell back to the nearest wet cell regardless of direction. "
                        "Published anyway, but the sample may be behind the break.",
                        spot["name"], _LAND_SEARCH_MAX_RADIUS, spot_lat, spot_lng,
                    )
                # Direction of the walk, which the old log line never reported.
                diag = _seaward_diag(spot, corr_lat, corr_lng)
                if diag is None:
                    walk_no_orientation += 1
                    where = "bearing unknown (spot has no orientation_deg)"
                elif diag[2]:
                    walk_seaward += 1
                    where = f"bearing {diag[0]:.0f}° = {diag[1]:.0f}° off normal, SEAWARD"
                else:
                    walk_landward += 1
                    walk_landward_names.append(spot["name"])
                    where = f"bearing {diag[0]:.0f}° = {diag[1]:.0f}° off normal, LANDWARD"
                walk_km = _sampled_distance_km(spot_lat, spot_lng, corr_lat, corr_lng)
                if fallback_cells > 0:
                    spots_fallback += 1
                    log.info(
                        "nwps: %s: nearest grid (%.4f, %.4f) was land, fell back to "
                        "(%.4f, %.4f) at %d cells / %.2f km away — %s",
                        spot["name"], spot_lat, spot_lng, corr_lat, corr_lng,
                        fallback_cells, walk_km, where,
                    )
                else:
                    spots_offshore_ok += 1
                    log.info("nwps: %s: nominal nearest cell (%.4f, %.4f) — %.2f km away — %s",
                             spot["name"], corr_lat, corr_lng, walk_km, where)

            # HOW FAR did we actually sample, on WHICHEVER path got us here? Checked once,
            # after both branches, so the baked node and the ring walk are measured alike.
            #
            # THIS REPORTS. IT MUST NEVER REFUSE. Do not "improve" this into a skip, a
            # None return, a substituted cell, or a clamp. A skipped spot produces NO
            # forecast rows AT ALL: it is absent from nwps.json, compute_ratings never
            # visits it, db_import writes nothing, and the frontend has nothing to
            # render. There is no fallback rater behind this — no buoy-only path, no
            # orientation stub. A slightly-wrong forecast beats a blank page, so an
            # over-cap sample is published and made loud, not withheld.
            sampled_km = _sampled_distance_km(spot_lat, spot_lng, corr_lat, corr_lng)
            # A DELIBERATE MOVE IS NOT A DEFECT. Only the baked node itself, and only while it
            # is the very node nwps_node_overrides.json names: a ring walk, or a roster that no
            # longer carries the override's node, still warns.
            if (sampled_km > far_cap_km and from_baked
                    and deliberate.get(_spot_slug(spot["name"])) == (corr_lat, corr_lng)):
                far_deliberate += 1
                log.info(
                    "nwps: %s — sampled cell (%.4f, %.4f) is %.2f km away, over this grid's "
                    "%.2f km cap by design: a move listed in nwps_node_overrides.json.",
                    spot["name"], corr_lat, corr_lng, sampled_km, far_cap_km,
                )
            elif sampled_km > far_cap_km:
                far_sampled += 1
                far_sampled_names.append(spot["name"])
                log.warning(
                    "nwps: %s — sampled cell (%.4f, %.4f) is %.2f km away, OVER this "
                    "grid's %.2f km cap (spacing %.2f km). Published anyway; the "
                    "forecast is from a cell that far off.",
                    spot["name"], corr_lat, corr_lng, sampled_km, far_cap_km,
                    grid_spacing_km_v,
                )

            # IS THE NODE EVEN ON THIS GRID? The check above measures how far the
            # REQUESTED node is; this one asks whether that node exists in the loaded
            # domain at all, and the two are independent — Cherry Grove Pier's node was
            # 2.08 km from the spot (comfortably inside chs's cap, so silent) and off
            # chs's grid entirely, so the forecast came from the 33.5800 edge row 27.8 km
            # away. The cap can never catch that: it measures to the node, and the node is
            # not what gets read.
            #
            # Checked once after BOTH branches, like the cap above, because both resolve
            # coordinates by argmin — the baked node via _baked_node_is_water and .sel,
            # the ring walk via its own axis indexing — so corr_lat/corr_lng is the thing
            # to test whichever path set it.
            #
            # THIS REPORTS. IT MUST NEVER REFUSE — same rule as the block above, for the
            # same reason: a skipped spot has no forecast rows at all and blanks its page.
            # An off-grid node is a wrong LABEL, and the edge cell it reads is still a real
            # forecast. Publish it, and make the label loud.
            miss = _grid_domain_miss(datasets, corr_lat, corr_lng)
            if miss is not None:
                lat_min, lat_max, lng_min, lng_max, res_lat, res_lng = miss
                out_of_domain += 1
                out_of_domain_names.append(spot["name"])
                log.warning(
                    "nwps: %s — node (%.5f, %.5f) is OUTSIDE the '%s' grid its nwps_wfo "
                    "names (domain lat %.4f..%.4f, lon %.4f..%.4f). The lookup clamped to "
                    "cell (%.5f, %.5f): %.2f km from the node, %.2f km from the spot. "
                    "Published anyway — but the forecast is that edge cell's, not the "
                    "node's. Fix the label, not this warning.",
                    spot["name"], corr_lat, corr_lng, spot.get("nwps_wfo") or wfo,
                    lat_min, lat_max, lng_min, lng_max, res_lat, res_lng,
                    _sampled_distance_km(corr_lat, corr_lng, res_lat, res_lng),
                    _sampled_distance_km(spot_lat, spot_lng, res_lat, res_lng),
                )

            series = _extract_time_series_from_datasets(datasets, corr_lat, corr_lng)
            if series:
                for entry in series:
                    entry["nwps_cycle"] = nwps_cycle
                # Physically impossible pairs are LOGGED, never clamped — see
                # _warn_impossible_swell_pairs. Counted so a run says how bad it was.
                n_bad = _warn_impossible_swell_pairs(series, spot["name"])
                if n_bad:
                    impossible_pairs += n_bad
                    impossible_pair_spots.append(spot["name"])
                out[spot["name"]] = series
                spots_with_data += 1

    NWPS_FORECAST_FILE.parent.mkdir(parents=True, exist_ok=True)
    NWPS_FORECAST_FILE.write_text(json.dumps(out, ensure_ascii=False))  # no indent — large
    log.info("nwps: %d cycle reads recorded to %s", write_reads(), NWPS_READS_FILE)
    warning = report_freshness(fresh)
    if warning:
        print(warning, flush=True)
    wfo_of = {s["name"]: s.get("nwps_wfo") for s in spots}
    written_by_wfo: dict[str, int] = {}
    for name in out:
        written_by_wfo[wfo_of.get(name)] = written_by_wfo.get(wfo_of.get(name), 0) + 1
    log.info("nwps: %d office freshness rows recorded to %s",
             write_freshness(freshness_rows(fresh, fetched_at, os.environ.get("GITHUB_RUN_ID") or None,
                                            dict(wfo_counts), written_by_wfo)),
             NWPS_FRESHNESS_FILE)
    log.info(
        "nwps: wrote %d spots to %s (WFOs ok=%d, missing=%d, parse_failed=%d)",
        spots_with_data, NWPS_FORECAST_FILE, wfos_ok, wfos_missing, wfos_parse_failed,
    )
    log.info(
        "nwps: land-fallback summary — nearest-water=%d, fell-back=%d, no-water-within-%d-cells=%d",
        spots_offshore_ok, spots_fallback, _LAND_SEARCH_MAX_RADIUS, spots_skipped_land,
    )
    log.info(
        "nwps: node-selection summary — baked-node=%d, baked-node-rejected-as-land=%d, "
        "ring-walk-seaward=%d, ring-walk-LANDWARD=%d, ring-walk-no-orientation=%d, "
        "ring-walk-no-seaward-cell=%d, over-far-cap=%d, over-far-cap-by-design=%d, "
        "out-of-domain=%d",
        nodes_baked, nodes_baked_land, walk_seaward, walk_landward, walk_no_orientation,
        walk_no_seaward, far_sampled, far_deliberate, out_of_domain,
    )
    # NAME the bad ones. A bare count is easy to scroll past, and both of these are
    # conditions someone has to act on rather than watch.
    if walk_landward_names:
        log.warning("nwps: %d spot(s) sampled LANDWARD of their own shore normal: %s",
                    len(walk_landward_names), ", ".join(sorted(walk_landward_names)))
    if walk_no_seaward_names:
        log.warning("nwps: %d spot(s) had NO seaward wet cell within %d cells and sampled "
                    "a landward one instead: %s",
                    len(walk_no_seaward_names), _LAND_SEARCH_MAX_RADIUS,
                    ", ".join(sorted(walk_no_seaward_names)))
    if baked_land_names:
        log.warning("nwps: %d baked node(s) tested as land: %s",
                    len(baked_land_names), ", ".join(sorted(baked_land_names)))
    if far_sampled_names:
        log.warning("nwps: %d spot(s) sampled BEYOND their grid's far cap (published "
                    "anyway, not skipped): %s",
                    len(far_sampled_names), ", ".join(sorted(far_sampled_names)))
    if out_of_domain_names:
        log.warning("nwps: %d spot(s) have a node OUTSIDE the grid their nwps_wfo names — "
                    "each published from that grid's edge cell, not from its node "
                    "(published anyway, not skipped). Their nwps_wfo is wrong: %s",
                    len(out_of_domain_names), ", ".join(sorted(out_of_domain_names)))
    if impossible_pairs:
        log.warning(
            "nwps: %d record(s) across %d spot(s) have swell_hs > hs — physically "
            "impossible, left unmodified: %s",
            impossible_pairs, len(set(impossible_pair_spots)),
            ", ".join(sorted(set(impossible_pair_spots))),
        )
    return out
