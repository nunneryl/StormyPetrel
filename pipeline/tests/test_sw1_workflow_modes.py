"""sw1-raycast.yml: mode=nwps-shelter and mode=rating-preview each run only their read-only job.

Read as text: PyYAML is not among the pipeline's requirements. Each job is the block under
`jobs:` that starts at two spaces of indent.
"""
from __future__ import annotations

import re
from pathlib import Path

WORKFLOW = Path(__file__).resolve().parents[2] / ".github" / "workflows" / "sw1-raycast.yml"


def _jobs():
    text = WORKFLOW.read_text(encoding="utf-8")
    body = text.split("\njobs:\n", 1)[1]
    parts = re.split(r"(?m)^  ([a-z0-9-]+):\n", body)
    return dict(zip(parts[1::2], parts[2::2]))


def _if(job):
    return re.search(r"(?m)^    if: (.+)$", job).group(1).strip()


def test_nwps_shelter_is_a_mode():
    text = WORKFLOW.read_text(encoding="utf-8")
    options = text.split("options:", 1)[1].split("workers:", 1)[0]
    assert re.findall(r"- ([a-z-]+)", options) == [
        "validate", "full", "star-preview", "tide-preview", "nwps-shelter", "rating-preview",
        "data-quality", "node-preview", "surf-preview", "period-preview", "nwps-cells",
        "tide-station", "buoy-assign", "nwps-blank", "best-months", "face-validation", "face-swell",
        "yardstick"]


def test_only_the_measurement_job_runs_for_nwps_shelter():
    jobs = _jobs()
    assert set(jobs) == {"raycast", "star-preview", "tide-preview", "nwps-shelter",
                         "rating-preview", "data-quality", "node-preview", "surf-preview",
                         "period-preview", "nwps-cells", "tide-station", "buoy-assign",
                         "nwps-blank", "best-months", "face-validation", "face-swell", "yardstick"}
    assert _if(jobs["nwps-shelter"]) == "${{ inputs.mode == 'nwps-shelter' }}"
    assert _if(jobs["raycast"]) == (
        "${{ inputs.mode != 'star-preview' && inputs.mode != 'tide-preview' "
        "&& inputs.mode != 'nwps-shelter' && inputs.mode != 'rating-preview' "
        "&& inputs.mode != 'data-quality' && inputs.mode != 'node-preview' "
        "&& inputs.mode != 'surf-preview' && inputs.mode != 'period-preview' "
        "&& inputs.mode != 'nwps-cells' && inputs.mode != 'tide-station' "
        "&& inputs.mode != 'buoy-assign' && inputs.mode != 'nwps-blank' "
        "&& inputs.mode != 'best-months' && inputs.mode != 'face-validation' "
        "&& inputs.mode != 'face-swell' && inputs.mode != 'yardstick' }}")
    assert _if(jobs["star-preview"]) == "${{ inputs.mode == 'star-preview' }}"
    assert _if(jobs["tide-preview"]) == "${{ inputs.mode == 'tide-preview' }}"
    assert _if(jobs["rating-preview"]) == "${{ inputs.mode == 'rating-preview' }}"


def test_the_nwps_cells_job_only_reads():
    job = _jobs()["nwps-cells"]
    assert _if(job) == "${{ inputs.mode == 'nwps-cells' }}"
    assert "    permissions:\n      contents: read\n" in job
    assert ('python -m pipeline.nwps_cells --spots "$SPOTS" --out nwps_cells.json '
            '--csv nwps_cells.csv') in job
    assert "SPOTS: ${{ inputs.spots }}" in job and "libeccodes0" in job
    for verb in ("git push", "git commit", "db_import", "--write"):
        assert verb not in job, verb


def test_the_nwps_blank_job_only_reads():
    job = _jobs()["nwps-blank"]
    assert _if(job) == "${{ inputs.mode == 'nwps-blank' }}"
    assert "    permissions:\n      contents: read\n" in job
    assert ('python -m pipeline.nwps_blank --spots "$SPOTS" --out nwps_blank.json '
            '--csv nwps_blank.csv') in job
    assert "SPOTS: ${{ inputs.spots }}" in job and "libeccodes0" in job
    assert "timeout-minutes: 150" in job
    assert "name: nwps-blank-${{ github.run_number }}" in job
    rest = job.replace("inputs.mode == 'nwps-blank'", "").replace("${{ inputs.spots }}", "")
    for verb in ("git push", "git commit", "db_import", "--write", "inputs."):
        assert verb not in rest, verb


