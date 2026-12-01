# Run 96: star preview of the MOP-frame split for Mavericks, Ocean Beach SF and Lunada Bay (#381, sw1-raycast mode star-preview)

- **Run:** sw1-raycast run 96 (Actions run 46546211076), branch `claude/mop-optimal` at `6708eef`, 2026-12-01 00:33Z. Passed.
- **Spots files:** ARCS = this branch (`6708eef`), BASELINE = `origin/main` (`1e6fbcb`).
- **Artifact:** `star-preview-96`, zip sha256 `c993479b056269c07219e4cda3aba88704db9d49bc00f2ef83fd4b7342f30b93` (GitHub's digest).
- **Saved:** `star_preview.json` (the artifact's only file) and `run_log.txt` (the job log, timestamps cut). Both are under 100 KB, so neither is gzipped ("Stored gzipped since 2026-11-12" applies to files of 100 KB or more). The sha256 of every saved file is in `../CHECKSUMS.sha256`.
- **Compared:** the published window from 2026-12-01T00:34Z (85,328 rows), on the wired rater (`wired_rescore`), as in runs 89–95.

## What this run can and cannot show

**The forward window has no MOP hours.** MOP is a nowcast, so it only ever feeds past and current hours. The forward window holds 0 `cdip_mop` rows, only NWPS (75,056 reproduced) and WW3 (6,907 reproduced). For the MOP-tier spots, the forecast days are rated on the WW3 path.

**So this run checks:**
- the open-ocean `optimal_swell_dir` (Mavericks 300, Ocean Beach 270, Lunada 280) on every WW3 hour of the three spots;
- that nothing else moves.

**It cannot check** the new `mop_optimal_swell_dir` (254, 264, 245), because only MOP hours read it. That side is covered by:
- the replay of last winter's MOP hours in the PR: Mavericks 73 up / 28 down, Ocean Beach 417 / 235, Lunada 1 / 3, with none losing more than 0.5;
- `test_mop_optimal.py`, which shows the MOP path reads the new field and every other path ignores it.

## The gate

**Result:** 3,371 rows NOT reproduced, and 110 within the stored values' rounding. **None are #381's**: `gate_by_changed_spot` is empty, and each of the three spots reproduces on 131–132 of its hours.

**Where the misses come from.** The log's examples are 38th Avenue (#377) and C Street Ventura (#374). These are hours published by pipeline runs from before #374–#379 merged, so they cannot reproduce against today's main. This is the same pattern as run 95 (2,082 then). The count grew because more of the window was published before #377 merged.

**Self-check:** 0 rows moved at spots whose facing, window and optimal are unchanged. No spot's facing changed.

## Per spot (WW3 hours)

| Spot | Best (open ocean) | Hours | Up | Down | Losing more than 0.5 | W–NW hours (up / down) |
|---|---|---|---|---|---|---|
| Mavericks, California | 244 → 300 | 131 | 5 | 1 | 0 | 119 (5 / 1) |
| Ocean Beach SF | 240 → 270 | 132 | 6 | 4 | 0 | 90 (6 / 3) |
| Lunada Bay | 244 → 280 | 132 | 1 | 9 | 0 | 99 (1 / 6) |

Every change is ±0.5, and no hour anywhere moves by more than 1.5.

### Mavericks
- **Biggest up:** 12-02 01Z, 289°, 3.5 → 4. A WNW swell now sits 11° off the best instead of 45°.
- **The one down:** 12-01 05Z, 267.5°, 4.5 → 4. Gain 0.958 → 0.922, because 267.5 is 32.5° off 300 against 23.5° off 244.

### Ocean Beach SF
- **Biggest up:** 12-02 00Z, 288°, 3.5 → 4.
- **Down:** for example 12-01 04Z, 266°, 4 → 3.5. The direction gain went up there (0.948 → 0.999), yet the stars fell. Ocean Beach is a sand beach break, so the beach-break closeout ceiling reads the effective face. A higher gain makes a bigger effective face, which crosses the ceiling on this big-swell hour. This is the ceiling working as designed, not the direction.

## Lunada Bay, on its own

**The result:** 1 hour up, 9 down, all ±0.5.
- **Biggest down:** 12-01 22Z, 246°, 1.5 → 1. Gain 1.0 → 0.915.
- **Biggest up:** 12-04 22Z, 276°, 1 → 1.5.

**Why it goes down.** The week's WW3 direction at Lunada sits around 246° (SW). That is where the stored 244 put full gain. Moving the open-ocean best to 280 (the guides' W–WNW) lowers those SW hours slightly and raises the W hours.

**The buoy caveat for its MOP value.** Its MOP-frame best depends on the buoy:
- **46221 (Santa Monica Bay):** bend −20°, 573 h. The guides' 281 arrives at MOP as 245.
- **46219 (San Nicolas Island, further offshore):** bend −52°, 2,302 h. The same 281 arrives as 239.

245 follows the nearer buoy and stays close to the stored 244. The buoy choice barely matters: replaying last winter's 2,905 MOP hours at 239 instead of 245 moves 40 of them by half a star (27 up, 13 down) and none by more.
