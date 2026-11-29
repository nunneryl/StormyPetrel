# Swell windows: Santa Barbara Channel and Ventura review (2026-11-29)

Surf guides put **Rincon's** best swell at W to WNW in winter. Our roster stored 192 (SSW), with
window arcs 145–192 and 228–267. The straight-ray cast cannot see swell that wraps into the Santa
Barbara Channel past Point Conception or between the Channel Islands, so it closed the window at
267 and pointed the best direction into the southern opening.

This review checks every roster spot from Jalama to County Line against surf guides.

**Sources used:**
- surfnerd.com and surf-forecast.com, which are template-written, so take them with care;
- thesurfatlas.com and Wikipedia, which are written by people;
- socalforecast.blogspot.com, which covers Rincon only;
- santabarbaraca.com and venturacountycoast.com, which are generic tourism pages;
- americansurfmagazine.com.

**Could not be read:** wannasurf (its database was down) and Surfline (403).

Directions below are where swell comes FROM, in degrees. Compass points convert as S 180, SW 225,
WSW 247.5, W 270, WNW 292.5, NW 315.

**Verdicts:**
- **AGREES:** our stored best direction is within about 25° of the guides'.
- **DISAGREES:** two or more sources agree on a direction more than 25° from ours.
- **INSUFFICIENT:** the sources conflict, or there is only a proxy.

## Changed in this PR

