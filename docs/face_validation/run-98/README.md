# Run 98: node-preview of Avila Beach's move into San Luis Obispo Bay (#386, sw1-raycast mode node-preview)

- **Run:** sw1-raycast run 98 (Actions run 46733432934), branch `claude/avila-node` at `df7cc66`, 2026-12-01 20:03Z. Passed.
  - Started by `/run node-preview spots=shell-beach-north,shell-beach,pismo-beach-pier` on #386.
  - The `/run` job dispatched the run, then failed looking it up before replying (a race: the new run was not yet visible). The fix is a separate PR.
- **Artifact:** `node-preview-98`, zip sha256 `3b9b57fb5c90ea5ab68a1b4b29484585077c08b06d95ddc7ce0426213d359998` (GitHub's digest).
- **Saved files:**
  - `node_preview.json.gz`: 170 KB raw, gzipped ("Stored gzipped since 2026-11-12" applies to files of 100 KB or more).
  - `node_preview_hours.csv`.
  - `run_log.txt`: the job log, timestamps cut.
  - The sha256 of every saved file is in `../CHECKSUMS.sha256`.

## The move

- **Avila Beach changes grid, mtr to lox:**
  - from mtr's cell at 35.13539, −120.7675 (5.6 km out, south of Point San Luis);
  - to lox's cell at buoy 46286, 35.16182, −120.7383 (1,758 m from the spot).
- **This is the first cross-grid move.** The old point was replayed on the mtr file of each cycle and the new point on the lox file (`replay_cycle(old_cycle=…)`, added in this PR).
- **New cell:** a wet cell, the cell `nwps.fetch` samples, 0.0 km from its centre (lox cycle 2026-12-01 00Z).

## The gate: PASS

- **Old points against the published window:** 124 hours, 0 input differences (hs, tp, dp, swell_hs), 0 star differences, 0 face differences, 0 filled from a neighbouring hour.
- **Not replayed:** none.

## Old point to new point (124 hours)

| | Old (mtr, outside the bay) | New (lox, at buoy 46286) |
|---|---|---|
| Mean NWPS Hs | 2.54 m | 0.76 m |
| Mean face | 9.80 ft | 2.94 ft |
| Mean surf height shown | 7.07 ft | 2.67 ft |
| Mean stars | 3.37 | 1.48 (2 up, 121 down, 1 same) |

The reference spots on the same hours, published (all calibrated against MOP):

| Spot | Stars | Face |
|---|---|---|
| Shell Beach (North) | 2.99 | 7.07 ft |
| Shell Beach | 3.43 | 7.05 ft |
| Pismo Beach Pier | 3.04 | 7.05 ft |

## Is the new point right?

The new point is the grid cell that contains buoy 46286, so its height is lox's forecast for the buoy.

**lox at that cell against what 46286 measured.** Six lox cycles were read on 2026-12-01: 30 Nov 06Z to 1 Dec 12Z, every hour that overlaps the buoy's realtime record.
- Over 138 hours the median ratio was **1.25** (p25 0.95, p75 1.39).
- By cycle it ranged from 0.78 to 1.39.

So the new point reads level with the buoy to a quarter high. The old point, on the same morning, read about 2× (2.42 m against 1.1–1.2 m).

**CDIP MOP agrees with the buoy and puts Avila level with it** (14 days: MOP at the buoy against the buoy, median 1.00; MOP at Avila minus the buoy, +0.00 m). MOP has the neighbours about 1.35× the buoy, so Avila is about 0.73 of them.
- **Expected surf height at Avila:** 0.73 × the neighbours' calibrated height (about 4.3 ft this week) ≈ 3.1 ft.
- **The new point shows 2.67 ft** (−14%).
- **The old point showed 7.07 ft** (+2.3×).

**Stars.** Avila drops to 1.5 against its neighbours' 3–3.4. That follows its smaller, sheltered surf.

**Face factor.** Avila's factor (1.2515, measured 6 Oct at the old in-bay mtr point) stays suspended (`moved_on` 2026-12-01). It is re-measured in the 7–11 Dec pass.