def test_the_tide_station_job_only_reads():
    job = _jobs()["tide-station"]
    assert _if(job) == "${{ inputs.mode == 'tide-station' }}"
    assert "    permissions:\n      contents: read\n" in job
    assert 'python -m pipeline.tide_station --spots "$SPOTS" --out tide_station.json' in job
    assert "SPOTS: ${{ inputs.spots }}" in job
    for verb in ("git push", "git commit", "db_import", "--write", "SUPABASE"):
        assert verb not in job, verb


def test_the_buoy_assign_job_only_reads():
    job = _jobs()["buoy-assign"]
    assert _if(job) == "${{ inputs.mode == 'buoy-assign' }}"
    assert "    permissions:\n      contents: read\n" in job
    assert ('python -m pipeline.buoy_assign --out buoy_assign.json --spots "$SPOTS" '
            '--recent-days 7') in job
    assert "SPOTS: ${{ inputs.spots }}" in job
    assert '--fresh-xml "$RUNNER_TEMP/ndbc/ndbc_stations.xml"' in job
    assert "buoy_assign_recent_wave.json" in job
    assert "uses: actions/cache/restore@v6" in job       # restores the geodata cache, never saves it
    assert "name: buoy-assign-${{ github.run_number }}" in job
    rest = job.replace("inputs.mode == 'buoy-assign'", "").replace("${{ inputs.spots }}", "")
    for verb in ("git push", "git commit", "db_import", "--write", "SUPABASE", "inputs."):
        assert verb not in rest, verb


def test_full_mode_lists_recent_wave_stations_before_enrich():
    job = _jobs()["raycast"]
    listing = job.index("python -m pipeline.ndbc_recent_wave --out pipeline/geodata/ndbc_recent_wave.json")
    assert listing < job.index("python -m pipeline.enrich --skip-raycast")


def test_full_mode_refreshes_ndbcs_files_before_the_list_and_enrich():
    # The cached copy kept 46453, silent since 2026-09-28, as a wave station (run 65).
    job = _jobs()["raycast"]
    xml = job.index('mv "$RUNNER_TEMP/ndbc/ndbc_stations.xml" pipeline/geodata/ndbc_stations.xml')
    obs = job.index('mv "$RUNNER_TEMP/ndbc/ndbc_latest_obs.txt" pipeline/geodata/ndbc_latest_obs.txt')
    listing = job.index("python -m pipeline.ndbc_recent_wave --out pipeline/geodata/ndbc_recent_wave.json")
    assert max(xml, obs) < listing < job.index("python -m pipeline.enrich --skip-raycast")
    start = job.index("- name: Download NDBC's station list and latest observations for this run")
    step = job[start:job.index("- name:", start + 1)]
    assert "if: ${{ inputs.mode == 'full' && inputs.then_enrich }}" in step
    assert "set -euo pipefail" in step
    assert step.count("curl -fsSL --retry 4 --retry-delay 5") == 2


def _refresh_step():
    job = _jobs()["raycast"]
    start = job.index("- name: Download NDBC's station list and latest observations for this run")
    return job, job[start:job.index("- name:", start + 1)]


def _refresh_script():
    _job, step = _refresh_step()
    lines = []
    for ln in step.split("run: |\n", 1)[1].splitlines():
        if ln.strip() and not ln.startswith(" " * 10):
            break                           # the next step's comments
        lines.append(ln[10:])
    return "\n".join(lines) + "\n"


