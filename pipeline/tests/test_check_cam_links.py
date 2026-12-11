"""pipeline/check_cam_links.py, the daily cam check: Lukas's rules (2026-12-09) for ok / unknown /
failed, the failure run (an unknown check leaves it alone), one check a day, the daylight window,
and the workflow. Every expected value is worked by hand. Refused, reset and timed-out connections
are real sockets on 127.0.0.1; nothing here reaches the internet."""
from __future__ import annotations

import os
import socket
import struct
import threading
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from pipeline import check_cam_links as C

ROOT = Path(__file__).resolve().parents[2]
T0 = datetime(2026, 12, 10, 18, 0, tzinfo=timezone.utc)


# --------------------------------------------------------------------------- #
# Pages that answered                                                          #
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("status, headers, body, want", [
    (200, {}, "<title>Pier Cam</title>", ("ok", "200")),
    (204, {}, "", ("ok", "204")),
    (404, {}, "<title>Not found</title>", ("failed", "404")),
    (410, {"Server": "cloudflare"}, "", ("failed", "410")),
    # bot blocks and rate limits: unknown, never failed
    (403, {"Server": "cloudflare", "CF-RAY": "1"}, "<title>Attention Required! | Cloudflare</title>", ("unknown", "403 cloudflare")),
    (403, {"cf-ray": "8"}, "", ("unknown", "403 cloudflare")),
    (403, {"Server": "nginx"}, "", ("unknown", "403")),
    (429, {}, "", ("unknown", "429")),
    (511, {}, "<title>Verifying…</title>", ("unknown", "511")),
    (200, {}, "<html><head><title>Just a moment...</title>", ("unknown", "200 bot check")),
    (200, {}, "<TITLE>\n  Verifying you are human\n</TITLE>", ("unknown", "200 bot check")),
    (503, {}, "", ("unknown", "503")),
    (500, {}, "", ("unknown", "500")),
    (401, {}, "", ("unknown", "401")),
    (400, {}, "", ("unknown", "400")),
    # "verifying" in the page but not its title: a normal page
    (200, {}, "<title>Beach Cam</title><p>verifying the tide</p>", ("ok", "200")),
])
def test_classify_http(status, headers, body, want):
    assert C.classify_http(status, headers, body) == want


# --------------------------------------------------------------------------- #
# Requests that raised                                                         #
# --------------------------------------------------------------------------- #
def test_a_dns_failure_as_requests_raises_it_is_hard():
    import requests
    from urllib3.exceptions import MaxRetryError, NameResolutionError
    gai = socket.gaierror(-2, "Name or service not known")
    exc = requests.ConnectionError(MaxRetryError(None, "/", NameResolutionError("cam.example", None, gai)))
    assert C.classify_error(exc) == ("failed", "dns")


def _free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def _get(url):
    import requests
    with requests.Session() as s:
        s.trust_env = False                           # straight to 127.0.0.1, never via a proxy
        return C.fetch(s, url)


def test_a_refused_connection_is_hard():
    port = _free_port()                               # nothing listens there
    with pytest.raises(Exception) as e:
        _get(f"http://127.0.0.1:{port}/cam")
    assert C.classify_error(e.value) == ("failed", "refused")


def _server(handle):
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)

    def serve():
        conn, _ = srv.accept()
        try:
            handle(conn)
        finally:
            srv.close()
    threading.Thread(target=serve, daemon=True).start()
    return srv.getsockname()[1]


def test_a_reset_connection_is_unknown_not_hard():
    # Lukas, 2026-12-09: sites often reset bots (South Padre Surf Company loads in a browser).
    def reset(conn):
        conn.recv(1024)
        conn.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
        conn.close()                                  # linger 0: the close sends a RST
    port = _server(reset)
    with pytest.raises(Exception) as e:
        _get(f"http://127.0.0.1:{port}/cam")
    assert C.classify_error(e.value) == ("unknown", "reset")


