"""The tide cache between CI runs (pipeline/tide_cache.py, forecast-pipeline.yml) and the tide
stage's full-refetch warning (forecast/tides.py).

2026-11-25: the per-date cache key already held the local-time caches that #367 made the stage
refuse. Every run that day restored them, refetched all 235 stations (12 minutes) and could not
save over the day's key; two runs timed out the 35-minute fetch step. Every expected value is
written by hand.
"""
from __future__ import annotations

import json
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

from pipeline import config, tide_cache
from pipeline.forecast import tides

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = (ROOT / ".github" / "workflows" / "forecast-pipeline.yml").read_text()


# --------------------------------------------------------------------------- #
# The key                                                                      #
# --------------------------------------------------------------------------- #
def test_the_key_names_the_format_and_is_unique_per_run():
    now = datetime(2026, 11, 29, 1, 45, tzinfo=timezone.utc)
    prefix, key = tide_cache.cache_key(now, run_id="46204910538", attempt="1")
    assert prefix == "tide-cache-gmt-v1-"
    assert key == "tide-cache-gmt-v1-2026-11-29-46204910538-1"
    assert tide_cache.cache_key(now, run_id="46204910538", attempt="2")[1] != key
    assert tide_cache.cache_key(now, run_id="46204910539", attempt="1")[1] != key


def test_an_entry_from_before_the_gmt_change_never_matches_the_prefix():
    prefix, _ = tide_cache.cache_key(datetime(2026, 11, 25, tzinfo=timezone.utc), "1", "1")
    assert not "tide-cache-2026-11-25".startswith(prefix)


def test_the_key_command_writes_both_outputs(tmp_path, monkeypatch):
    out = tmp_path / "out"
    monkeypatch.setenv("GITHUB_OUTPUT", str(out))
    monkeypatch.setenv("GITHUB_RUN_ID", "777")
    monkeypatch.setenv("GITHUB_RUN_ATTEMPT", "1")
    assert tide_cache.main(["key"]) == 0
    lines = out.read_text().splitlines()
    assert lines[0] == "prefix=tide-cache-gmt-v1-"
    assert re.fullmatch(r"key=tide-cache-gmt-v1-\d{4}-\d\d-\d\d-777-1", lines[1]), lines


# --------------------------------------------------------------------------- #
# When to save                                                                 #
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("run, save", [
    (None, False),                                                         # the stage never ran
    ({"counts": {"live": 0, "cached": 235}}, False),                       # all cached: no entry
    ({"counts": {"live": 1, "cached": 234}}, False),                       # one retry: no entry
    ({"counts": {"live": 3, "cached": 232}}, True),
    ({"counts": {"live": 41, "cached": 194}}, True),                       # a horizon wave
    ({"counts": {"live": 235, "cached": 0}, "full_refetch": True}, True),  # 25 Nov
])
def test_the_save_decision(run, save):
    assert tide_cache.save_decision(run)[0] is save


def test_should_save_reads_the_run_file(tmp_path, monkeypatch):
    run_file = tmp_path / "tides_run.json"
    run_file.write_text(json.dumps({"counts": {"live": 235}, "full_refetch": True}))
    monkeypatch.setattr(tide_cache, "TIDES_RUN_FILE", run_file)
    monkeypatch.setattr(tide_cache, "_read_run",
                        lambda path=None: json.loads(run_file.read_text()))
    out = tmp_path / "out"
    monkeypatch.setenv("GITHUB_OUTPUT", str(out))
    assert tide_cache.main(["should-save"]) == 0
    text = out.read_text()
    assert "save=true\n" in text and "a full refetch" in text


# --------------------------------------------------------------------------- #
# The stage: why each station was fetched, the run file, the warning           #
# --------------------------------------------------------------------------- #
def test_full_refetch_threshold():
    assert tides.full_refetch(235, 235) and tides.full_refetch(118, 235)
    assert not tides.full_refetch(117, 235)          # under half
    assert not tides.full_refetch(41, 235)           # a horizon wave
    assert not tides.full_refetch(10, 10)            # a handful is never "full"


def _rows(start, days):
    return [{"t": (start + timedelta(days=k)).strftime("%Y-%m-%d 12:00"), "v": "1.0"}
            for k in range(days)]


