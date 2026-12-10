"""pipeline/indexnow.py: the URLs, the request, the batches, the key file, and that nothing it meets
can fail the pipeline run. Expected values are written by hand. Also: resolve-cams is gone and
cams-check still has the YouTube key."""
from __future__ import annotations

import http.server
import json
import re
import threading
from pathlib import Path

import pytest

from pipeline import indexnow as IN

ROOT = Path(__file__).resolve().parents[2]
BASE = "https://stormypetrel.surf"
ENV = {"REVALIDATE_URL": "https://stormypetrel.surf/api/revalidate"}
PATHS = ["/", "/spot-days.json", "/map", "/regions", "/region/new-jersey", "/spot/deal", "/spot/deal"]


def test_the_site_is_the_webhook_host_unless_set():
    assert IN.site_base(ENV) == BASE
    assert IN.site_base(dict(ENV, INDEXNOW_BASE_URL="https://example.test/")) == "https://example.test"
    assert IN.site_base({}) is None and IN.site_base({"REVALIDATE_URL": "not a url"}) is None


def test_the_url_list():
    # pages only (no /spot-days.json), each once, then /cams and the sitemap
    assert IN.url_list(BASE, PATHS) == [
        "https://stormypetrel.surf/", "https://stormypetrel.surf/map", "https://stormypetrel.surf/regions",
        "https://stormypetrel.surf/region/new-jersey", "https://stormypetrel.surf/spot/deal",
        "https://stormypetrel.surf/cams", "https://stormypetrel.surf/sitemap.xml"]
    assert IN.url_list(BASE, ["/cams", 7, "relative"]) == [
        "https://stormypetrel.surf/cams", "https://stormypetrel.surf/sitemap.xml"]


def test_the_payload():
    assert IN.payload(BASE, ["https://stormypetrel.surf/"]) == {
        "host": "stormypetrel.surf", "key": "de6791017ad347509c47967856be4fe3",
        "keyLocation": "https://stormypetrel.surf/de6791017ad347509c47967856be4fe3.txt",
        "urlList": ["https://stormypetrel.surf/"]}


def test_the_key_file_is_served_from_the_site_root_and_holds_the_key_only():
    # IndexNow: 8 to 128 characters of a-z, A-Z, 0-9 and '-'; the file at /<key>.txt holds it
    assert re.fullmatch(r"[A-Za-z0-9-]{8,128}", IN.KEY)
    assert IN.KEY_FILE == ROOT / "frontend" / "public" / f"{IN.KEY}.txt"
    assert IN.KEY_FILE.read_text(encoding="utf-8").strip() == IN.KEY


def test_one_call_for_a_run_and_batches_of_ten_thousand_beyond(monkeypatch):
    calls = []
    send = lambda body: (calls.append(body) or (200, ""))
    paths = [f"/spot/s{i}" for i in range(700)]
    assert IN.submit(BASE, paths, send=send) == [(702, 200, "")]
    assert len(calls) == 1 and IN.MAX_URLS_PER_CALL == 10_000
    calls.clear()
    monkeypatch.setattr(IN, "MAX_URLS_PER_CALL", 300)
    assert [n for n, _s, _t in IN.submit(BASE, paths, send=send)] == [300, 300, 102]
    assert [len(c["urlList"]) for c in calls] == [300, 300, 102]


@pytest.mark.parametrize("status, text, warned", [
    (200, "", False), (202, "", False), (403, "UserForbiddedToAccessSite", True),
    (429, "TooManyRequests", True), (None, "URLError: timed out", True)])
def test_every_answer_is_logged_and_the_run_goes_on(tmp_path, capsys, caplog, status, text, warned):
    f = tmp_path / "paths.json"
    f.write_text(json.dumps(PATHS))
    caplog.set_level("INFO", logger="indexnow")
    assert IN.main([str(f)], env=ENV, send=lambda body: (status, text)) == 0
    log = caplog.text
    assert f"sent 7 URL(s), HTTP {status if status is not None else 'none'}" in log
    assert (text in log) if text else True
    assert ("::warning::IndexNow: 7 URL(s) sent" in capsys.readouterr().out) == warned


