# Run 92: star preview of the five Rincón, Puerto Rico best directions (#378, sw1-raycast mode star-preview)

- **Run:** sw1-raycast run 92 (Actions run 46439443588), branch `claude/rincon-pr` at `3abadca`, 2026-11-30 14:29–14:31Z. Passed. Spots files: ARCS = this branch (`3abadca`), BASELINE = `origin/claude/ca-wrap` (`f775e43`).
- **Artifact:** `star-preview-92`, zip sha256 `e37694e92cb5e4dc8465216f8c44d838870e3d4349bad13529e4fe55c676146f` (GitHub's digest).
- **Saved:** `star_preview.json` (the artifact's only file) and `run_log.txt` (the job log, timestamps cut); both are under 100 KB, so neither is gzipped (Stored gzipped since 2026-11-12 applies to files of 100 KB or more). The sha256 of every saved file is in `../CHECKSUMS.sha256`.
- **Compared:** the published window from 2026-11-30T14:29Z, 85,770 rows, on the WIRED rater (`wired_rescore`: calibration factor, wind cap, beach ceiling), which this run is the first to use for the window compare. Runs 85–88 used the bare rescore, which left out every hour a calibrated spot's factor moved (Leadbetter Beach: 0 of 117); 87 and 88 also ran in `validate` mode. They are superseded by runs 89–92.

## The gate

- 2,569 rows NOT reproduced, 132 within the stored values' rounding. **Expected:** the baseline is the PR below this one in the stack, whose own spots' published hours were rated on main's windows, so those spots' hours cannot reproduce against it. They are left out of this run's comparison; this PR's own spots reproduce on every hour (the table's Hours column).
- Window compare: 83,069 hours compared; 508 changed at 5 spots (508 up, 0 down). Facing: no spot's facing changed (`unchanged_spots_moved` empty).

## Per spot

Hours are every published hour the replay reproduced. W–NW is the rated swell's direction from 250 to 330°.

| Spot | Best | Hours | Up | Down | Biggest up | Biggest down | Hours losing more than 0.5 | W–NW hours (up / down) |
|---|---|---|---|---|---|---|---|---|
| Dogmans Rincon | 244 → 290 | 136 | 98 | 0 | +1 (1 → 2, 11-30 16Z, 333°) | — | 0 | 0 (0 / 0) |
| Indicators | 284 → 340 | 136 | 121 | 0 | +1 (1 → 2, 12-03 17Z, 27°) | — | 0 | 0 (0 / 0) |
| Maria's | 284 → 315 | 135 | 82 | 0 | +0.5 (1.5 → 2, 12-01 02Z, 333°) | — | 0 | 0 (0 / 0) |
| Rincon Domes | 284 → 0 | 135 | 106 | 0 | +1 (1 → 2, 12-03 14Z, 27°) | — | 0 | 0 (0 / 0) |
| Tres Palmas | 272 → 315 | 136 | 101 | 0 | +1 (1 → 2, 12-05 02Z, 5°) | — | 0 | 0 (0 / 0) |

## Hours losing more than 0.5 stars: 0

## Reading

- **508 hours up, none down.** The rated swells were N–NNE (5–27°) and NW–NNW (333°). Their direction scores were too low against the old WNW best (272–284) and are now near the new N–NW best.
- **Biggest moves:** +1 at each spot. For example, Rincon Domes and Indicators went 1 → 2 stars on a 27° swell (3 Dec), Tres Palmas 1 → 2 on 5° (5 Dec), and Dogman's 1 → 2 on 333° (30 Nov).
- **W–NW band (250–330°):** no hours. This week's swell at Rincón came from N–NNW.

**Verdict:** Safe to merge. Every changed hour went up, and none went down.

