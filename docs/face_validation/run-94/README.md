# Run 94: node preview of the two moved pins, with Cape Hatteras at ENE (#379, sw1-raycast mode node-preview)

- **Run:** sw1-raycast run 94 (Actions run 46531744671), branch `claude/pin-moves` at `3a1325c`, 2026-11-30 22:55Z, `baseline_ref` main (`7611475`, with #374 merged). The job succeeded and the gate passed.
- **Artifact:** `node-preview-94`, zip sha256 `972e910726b208995ca4e99b474212e5cca85426e88fc5c84259da0ff09f09f4` (GitHub's digest).
- **Stored gzipped since 2026-11-12** (the rule for every saved file): `node_preview.json`, `node_preview_hours.csv` and `run_log.txt` (the job log, timestamps cut) are kept as `.gz`; `gunzip -c` gives each file byte for byte. The sha256 of each is in `../CHECKSUMS.sha256`.
- **What changed since run 93:** Cape Hatteras Lighthouse's best direction is now ENE (67.5), a cited override. The cells and the references are unchanged.
- **Window:** the published forecasts from 2026-11-30T22:56Z, replayed from 2026-11-28T22:56Z for the buoys.
- **Cycles read:** mhx 2026112812 to 2026113012 (5 cycles); sju 2026112818 to 2026113012 (8 cycles).

## The gate

- **Result:** 364 hours (Cape Hatteras Lighthouse 182, Table Tops Aguadilla 182), with 0 input, 0 star and 0 face differences at the old nodes. 0 hours were filled from a neighbouring hour, and 0 were not replayed.
- **New nodes:** each is a wet cell and the cell `nwps.fetch` samples, in every cycle read (5 of 5 and 8 of 8).

## Per spot, old point -> new point

| Spot | Hours | Stars | Face, ft | Height, m | Buoy: node / buoy, within 20% |
|---|---|---|---|---|---|
| Cape Hatteras Lighthouse | 182 | 1.43 -> 1.20 (up 12, down 62) | 2.68 -> 2.98 | 0.79 -> 0.88 | 41120 (47 h, mean 1.49 m): 0.82 -> 0.74, 51% -> 34% |
| Table Tops Aguadilla | 182 | 1.88 -> 2.34 (up 159, down 0) | 3.26 -> 4.92 | 0.93 -> 1.40 | 41121 (48 h, mean 1.35 m): 0.73 -> 1.08, 25% -> 79% |

**Neighbours, published, on the same hours (face, ft):**
- **Cape Hatteras Lighthouse:** new cell 2.98 against North Buxton 2.50 and The Point Buxton 2.80.
- **Table Tops Aguadilla:** new cell 4.92 against Surfers Beach Aguadilla 3.90 and Shacks Beach 4.87.

## Reading

- **Table Tops Aguadilla:** as in run 93. It reads 1.08 of its buoy (79% of hours within 20%), with 159 hours up and none down. Its face matches Shacks Beach.
- **Cape Hatteras Lighthouse: the cell is kept** (decided 2026-11-30). It agrees with its neighbours, and NWPS reads about -0.6 ft at the North Carolina buoys on /accuracy, so the 0.74 of buoy 41120 is likely regional. A scan for a deeper cell is in the post-launch backlog.
- **Cape Hatteras Lighthouse's stars fall** (1.43 -> 1.20) although its face rises (2.68 -> 2.98 ft). That comes from the ENE best direction.
  - **The week's swell:** the whole-spectrum NWPS direction at the old point sat at 135–225° on 149 of the 182 hours.
  - **Where the losses fall:** 60 of the 62 down hours are on swell from 135–225°, 44 of them at 180–225°. Hours from 0–135° are almost unchanged: 3 up, 2 down, 28 the same.
  - **Against run 93, the same cell at best 100:** on the 170 hours both runs share, ENE moves 63 hours down (55 by 0.5, 5 by 1, 3 by 1.5) and 2 up.
  - **What it means:** this is the cost of following the guides' NE/E best at the north-side break, on a week of S–SSW swell. surfnerd notes that "a solid south or southeast swell sends the Third into heavy, sweeping rights", so south swell does work here, at a different peak.
