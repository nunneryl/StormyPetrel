# Swell windows: roster-wide sample (2026-11-29)

After the Santa Barbara Channel review (`docs/swell_window_review_sb_ventura.md`) found the whole
channel's best direction pointing into the southern opening, this read-only sample checked the
stored best swell direction and window of 86 spots in 13 regions against surf guides. Nothing was
changed by the sample itself.

**Method.**
- **Sources:** surfnerd.com ("Workable swell: X - Y. Best from Z"), surf-forecast.com ("the
  ideal swell direction is from the …"), en.wannasurf.com (list of good directions),
  socalforecast.blogspot.com break maps, thesurfatlas.com, Wikipedia and local guides. Every page
  was matched to the spot by its coordinates; name collisions were dropped.
- **Verdicts on the best direction:** AGREES within 25°; CLOSE at 25–45°, or the sources split;
  DISAGREES more than 45° off with at least two sources agreeing; INSUFFICIENT with fewer than two
  usable sources, or conflicting ones.
- **Error rate:** DISAGREES / (checked − INSUFFICIENT).
- **Window:** whether the guides' best and workable directions fall inside our arcs' true edges
  (min − pad to max + pad).

**Caveats.** surfnerd, surf-forecast and wannasurf appear to share crowd-sourced data, so they are
not fully independent, and surf-forecast sometimes contradicts itself on one page. With five to ten
spots a region the rates are rough.

## Error rate by region

| Region | Checked | Agrees | Close | Disagrees | Insufficient | Error rate | Guides' best outside our window |
|---|---|---|---|---|---|---|---|
| Hawaii | 7 | 3 | 3 | 0 | 1 | 0% | 2 |
| Puerto Rico | 7 | 1 | 4 | 1 | 1 | 17% | 0 |
| Washington / Oregon | 6 | 4 | 2 | 0 | 0 | 0% | 0 |
| Northern California | 7 | 2 | 2 | 2 | 1 | 33% | 3 |
| Central California | 7 | 3 | 3 | 1 | 0 | 14% | 3 |
| LA / Orange County | 7 | 3 | 2 | 1 | 1 | 17% | 2 |
| San Diego | 7 | 6 | 1 | 0 | 0 | 0% | 0 |
| Texas + Florida Gulf | 10 | 7 | 1 | 0 | 2 | 0% | 1 |
| Florida Atlantic | 6 | 1 | 2 | 2 | 1 | 40% | 1 |
| Georgia / South Carolina | 5 | 3 | 1 | 0 | 1 | 0% | 0 |
| North Carolina | 6 | 0 | 1 | 4 | 1 | 80% | 2 |
| Mid-Atlantic | 5 | 0 | 2 | 1 | 2 | 33% | 1 |
| New York / New England | 6 | 2 | 2 | 2 | 0 | 33% | 1 |
| **Total** | **86** | 35 | 26 | 14 | 11 | **19%** | 16 |

## Clusters (the Santa Barbara pattern: swell wrapping round a headland, cape or island)

Fixed before launch, one PR each:

1. **Santa Cruz, north shore of Monterey Bay (13 spots).** Every window ends at 223–271, cutting
   out the W/NW swell that wraps round Point Santa Cruz; Steamer Lane is stored at 216 where three
   sources say NW for the main peak.
2. **Central California bays:** Moss Landing, Morro Rock, Pismo. At 5 of 7 Central California
   spots the stored best is 14–67° south of the guides, never north.
3. **El Porto (South Bay):** guides NW–WNW, stored 232, window ends at 281.
4. **Rincón, Puerto Rico:** Domes, Indicators, Maria's, Steps (284) and Tres Palmas (272); guides
   N to NW. The windows already reach about 30°, so only the best direction moves.
5. **North Carolina capes:** Cape Hatteras Lighthouse (guides E/NE, stored 140, window from 51)
   and Fort Fisher (guides NE, stored 116).

Checked before any change:

- **Seal Beach:** its window gap (206–234) is Catalina Island's shadow — Catalina spans 201–238°
  from the pier at 44–54 km on the ray-cast's own coastline (GSHHG L1). Like Oxnard's, the gap
  stays.
- **Mavericks, Ocean Beach, Lunada Bay:** stored best 30–70° south of the guides' W–WNW. All three
  are CDIP MOP-tier, whose MOP-fed hours rate MOP's nearshore direction; a check suited to that
  frame comes first. Done 2026-12-01: MOP history paired with an offshore buoy showed the stored
  240–244 to be MOP-frame values (groundswell bends 20–52° toward the shore normal before MOP
  measures it). Each now stores the guides' open-ocean best in `optimal_swell_dir` (Mavericks
  300, Ocean Beach 270, Lunada 280) and MOP's own in `mop_optimal_swell_dir` (254, 264, 245),
  which only the MOP-fed hours read (`forecast.mop.mop_optimal`).

## The free check: best direction outside its own window

Nine spots stored a best direction outside their own window (the guides' best then scores at
most 0.40 on the global-model path). A test, `pipeline/tests/test_best_inside_window.py`, added in
its own PR, fails on any such spot that is not fixed or listed as a justified exception.

## Isolated spots and smaller problems

In `docs/post_launch_backlog.md` (Swell windows): the East Coast north-east window edge, Honolua
Bay, Short Sands, Indian Rocks Beach, New Smyrna Inlet, Kitty Hawk, Rodanthe, Virginia Beach 1st
Street Jetty, Rockaway, The Wall, and the Malibu and Waimea window edges.

No regional fix needed: Hawaii otherwise, Washington and Oregon, San Diego, Texas and the Gulf, and
the Georgia and South Carolina best directions.
