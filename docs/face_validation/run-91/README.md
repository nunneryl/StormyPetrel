# Run 91: star preview of the 14 California wrap spots (#377, sw1-raycast mode star-preview)

- **Run:** sw1-raycast run 91 (Actions run 46438208800), branch `claude/ca-wrap` at `f775e43`, 2026-11-30 14:22–14:24Z. Passed. Spots files: ARCS = this branch (`f775e43`), BASELINE = `origin/claude/best-inside-window` (`bfacbd9`).
- **Artifact:** `star-preview-91`, zip sha256 `21d46413c09fd614018f11e97d6061fb09e21180b7a0e0c165e4d26aa3a8a7a0` (GitHub's digest).
- **Saved:** `star_preview.json` (the artifact's only file) and `run_log.txt` (the job log, timestamps cut); both are under 100 KB, so neither is gzipped (Stored gzipped since 2026-11-12 applies to files of 100 KB or more). The sha256 of every saved file is in `../CHECKSUMS.sha256`.
- **Compared:** the published window from 2026-11-30T14:23Z, 85,770 rows, on the WIRED rater (`wired_rescore`: calibration factor, wind cap, beach ceiling), which this run is the first to use for the window compare. Runs 85–88 used the bare rescore, which left out every hour a calibrated spot's factor moved (Leadbetter Beach: 0 of 117); 87 and 88 also ran in `validate` mode. They are superseded by runs 89–92.

## The gate

- 1,948 rows NOT reproduced, 127 within the stored values' rounding. **Expected:** the baseline is the PR below this one in the stack, whose own spots' published hours were rated on main's windows, so those spots' hours cannot reproduce against it. They are left out of this run's comparison; this PR's own spots reproduce on every hour (the table's Hours column).
- Window compare: 83,695 hours compared; 626 changed at 9 spots (440 up, 186 down). Facing: no spot's facing changed (`unchanged_spots_moved` empty).

## Per spot

Hours are every published hour the replay reproduced. W–NW is the rated swell's direction from 250 to 330°.

| Spot | Best | Hours | Up | Down | Biggest up | Biggest down | Hours losing more than 0.5 | W–NW hours (up / down) |
|---|---|---|---|---|---|---|---|---|
| 38th Avenue | 220 (kept) | 129 | 0 | 12 | — | -0.5 (1.5 → 1, 12-03 08Z, 249° → 300°, another partition) | 0 | 111 (0 / 12) |
| Cowell's Beach Children's Surfing Area | 204 → 270 | 130 | 99 | 12 | +1 (2 → 3, 12-01 01Z, 276°) | -0.5 (2.5 → 2, 12-01 23Z, 225° → 296°, another partition) | 0 | 112 (99 / 2) |
| El Porto | 232 → 290 | 136 | 4 | 76 | +1 (2.5 → 3.5, 12-03 02Z, 246° → 271°, another partition) | -1.5 (3 → 1.5, 12-02 01Z, 188°) | 26 | 61 (4 / 10) |
| First Peak | 220 (kept) | 129 | 0 | 0 | — | — | 0 | 111 (0 / 0) |
| Mitchell's Cove | 216 → 290 | 130 | 95 | 18 | +1 (2.5 → 3.5, 12-01 05Z, 280°) | -1 (3 → 2, 12-02 20Z, 218°) | 4 | 112 (95 / 0) |
| Morro Rock | 248 → 315 | 130 | 26 | 15 | +0.5 (4 → 4.5, 12-01 05Z, 284°) | -2 (4.5 → 2.5, 12-03 00Z, 207°) | 6 | 121 (26 / 7) |
| Moss Landing | 256 → 290 | 130 | 33 | 4 | +0.5 (4 → 4.5, 12-01 05Z, 278°) | -0.5 (3 → 2.5, 11-30 17Z, 266°) | 0 | 124 (33 / 2) |
| Natural Bridges | 224 → 315 | 130 | 95 | 24 | +1 (1.5 → 2.5, 12-03 08Z, 300°) | -2 (3 → 1, 12-03 00Z, 200°) | 14 | 112 (95 / 6) |
| Pismo Beach Pier | 232 (kept) | 136 | 0 | 0 | — | — | 0 | 127 (0 / 0) |
| Pleasure Point | 224 (kept) | 130 | 0 | 0 | — | — | 0 | 112 (0 / 0) |
| Second Peak | 220 (kept) | 129 | 0 | 0 | — | — | 0 | 111 (0 / 0) |
| Sewer Peak | 224 (kept) | 130 | 0 | 0 | — | — | 0 | 112 (0 / 0) |
| Steamer Lane | 216 → 270 | 130 | 88 | 13 | +1 (1.5 → 2.5, 12-01 18Z, 292°) | -0.5 (2.5 → 2, 12-02 14Z, 216°) | 0 | 112 (88 / 1) |
| The Hook | 220 (kept) | 129 | 0 | 12 | — | -0.5 (1.5 → 1, 12-03 08Z, 249° → 300°, another partition) | 0 | 111 (0 / 12) |

## Hours losing more than 0.5 stars: 50

| Spot | Hour | Stars | Rated swell from |
|---|---|---|---|
| El Porto | 12-01 23Z | 2.5 → 1.5 | 188° |
| El Porto | 12-02 00Z | 3 → 2 | 188° |
| El Porto | 12-02 01Z | 3 → 1.5 | 188° |
| El Porto | 12-02 02Z | 2.5 → 1.5 | 191° |
| El Porto | 12-02 03Z | 2.5 → 1.5 | 191° |
| El Porto | 12-02 04Z | 2.5 → 1.5 | 191° |
| El Porto | 12-02 05Z | 2.5 → 1.5 | 183° |
| El Porto | 12-02 06Z | 2.5 → 1.5 | 183° |
| El Porto | 12-02 07Z | 2.5 → 1.5 | 183° |
| El Porto | 12-02 10Z | 2.5 → 1.5 | 191° |
| El Porto | 12-02 11Z | 2.5 → 1.5 | 197° |
| El Porto | 12-02 12Z | 2.5 → 1.5 | 197° |
| El Porto | 12-02 13Z | 2.5 → 1.5 | 197° |
| El Porto | 12-02 17Z | 3 → 2 | 214° |
| El Porto | 12-02 19Z | 3 → 2 | 214° |
| El Porto | 12-02 20Z | 3 → 2 | 223° |
| El Porto | 12-02 21Z | 3 → 2 | 223° |
| El Porto | 12-02 22Z | 3 → 2 | 223° |
| El Porto | 12-02 23Z | 3 → 2 | 224° |
| El Porto | 12-03 00Z | 3 → 2 | 224° |
| El Porto | 12-03 01Z | 3 → 2 | 224° |
| El Porto | 12-03 14Z | 3.5 → 2.5 | 229° → 244° (another partition) |
| El Porto | 12-03 15Z | 3.5 → 2.5 | 229° → 244° (another partition) |
| El Porto | 12-03 16Z | 3.5 → 2.5 | 229° → 244° (another partition) |
| El Porto | 12-04 05Z | 2.5 → 1.5 | 201° → 235° (another partition) |
| El Porto | 12-04 06Z | 2.5 → 1.5 | 201° → 235° (another partition) |
| Mitchell's Cove | 12-02 20Z | 3 → 2 | 218° |
| Mitchell's Cove | 12-02 23Z | 2.5 → 1.5 | 200° |
| Mitchell's Cove | 12-03 00Z | 2.5 → 1.5 | 200° |
| Mitchell's Cove | 12-03 01Z | 2.5 → 1.5 | 200° |
| Morro Rock | 12-02 23Z | 4.5 → 3 | 207° |
| Morro Rock | 12-03 00Z | 4.5 → 2.5 | 207° |
| Morro Rock | 12-03 01Z | 4.5 → 2.5 | 207° |
| Morro Rock | 12-04 08Z | 3 → 1.5 | 203° |
| Morro Rock | 12-04 09Z | 3 → 1.5 | 203° |
| Morro Rock | 12-04 10Z | 3 → 1.5 | 203° |
| Natural Bridges | 12-02 08Z | 3 → 1.5 | 220° |
| Natural Bridges | 12-02 09Z | 3 → 1.5 | 220° |
| Natural Bridges | 12-02 10Z | 3 → 1.5 | 220° |
| Natural Bridges | 12-02 14Z | 2.5 → 1.5 | 216° |
| Natural Bridges | 12-02 15Z | 3 → 1.5 | 216° |
| Natural Bridges | 12-02 16Z | 3 → 1.5 | 216° |
| Natural Bridges | 12-02 17Z | 3 → 2 | 233° |
| Natural Bridges | 12-02 20Z | 3 → 2 | 218° |
| Natural Bridges | 12-02 21Z | 3 → 1.5 | 218° |
| Natural Bridges | 12-02 22Z | 3 → 1.5 | 218° |
| Natural Bridges | 12-02 23Z | 2.5 → 1 | 200° |
| Natural Bridges | 12-03 00Z | 3 → 1 | 200° |
| Natural Bridges | 12-03 01Z | 3 → 1 | 200° |
| Natural Bridges | 12-04 07Z | 2 → 1 | 202° |

## Reading

- **Winter swell:** 1,549 of 1,828 hours were rated on W–NW swell. 440 moved up and 52 down. The gains:
  - **Cowell's:** 99 up, at most +1 (2 → 3 on 276°).
  - **Steamer Lane:** 88 up, at most +1 (1.5 → 2.5 on 292°). Steamer Lane has no hour losing more than 0.5.
  - **Mitchell's Cove:** 95 up.
  - **Natural Bridges:** 95 up.
  - **Moss Landing:** 33 up, none losing more than 0.5.
  - **Morro Rock:** 26 up.
- **Window-only spots** (Pleasure Point, Sewer, First, Second Peak, Pismo): no hour moved.
  - **38th Avenue and The Hook:** 12 hours each at −0.5, all "another partition" (249° → 300°). The wider window now lets a smaller NW partition be chosen over the 249° one. This is the Lovers Point effect, at −0.5 only.
- **50 hours lose more than 0.5 stars**, all on S–SW swells, when the best direction moved to W–NW:
  - **El Porto** (232 → 290): 26 hours. 21 are on 183–224° swells (1–3 Dec), at −1 or −1.5 (3 → 1.5 at 01Z on 2 Dec). 5 are on a partition the wider window now picks (229 → 244°, 201 → 235°). Overall El Porto moved 4 up and 76 down this week, a south/south-west swell week.
    - **For the change:** surf-forecast says "SW swells get mostly blocked by Palos Verdes Peninsula and the southern Channel Islands".
    - **Against it:** surfnerd lists S–NW as workable, and Easy Reader says "Everything from a 180 degree south to a 300 degree Northwest can get in here".
  - **Natural Bridges** (224 → 315): 14 hours, −1 to −2, on 200–233°. surfnerd's workable range is W–N, so a SSW swell should be poor there.
  - **Morro Rock** (248 → 315): 6 hours, −1.5 to −2, on 203–207° (4.5 → 2.5 at 3 Dec 00–01Z).
    - **For the change:** surf-forecast and surfnerd both say NW.
    - **Against it:** worldbeachguide's Morro Bay page says "Works best on summer S swells".
  - **Mitchell's Cove** (216 → 290): 4 hours at −1, on 200–218°.

**Verdict:** Safe by the guides, with two calls for you: El Porto and Morro Rock. Winter W–NW swell rates up at Santa Cruz, Moss Landing and Morro Rock, and the Santa Cruz point breaks lose only on south swell, which the guides say they don't take. El Porto takes a large south-swell loss this week (76 hours down), and Morro Rock drops 2 stars on a 207° swell. Both follow the NW best the guides give, but one source at each says south swell works. If you'd rather soften those two, El Porto at 260–270 and Morro Rock at about 290 would halve the loss. That would be a one-line change in each hold.