def test_a_timeout_is_unknown(monkeypatch):
    done = threading.Event()
    port = _server(lambda conn: done.wait(5))       # accepts, never answers
    monkeypatch.setattr(C, "TIMEOUT", 0.5)
    with pytest.raises(Exception) as e:
        _get(f"http://127.0.0.1:{port}/cam")
    done.set()
    assert C.classify_error(e.value) == ("unknown", "timeout")


def test_tls_redirects_and_anything_else_are_unknown():
    import requests
    assert C.classify_error(requests.exceptions.SSLError("certificate verify failed")) == ("unknown", "tls")
    assert C.classify_error(requests.TooManyRedirects("30 redirects")) == ("unknown", "redirects")
    assert C.classify_error(ValueError("odd")) == ("unknown", "error ValueError")


# --------------------------------------------------------------------------- #
# YouTube                                                                      #
# --------------------------------------------------------------------------- #
WATCH = "https://www.youtube.com/watch?v=AbCdEfGhIjK"
OE = C.OEMBED + "https%3A%2F%2Fwww.youtube.com%2Fwatch%3Fv%3DAbCdEfGhIjK"
LIVE = '<script>var ytInitialPlayerResponse = {"videoDetails":{"isLive":true},"microformat":{"liveBroadcastDetails":{"isLiveNow":true}}}'
ENDED = '{"videoDetails":{"isLiveContent":true},"microformat":{"liveBroadcastDetails":{"isLiveNow":false,"endTimestamp":"x"}}}'
PLAIN = '{"videoDetails":{"videoId":"AbCdEfGhIjK","isLiveContent":false}}'


def _fake(pages):
    def get(url, limit):
        p = pages[url]
        if isinstance(p, BaseException):
            raise p
        return p
    return get


def _p(status, body="", url=WATCH):
    return C.Page(status, {}, body, url)


@pytest.mark.parametrize("oembed, watch, want", [
    (_p(200, "{}"), _p(200, LIVE), ("ok", "youtube live")),
    (_p(401), _p(200, LIVE), ("ok", "youtube live")),                       # exists, embed off
    (_p(200, "{}"), _p(200, ENDED), ("failed", "youtube not live")),       # the stream ended
    (_p(200, "{}"), _p(200, PLAIN), ("failed", "youtube not live")),       # never a stream
    (_p(404), None, ("failed", "youtube 404")),                            # the video is gone
    (_p(429), None, ("unknown", "youtube 429")),
    (_p(200, "{}"), _p(429), ("unknown", "youtube 429")),                  # rate-limited runner
    (_p(200, "{}"), _p(200, "<title>Sorry</title>", "https://www.google.com/sorry/index?x"),
     ("unknown", "youtube 429")),
    (_p(200, "{}"), _p(200, "", "https://consent.youtube.com/m?x"), ("unknown", "youtube consent")),
    (_p(200, "{}"), _p(200, "<html>no player here</html>"), ("unknown", "youtube unreadable")),
    (_p(200, "{}"), _p(500), ("unknown", "youtube 500")),
    (_p(400), None, ("unknown", "youtube oembed 400")),
    (ConnectionResetError("reset"), None, ("unknown", "youtube reset")),     # youtube.com's trouble
])
def test_youtube(oembed, watch, want):
    pages = {OE: oembed}
    if watch is not None:
        pages[WATCH] = watch
    assert C.check(_fake(pages), WATCH) == want


def test_youtube_live_reads_only_a_clear_answer():
    assert (C.youtube_live(LIVE), C.youtube_live(ENDED), C.youtube_live(PLAIN), C.youtube_live("")) == \
        (True, False, False, None)


def test_only_youtube_hosts_take_the_youtube_path():
    assert [C.is_youtube(u) for u in (WATCH, "https://youtu.be/AbCdEfGhIjK", "https://m.youtube.com/watch?v=x",
                                      "https://notyoutube.com/x", "https://surfchex.com/cams/x/")] == \
        [True, True, True, False, False]