**Rincon.**
- **Before:** best 192, window 145–192 and 228–267.
- **After:**
  - best **275**;
  - window **143–194** (the cast's south arc, kept by its true edges);
  - window **228–315** (the west arc widened to NW).
- **Held** in `spot_swell_window_holds.json`, so a full ray-cast or re-enrich keeps it.
- **Sources** (seven agree):
  - **socalforecast.blogspot.com** (2008-02-26, *Surf Break Maps: Rincon Point*): "Best swell direction: W (260-280 degrees)"; "Best Season: Late Fall through early Spring"; "The summer is basically flat"; long-period WNW is shadowed by the shelf off Point Conception.
  - **surf-forecast.com**, Rincon – Indicator (https://www.surf-forecast.com/breaks/Rincon-Point): "the ideal swell direction is from the west northwest"; winter. Rivermouth: WNW. The Cove: NNW.
  - **surfnerd.com** (https://www.surfnerd.com/surf-forecast/rincon-point): "Workable swell: W - N. Best from NW"; "Seasons: Autumn, Winter".
  - **Wikipedia** (https://en.wikipedia.org/wiki/Rincon_(surfspot)): "best at low tide during the winter months when swells are coming mostly from the west and northwest".
  - **The Surf Atlas** (https://thesurfatlas.com/surfing-in-the-usa/rincon-point/): "Winter NW swells and direct W swells march through a gap between the Channel Islands and Point Conception".
  - **American Surf Magazine** (https://www.americansurfmagazine.com/article/rincon-surf-guide): "works best with a northwest swell direction".
  - **venturacountycoast.com**: "West, Northwest", "Fall through Winter".

## The other 17: changed in this PR (decided 2026-11-29)

**What changes for each spot:**
- The best direction moves to the proposed value in the table below.
- Only the west arc is extended on the W/NW side, to the proposed window's upper limit.
- The cast arcs are kept by their true sector edges, so every Channel Island gap to the south stays as it is.
- Each spot is held in `spot_swell_window_holds.json` with its sources.

**The new windows:**

| Spot | Best | Window before → after |
|---|---|---|
| El Capitan SB | 204 → 270 | 121–136, 164–176, 200–259 → 119–138, 162–178, 198–300 |
| Refugio SB | 200 → 260 | 121–136, 160–176, 200–259 → 119–138, 158–178, 198–295 |
| Devereux | 216 → 265 | 125–144, 180–192, 216–267 → 123–146, 178–194, 214–295 |
| Campus Point | 196 → 265 | 125–152, 184–196, 220–263 → 123–154, 182–198, 218–295 |
| Mesa Lane | 208 → 250 | 129–160, 200–267 → 127–162, 198–280 |
| Leadbetter | 204 → 265 | 129–164, 204–243 → 127–166, 202–290 |
| Sandspit | 164 → 265 | 129–164, 204–227 → 127–166, 202–290 |
| Hammonds | 172 → 265 | 133–172, 208–243 → 131–174, 206–290 |
| Miramar | 172 → 260 | 137–172, 208–243 → 135–174, 206–280 |
| Carpinteria SB | 184 → 265 | 141–184, 224–263 → 139–186, 222–295 |
| Mussel Shoals | 196 → 280 | 145–196, 232–271 → 143–198, 230–300 |
| Pitas Point | 204 → 280 | 149–208, 240–271 → 147–210, 238–300 |
| Mondos | 204 → 270 | 149–208, 240–271 → 147–210, 238–295 |
| Ventura Point | 212 → 275 | 157–224, 248–275 → 155–226, 246–300 |
| C Street | 212 → 275 | 165–224, 248–267 → 163–226, 246–300 |
| Silver Strand | 204 → 280 | 133–248, 260–283 → 131–250, 258–300 (its 250–258 gap kept: Santa Cruz Island) |
| Port Hueneme | 208 → 280 | 133–283 → 131–300 |

**Oxnard Beach is held.**
- Its gap runs from 242 to 258 (the cast arcs 165–240 and 260–283 with their 2° pad).
- Seen from the spot (34.178, -119.240), Santa Cruz Island spans **237.5°** (San Pedro Point) to **258.4°** (Fraser Point).
- So the gap is exactly Santa Cruz Island's shadow, one of the confirmed island shadows, and it stays.

## The review: every spot as found


| Spot | Stored best / arcs | Guides | Verdict | Proposed best / window |
|---|---|---|---|---|
| El Capitan SB | 204 / 121–136, 164–176, 200–259 | surf-forecast W, winter; surfnerd "SW - NW", W optimal; Surf Atlas "needs W elements"; santabarbaraca "a good-sized west swell" | DISAGREES | 270 / 225–300 |
| Refugio SB | 200 / 121–136, 160–176, 200–259 | surf-forecast W, winter; surfnerd SW–N, "Best from SW", needs "a proper west swell"; Surf Atlas W | DISAGREES | 260 / 200–295 |
| Devereux | 216 / 125–144, 180–192, 216–267 | surf-forecast W, winter; surfnerd (two pages) "Best from W", SW–NW; Surf Atlas winter westerlies | DISAGREES | 265 / 216–295 |
| Campus Point | 196 / 125–152, 184–196, 220–263 | surf-forecast W, winter; surfnerd SW–NW, W best, Oct–Feb; santabarbaraca winter | DISAGREES | 265 / 220–295 |
| Mesa Lane | 208 / 129–160, 200–267 | surf-forecast ("Mesa") WSW, January; Surf Atlas "more westerly exposure", winter | DISAGREES | 250 / 200–280 |
| Leadbetter | 204 / 129–164, 204–243 | surf-forecast W, winter; surfnerd "SW - NW. Best from W" | DISAGREES | 265 / 215–290 |
| Sandspit | 164 / 129–164, 204–227 | surf-forecast W, winter; surfnerd "Best from W", Oct–Feb; santabarbaraca winter | DISAGREES | 265 / 225–290 |
| Hammonds | 172 / 133–172, 208–243 | surf-forecast (Hammonds Reef) W, winter; surfnerd "Best from W", SW–NW, Oct–Feb | DISAGREES | 265 / 215–290 |
| Miramar | 172 / 137–172, 208–243 | surf-forecast W, winter; surfnerd S–W; Surf Atlas "a decent winter swell" | DISAGREES | 260 / 210–280 |
| Carpinteria SB | 184 / 141–184, 224–263 | surfnerd (tarpits-carpinteria page) "Best from W", SW–NW; Surf Atlas W, winter NW under 10 s | DISAGREES | 265 / 224–295 |
| Mussel Shoals | 196 / 145–196, 232–271 | surf-forecast ("Little Rincon") WNW, winter; surfnerd "Best from W", S–NW, winter; Surf Atlas winter, W | DISAGREES | 280 / 235–300 |
| Pitas Point | 204 / 149–208, 240–271 | surf-forecast WNW, winter; surfnerd "S - NW. Best from W", autumn/winter; Surf Atlas "strong W swells" | DISAGREES | 280 / 240–300 |
| Mondos | 204 / 149–208, 240–271 | surf-forecast W, winter; surfnerd WSW–WNW, Oct–Feb | DISAGREES | 270 / 240–295 |
| Ventura Point | 212 / 157–224, 248–275 | surf-forecast ("Ventura Point - California Street") W, winter; Surf Atlas "any westerly swells"; surfnerd C St NW best | DISAGREES | 275 / 248–300 |
| C Street | 212 / 165–224, 248–267 | surfnerd NW "the best match", S–NW; surf-forecast W; Surf Atlas westerly | DISAGREES | 275 / 248–300 |
| Silver Strand | 204 / 133–248, 260–283 | surf-forecast WNW, winter; surfnerd "Best from W", S–NW, winter; venturacountycoast WNW, winter | DISAGREES | 280 / 133–300 (gap filled) |
| Port Hueneme | 208 / 133–283 | surf-forecast WNW, winter; surfnerd "Best from W", S–NW; Surf Atlas W–NW better | DISAGREES | 280 / 133–300 |
| Oxnard Beach | 220 / 165–240, 260–283 | surf-forecast (Oxnard Shores) WSW; surfnerd SSE–WNW | CLOSE (28°); guides' WSW falls in the gap between our arcs | 245 / 165–295 (gap filled) |
| Jalama Beach | 224 / 165–287 | surf-forecast SW; surfnerd "Best from SW", S–NW | AGREES | keep (window to ~315 on one source) |
| Faria Beach | 204 / 153–204, 236–271 | surf-forecast SW; surfnerd "Best from SW", S–NW, summer | AGREES | keep (window to ~300 on one source) |
| Ventura Harbor | 224 / 177–232, 252–279 | surf-forecast (New Jetty/South Jetty) WSW; surfnerd SSE–WNW; Surf Atlas SW, summer | AGREES | keep (window to ~295 optional) |
| Rockpile | 220 / 137–144, 180–188, 212–267 | no page for this spot; Isla Vista proxy W (surf-forecast, surfnerd) | INSUFFICIENT | (265 / 212–290 if the proxy is accepted) |
| Tarpits | 188 / 141–188, 228–267 | surfnerd tarpits S; surfnerd tarpits-carpinteria W; surf-forecast SW | INSUFFICIENT | — |
| Emma Wood SB | 212 / 157–220, 244–275 | surf-forecast SW; surfnerd W (outside reef), SSE–WNW (inside) | INSUFFICIENT | — |
| County Line | 204 / 129–283 | surf-forecast W; surfnerd "Best from SW" | INSUFFICIENT | — |

**The pattern** runs from Point Conception to Port Hueneme:
- **Best direction:** the winter points and reefs should move to about 260–280.
- **Window:** the main arc should run to about 290–300, so W and WNW swell wrapping into the Channel is inside it.
- **Spots that also take summer swell:** Faria, Ventura Harbor, Port Hueneme and Emma Wood's inside peaks take summer S/SW as well.
- **Very long-period WNW** (16 s or more, per socalforecast) is shadowed by Point Conception. The window can't express that; it would need a period-dependent rule.
