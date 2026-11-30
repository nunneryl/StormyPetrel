# Run 90: star preview of the five best-inside-window fixes (#376, sw1-raycast mode star-preview)

- **Run:** sw1-raycast run 90 (Actions run 46437285405), branch `claude/best-inside-window` at `bfacbd9`, 2026-11-30 14:17–14:18Z. Passed. Spots files: ARCS = this branch (`bfacbd9`), BASELINE = `origin/claude/rincon-window` (`db408d4`).
- **Artifact:** `star-preview-90`, zip sha256 `cd0a6d465c4f7e5a0c4a7c04c31c0eba4f911fcc1585ee5572a60421fc9f127b` (GitHub's digest).
- **Saved:** `star_preview.json` (the artifact's only file) and `run_log.txt` (the job log, timestamps cut); both are under 100 KB, so neither is gzipped (Stored gzipped since 2026-11-12 applies to files of 100 KB or more). The sha256 of every saved file is in `../CHECKSUMS.sha256`.
- **Compared:** the published window from 2026-11-30T14:17Z, 85,770 rows, on the WIRED rater (`wired_rescore`: calibration factor, wind cap, beach ceiling), which this run is the first to use for the window compare. Runs 85–88 used the bare rescore, which left out every hour a calibrated spot's factor moved (Leadbetter Beach: 0 of 117); 87 and 88 also ran in `validate` mode. They are superseded by runs 89–92.

## The gate

- 1,740 rows NOT reproduced, 128 within the stored values' rounding. **Expected:** the baseline is the PR below this one in the stack, whose own spots' published hours were rated on main's windows, so those spots' hours cannot reproduce against it. They are left out of this run's comparison; this PR's own spots reproduce on every hour (the table's Hours column).
- Window compare: 83,902 hours compared; 208 changed at 5 spots (99 up, 109 down). Facing: no spot's facing changed (`unchanged_spots_moved` empty).

## Per spot

Hours are every published hour the replay reproduced. W–NW is the rated swell's direction from 250 to 330°.

| Spot | Best | Hours | Up | Down | Biggest up | Biggest down | Hours losing more than 0.5 | W–NW hours (up / down) |
|---|---|---|---|---|---|---|---|---|
| Big Beach Makena | 264 → 200 | 135 | 55 | 40 | +1.5 (2 → 3.5, 12-01 17Z, 357° → 188°, another partition) | -1.5 (3 → 1.5, 11-30 21Z, 345°) | 7 | 11 (0 / 3) |
| Flemings Beach | 344 → 350 | 136 | 3 | 19 | +0.5 (2.5 → 3, 11-30 20Z, 63°) | -0.5 (2.5 → 2, 12-02 01Z, 248°) | 0 | 0 (0 / 0) |
| South Beach Miami | 80 → 45 | 130 | 0 | 7 | — | -1 (1 → 0, 11-30 22Z, 138°) | 7 | 0 (0 / 0) |
| Third Beach Newport | 176 → 140 | 130 | 2 | 31 | +0.5 (1.5 → 2, 11-30 15Z, 107°) | -0.5 (2 → 1.5, 11-30 20Z, 198°) | 0 | 0 (0 / 0) |
| Thousand Peaks Maui | 200 → 225 | 135 | 39 | 12 | +0.5 (1.5 → 2, 12-03 14Z, 244°) | -0.5 (2.5 → 2, 12-01 07Z, 187°) | 0 | 0 (0 / 0) |

## Hours losing more than 0.5 stars: 14

| Spot | Hour | Stars | Rated swell from |
|---|---|---|---|
| Big Beach Makena | 11-30 20Z | 2.5 → 1.5 | 345° |
| Big Beach Makena | 11-30 21Z | 3 → 1.5 | 345° |
| Big Beach Makena | 11-30 22Z | 3 → 1.5 | 345° |
| Big Beach Makena | 12-04 14Z | 2 → 1 | 356° |
| Big Beach Makena | 12-04 15Z | 2 → 1 | 356° |
| Big Beach Makena | 12-04 16Z | 2 → 1 | 356° |
| Big Beach Makena | 12-05 23Z | 3.5 → 2.5 | 277° |
| South Beach Miami | 11-30 22Z | 1 → 0 | 138° |
| South Beach Miami | 11-30 23Z | 1 → 0 | 138° |
| South Beach Miami | 12-01 00Z | 1 → 0 | 138° |
| South Beach Miami | 12-01 01Z | 1 → 0 | 138° |
| South Beach Miami | 12-01 02Z | 1 → 0 | 136° |
| South Beach Miami | 12-01 03Z | 1 → 0 | 136° |
| South Beach Miami | 12-01 04Z | 1 → 0 | 136° |

## Reading

- **Big Beach Makena** (best 264 → 200): 55 hours up, 40 down. All 7 hours that lost more than 0.5 stars were rated on a 345–356° swell (30 Nov 20–22Z, 4 Dec 14–16Z), plus one hour on a 277° swell.
  - **The north-swell hours were wrong before.** A north swell can't reach this south-west-facing beach: Maui's own coast lies between. Under the old best (264), a 345° swell sat 81° off and scored up to 3 stars. Now it sits 145° off.
  - **The gains** are mostly on a SSW partition the new best now picks (+1.5 on 188°, 1 Dec 17Z).
- **South Beach Miami** (80 → 45): 7 hours went from 1 star to 0, all on a 136–138° swell (30 Nov 22Z – 1 Dec 04Z). That direction is inside the Bahamas gap that the hold keeps closed. The new best agrees with the guides' NNE–NE.
- **Flemings Beach** (344 → 350): 3 up, 19 down, all −0.5.
- **Third Beach Newport** (176 → 140): 2 up, 31 down, all −0.5, on S–SSW swells (198°). The guides put its best at SE.
- **Thousand Peaks Maui** (200 → 225): 39 up, 12 down, all ±0.5. It now reaches full gain on its best direction instead of the 0.40 rung.
- **W–NW band:** not relevant to these spots (11 hours, all at Makena).

**Verdict:** Safe to merge. Most of the 14 hours that lose more than 0.5 stars are hours the old best direction over-rated: a north swell at a beach Maui blocks, and a south-east swell from inside the Bahamas gap. The one exception is a single Makena hour on a 277° swell (−1). Every other change is ±0.5.