# --------------------------------------------------------------------------- #
# The run: an unknown check leaves it alone; only ok resets                    #
# --------------------------------------------------------------------------- #
def _sequence(states):
    """Apply a sequence of check results one day apart to one cam; return its columns after each."""
    row = {"id": 1, "check_state": None, "fail_streak": 0, "failing_since": None, "last_ok_at": None}
    seen = []
    for day, state in enumerate(states):
        row.update(C.next_columns(row, state, state, T0 + timedelta(days=day)))
        seen.append((row["fail_streak"], row["failing_since"], row["last_ok_at"]))
    return seen


def _at(day):
    return (T0 + timedelta(days=day)).isoformat()


def test_fail_unknown_fail_is_down_from_the_first_failure():
    assert _sequence(["ok", "failed", "unknown", "failed"]) == [
        (0, None, _at(0)), (1, _at(1), _at(0)), (1, _at(1), _at(0)), (2, _at(1), _at(0))]


def test_bot_blocks_alone_never_add_to_the_run():
    assert [s[0] for s in _sequence(["unknown"] * 30)] == [0] * 30
    assert [s[0] for s in _sequence(["failed", "unknown", "unknown", "unknown"])] == [1, 1, 1, 1]


def test_only_ok_resets():
    assert _sequence(["failed", "failed", "failed", "ok", "failed"]) == [
        (1, _at(0), None), (2, _at(0), None), (3, _at(0), None), (0, None, _at(3)), (1, _at(4), _at(3))]


def test_next_columns_writes_only_what_the_state_changes():
    row = {"fail_streak": 3, "failing_since": "x"}
    assert C.next_columns(row, "unknown", "429", T0) == {
        "check_state": "unknown", "check_detail": "429", "last_checked_at": T0.isoformat()}
    with pytest.raises(ValueError):
        C.next_columns(row, "down", "", T0)


@pytest.mark.parametrize("row, want", [
    ({"check_state": None, "last_checked_at": (T0 - timedelta(minutes=5)).isoformat()}, True),   # seeded, never checked
    ({"check_state": "ok", "last_checked_at": None}, True),
    ({"check_state": "ok", "last_checked_at": (T0 - timedelta(hours=19, minutes=59)).isoformat()}, False),
    ({"check_state": "unknown", "last_checked_at": (T0 - timedelta(hours=20)).isoformat()}, True),
    ({"check_state": "failed", "last_checked_at": "2026-12-09T18:04:00Z"}, True),                 # 23 h 56 m
    ({"check_state": "failed", "last_checked_at": "2026-12-10T08:00:00+00:00"}, False),           # 10 h
])
def test_is_due(row, want):
    assert C.is_due(row, T0) is want


@pytest.mark.parametrize("hhmm, want", [("17:29", False), ("17:30", True), ("18:00", True),
                                        ("21:00", True), ("21:01", False), ("03:00", False)])
def test_daylight_window(hhmm, want):
    h, m = map(int, hhmm.split(":"))
    assert C.in_daylight(T0.replace(hour=h, minute=m)) is want


def test_run_checks_the_due_rows_writes_each_and_skips_the_rest():
    rows = [{"id": 1, "spot_slug": "a", "attribution_url": "https://a.example/", "check_state": None,
             "fail_streak": 0, "failing_since": None},
            {"id": 2, "spot_slug": "b", "attribution_url": "https://b.example/", "check_state": "failed",
             "fail_streak": 1, "failing_since": "2026-12-09T18:00:00+00:00",
             "last_checked_at": "2026-12-09T18:00:00+00:00"},
            {"id": 3, "spot_slug": "c", "attribution_url": "https://c.example/", "check_state": "ok",
             "fail_streak": 0, "failing_since": None, "last_checked_at": "2026-12-10T12:00:00+00:00"}]
    get = _fake({"https://a.example/": _p(200, "<title>A</title>"), "https://b.example/": _p(404),
                 "https://c.example/": _p(429)})
    written, slept = [], []
    res = C.run(rows, get, T0, write=lambda i, cols: written.append((i, cols)), sleep=slept.append)
    assert [(r["id"], r["state"], r["detail"], r["fail_streak"]) for r in res] == [
        (1, "ok", "200", 0), (2, "failed", "404", 2)]
    assert [i for i, _ in written] == [1, 2] and slept == [C.DELAY_S, C.DELAY_S]
    assert written[1][1]["failing_since"] == "2026-12-09T18:00:00+00:00"     # the run's start kept
    # --force checks the third too; an unknown result reports the streak it leaves
    res = C.run(rows[2:], get, T0, write=None, force=True, sleep=slept.append)
    assert [(r["state"], r["detail"], r["fail_streak"]) for r in res] == [("unknown", "429", 0)]
    text = C.summary(C.run(rows[:2], get, T0, sleep=slept.append), 1, dry_run=True)
    assert "dry run: nothing written" in text and "| ok | 1 |" in text and "| failed | 1 |" in text
    assert "**Down** (2 or more hard failures since the last ok): 1" in text