def test_a_failed_refresh_stops_the_job_and_nothing_after_it_runs():
    job, step = _refresh_step()
    assert "continue-on-error" not in job
    assert '|| fail "Could not download NDBC\'s activestations.xml."' in step
    assert '|| fail "Could not download NDBC\'s latest_obs.txt."' in step
    check = step.index("python -m pipeline.ndbc_fresh")
    assert check < step.index('mv "$RUNNER_TEMP/ndbc/ndbc_stations.xml"')
    assert check < step.index('mv "$RUNNER_TEMP/ndbc/ndbc_latest_obs.txt"')
    # The steps that would use the files run only when every step before them passed.
    after = job[job.index(step) + len(step):job.index("- name: Push the review branch")]
    nxt = job.index("- name:", job.index("- name: Push the review branch") + 1)
    for chunk in (after, job[job.index("- name: Push the review branch"):nxt]):
        for cond in re.findall(r"(?m)^        if: (.+)$", chunk):
            assert "always()" not in cond and "failure()" not in cond, cond


# The step's own script, run with a stand-in curl. Each case starts from cached files that say
# CACHED; a failed or broken download must leave them as they were and exit 1 with an ::error::.
_GOOD_XML = "<stations>" + "".join(
    f'<station id="s{i}" lat="{i % 80}.5" lon="-{i % 170}.5" name="n{i}"/>' for i in range(500)
) + "</stations>\n"
_GOOD_OBS = ("#STN LAT LON WVHT\n#text deg deg m\n"
             + "".join(f"s{i} 1.0 2.0 {'MM' if i % 2 else '1.2'}\n" for i in range(200)))


def _run_refresh(tmp_path, curl_body):
    import os
    import subprocess
    import sys
    work, bin_, temp = tmp_path / "work", tmp_path / "bin", tmp_path / "temp"
    (work / "pipeline" / "geodata").mkdir(parents=True)
    bin_.mkdir(); temp.mkdir()
    for f in ("ndbc_stations.xml", "ndbc_latest_obs.txt"):
        (work / "pipeline" / "geodata" / f).write_text("CACHED\n")
    (tmp_path / "good.xml").write_text(_GOOD_XML)
    (tmp_path / "good.txt").write_text(_GOOD_OBS)
    curl = bin_ / "curl"
    curl.write_text("#!/usr/bin/env bash\nout=\nwhile [[ $# -gt 0 ]]; do\n"
                    '  if [[ "$1" == -o ]]; then out="$2"; shift; fi; url="$1"; shift\ndone\n'
                    + curl_body.format(good=tmp_path))
    curl.chmod(0o755)
    (bin_ / "python").symlink_to(sys.executable)
    env = {**os.environ, "PATH": f"{bin_}:{os.environ['PATH']}", "RUNNER_TEMP": str(temp),
           "PYTHONPATH": str(WORKFLOW.parents[2])}
    r = subprocess.run(["bash", "-c", _refresh_script()], cwd=work, env=env,
                       capture_output=True, text=True)
    cached = [(work / "pipeline" / "geodata" / f).read_text()
              for f in ("ndbc_stations.xml", "ndbc_latest_obs.txt")]
    return r, cached


def test_a_download_that_fails_stops_the_run_and_keeps_nothing(tmp_path):
    r, cached = _run_refresh(tmp_path, 'echo "curl: (22) The requested URL returned error: 503" >&2\nexit 22\n')
    assert r.returncode == 1
    assert "::error::Could not download NDBC's activestations.xml. The full run stops here" in r.stdout
    assert cached == ["CACHED\n", "CACHED\n"]


def test_a_200_with_the_wrong_body_stops_the_run_and_keeps_nothing(tmp_path):
    r, cached = _run_refresh(tmp_path, 'echo "<html>Service unavailable</html>" > "$out"\n')
    assert r.returncode == 1
    assert "::error::NDBC activestations.xml lists 0 stations with coordinates" in r.stdout
    assert "::error::NDBC latest_obs.txt has no header row naming STN and WVHT." in r.stdout
    assert "::error::NDBC's files downloaded but do not look right (see above)." in r.stdout
    assert cached == ["CACHED\n", "CACHED\n"]


def test_good_files_replace_the_cached_copies(tmp_path):
    body = ('case "$url" in *activestations*) cp {good}/good.xml "$out";; '
            '*) cp {good}/good.txt "$out";; esac\n')
    r, cached = _run_refresh(tmp_path, body)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "ndbc_fresh: both NDBC files look right" in r.stdout
    assert cached == [_GOOD_XML, _GOOD_OBS]


