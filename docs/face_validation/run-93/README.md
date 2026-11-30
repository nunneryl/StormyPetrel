# Run 93: node preview of the two moved pins (#379, sw1-raycast mode node-preview)

- **Run:** sw1-raycast run 93 (Actions run 46440247472), branch `claude/pin-moves` at `e91e6e3`, 2026-11-30 14:33–14:37Z, `baseline_ref` main. The job succeeded and the gate passed.
- **Artifact:** `node-preview-93`, zip sha256 `e4aa29d5d5eab11e769f594326acc8f91de91279352dfbc3d51d2934b7e05b19` (GitHub's digest).
- **Stored gzipped since 2026-11-12** (the rule for every saved file): `node_preview.json`, `node_preview_hours.csv` and `run_log.txt` (the job log, timestamps cut) are kept as `.gz`; `gunzip -c` gives each file byte for byte. The sha256 of each is in `../CHECKSUMS.sha256`.
- **Window:** the published forecasts from 2026-11-30T14:34Z, replayed from 2026-11-28T14:34Z because buoys were named.
- **Cycles read:** mhx 2026112812, 2026112900, 2026112912, 2026113000; sju every 6 h from 2026112812 to 2026113006 (8 cycles). NOMADS sizes matched the files read in every case.
- **References:** `north-buxton, the-point-buxton, cape-hatteras-lighthouse=41120, surfers-beach-aguadilla, shacks-beach, table-tops-aguadilla=41121`.
- **Superseded for Cape Hatteras Lighthouse's stars.** After this run, the spot's best direction was set to ENE (67.5), and the new node's stars depend on it. The gate, the cells and the heights below do not depend on it. Run 94 repeats the preview with the override.

## The gate

- **Result:** 362 hours (Cape Hatteras Lighthouse 178, Table Tops Aguadilla 184), with 0 input, 0 star and 0 face differences at the old nodes. 0 hours were filled from a neighbouring hour, and 0 were not replayed.
- **New nodes:** each is a wet cell and the cell `nwps.fetch` samples, in every cycle read: 4 of 4 for mhx and 8 of 8 for sju. Each lies within 0.01 km of its cell centre.

## Per spot, old point -> new point

| Spot | Hours | Stars | Face, ft | Height, m | Buoy: node / buoy, within 20% |
|---|---|---|---|---|---|
| Cape Hatteras Lighthouse | 178 | 1.48 -> 1.44 (up 36, down 46) | 2.84 -> 2.97 | 0.83 -> 0.87 | 41120 (47 h, mean 1.43 m): 0.79 -> 0.70, 43% -> 28% |
| Table Tops Aguadilla | 184 | 1.88 -> 2.35 (up 167, down 0) | 3.19 -> 4.85 | 0.91 -> 1.39 | 41121 (48 h, mean 1.34 m): 0.73 -> 1.08, 25% -> 79% |

**Neighbours, published, on the same hours (face, ft):**
- **Cape Hatteras Lighthouse:** new cell 2.97 against North Buxton 2.45 and The Point Buxton 2.82.
- **Table Tops Aguadilla:** new cell 4.85 against Surfers Beach Aguadilla 3.86 and Shacks Beach 4.81.

**Surf height shown:**
- **Cape Hatteras Lighthouse:** 2.57 -> 2.70 ft. From the new cell's depth (13.0 m) it would be 2.72 ft, 1.009 of the 10 m figure.
- **Table Tops Aguadilla:** 2.92 -> 4.12 ft. From 35.0 m it would also be 4.12 ft, 1.002 of the 10 m figure.

## Reading

- **Table Tops Aguadilla passes the buoy-first bar of run 83.** It reads 1.08 of buoy 41121, and 79% of hours fall within 20%. Its face matches Shacks Beach, the nearest north-facing neighbour. The old point was the run-82 cell chosen for the west-coast pin.
- **Cape Hatteras Lighthouse's new cell reads 0.70 of buoy 41120.** That is below run 83's bar (0.83 to 1.06), and the old point read 0.79.
  - **The buoy is offshore:** 41120 lies about 21 km from the pin. The 13 m cell, 2.5 km off the north-side beach, reads in line with the unmoved neighbours: 1.05 of The Point Buxton's face and 1.21 of North Buxton's.
  - **The old point** was on the wrong side of Cape Point for this break: south of the Point, 4.35 km from the moved pin.
  - **Next step if wanted:** a further scan for a deeper cell. The depth lookups were rate-limited by ERDDAP on 2026-11-30.