# --------------------------------------------------------------------------- #
# The database applies them as migration 037 states                           #
# --------------------------------------------------------------------------- #
DB_URL = os.environ.get("TEST_DATABASE_URL")
ON_CI = os.environ.get("GITHUB_ACTIONS") == "true"


@pytest.mark.skipif(not DB_URL and not ON_CI, reason="TEST_DATABASE_URL is not set (CI provides one)")
def test_the_columns_it_writes_fit_migration_037_and_is_down_follows():
    psycopg2 = pytest.importorskip("psycopg2")
    conn = psycopg2.connect(DB_URL)
    conn.autocommit = True
    cur = conn.cursor()
    schema = f"tccl_{uuid.uuid4().hex[:10]}"
    cur.execute(f"CREATE SCHEMA {schema}; SET search_path TO {schema};")
    try:
        cur.execute("CREATE TABLE cams (id SERIAL PRIMARY KEY, spot_slug TEXT, cam_name TEXT NOT NULL, "
                    "provider TEXT NOT NULL, attribution_url TEXT, status TEXT DEFAULT 'active', "
                    "last_checked_at TIMESTAMPTZ)")
        cur.execute("INSERT INTO cams (spot_slug, cam_name, provider) VALUES ('s', 'c', 'webcam')")
        cur.execute((ROOT / "pipeline" / "migrations" / "037_cam_checks.sql").read_text())
        row = {"fail_streak": 0, "failing_since": None}
        downs = []
        for day, state in enumerate(["failed", "unknown", "failed", "unknown", "ok"]):
            cols = C.next_columns(row, state, state, T0 + timedelta(days=day))
            row.update(cols)
            sets = ", ".join(f"{k} = %s" for k in cols)
            cur.execute(f"UPDATE cams SET {sets} WHERE id = 1 RETURNING is_down", list(cols.values()))
            downs.append(cur.fetchone()[0])
        assert downs == [False, False, True, True, False]
    finally:
        cur.execute(f"DROP SCHEMA {schema} CASCADE")
        conn.close()


# --------------------------------------------------------------------------- #
# The workflow                                                                 #
# --------------------------------------------------------------------------- #
def test_the_workflow_runs_daily_at_18_utc_in_daylight_only():
    text = (ROOT / ".github" / "workflows" / "cams-check.yml").read_text()
    assert "schedule:\n    - cron: '0 18 * * *'" in text
    assert 'if [ "$SCHEDULED" = "true" ]; then set -- "$@" --daylight-only; fi' in text
    assert "SCHEDULED: ${{ github.event_name == 'schedule' }}" in text
    assert 'if [ "$CAMS_DRY_RUN" = "true" ]; then set -- "$@" --dry-run; fi' in text
    assert "permissions:\n  contents: read" in text and "python -m pipeline.check_cam_links" in text


# --------------------------------------------------------------------------- #
# YouTube through the Data API (Lukas, 2026-12-09)                              #
# --------------------------------------------------------------------------- #
def _vid(n):
    return f"v{n:010d}"                               # 11 characters


