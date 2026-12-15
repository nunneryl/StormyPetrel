# Post-launch backlog

Work agreed to wait until after launch. Each item names where its detail lives. Nothing here
changes what visitors see today; it is accuracy and housekeeping.

## Accuracy: a maintenance lane (decided 2026-12-01)

Accuracy work is maintenance from here; growth is the main lane. What stays live:

- **The weekly accuracy report**, reviewed each Monday.
- **The face drift watch** in that report (`scripts/face_drift.py`, #416): it flags when the
  ratio of our face to MOP steps at the calibrated California spots. On a flag, re-measure
  (`/run face-validation` on a PR) and star-preview before adopting.
- **Done 2026-12-11: the winter face-factor re-measurement.** Adopted as the live factors after
  NWPS v1.5 moved the ratio (sw1-raycast runs 100-103, #416). Pacifica Linda Mar and Rockaway
  Beach Pacifica came back at their new sample points; Avila Beach did not (below).
- **Re-measure Avila Beach on or after 2026-12-29**, 28 days after its sample point moved on
  2026-12-01: its 12-11 measurement straddled the move and was held out on spread (p75/p25
  1.80). Run face-validation, then `python3 scripts/build_face_factors.py` (dry run first); a
  factor for Avila alone means the whole file is rebuilt from that window, so compare the rest
  with `scripts/diff_face_factors.py` and star-preview before adopting.
- **Re-run face-swell in spring, late March to April 2027**, once south swells return: compare a
  spring window with the 2026-11-13 to 12-11 window, both on NWPS v1.5, to test whether the
  ratio depends on swell direction or period within one model version (`scripts/face_ratio_by_swell.py`;
  set its WINDOWS to the two windows, then `/run face-swell`). If it does, a per-spot constant is
  the wrong shape: see the #416 write-up for per-spot bins against CDIP's transfer table
  (R_CA_coefficients).
- **Re-measure Newport Point and Blackies in summer, with south swell.** From 2026-11-10 to
  12-11 (west and north-west swell) both read about 2x MOP against the median spot, steady by
  period (x0.45-0.55 from 10 s, x0.67-0.69 under 10 s) and fortnight: MOP spreads the energy
  over the head of the Newport submarine canyon at the pier. No adjustment was made, because NWS
  agrees with our heights there (3.3 ft against a 3.0 ft midpoint, 77% of hours inside its
  range, yardstick run 104), and the canyon is known to focus south swell towards the Wedge.
  Re-run face-swell on a summer window (south swell) and compare before deciding on a
  canyon adjustment like Blacks Beach's.
- **The November archive.**
- **Fixing a page only when it is clearly misleading.**

Everything else waits for the **monthly accuracy batch**, one PR per item, in this order:

1. **The next NWPS sample-point batch**, with the New Jersey and South Carolina/Georgia reviews
   (below, under NWPS sample points).
2. **The weekly report's tables:**
   - The "sample point moved" table prints blank before/after cells and a "–" region for spots
     with no pairs (Dogmans Rincón, Fort Fisher, Long Beach Township on 2026-12-01).
   - The spot-against-buoy tables score the model's raw height. At a calibrated spot that is not
     the height the page shows: Pismo Beach Pier, Shell Beach, Shell Beach North and Grover
     Beach read +0.64 to +0.83 m there while their pages, divided by their MOP factors, sit near
     MOP.
   - Add the calibrated height beside the raw one.
3. **The other weekly-report items** raised in the review (the rest of each Monday's list,
   recorded in the batch's PR).
4. **Is short-period swell over-rated at the SoCal calibrated spots?** (raised 2026-12-02, from
   the swell bulletin examples). San Diego spots read 6-8ft from an 8-9 s SSW swell, and the
   Southern California bulletin calls it Epic. In the live rows behind the bulletin's examples
   (production pages, 2 Dec 03:00 UTC) the zone's best hours were 4-5★ on modest periods:
   Imperial Beach 5★ at 6.9 ft calibrated from 11.7 s at 217°; PB Point and San Onofre 4★ at
   6.7 ft calibrated on a 7.4 s wind sea; San Diego Blacks Beach 4★ at 6.8 ft calibrated from 7.2 s.
   Check whether the calibration (model height scaled to CDIP) lifts short-period energy into
   heights, and so stars, that the period does not support: compare stars and calibrated height
   against MOP's and the buoys' period at those spots, hour by hour, before changing anything.
5. **Re-fit the 0.70 surf-height scale** (parked 2026-12-15). The NWS Surf Zone Forecast parser
   behind the original fit read only the first beach facing in zones that split by facing
   (usually "Northwest Facing Beaches"), so south-facing spots were scored against the larger
   north-west range. The facing-aware parser from the yardstick work (#432) reads each facing:
   re-fit the scale with it, across all offices, and star-preview before adopting.
6. **The Pacific Northwest and Puerto Rico height gap** (parked 2026-12-15). In yardstick run 104,
   93% of Pacific Northwest hours and 92% of Puerto Rico hours sat below the NWS Surf Zone
   Forecast range, far more than any other region. Find out whether it is the sample points, the
   scale or the NWS ranges before changing anything; it is separate from the California yardstick.

## NWPS direction trust labels (#192)

The trust job (reverify-trust-accumulate, issue #192) compares the nearshore model's swell
direction with each zone's buoy and settles a zone as PASS or FAIL. A PASS tag
(`trust_by_zone` in `scripts/nwps_okx_assignments.json`) only changes one stored label,
`nwps_direction_status`, from "pending" to "verified". No page reads that label, and the
ratings use WW3's swell direction, not the nearshore model's, so tagging changes no stars,
heights or copy.

To do, in one PR:

1. **Tag the 8 newly passing zones:** pqr/46278 (Oregon, 10 spots), crp/42092 (Texas, 6),
   jax/41112 and jax/41117 (northeast Florida, 4 and 9), mlb/41113 (Space Coast, 8),
   mhx/44056, mhx/44086 and mhx/44095 (Outer Banks, 7, 4 and 5). akq/44099 and phi/44091
   passed too and are already tagged.
2. **Move okx/44025 (Long Island, 30 spots), phi/44065 (north New Jersey, 14) and box/44097
   (Rhode Island, 27) from PASS to pending.** They were tagged earlier and have since settled
   FAIL. Add each to `buoy_reference.pending[]` in the same change: a zone that is neither
   PASS nor pending is HELD by `apply_nwps_assignments`, which would take its spots off NWPS
   height altogether.
3. **Preview:** `apply_nwps_assignments` dry run, then a star preview showing no rating
   changes (only `nwps_direction_status` should differ), before `--apply`.

Decided 2026-11-29: after launch.

## NWPS sample points

- **New Jersey whole-coast sample-point review.** The unmoved New Jersey points read 0.53 to
  0.76 of NWPS at buoys 44091 and 44065, so Long Beach Township's new cell reads 1.26 of them
  while 0.84 of its buoy. Detail: the `_comment` in `pipeline/data/nwps_node_overrides.json`
  and `docs/face_validation/run-83/README.md`.
- **South Carolina and Georgia whole-coast review.** Dewees Island, Fripp Island, Hunting
  Island, Berts Bar, Isle of Palms and Windjammer were held from the 2026-11-23 review: their
  10 m cells, 6 to 11 km out, read 1.7 to 2.0 of neighbours whose own cells are close in and
  low. Detail: the same `_comment`.
- **Surfers Beach Aguadilla**, held from node-preview run 83: its own point already read 1.07
  of buoy 41121. Detail: `docs/face_validation/run-83/README.md`.
- **Survey the finer NWPS nests (read-only).** The pipeline reads only each office's CG1 grid,
  but NOMADS also publishes finer nests: mtr's CG2 (1 km, 37.3-38.4 N, 123.3-122.3 W: Half Moon
  Bay to Point Reyes) and CG3 (0.5 km, 36.2-37.0 N, 122.2-121.7 W: Monterey Bay), seen
  2026-12-14. List every office's nests, which spots each covers, and how much each spot's
  height would change if read from the nest's nearest wet cell. Found on Monterey Beach (setup
  fix 5, 2026-12-14): its CG1 point is 2.7 km out in 43 m, the nearest wet CG1 cell, while CG3
  cells about 1 km off the beach read 0.69 to 0.79 of it on the 14 Dec 00Z cycle. Monterey Beach
  is left as is until the survey. CG3 confirmed Manresa's and Moss Landing's CG1 points (within
  a few per cent).

## Spot descriptions

- **Best months, around April 2027**, once the forecast archive covers a full year (it starts
  in April 2026, so no northern-winter month can rank yet). Run sw1-raycast mode
  `best-months`, commit `pipeline/data/spot_best_months.json`, and add the sentence as a new
  template version. Detail: `pipeline/best_months.py` and the `pipeline/descriptions.py`
  docstring.

## Swell windows

From the roster-wide sample of 2026-11-29 (`docs/swell_window_roster_sample.md`). The wrap-spot
clusters it found (Santa Cruz, the Central California bays, El Porto, Rincón in Puerto Rico,
the North Carolina capes) are fixed before launch, each in its own PR. These wait:

- **East Coast north-east window edge.** At 21 of the 29 East Coast spots sampled, the window's
  north edge cuts out NE swell the guides list as workable, often by only 2–5°. Georgia and
  South Carolina show it most: best directions fine, every window starting at 55–75°. On NWPS
  hours the window only picks which global-model partition is rated, so the cost is smaller
  than a wrong best direction; a north-edge pad or a re-cast rule is the likely fix, previewed
  like any window change.
- **Isolated spots**, one at a time with their guides:
  - Honolua Bay: Molokai blocks the cast, so the NW it is known for falls in the gap between
    its two arcs.
  - Short Sands (Oswald West): best stored 39° west of the guides' SW.
  - Indian Rocks Beach: its NW gap (298–326) is open Gulf, which looks like the ray-cast
    distance limit rather than land.
  - New Smyrna Inlet, Kitty Hawk Pier, Rodanthe: off, but the guides disagree with each other
    here (S-Turns, 1.5 km from Rodanthe, says SE where Rodanthe says NE).
  - Virginia Beach 1st Street Jetty, Rockaway Beach, The Wall (Hampton).
  - Fort Fisher (North Carolina, in Cape Fear's lee): stored best 116, window from 47. Only
    surf-forecast names a best direction (NE, and its page sits 8 km south); surfnerd mentions "a
    good northeast swell", wannasurf lists SE, E and NE. Decided 2026-11-30: not enough to change
    it before launch. If fixed: best about 45 and the window opened to about 22.5, as at Cape
    Hatteras.
- **Scan for a deeper Cape Hatteras Lighthouse cell.** The sample point chosen when the pin moved
  (#379: 13 m, 2.5 km off the north-side beach) reads 0.70 of buoy 41120 in node-preview run 93,
  against 1.05 of The Point Buxton's face. NWPS reads about -0.6 ft at the North Carolina buoys on
  /accuracy, so the 0.70 is likely regional. Kept 2026-11-30; a deeper cell can be tried when the
  ERDDAP depth lookups are not rate-limited.
- **Malibu and Waimea Bay window edges** (found checking the Learn presets, `docs/learn_audit.md`
  §2.7): Malibu's window ends at 247 while the guides call W workable; Waimea's ends at 7 while
  they say NNE. Best directions agree.
- **MOP-tier spots left after the 2026-12-01 check** (the other 45 MOP spots against the surf
  guides and MOP's measured bend; seven were fixed in their own PR, each keeping its old value
  for the MOP-fed hours):
  - Pedro Point: stored 252, the guides' best 300 (surfnerd, surf-forecast, wannasurf). Not a
    MOP-frame value: groundswell from buoy 46214 bends only 6° there, so 300 reaches MOP as 288.
    The stored value is simply south of both; it needs its own look at the point's geometry.
  - Torrance Beach: stored 260, the guides' 292.5. MOP frame 278 from 46219 (San Nicolas); from
    46221 (Santa Monica Bay) only 7 paired hours, too few to say which frame 260 is in.
  - Trestles: stored 228. The only best direction found is a second-hand 1963 "South swell"
    (via Wikipedia); no surf guide has a generic Trestles page. Not enough to change it.
  - Upper Trestles: stored 228 against the guides' 255, and 228 matches MOP's frame (226–232).
    But American Surf Magazine says W/WNW, which would split the sources, so it waits for a
    clearer second source.
  - Ocean Beach Pier SD: stored 260. The two explicit bests disagree by 45° (surfnerd NW,
    surf-forecast W); wannasurf only lists "NorthWest, West". Not two agreeing sources.
- **Two-season spots** (e.g. Swamis, Cardiff Reef, El Porto). One best direction can't represent
  a spot that works on both winter W–NW and summer S–SW swell: run 97 (#384) shows the cost, with
  a S–SW partition losing gain at Swamis and Cardiff once their best moved to the guides' W–WNW.
  Revisit after launch with visitor reports, or a two-peak direction score (a second optimal with
  its own weight).
- **Invalid GSHHG polygons stop the ray-cast** (found adding Popham Beach, 2026-12-01). At the
  Kennebec mouth a full-resolution GSHHG polygon is invalid ("side location conflict at
  -69.74855 43.761505"), so shapely raises a GEOS TopologyException in both `enrich` and
  `sw1_raycast --mode full`. Popham therefore has the centred fallback window [66–226], as Reid
  State Park next door [60–220]. Fix: `make_valid` the polygons the ray-cast loads (or buffer(0)),
  then a roster-wide preview, since repairing a polygon can open or shut rays at other spots.

## Growth ideas parked for later (2026-12-01)

From the Search Console queries; none is built until it is picked up:

- **Area pages** for searches broader than a state: the Great Lakes, Cape Cod and the Big Island
  (Hawaii). Each would be a page grouping existing spots, like a region page.
- **Alternate spot names** (e.g. "Mickler's" for Ponte Vedra Beach). The `spots.aka_names` column
  exists but nothing fills it: db_import leaves it null and site search matches only name and
  state. Needs a roster field, the db_import write, search over it and an "also known as" line.