@pytest.mark.parametrize("content", [None, "not json", '{"paths": []}'])
def test_a_missing_or_bad_paths_file_sends_nothing_and_exits_0(tmp_path, capsys, content):
    f = tmp_path / "paths.json"
    if content is not None:
        f.write_text(content)
    sent = []
    assert IN.main([str(f)], env=ENV, send=lambda body: sent.append(body) or (200, "")) == 0
    assert sent == [] and "::warning::IndexNow: could not read" in capsys.readouterr().out


def test_no_site_sends_nothing_and_exits_0(tmp_path, capsys):
    f = tmp_path / "paths.json"
    f.write_text("[]")
    assert IN.main([str(f)], env={}, send=lambda body: pytest.fail("sent")) == 0
    assert "::warning::IndexNow: no INDEXNOW_BASE_URL" in capsys.readouterr().out


class _Stub(http.server.BaseHTTPRequestHandler):
    seen: list = []
    answer = (202, b"")

    def do_POST(self):  # noqa: N802
        n = int(self.headers["Content-Length"])
        _Stub.seen.append((self.path, dict(self.headers), json.loads(self.rfile.read(n))))
        self.send_response(_Stub.answer[0])
        self.end_headers()
        self.wfile.write(_Stub.answer[1])

    def log_message(self, *a):
        pass


@pytest.fixture
def stub(monkeypatch):
    srv = http.server.HTTPServer(("127.0.0.1", 0), _Stub)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setattr(IN, "ENDPOINT", f"http://127.0.0.1:{srv.server_address[1]}/indexnow")
    _Stub.seen.clear()
    yield srv
    srv.shutdown()


def test_the_request_on_the_wire(stub):
    _Stub.answer = (202, b"")
    assert IN.post(IN.payload(BASE, ["https://stormypetrel.surf/"])) == (202, "")
    path, headers, body = _Stub.seen[0]
    assert path == "/indexnow" and headers["Content-Type"] == "application/json; charset=utf-8"
    assert body["key"] == IN.KEY and body["urlList"] == ["https://stormypetrel.surf/"]


def test_an_error_answer_is_returned_not_raised(stub):
    _Stub.answer = (422, b"Unprocessable Entity")
    assert IN.post({"x": 1}) == (422, "Unprocessable Entity")


def test_no_answer_at_all_is_returned_not_raised(monkeypatch):
    monkeypatch.setattr(IN, "ENDPOINT", "http://127.0.0.1:9/indexnow")      # nothing listens
    status, text = IN.post({"x": 1}, timeout=2)
    assert status is None and text


def test_the_pipeline_step():
    text = (ROOT / ".github" / "workflows" / "forecast-pipeline.yml").read_text()
    step = text.split("      - name: Tell search engines which pages changed (IndexNow)\n", 1)[1].split("\n\n", 1)[0]
    assert "if: ${{ !cancelled() && steps.revalidate.outcome == 'success' }}" in step
    assert "continue-on-error: true" in step and "timeout-minutes: 3" in step
    assert "run: python -m pipeline.indexnow pipeline/forecast_data/revalidated_paths.json" in step
    # after the revalidation and the page warm-up, so engines are pointed at rebuilt pages
    assert text.index("--paths-out pipeline/forecast_data/revalidated_paths.json") < text.index(
        "python -m pipeline.warm_pages") < text.index("python -m pipeline.indexnow")


def test_resolve_cams_is_gone_and_cams_check_keeps_the_youtube_key():
    assert not (ROOT / ".github" / "workflows" / "resolve-cams.yml").exists()
    assert not (ROOT / "pipeline" / "resolve_cams.py").exists()
    for wf in (ROOT / ".github" / "workflows").glob("*.yml"):
        assert "resolve_cams" not in wf.read_text() and "resolve-cams" not in wf.read_text(), wf.name
    assert "YOUTUBE_API_KEY: ${{ secrets.YOUTUBE_API_KEY }}" in (
        ROOT / ".github" / "workflows" / "cams-check.yml").read_text()