@pytest.mark.parametrize("url, want", [
    ("https://www.youtube.com/watch?v=AbCdEfGhIjK", "AbCdEfGhIjK"),
    ("https://www.youtube.com/watch?feature=share&v=AbCdEfGhIjK&t=3", "AbCdEfGhIjK"),
    ("https://youtu.be/AbCdEfGhIjK?si=x", "AbCdEfGhIjK"),
    ("https://www.youtube.com/live/AbCdEfGhIjK", "AbCdEfGhIjK"),
    ("https://m.youtube.com/shorts/AbCdEfGhIjK", "AbCdEfGhIjK"),
    ("https://www.youtube.com/@BeachLive/streams", None),
    ("https://www.youtube.com/watch?v=short", None),
    ("https://example.com/watch?v=AbCdEfGhIjK", None),
])
def test_youtube_video_id(url, want):
    assert C.youtube_video_id(url) == want


def _items(**live):
    return {"items": [{"id": v, "snippet": {"liveBroadcastContent": c}} for v, c in live.items()]}


def test_the_api_reads_live_none_upcoming_and_removed():
    urls = {k: f"https://www.youtube.com/watch?v={_vid(i)}" for i, k in enumerate(
        ["live", "none", "upcoming", "gone", "odd"])}
    calls = []

    def fetch(ids):
        calls.append(list(ids))
        return 200, _items(**{_vid(0): "live", _vid(1): "none", _vid(2): "upcoming", _vid(4): "weird"})
    got = C.youtube_api_results(list(urls.values()) + ["https://www.youtube.com/@chan"], fetch)
    assert {k: got[u] for k, u in urls.items()} == {
        "live": ("ok", "youtube live"), "none": ("failed", "youtube not live"),
        "upcoming": ("failed", "youtube not live"), "gone": ("failed", "youtube removed"),
        "odd": ("unknown", "youtube api unreadable")}
    assert got["https://www.youtube.com/@chan"] == ("unknown", "youtube no video id")
    assert calls == [[_vid(i) for i in range(5)]]                  # one call for five


def test_the_api_takes_50_ids_a_call_and_asks_for_a_repeated_video_once():
    urls = [f"https://www.youtube.com/watch?v={_vid(i)}" for i in range(120)]
    urls.append("https://youtu.be/" + _vid(7))                      # the same video as urls[7]
    calls = []

    def fetch(ids):
        calls.append(len(ids))
        return 200, _items(**{v: "live" for v in ids})
    got = C.youtube_api_results(urls, fetch)
    assert calls == [50, 50, 20]
    assert len(got) == 121 and set(got.values()) == {("ok", "youtube live")}


@pytest.mark.parametrize("answer, want", [
    ((403, {"error": {"code": 403, "errors": [{"reason": "quotaExceeded"}]}}), ("unknown", "youtube api 403")),
    ((400, {"error": {"code": 400, "errors": [{"reason": "keyInvalid"}]}}), ("unknown", "youtube api 400")),
    ((500, None), ("unknown", "youtube api 500")),
    ((200, None), ("unknown", "youtube api 200")),                  # not JSON
    ((200, {"kind": "youtube#videoListResponse"}), ("unknown", "youtube api 200")),   # no items
])
def test_an_api_error_or_the_quota_is_unknown_never_hard(answer, want):
    got = C.youtube_api_results(["https://www.youtube.com/watch?v=" + _vid(1)], lambda ids: answer)
    assert list(got.values()) == [want]


def test_an_api_call_that_raises_is_unknown_for_its_batch_only():
    import requests
    urls = [f"https://www.youtube.com/watch?v={_vid(i)}" for i in range(60)]
    n = []

    def fetch(ids):
        n.append(1)
        if len(n) == 1:
            raise requests.ReadTimeout("HTTPSConnectionPool(host='www.googleapis.com'): Read timed out.")
        return 200, _items(**{v: "live" for v in ids})
    got = C.youtube_api_results(urls, fetch)
    assert [got[u] for u in urls[:50]] == [("unknown", "youtube api timeout")] * 50
    assert [got[u] for u in urls[50:]] == [("ok", "youtube live")] * 10