def test_the_rating_preview_only_reads():
    job = _jobs()["rating-preview"]
    assert "    permissions:\n      contents: read\n" in job
    assert "python -m pipeline.star_preview --onshore blown-2.5,blown-2.5-measured \\\n" in job
    assert "--since 2026-10-23T00:00:00+00:00 \\\n" in job
    assert '--baseline "$RUNNER_TEMP/baseline.json" --out rating_preview.json' in job
    assert "BASELINE_REF: ${{ inputs.baseline_ref }}" in job
    assert "SPOTS: ${{ inputs.spots }}" in job
    for verb in ("git push", "git commit", "db_import", "--write"):
        assert verb not in job, verb


def test_the_measurement_job_only_reads():
    job = _jobs()["nwps-shelter"]
    assert "    permissions:\n      contents: read\n" in job
    assert "python -m pipeline.star_preview --nwps-shelter \\\n" in job
    assert '--baseline "$RUNNER_TEMP/baseline.json" --out nwps_shelter.json' in job
    assert "SUPABASE_SERVICE_KEY: ${{ secrets.SUPABASE_SERVICE_KEY }}" in job
    for verb in ("git push", "git commit", "db_import", "--write"):
        assert verb not in job, verb


def test_the_measurement_reads_the_baseline_ref():
    job = _jobs()["nwps-shelter"]
    assert "BASELINE_REF: ${{ inputs.baseline_ref }}" in job
    assert 'git show "$base:pipeline/spots_enriched.json" > "$RUNNER_TEMP/baseline.json"' in job


def test_at_most_ten_dispatch_inputs():
    """GitHub has long documented ten as the most workflow_dispatch inputs; more and no mode
    can be dispatched. Ten is the count today."""
    text = WORKFLOW.read_text(encoding="utf-8")
    block = text.split("    inputs:\n", 1)[1].split("\nenv:", 1)[0]
    names = re.findall(r"(?m)^      ([a-z_]+):$", block)
    assert names == ["mode", "workers", "debug_blockers", "sweep_mainland_solid", "spots",
                     "then_enrich", "then_preview", "arcs_ref", "baseline_ref", "tide_modes"]


def test_the_data_quality_sweep_only_reads():
    job = _jobs()["data-quality"]
    assert _if(job) == "${{ inputs.mode == 'data-quality' }}"
    assert "    permissions:\n      contents: read\n" in job
    assert "python -m pipeline.data_quality --sections hrrr,true-north,wind-preview,partitions,tides,cams \\\n" in job
    assert "SPOTS: ${{ inputs.spots }}" in job
    for verb in ("git push", "git commit", "db_import", "--write"):
        assert verb not in job, verb


def test_the_node_preview_only_reads():
    job = _jobs()["node-preview"]
    assert _if(job) == "${{ inputs.mode == 'node-preview' }}"
    assert "    permissions:\n      contents: read\n      actions: read " in job
    assert "write" not in job.split("    permissions:")[1].split("    env:")[0]
    assert 'python -m pipeline.node_preview --baseline "$RUNNER_TEMP/baseline.json" \\\n' in job
    assert ('--reference "$SPOTS" --out node_preview.json --csv node_preview_hours.csv \\\n'
            '            --logger-log "$RUNNER_TEMP/nwps_pub.log"') in job
    # the double-post rule's evidence: the publication logger's last 12 successful runs, read-only
    assert "GH_TOKEN: ${{ github.token }}" in job
    assert ("gh run list --repo \"$GITHUB_REPOSITORY\" --workflow nwps-publication-log.yml \\\n"
            "                  --status success --limit 12 --json databaseId") in job
    assert 'gh run view "$id" --repo "$GITHUB_REPOSITORY" --log >> "$RUNNER_TEMP/nwps_pub.log" || true' in job
    assert job.index("--logger-log") > job.index("gh run view")
    assert "SPOTS: ${{ inputs.spots }}" in job
    assert "BASELINE_REF: ${{ inputs.baseline_ref }}" in job
    assert 'git show "$base:pipeline/spots_enriched.json" > "$RUNNER_TEMP/baseline.json"' in job
    assert "libeccodes0" in job
    for verb in ("git push", "git commit", "db_import", "--write"):
        assert verb not in job, verb


