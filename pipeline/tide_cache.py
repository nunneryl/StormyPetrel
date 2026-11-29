"""The CI cache entry that carries the tide predictions (pipeline/cache/tides) between pipeline runs.

forecast-pipeline.yml calls this twice:

    python -m pipeline.tide_cache key          before the fetch: writes `prefix` and `key`
    python -m pipeline.tide_cache should-save  after the fetch: writes `save` (true/false) and why

THE KEY. TIDE_CACHE_KEY_PREFIX (it names the time zone and the cache format) + the UTC date + the run
id and attempt, so no two runs share a key. The restore asks for that exact key, which never exists,
and falls back to the prefix, which gives the NEWEST entry in this format. So:
  * an entry in another format (another prefix) is never restored, and a format change starts cold
    once rather than every run;
  * a run that refetched can always save: the old per-date key could not be overwritten, so on
    2026-11-25 every run restored the morning's local-time entry, threw it away, refetched all 235
    stations (12 minutes) and was not allowed to save the result; two of them timed out the fetch
    step.

WHEN IT SAVES. Only when the tide stage fetched at least TIDE_CACHE_SAVE_MIN_LIVE stations live
(pipeline/forecast_data/tides_run.json, written by forecast/tides.py). A run that served everything
from the cache adds nothing worth an 8 MiB entry, and one station retried every run costs a second a
run, not an entry a run. Entries are saved only on the days a batch of stations reaches the end of
its 25-30 day horizon (or after a cold start), and an entry no run restores any more (a newer one
exists) is evicted by GitHub after 7 days unused, so this cache stays small next to the
nwps-trust-history cache, which is irreplaceable and must never be pushed out.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone

from .config import TIDE_CACHE_KEY_PREFIX, TIDE_CACHE_SAVE_MIN_LIVE, TIDES_RUN_FILE


def cache_key(now=None, run_id=None, attempt=None):
    """(prefix, key) for this run."""
    now = now or datetime.now(timezone.utc)
    run_id = run_id or os.environ.get("GITHUB_RUN_ID") or "local"
    attempt = attempt or os.environ.get("GITHUB_RUN_ATTEMPT") or "1"
    return TIDE_CACHE_KEY_PREFIX, f"{TIDE_CACHE_KEY_PREFIX}{now:%Y-%m-%d}-{run_id}-{attempt}"


def save_decision(run):
    """(save, why) from the tide stage's run file (None when the stage wrote none)."""
    if not run:
        return False, "the tide stage wrote no run file (it did not run, or crashed first)"
    live = int((run.get("counts") or {}).get("live", 0))
    if live < TIDE_CACHE_SAVE_MIN_LIVE:
        return False, f"{live} station(s) fetched live, under {TIDE_CACHE_SAVE_MIN_LIVE}: nothing worth a new entry"
    full = " (a full refetch)" if run.get("full_refetch") else ""
    return True, f"{live} station(s) fetched live{full}: saving them for the next run"


def _read_run(path=TIDES_RUN_FILE):
    try:
        return json.loads(open(path, encoding="utf-8").read())
    except (OSError, ValueError):
        return None


def _write_outputs(pairs):
    out = os.environ.get("GITHUB_OUTPUT")
    lines = [f"{k}={v}" for k, v in pairs]
    if out:
        with open(out, "a", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
    print("\n".join(lines))


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    cmd = argv[0] if argv else ""
    if cmd == "key":
        prefix, key = cache_key()
        _write_outputs([("prefix", prefix), ("key", key)])
        return 0
    if cmd == "should-save":
        save, why = save_decision(_read_run())
        _write_outputs([("save", "true" if save else "false"), ("why", why)])
        return 0
    print("usage: python -m pipeline.tide_cache key | should-save", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