@pytest.fixture
def stage(tmp_path, monkeypatch):
    monkeypatch.setattr(tides, "TIDES_CACHE_DIR", tmp_path / "cache")
    monkeypatch.setattr(tides, "TIDES_FORECAST_FILE", tmp_path / "tides.json")
    monkeypatch.setattr(tides, "TIDES_RUN_FILE", tmp_path / "tides_run.json")
    monkeypatch.setattr(tides, "_NO_PREDICTIONS_FILE", tmp_path / "cache" / "_no_predictions.json")
    monkeypatch.setattr(tides, "NOAA_COOPS_MIN_INTERVAL_S", 0.0)
    (tmp_path / "cache").mkdir()
    return tmp_path


def _fake_fetch(sid, begin, horizon_h, pacer, skip_hourly):
    rows = _rows(date.today(), 30)
    return rows, rows


def _spots(n):
    return [{"name": f"S{i}", "nearest_tide_station_id": f"94{i:05d}"} for i in range(n)]


def test_a_run_over_local_time_caches_is_a_full_refetch_and_says_why(stage, caplog, capsys):
    spots = _spots(24)
    for s in spots[:20]:                                     # the 25 Nov state: no marker
        sid = s["nearest_tide_station_id"]
        (stage / "cache" / f"{sid}.json").write_text(json.dumps({"station_id": sid, "hilo": []}))
    tides.fetch(spots, _fetch_station=_fake_fetch)
    run = json.loads((stage / "tides_run.json").read_text())
    assert run["counts"]["live"] == 24 and run["full_refetch"] is True
    assert run["live_reasons"] == {"another format": 20, "no cache": 4}
    assert "FULL REFETCH — 24 of 24 active stations fetched live (20 another format, 4 no cache)" \
        in caplog.text
    assert "::warning title=tides full refetch::" in capsys.readouterr().out
    assert tide_cache.save_decision(run)[0] is True


def test_a_warm_run_is_not_a_full_refetch_and_saves_nothing(stage, caplog, capsys):
    spots = _spots(24)
    today = date.today()
    for s in spots:
        sid = s["nearest_tide_station_id"]
        (stage / "cache" / f"{sid}.json").write_text(json.dumps({
            "station_id": sid, "time_zone": config.TIDE_TIME_ZONE, "fetched_at": "x",
            "covers_from": today.isoformat(), "covers_until": (today + timedelta(days=20)).isoformat(),
            "hilo": _rows(today, 20), "hourly": _rows(today, 20)}))
    tides.fetch(spots, _fetch_station=_fake_fetch)
    run = json.loads((stage / "tides_run.json").read_text())
    assert run["counts"]["live"] == 0 and run["counts"]["cached"] == 24
    assert run["full_refetch"] is False and run["live_reasons"] == {}
    assert "FULL REFETCH" not in caplog.text and "::warning" not in capsys.readouterr().out
    assert tide_cache.save_decision(run)[0] is False


# --------------------------------------------------------------------------- #
# The workflow                                                                 #
# --------------------------------------------------------------------------- #
def _step(name):
    i = WORKFLOW.index(f"- name: {name}")
    j = WORKFLOW.find("\n      - name:", i + 1)
    return WORKFLOW[i:j]


def test_the_workflow_restores_by_the_format_prefix_and_saves_only_when_told():
    assert "run: python -m pipeline.tide_cache key" in _step("Compute tide cache key")
    restore = _step("Restore tide prediction cache")
    assert "key: ${{ steps.tide-cache-key.outputs.key }}" in restore
    assert "${{ steps.tide-cache-key.outputs.prefix }}" in restore
    assert "run: python -m pipeline.tide_cache should-save" in _step("Decide whether to save the tide cache")
    save = _step("Save tide prediction cache")
    assert "if: always() && steps.tide-cache-save.outputs.save == 'true'" in save
    assert "key: ${{ steps.tide-cache-key.outputs.key }}" in save
    assert "tide-cache-$(date" not in WORKFLOW                       # the old per-date key is gone


def test_the_fetch_step_has_room_for_a_full_refetch_day():
    fetch = int(re.search(r"timeout-minutes: (\d+)", _step("Fetch all forecast / observation sources")).group(1))
    job = WORKFLOW[WORKFLOW.index("  full-pipeline:"):WORKFLOW.index("    steps:", WORKFLOW.index("  full-pipeline:"))]
    job_timeout = int(re.search(r"timeout-minutes: (\d+)", job).group(1))
    # other fetchers up to 25 min (26-29 Nov) + the tide stage's own 20-min deadline
    assert fetch >= 25 + config.TIDE_STAGE_DEADLINE_S / 60, fetch
    # the steps after the fetch took ~9 min on 29 Nov (interpret to accuracy capture)
    assert job_timeout >= fetch + 15, (job_timeout, fetch)
