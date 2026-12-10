"""Tell search engines which pages a full run just rewrote, through IndexNow.

WHAT. After a full pipeline run, pipeline/revalidate.py refreshes every spot page, every region
page, /, /map and /regions, and writes the paths it posted (--paths-out). This sends those pages'
full URLs, plus /cams and the sitemap, to https://api.indexnow.org/indexnow in one POST (Bing,
Yandex, Seznam, Naver and the other IndexNow engines share what it receives). A run has about 700
URLs; IndexNow takes up to MAX_URLS_PER_CALL in one call, and a longer list would go in batches
of that size.

THE KEY. IndexNow checks that the site owns the key by fetching https://<host>/<KEY>.txt, which
must hold the key and nothing else: frontend/public/<KEY>.txt, served at the site root. The key is
public by design (anyone can read that file); it is not a secret and lives here in the code.

NEVER FAILS THE RUN. Every outcome (a 200 or 202, a 4xx or 5xx, a timeout, a missing paths file)
is logged with the number of URLs sent and the response, and the script exits 0. The data is
already written and the pages already refreshed; IndexNow only asks engines to come sooner.

RESPONSES (IndexNow's documented codes): 200 received; 202 received, key not yet validated;
400 bad request; 403 key not valid (the key file is missing or differs); 422 a URL is not on the
host, or the key does not match the schema; 429 too many requests.

    python -m pipeline.indexnow pipeline/forecast_data/revalidated_paths.json
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

log = logging.getLogger("indexnow")

KEY = "de6791017ad347509c47967856be4fe3"
KEY_FILE = Path(__file__).resolve().parents[1] / "frontend" / "public" / f"{KEY}.txt"
ENDPOINT = "https://api.indexnow.org/indexnow"
MAX_URLS_PER_CALL = 10_000
TIMEOUT_S = 30.0
USER_AGENT = "StormyPetrel-Pipeline/0.1 (+https://stormypetrel.surf)"
# Always sent, whatever revalidate posted: the cams page (written by the daily cam check and the
# seed, not revalidated by the full run) and the sitemap.
EXTRA_PATHS = ("/cams", "/sitemap.xml")
# Posted to the revalidate webhook but not a page: the homepage's data file.
NOT_PAGES = ("/spot-days.json",)


def site_base(env: dict) -> str | None:
    """https://stormypetrel.surf: INDEXNOW_BASE_URL, else REVALIDATE_URL's scheme and host."""
    explicit = (env.get("INDEXNOW_BASE_URL") or "").strip().rstrip("/")
    if explicit:
        return explicit
    parts = urllib.parse.urlsplit((env.get("REVALIDATE_URL") or "").strip())
    if not parts.scheme or not parts.netloc:
        return None
    return f"{parts.scheme}://{parts.netloc}"


def url_list(base: str, paths: list[str]) -> list[str]:
    """Full URLs for *paths* and EXTRA_PATHS, pages only, each once, in order."""
    out, seen = [], set()
    for p in list(paths) + list(EXTRA_PATHS):
        if not isinstance(p, str) or not p.startswith("/") or p in NOT_PAGES:
            continue
        url = base + p
        if url not in seen:
            seen.add(url)
            out.append(url)
    return out


def payload(base: str, urls: list[str]) -> dict:
    host = urllib.parse.urlsplit(base).netloc
    return {"host": host, "key": KEY, "keyLocation": f"{base}/{KEY}.txt", "urlList": urls}


def post(body: dict, timeout: float = TIMEOUT_S) -> tuple[int | None, str]:
    """(HTTP status, a few words of the response). Status None when no answer came."""
    req = urllib.request.Request(
        ENDPOINT, data=json.dumps(body).encode("utf-8"), method="POST",
        headers={"Content-Type": "application/json; charset=utf-8", "User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read(300).decode("utf-8", "replace").strip()
    except urllib.error.HTTPError as e:
        return e.code, e.read(300).decode("utf-8", "replace").strip()
    except Exception as e:  # noqa: BLE001 - a URL error, a timeout, anything: logged, never raised
        return None, f"{type(e).__name__}: {e}"


def submit(base: str, paths: list[str], send=post) -> list[tuple[int, int | None, str]]:
    """POST the URLs in batches of MAX_URLS_PER_CALL. [(urls sent, status, response)] per call."""
    urls = url_list(base, paths)
    results = []
    for i in range(0, len(urls), MAX_URLS_PER_CALL):
        batch = urls[i:i + MAX_URLS_PER_CALL]
        status, text = send(payload(base, batch))
        results.append((len(batch), status, text))
        ok = status in (200, 202)
        (log.info if ok else log.warning)(
            "IndexNow: sent %d URL(s), HTTP %s%s", len(batch), status if status is not None else "none",
            f" ({text})" if text else "")
    return results


def main(argv: list[str] | None = None, env: dict | None = None, send=post) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("paths_file", type=Path, help="revalidate.py --paths-out")
    a = ap.parse_args(argv)
    env = os.environ if env is None else env
    base = site_base(env)
    if not base:
        print("::warning::IndexNow: no INDEXNOW_BASE_URL or REVALIDATE_URL; nothing sent")
        return 0
    try:
        paths = json.loads(a.paths_file.read_text(encoding="utf-8"))
        if not isinstance(paths, list):
            raise ValueError("not a list")
    except (OSError, ValueError) as e:
        print(f"::warning::IndexNow: could not read {a.paths_file} ({e}); nothing sent")
        return 0
    results = submit(base, paths, send=send)
    sent = sum(n for n, _s, _t in results)
    failed = [s for _n, s, _t in results if s not in (200, 202)]
    if failed:
        print(f"::warning::IndexNow: {sent} URL(s) sent; HTTP {failed} (see the log). The run is not affected.")
    else:
        log.info("IndexNow: %d URL(s) accepted in %d call(s)", sent, len(results))
    return 0


if __name__ == "__main__":
    sys.exit(main())