def test_the_key_goes_in_a_header_never_the_url():
    seen = {}

    class R:
        status_code = 200

        def json(self):
            return {"items": []}

    class S:
        def get(self, url, params=None, headers=None, timeout=None):
            seen.update(url=url, params=params, headers=headers)
            return R()
    status, payload = C.youtube_api_fetcher(S(), "SECRET-KEY-123")(["AbCdEfGhIjK", "BbCdEfGhIjK"])
    assert (status, payload) == (200, {"items": []})
    assert seen["url"] == "https://www.googleapis.com/youtube/v3/videos"
    assert seen["params"] == {"part": "snippet", "id": "AbCdEfGhIjK,BbCdEfGhIjK", "maxResults": 50}
    assert seen["headers"] == {"X-Goog-Api-Key": "SECRET-KEY-123"}
    assert "SECRET" not in seen["url"] and "SECRET" not in str(seen["params"])


def test_run_uses_the_api_for_youtube_and_the_page_for_the_rest():
    rows = [{"id": 1, "spot_slug": "y", "attribution_url": "https://www.youtube.com/watch?v=" + _vid(1),
             "check_state": None, "fail_streak": 1, "failing_since": "2026-12-08T18:00:00+00:00"},
            {"id": 2, "spot_slug": "p", "attribution_url": "https://p.example/", "check_state": None,
             "fail_streak": 0, "failing_since": None}]
    fetched, slept, asked = [], [], []

    def get(url, limit):
        fetched.append(url)
        return _p(200, "<title>P</title>", url)

    def youtube(urls):
        asked.append(list(urls))
        return {u: ("failed", "youtube not live") for u in urls}
    res = C.run(rows, get, T0, sleep=slept.append, youtube=youtube)
    assert asked == [[rows[0]["attribution_url"]]]
    assert fetched == ["https://p.example/"]                         # no oEmbed, no watch page
    assert slept == [C.DELAY_S]                                      # no delay for the API's answers
    assert [(r["state"], r["detail"], r["fail_streak"]) for r in res] == [
        ("failed", "youtube not live", 2), ("ok", "200", 0)]


def test_without_a_key_run_falls_back_to_the_watch_page():
    url = WATCH
    rows = [{"id": 1, "spot_slug": "y", "attribution_url": url, "check_state": None,
             "fail_streak": 0, "failing_since": None}]
    res = C.run(rows, _fake({OE: _p(200, "{}"), WATCH: _p(200, LIVE)}), T0, sleep=lambda s: None, youtube=None)
    assert [(r["state"], r["detail"]) for r in res] == [("ok", "youtube live")]


def test_main_picks_the_api_only_with_a_key_and_never_logs_it(monkeypatch, caplog, capsys):
    import logging
    seen = {}

    def fake_run(rows, get, now, write=None, force=False, youtube=None):
        seen["youtube"] = youtube
        if youtube is not None:
            youtube(["https://www.youtube.com/watch?v=" + _vid(1)])
        return []
    monkeypatch.setattr(C, "run", fake_run)
    monkeypatch.setattr(C, "_rows_from_seed", lambda: [])
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)

    def boom(session, key):
        def fetch_batch(ids):
            raise RuntimeError(f"failed with key={key}")            # an error that quotes the key
        return fetch_batch
    monkeypatch.setattr(C, "youtube_api_fetcher", boom)
    caplog.set_level(logging.DEBUG)
    monkeypatch.delenv("YOUTUBE_API_KEY", raising=False)
    assert C.main(["--from-seed"]) == 0 and seen["youtube"] is None
    assert "YOUTUBE_API_KEY is not set" in caplog.text
    monkeypatch.setenv("YOUTUBE_API_KEY", "SECRET-KEY-123")
    assert C.main(["--from-seed"]) == 0 and seen["youtube"] is not None
    out = capsys.readouterr()
    assert "SECRET-KEY-123" not in caplog.text + out.out + out.err


def test_the_workflow_passes_the_youtube_key_from_its_secret():
    text = (ROOT / ".github" / "workflows" / "cams-check.yml").read_text()
    assert "YOUTUBE_API_KEY: ${{ secrets.YOUTUBE_API_KEY }}" in text
