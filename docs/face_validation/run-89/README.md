# Run 89: star preview of Rincon and the 17 Santa Barbara Channel and Ventura windows (#374, sw1-raycast mode star-preview)

- **Run:** sw1-raycast run 89 (Actions run 46436284816), branch `claude/rincon-window` at `db408d4`, 2026-11-30 14:11–14:13Z. Passed. Spots files: ARCS = this branch (`db408d4`), BASELINE = `origin/main` (`0dc5fb1`).
- **Artifact:** `star-preview-89`, zip sha256 `1c9a452b2525ee947108580620036767617d9ce0f72cf73c762dbccf9ae23248` (GitHub's digest).
- **Saved:** `star_preview.json` (the artifact's only file) and `run_log.txt` (the job log, timestamps cut); both are under 100 KB, so neither is gzipped (Stored gzipped since 2026-11-12 applies to files of 100 KB or more). The sha256 of every saved file is in `../CHECKSUMS.sha256`.
- **Compared:** the published window from 2026-11-30T14:12Z, 85,770 rows, on the WIRED rater (`wired_rescore`: calibration factor, wind cap, beach ceiling), which this run is the first to use for the window compare. Runs 85–88 used the bare rescore, which left out every hour a calibrated spot's factor moved (Leadbetter Beach: 0 of 117); 87 and 88 also ran in `validate` mode. They are superseded by runs 89–92.

## The gate

- 0 rows NOT reproduced; 124 within the stored values' rounding; the stored wind_mult reproduced on every row.
- Window compare: 85,646 hours compared; 1,745 changed at 18 spots (1,609 up, 136 down). Facing: no spot's facing changed (`unchanged_spots_moved` empty).

## Per spot

Hours are every published hour the replay reproduced. W–NW is the rated swell's direction from 250 to 330°.

| Spot | Best | Hours | Up | Down | Biggest up | Biggest down | Hours losing more than 0.5 | W–NW hours (up / down) |
|---|---|---|---|---|---|---|---|---|
| C Street Ventura | 212 → 275 | 136 | 57 | 15 | +0.5 (2 → 2.5, 11-30 15Z, 260°) | -1 (2.5 → 1.5, 12-02 05Z, 176°) | 3 | 106 (57 / 2) |
| Campus Point UCSB | 196 → 265 | 134 | 54 | 5 | +1 (1 → 2, 12-01 20Z, 274°) | -0.5 (1.5 → 1, 12-02 03Z, 219°) | 0 | 108 (54 / 0) |
| Carpinteria State Beach | 184 → 265 | 136 | 120 | 6 | +1 (1.5 → 2.5, 11-30 17Z, 264°) | -1.5 (3 → 1.5, 12-02 05Z, 170°) | 3 | 124 (120 / 0) |
| Devereux | 216 → 265 | 136 | 81 | 16 | +0.5 (2 → 2.5, 11-30 22Z, 265°) | -0.5 (2.5 → 2, 12-02 14Z, 221°) | 0 | 109 (81 / 0) |
| El Capitan State Beach | 204 → 270 | 136 | 113 | 3 | +1 (2 → 3, 12-01 09Z, 283°) | -0.5 (3 → 2.5, 12-02 23Z, 211°) | 0 | 127 (112 / 0) |
| Hammonds | 172 → 265 | 136 | 114 | 2 | +1.5 (1 → 2.5, 12-02 08Z, 284°) | -0.5 (2 → 1.5, 12-05 06Z, 216°) | 0 | 109 (109 / 0) |
| Leadbetter Beach | 204 → 265 | 136 | 86 | 16 | +1 (1 → 2, 12-02 08Z, 284°) | -0.5 (2 → 1.5, 12-02 03Z, 219°) | 0 | 109 (86 / 0) |
| Mesa Lane | 208 → 250 | 136 | 88 | 6 | +1 (2 → 3, 12-02 05Z, 281°) | -0.5 (3 → 2.5, 12-02 14Z, 221°) | 0 | 109 (88 / 0) |
| Miramar | 172 → 260 | 135 | 114 | 3 | +1.5 (1 → 2.5, 12-02 08Z, 284°) | -0.5 (2 → 1.5, 12-02 05Z, 172°) | 0 | 105 (105 / 0) |
| Mondos | 204 → 270 | 136 | 81 | 7 | +1 (2.5 → 3.5, 12-01 20Z, 266°) | -1 (2.5 → 1.5, 12-02 05Z, 176°) | 3 | 106 (81 / 0) |
| Mussel Shoals | 196 → 280 | 136 | 94 | 7 | +1 (2 → 3, 12-01 21Z, 266°) | -1 (2.5 → 1.5, 12-02 05Z, 176°) | 2 | 106 (92 / 0) |
| Pitas Point | 204 → 280 | 136 | 79 | 12 | +1 (2.5 → 3.5, 12-01 22Z, 266°) | -1 (2.5 → 1.5, 12-02 05Z, 176°) | 3 | 106 (76 / 0) |
| Port Hueneme | 208 → 280 | 135 | 55 | 11 | +0.5 (2 → 2.5, 11-30 16Z, 260°) | -1 (2.5 → 1.5, 12-02 05Z, 176°) | 3 | 105 (55 / 0) |
| Refugio State Beach | 200 → 260 | 135 | 126 | 3 | +1 (1.5 → 2.5, 12-01 06Z, 279°) | -0.5 (3 → 2.5, 12-02 23Z, 211°) | 0 | 126 (121 / 0) |
| Rincon | 192 → 275 | 136 | 102 | 5 | +1 (2 → 3, 12-01 05Z, 262°) | -1 (2.5 → 1.5, 12-02 05Z, 176°) | 2 | 106 (99 / 0) |
| Sandspit | 164 → 265 | 136 | 111 | 0 | +2 (1 → 3, 12-01 12Z, 276°) | — | 0 | 109 (105 / 0) |
| Silver Strand | 204 → 280 | 135 | 78 | 5 | +0.5 (2 → 2.5, 11-30 15Z, 260°) | -1 (2.5 → 1.5, 12-02 05Z, 176°) | 2 | 105 (78 / 0) |
| Ventura Point | 212 → 275 | 136 | 56 | 14 | +1 (2.5 → 3.5, 12-02 02Z, 172° → 266°, another partition) | -1 (2.5 → 1.5, 12-02 05Z, 176°) | 3 | 106 (56 / 0) |

## Hours losing more than 0.5 stars: 24

| Spot | Hour | Stars | Rated swell from |
|---|---|---|---|
| C Street Ventura | 12-02 05Z | 2.5 → 1.5 | 176° |
| C Street Ventura | 12-02 06Z | 3 → 2 | 176° |
| C Street Ventura | 12-02 07Z | 2.5 → 1.5 | 176° |
| Carpinteria State Beach | 12-02 05Z | 3 → 1.5 | 170° |
| Carpinteria State Beach | 12-02 06Z | 2.5 → 1.5 | 170° |
| Carpinteria State Beach | 12-02 07Z | 2.5 → 1.5 | 170° |
| Mondos | 12-02 05Z | 2.5 → 1.5 | 176° |
| Mondos | 12-02 06Z | 2.5 → 1.5 | 176° |
| Mondos | 12-02 07Z | 2.5 → 1.5 | 176° |
| Mussel Shoals | 12-02 05Z | 2.5 → 1.5 | 176° |
| Mussel Shoals | 12-02 06Z | 2.5 → 1.5 | 176° |
| Pitas Point | 12-02 05Z | 2.5 → 1.5 | 176° |
| Pitas Point | 12-02 06Z | 2.5 → 1.5 | 176° |
| Pitas Point | 12-02 07Z | 2.5 → 1.5 | 176° |
| Port Hueneme | 12-02 05Z | 2.5 → 1.5 | 176° |
| Port Hueneme | 12-02 06Z | 2.5 → 1.5 | 176° |
| Port Hueneme | 12-02 07Z | 2.5 → 1.5 | 176° |
| Rincon | 12-02 05Z | 2.5 → 1.5 | 176° |
| Rincon | 12-02 07Z | 2.5 → 1.5 | 176° |
| Silver Strand | 12-02 05Z | 2.5 → 1.5 | 176° |
| Silver Strand | 12-02 06Z | 2.5 → 1.5 | 176° |
| Ventura Point | 12-02 05Z | 2.5 → 1.5 | 176° |
| Ventura Point | 12-02 06Z | 2.5 → 1.5 | 176° |
| Ventura Point | 12-02 07Z | 3 → 2 | 176° |

## Reading

- **Winter swell was in the window.** On 1,981 of the 2,442 hours (81%), the swell rated came from W–NW (250–330°). Those hours moved up 1,575 times and down twice. The largest moves:
  - **Sandspit:** +2 (1 → 3 stars) on a 276° swell, 1 Dec 12Z.
  - **Hammonds and Miramar:** +1.5 on 284°, 2 Dec 08Z.
  - **The rest:** up to +1, on 260–284° through 30 Nov – 3 Dec.
- **Rincon:** 106 W–NW hours, 99 up and none down; +1 at most (2 → 3 on 262°, 1 Dec 05Z).
- **All 24 hours losing more than 0.5 stars fall on one swell.** It came from the south, 170–176°, on 2 Dec 05–07Z, and hit nine spots: C Street, Carpinteria, Mondos, Mussel Shoals, Pitas Point, Port Hueneme, Rincon, Silver Strand and Ventura Point. Each lost 1 star, except Carpinteria's 05Z hour, which lost 1.5 (3 → 1.5).
  - **Why:** the best direction moved from 184–212 to 265–280°, so a 176° swell now sits about 100° off it. Its direction score drops from about 0.9 to about 0.42.
  - **What the guides say:** they list S as workable at these spots (surfnerd "S - NW") but put the best at W–WNW in winter. Port Hueneme and Silver Strand do take summer south swell.
  - **What it means:** one best direction can't score both seasons fully. This is the cost of following the guides' winter best, and it lands on south swells.
- **The other 112 down hours lost 0.5 stars each.** Most were on 211–229° swells; at El Capitan, Refugio, Devereux, Campus Point, Leadbetter and Mesa Lane, those were the only losses.

**Verdict:** Safe to merge, on one condition. Winter W–NW swell rates up across the channel and never down. The cost is one star on south swells at the Ventura end (2 Dec 05–07Z here). That trade comes with following the guides' winter best direction.

