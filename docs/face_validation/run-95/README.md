# Run 95: star preview of the 14 California wrap spots, El Porto and Morro Rock softened (#377, sw1-raycast mode star-preview)

- **Run:** sw1-raycast run 95 (Actions run 46539947388), branch `claude/ca-wrap` at `1487b20`, 2026-11-30 23:49Z. Passed. Spots files: ARCS = this branch (`1487b20`), BASELINE = `origin/main` (`b6353c7`).
- **Artifact:** `star-preview-95`, zip sha256 `605a0129717606c0f076958b4e6832a3901615eee86c37b9988a773e01655213` (GitHub's digest).
- **Saved:** `star_preview.json` (the artifact's only file) and `run_log.txt` (the job log, timestamps cut); both are under 100 KB, so neither is gzipped (Stored gzipped since 2026-11-12 applies to files of 100 KB or more). The sha256 of every saved file is in `../CHECKSUMS.sha256`.
- **Compared:** the published window from 2026-11-30T23:49Z, 85,974 rows, on the WIRED rater (`wired_rescore`: calibration factor, wind cap, beach ceiling), as in runs 89–92. This run supersedes run 91 for #377: it follows the softening of El Porto (290 → 265) and Morro Rock (315 → 290).

## The gate

- 2,082 rows NOT reproduced, 108 within the stored values' rounding. **None are #377's.** The log's examples are all C Street Ventura, a #374 spot. These are most likely the hours of the spots #374 and #376 changed, published by pipeline runs from before those merges, so they cannot reproduce against today's main. Every one of #377's 14 spots reproduces on all 132–133 of its hours.
- Window compare: 83,784 hours compared; 633 changed at 13 spots (487 up, 146 down). Facing: no spot's facing changed (`unchanged_spots_moved` empty).

## Per spot

Hours are every published hour the replay reproduced. W–NW is the rated swell's direction from 250 to 330°.

| Spot | Best | Hours | Up | Down | Biggest up | Biggest down | Hours losing more than 0.5 | W–NW hours (up / down) |
|---|---|---|---|---|---|---|---|---|
| 38th Avenue | 220 (kept) | 133 | 0 | 6 | — | -0.5 (1.5 → 1, 12-05 02Z, 297° → 300°, another partition) | 0 | 106 (0 / 6) |
| Cowell's Beach Children's Surfing Area | 204 → 270 | 133 | 100 | 13 | +1 (2 → 3, 12-01 02Z, 279°) | -0.5 (2.5 → 2, 12-02 15Z, 224°) | 0 | 106 (100 / 0) |
| El Porto | 232 → 265 | 133 | 1 | 41 | +0.5 (3 → 3.5, 12-02 20Z, 269°) | -1 (3 → 2, 12-02 06Z, 187°) | 4 | 53 (1 / 3) |
| First Peak | 220 (kept) | 133 | 5 | 0 | +0.5 (1 → 1.5, 12-03 14Z, 300° → 293°, another partition) | — | 0 | 106 (5 / 0) |
| Mitchell's Cove | 216 → 290 | 133 | 103 | 21 | +1 (2.5 → 3.5, 12-01 03Z, 279°) | -1 (3 → 2, 12-02 13Z, 216°) | 12 | 106 (103 / 0) |
| Morro Rock | 248 → 290 | 133 | 40 | 4 | +0.5 (4 → 4.5, 12-01 03Z, 281°) | -1 (4.5 → 3.5, 12-02 23Z, 206°) | 1 | 124 (40 / 1) |
| Moss Landing | 256 → 290 | 133 | 26 | 7 | +0.5 (3.5 → 4, 12-01 03Z, 277°) | -0.5 (4.5 → 4, 12-02 20Z, 247°) | 0 | 118 (26 / 0) |
| Natural Bridges | 224 → 315 | 133 | 98 | 27 | +1 (2 → 3, 12-01 20Z, 294°) | -2 (3 → 1, 12-02 23Z, 201°) | 21 | 106 (98 / 0) |
| Pismo Beach Pier | 232 (kept) | 133 | 0 | 3 | — | -0.5 (2.5 → 2, 12-03 23Z, 204° → 298°, another partition) | 0 | 124 (0 / 3) |
| Pleasure Point | 224 (kept) | 132 | 6 | 0 | +0.5 (1 → 1.5, 12-03 14Z, 300° → 293°, another partition) | — | 0 | 105 (6 / 0) |
| Second Peak | 220 (kept) | 133 | 0 | 0 | — | — | 0 | 106 (0 / 0) |
| Sewer Peak | 224 (kept) | 132 | 6 | 0 | +0.5 (1 → 1.5, 12-03 14Z, 300° → 293°, another partition) | — | 0 | 105 (6 / 0) |
| Steamer Lane | 216 → 270 | 133 | 102 | 17 | +1 (1 → 2, 12-03 07Z, 293°) | -0.5 (2.5 → 2, 12-02 09Z, 220°) | 0 | 106 (102 / 0) |
| The Hook | 220 (kept) | 133 | 0 | 7 | — | -0.5 (1.5 → 1, 12-05 02Z, 297° → 300°, another partition) | 0 | 106 (0 / 7) |

## Hours losing more than 0.5 stars: 38

| Spot | Hour | Stars | Rated swell from |
|---|---|---|---|
| El Porto | 12-02 06Z | 3 → 2 | 187° |
| El Porto | 12-06 00Z | 3 → 2 | 190° |
| El Porto | 12-06 01Z | 3 → 2 | 190° |
| El Porto | 12-06 02Z | 3 → 2 | 190° |
| Mitchell's Cove | 12-02 13Z | 3 → 2 | 216° |
| Mitchell's Cove | 12-02 17Z | 3 → 2 | 216° |
| Mitchell's Cove | 12-02 18Z | 3 → 2 | 216° |
| Mitchell's Cove | 12-02 19Z | 3 → 2 | 216° |
| Mitchell's Cove | 12-03 00Z | 2.5 → 1.5 | 201° |
| Mitchell's Cove | 12-03 01Z | 2.5 → 1.5 | 201° |
| Mitchell's Cove | 12-04 08Z | 2 → 1 | 203° |
| Mitchell's Cove | 12-04 09Z | 2 → 1 | 203° |
| Mitchell's Cove | 12-04 10Z | 2 → 1 | 203° |
| Mitchell's Cove | 12-04 14Z | 2 → 1 | 198° |
| Mitchell's Cove | 12-04 15Z | 2 → 1 | 198° |
| Mitchell's Cove | 12-04 16Z | 2 → 1 | 198° |
| Morro Rock | 12-02 23Z | 4.5 → 3.5 | 206° |
| Natural Bridges | 12-02 08Z | 3 → 1.5 | 220° |
| Natural Bridges | 12-02 09Z | 2.5 → 1.5 | 220° |
| Natural Bridges | 12-02 10Z | 2.5 → 1.5 | 220° |
| Natural Bridges | 12-02 11Z | 3 → 1.5 | 216° |
| Natural Bridges | 12-02 12Z | 3 → 1.5 | 216° |
| Natural Bridges | 12-02 13Z | 3 → 1.5 | 216° |
| Natural Bridges | 12-02 14Z | 3 → 2 | 224° |
| Natural Bridges | 12-02 15Z | 3 → 2 | 224° |
| Natural Bridges | 12-02 16Z | 3 → 2 | 224° |
| Natural Bridges | 12-02 17Z | 3 → 1.5 | 216° |
| Natural Bridges | 12-02 18Z | 3 → 2 | 216° |
| Natural Bridges | 12-02 19Z | 3 → 1.5 | 216° |
| Natural Bridges | 12-02 23Z | 3 → 1 | 201° |
| Natural Bridges | 12-03 00Z | 3 → 1 | 201° |
| Natural Bridges | 12-03 01Z | 3 → 1 | 201° |
| Natural Bridges | 12-04 08Z | 2 → 1 | 203° |
| Natural Bridges | 12-04 09Z | 2 → 1 | 203° |
| Natural Bridges | 12-04 10Z | 2 → 1 | 203° |
| Natural Bridges | 12-04 14Z | 2 → 1 | 198° |
| Natural Bridges | 12-04 15Z | 2 → 1 | 198° |
| Natural Bridges | 12-04 16Z | 2 → 1 | 198° |

## Reading

- **El Porto (best 232 → 265):** 1 hour up, 41 down. Only 4 hours lose more than 0.5, each −1, on a 187–190° swell (2 Dec 06Z and 6 Dec 00–02Z).
  - **At 290 (run 91):** 4 up, 76 down, with 26 hours losing more than 0.5, by up to −1.5.
  - **Why it improved:** the softening halves the south-swell cost.
- **Morro Rock (248 → 290):** 40 up, 4 down. One hour loses more than 0.5: −1 on 206° (4.5 → 3.5, 2 Dec 23Z).
  - **At 315 (run 91):** 6 hours lost 1.5 to 2.
  - **Gains:** the W–NW hours go up 40 times.
- **Unchanged values, the same pattern as run 91:**
  - **Steamer Lane:** 102 up, 17 down, none losing more than 0.5.
  - **Cowell's:** 100 up, 13 down, none losing more than 0.5.
  - **Mitchell's Cove:** 103 up, 21 down. 12 hours lose 1 on 198–216° (2–4 Dec).
  - **Natural Bridges:** 98 up, 27 down. 21 hours lose 1 to 2 on 198–224°; the −2s are on 201°, 2 Dec 23Z – 3 Dec 01Z.
  - **Why Natural Bridges and Mitchell's lose:** both moved to NW / W–NW, which their guides give as best. surfnerd's workable range is "W - N" at Natural Bridges and "S - N" at Mitchell's, so SSW is at or past the edge of what the guides call workable.
- **Window-only spots** (Pleasure Point, Sewer, First, Second, 38th, The Hook, Pismo): at most ±0.5. 38th Avenue, The Hook and Pismo have 3 to 7 hours at −0.5, each where the wider window picks a NW partition over a 297–300° one (the Lovers Point effect).
- **W–NW band (250–330°):** 1,477 hours, 487 up and 20 down.

**Verdict:** Safe to merge. The softening works: El Porto's south-swell losses fall from 26 hours (up to −1.5) to 4 hours at −1, and Morro Rock's from six hours of −1.5 to −2 down to one hour at −1. Winter W–NW swell rates up across the 14 spots. The remaining big losses (Natural Bridges and Mitchell's Cove, on SSW swell) are at spots whose guides put the best at W–NW and say little or nothing for SSW.