def test_the_surf_preview_only_reads():
    job = _jobs()["surf-preview"]
    assert _if(job) == "${{ inputs.mode == 'surf-preview' }}"
    assert "    permissions:\n      contents: read\n" in job
    assert ("python -m pipeline.surf_preview --out surf_preview.json --csv surf_preview_hours.csv \\\n"
            "            --compare-out face_compare.json --srf-prefix face_compare") in job
    assert "SUPABASE_SERVICE_KEY: ${{ secrets.SUPABASE_SERVICE_KEY }}" in job
    assert "name: surf-preview-${{ github.run_number }}" in job
    for verb in ("git push", "git commit", "db_import", "--write"):
        assert verb not in job, verb


def test_the_period_preview_only_reads():
    job = _jobs()["period-preview"]
    assert _if(job) == "${{ inputs.mode == 'period-preview' }}"
    assert "    permissions:\n      contents: read\n" in job
    assert ("python -m pipeline.period_preview --out period_preview.json --csv period_preview_hours.csv \\\n"
            "            --archive-csv period_preview_archive.csv --compare-out face_compare.json \\\n"
            "            --away-csv period_preview_away.csv") in job
    assert "            period_preview_away.csv\n" in job      # run 76: kept with the rest
    assert "name: period-preview-${{ github.run_number }}" in job
    for verb in ("git push", "git commit", "db_import", "--write"):
        assert verb not in job, verb


def test_the_face_validation_job_only_reads():
    """The face-factor measurement (scripts/mop_face_validation.py) on a GitHub runner: CDIP
    THREDDS is open there, the Supabase key only SELECTs, 28 days back (fixed: ten inputs), and
    the result is the artifact build_face_factors.py reads."""
    job = _jobs()["face-validation"]
    assert _if(job) == "${{ inputs.mode == 'face-validation' }}"
    assert "    permissions:\n      contents: read\n" in job
    assert "FACE_DAYS_BACK: '28'" in job
    assert ('python3 scripts/mop_face_validation.py --days-back "$FACE_DAYS_BACK" \\\n'
            '            --out mop_face_validation_out.json') in job
    assert "SUPABASE_SERVICE_KEY: ${{ secrets.SUPABASE_SERVICE_KEY }}" in job
    assert "name: face-validation-${{ github.run_number }}" in job
    assert "path: mop_face_validation_out.json" in job
    for verb in ("git push", "git commit", "db_import", "--write", "--apply"):
        assert verb not in job, verb


def test_the_mop_point_list_the_measurement_needs_is_committed():
    root = WORKFLOW.parents[2]
    assert (root / "scripts" / "mop_points.json").stat().st_size > 1_000_000
    ignored = [l.strip() for l in (root / ".gitignore").read_text().splitlines()
               if l.strip() and not l.lstrip().startswith("#")]
    assert "mop_points.json" not in ignored and "mop_ca_verdicts.json" in ignored


def test_the_star_preview_also_previews_candidate_face_factors():
    """A face-factor re-measurement on a branch, as a candidate file: the star-preview job
    replays the published window with the baseline's factors and re-rates it with the
    candidate's, only when the candidate exists, and uploads that report with the other."""
    text = WORKFLOW.read_text(encoding="utf-8")
    job = text.split("\n  star-preview:\n", 1)[1].split("\n  tide-preview:\n", 1)[0]
    step = job.split("- name: Preview candidate face factors against the baseline's (SELECT only)", 1)[1]
    step = step.split("\n      - name:", 1)[0]
    assert "if [[ -f pipeline/data/spot_face_factors_candidate.json ]]; then" in step
    assert "new=pipeline/data/spot_face_factors_candidate.json" in step
    # ...and when the branch stops applying the factors while the baseline still applies them
    assert ("elif grep -q '^FACTORS_APPLIED = False' pipeline/forecast/face_correction.py \\\n"
            "              && ! git show \"$base:pipeline/forecast/face_correction.py\" | grep -q "
            "'^FACTORS_APPLIED = False'; then\n            new=none") in step
    assert 'git show "$base:pipeline/data/spot_face_factors.json" > "$RUNNER_TEMP/factors_old.json"' in step
    assert '--factors-new "$new" --out star_preview_factors.json' in step
    assert "BASELINE_REF: ${{ inputs.baseline_ref }}" in step and "${{ inputs" not in step.split("run: |", 1)[1]
    assert "path: |\n            star_preview.json\n            star_preview_factors.json" in job


