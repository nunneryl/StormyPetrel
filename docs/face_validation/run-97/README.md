# Run 97: star preview of the open-ocean best for seven MOP-tier spots (#384, sw1-raycast mode star-preview)

- **Run:** sw1-raycast run 97 (Actions run 46550981901), branch `claude/mop-north-county` at `c087163`, 2026-12-01 01:08Z. Passed.
  - The first run started from a PR comment (`/run star-preview baseline=main`, #382).
- **Spots files:** ARCS = this branch (`c087163`), BASELINE = `origin/main` (`5d930f9`).
- **Artifact:** `star-preview-97`, zip sha256 `faa81b07837c44122d4c4f28d58f7b946a015c78d02d0a8fb8a65bd700edffb6` (GitHub's digest).
- **Saved:**
  - `star_preview.json` (the artifact's only file) and `run_log.txt` (the job log, timestamps cut).
  - Both are under 100 KB, so neither is gzipped ("Stored gzipped since 2026-11-12" applies to files of 100 KB or more).
  - The sha256 of every saved file is in `../CHECKSUMS.sha256`.
- **Compared:** the published window from 2026-12-01T01:09Z (84,682 rows), on the wired rater (`wired_rescore`), as in runs 89–96.

## What this run can and cannot show

**MOP hours: unchanged, and not in this window.**
- Each of the seven keeps its old value as `mop_optimal_swell_dir`, so its MOP-fed hours rate exactly as before (`test_mop_optimal.py`).
- The forward window has no MOP hours anyway (MOP is a nowcast).

**Forecast hours: what this run checks.** It covers the forecast-model (WW3) hours, which now use the guides' open-ocean best, and confirms nothing else moves.

## The gate

**None of the unreproduced rows are #384's.** 3,373 rows NOT reproduced and 110 within the stored values' rounding, with `gate_by_changed_spot` empty.
- **NWPS:** 3,339. These are hours of the spots #374–#379 changed, published before those merged (as in runs 95 and 96).
- **WW3:** 29 (3 in run 96). That is run 96's 26 changed hours at Mavericks, Ocean Beach SF and Lunada Bay, published before #381 merged, plus the 3 of before.

**Self-check:** 0 rows moved at spots whose facing, window and optimal are unchanged. No spot's facing changed.

## Per spot (WW3 hours)

| Spot | Best (open ocean) | Hours | Up | Down | Losing more than 0.5 | W–NW hours (up / down) |
|---|---|---|---|---|---|---|
| Cardiff Reef | 248 → 292.5 | 131 | 0 | 30 | 0 | 98 (0 / 24) |
| Del Mar Beach | 252 → 280 | 131 | 0 | 10 | 0 | 92 (0 / 5) |
| Leucadia | 244 → 270 | 131 | 0 | 6 | 0 | 87 (0 / 4) |
| Montara State Beach | 256 → 280 | 131 | 1 | 0 | 0 | 119 (1 / 0) |
| South Ocean Beach | 240 → 270 | 131 | 4 | 4 | 0 | 89 (4 / 3) |
| Swamis | 248 → 270 | 131 | 2 | 8 | 0 | 87 (2 / 8) |
| Torrey Pines State Beach | 256 → 280 | 131 | 0 | 7 | 0 | 92 (0 / 3) |

Totals: 72 changed hours, 7 up and 65 down. Every change is ±0.5, and no hour anywhere moves by more than 1.5.

## Why mostly down, even on W hours

**The mechanism.** The WW3 path rates the RMS of every swell partition weighted by its direction gain (`combine_ww3_partitions`: `combined_hs = sqrt(Σ hs² × gain)`). This week the San Diego spots carry a W–WNW groundswell together with a S–SW partition (about 200–210°).

**What the new best does.** Moving the best from about 250 to 270–292.5 has two effects:
- it raises the W partition's gain slightly (e.g. Swamis 12-03 05Z: 274°, gain 0.95 → 0.999);
- it lowers the S–SW partition's gain more, so the combined height falls and the hour drops half a star (that hour: 3.5 → 3).

**Cases:**
- **Cardiff Reef** moves the most (best 292.5, the furthest from SW). On 20 of its hours the dominant partition changes (logged as "another partition"; e.g. 12-02 02Z, 207° → 281°, 1.5 → 1).
- **Montara and South Ocean Beach**, with less SW energy this week, go up as often as down.

**Reading.** This is the intended effect: at spots the guides call best from W–WNW, SW energy counts for less. No hour loses more than half a star.
