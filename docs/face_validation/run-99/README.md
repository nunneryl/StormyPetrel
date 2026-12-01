# Run 99: the NWPS cells around Popham Beach's sample point (#392, sw1-raycast mode nwps-cells)

- **Run:** sw1-raycast run 99 (Actions run 46745634642), branch `claude/popham-beach` at `433d078`, 2026-12-01 21:09Z. Passed.
  - Started from a PR comment: `/run nwps-cells spots=popham-beach,reid-state-park`.
- **Artifact:** `nwps-cells-99`, zip sha256 `558a31b37911945c5fa4f73b2a8aa9c6c50295790a6903b5f07e9d5d36e92c8a` (GitHub's digest).
- **Saved:**
  - `nwps_cells.json.gz` (the artifact's JSON) and `run_log.txt.gz` (the job log, timestamps cut).
  - Both are gzipped ("Stored gzipped since 2026-11-12" applies to files of 100 KB or more, and each is).
  - The sha256 of every saved file is in `../CHECKSUMS.sha256`.
- **What it reads:** the gyx CG1 grid around each spot's sample cell, a 7 × 7 block, in the 4 newest NOMADS cycles (2026-11-30 18Z to 2026-12-01 12Z), 145 hours each.

Popham Beach is not in the spots table yet (it is added by the first full run after #392 merges), so the archive comparisons have nothing for it and the run lists it under `errors` as "not in the spots table". The grid read uses the branch's roster, so its cells are read normally.

## The chosen cell, B: 43.70784, −69.76953

| Cycle | Wet hours | Hs mean / max (m) | Tp mean (s) | Next cell seaward (43.68529, −69.76953), Hs mean | B / seaward |
|---|---|---|---|---|---|
| gyx 2026-11-30 18Z | 145 of 145 | 0.740 / 1.815 | 6.50 | 0.803 | 0.922 |
| gyx 2026-12-01 00Z | 145 of 145 | 0.696 / 1.427 | 6.49 | 0.763 | 0.912 |
| gyx 2026-12-01 06Z | 145 of 145 | 0.667 / 1.152 | 6.52 | 0.729 | 0.915 |
| gyx 2026-12-01 12Z | 145 of 145 | 0.658 / 1.055 | 6.34 | 0.724 | 0.909 |

B passes the sample-point rule in all four cycles:
- wet every hour;
- at least 0.9 of the next cell seaward (0.909–0.922; 0.915 was measured on the two cycles used to choose it).

## The nearer cell, A: 43.73039, −69.76953 (rejected)

A is wet in every hour too, but reads only 0.855–0.872 of B. So beyond being under 10 m deep (about 8 m, ETOPO 2022), it fails the 0.9 test against the next cell seaward. This is the shoaling a too-shallow sample point would bring.

## Against Reid State Park (gyx cell 43.77549, −69.70859, 6 km east)

| Cycle | Popham Hs mean | Reid Hs mean | Popham / Reid |
|---|---|---|---|
| 2026-11-30 18Z | 0.740 | 0.682 | 1.09 |
| 2026-12-01 00Z | 0.696 | 0.658 | 1.06 |
| 2026-12-01 06Z | 0.667 | 0.631 | 1.06 |
| 2026-12-01 12Z | 0.658 | 0.622 | 1.06 |

The peak periods match within about 0.3 s. Popham reads 6–9% above Reid, which is consistent with its cell sitting further out in 23 m of water. Reid's depth was not measured here. Reid's own cell is 0.945–0.952 of its seaward neighbour.

## Reading

The sample point is sound: wet throughout, not shoaled, and in line with the established spot next door.