def test_the_star_preview_also_previews_canyon_multipliers():
    """A canyon-multipliers file on a branch (forecast/canyon.py): the star-preview job replays the
    published window with none and re-rates it with the branch's file, only when that file exists
    and differs from the baseline's, and uploads that report with the others."""
    text = WORKFLOW.read_text(encoding="utf-8")
    job = text.split("\n  star-preview:\n", 1)[1].split("\n  tide-preview:\n", 1)[0]
    step = job.split("- name: Preview canyon multipliers against none (SELECT only)", 1)[1]
    step = step.split("\n      - name:", 1)[0]
    assert "if [[ ! -f pipeline/data/canyon_multipliers.json ]] \\\n" in step
    assert ('git show "$base:pipeline/data/canyon_multipliers.json" 2>/dev/null \\\n'
            "                 | cmp -s - pipeline/data/canyon_multipliers.json; then") in step
    assert ("--canyon-new pipeline/data/canyon_multipliers.json --out star_preview_canyon.json"
            in step)
    assert "BASELINE_REF: ${{ inputs.baseline_ref }}" in step and "${{ inputs" not in step.split("run: |", 1)[1]
    assert ("path: |\n            star_preview.json\n            star_preview_factors.json\n"
            "            star_preview_canyon.json") in job


def test_the_face_swell_job_only_reads():
    """The direction-and-period analysis of the face ratio (scripts/face_ratio_by_swell.py):
    CDIP and a forecasts SELECT, no write anywhere, the spots input through the environment."""
    job = _jobs()["face-swell"]
    assert _if(job) == "${{ inputs.mode == 'face-swell' }}"
    assert "permissions:\n      contents: read\n" in job
    assert "SPOTS: ${{ inputs.spots }}" in job and "${{ inputs" not in job.split("run: |", 1)[1]
    assert ('python3 scripts/face_ratio_by_swell.py ${SPOTS:+--spots "$SPOTS"} \\\n'
            '            --out face_ratio_by_swell.json --pairs face_ratio_pairs.json.gz') in job
    assert "name: face-swell-${{ github.run_number }}" in job
    assert "git push" not in job and "upsert" not in job and "contents: write" not in job


def test_face_ratio_by_swell_selftest():
    import subprocess, sys
    done = subprocess.run([sys.executable, "scripts/face_ratio_by_swell.py", "--selftest"],
                          cwd=WORKFLOW.parents[2], capture_output=True, text=True)
    assert done.returncode == 0 and "ALL PASS" in done.stdout, done.stdout + done.stderr


def test_the_yardstick_job_only_reads():
    """The California yardstick's candidates (scripts/yardstick.py): forecasts, spots and
    buoy_observations SELECTs, IEM, api.weather.gov and CDIP reads; no input reaches the shell and
    nothing is written anywhere but the uploaded report."""
    job = _jobs()["yardstick"]
    assert _if(job) == "${{ inputs.mode == 'yardstick' }}"
    assert "permissions:\n      contents: read\n" in job
    assert "${{ inputs" not in job.split("run: |", 1)[1]
    assert "python3 scripts/yardstick.py --out yardstick.json --pairs yardstick_pairs.json.gz" in job
    assert "name: yardstick-${{ github.run_number }}" in job
    assert "git push" not in job and "upsert" not in job and "contents: write" not in job
    src = (WORKFLOW.parents[2] / "scripts" / "yardstick.py").read_text(encoding="utf-8")
    # Every database call is a SELECT: each client.table(...) is followed by .select(.
    calls = re.findall(r"\.table\(\"[a-z_]+\"\)\s*\.(\w+)\(", src)
    assert calls and set(calls) == {"select"}, calls


def test_yardstick_selftest():
    import subprocess, sys
    done = subprocess.run([sys.executable, "scripts/yardstick.py", "--selftest"],
                          cwd=WORKFLOW.parents[2], capture_output=True, text=True)
    assert done.returncode == 0 and "ALL PASS" in done.stdout, done.stdout + done.stderr
