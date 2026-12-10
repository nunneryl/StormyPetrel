# Spot descriptions v3: 20 random ones, as approved with fixes

Each of the 647 active spots' descriptions is written once from its facts, checked against them and stored with them in `pipeline/data/spot_descriptions.json`. Nothing here is live: the site still shows the template text until this PR merges and the next pipeline run writes the stored texts.

**How they are built**

- **Facts only.** The facts are:
  - break type and bottom from a reviewed, researched or scraped source;
  - from the research quote, only left/right and exposed/sheltered;
  - tide preference from a stated source;
  - our own facing, swell window, best swell and offshore wind, in compass words;
  - the nearest buoy within 150 km, the main cam, and up to 3 spots within 25 km;
  - the town: GeoNames' nearest place within 5 km, only when it is a current US Census place (2024 places list, and New England's town governments). A spot whose own name holds a Census place names no other town.
- **Shape.** Paragraph 1 says what the spot is and where. Paragraph 2 says when to surf it. A closing line covers the cam and buoy, with the buoy's distance only when it is over 50 km or within 5 km. A buoy is named, or called "the nearest offshore buoy", never by its number. The "Nearby spots" line comes last.
- **The checker** (`check_text`) fails a text that holds any of these:
  - a direction, number, name, break, bottom, side, tide, cam or buoy not in its facts;
  - a degree, an internal term or a marketing word;
  - a claim no fact holds (hazards, crowds, seasons, wave quality, piers, inlets and so on).
- **Rewrites.** A text is rewritten only when one of its facts changes; CI fails until it is.

**Length.** Shorter than 80–140 words, and that's fine: facts only, nothing padded.

| | Spots | Min | Median | Max | 80 or more |
|---|---|---|---|---|---|
| Full (break type plus bottom or trait) | 435 | 32 | 54 | 84 | 3 |
| Short (no sourced break type, or type only) | 212 | 32 | 47 | 76 | 0 |

**Where the short ones are** (a later research pass can source their break types):

| Region | Short | Full | Short with no sourced break type |
|---|---|---|---|
| Gulf | 33 | 14 | 28 |
| New Jersey | 23 | 34 | 20 |
| Outer Banks | 22 | 3 | 22 |
| Florida Atlantic | 20 | 27 | 15 |
| New England | 18 | 58 | 17 |
| Long Island | 18 | 12 | 18 |
| SoCal | 15 | 109 | 11 |
| NorCal | 15 | 61 | 12 |
| South Carolina | 12 | 6 | 10 |
| NC south | 10 | 4 | 9 |
| Washington | 7 | 7 | 6 |
| Delaware | 4 | 2 | 4 |
| Puerto Rico | 4 | 20 | 3 |
| Hawaii | 3 | 52 | 2 |
| Georgia | 3 | 3 | 2 |
| Oregon | 2 | 18 | 2 |
| Virginia | 2 | 3 | 2 |
| Maryland | 1 | 2 | 1 |

## The 20

Picked at random (seed 1), at most 2 per state, 10 full and 10 short.

**1. Imperial Beach** · California · full · 45 words

> Imperial Beach is an exposed beach break on the California coast. It faces west, with a swell window from south to west-northwest.
>
> It works best on a west-southwest swell, with an offshore wind from the east. The nearest buoy is the Point Loma South buoy.
>
> Nearby spots: Imperial Beach Pier (1 km), Tijuana Slough (3 km) and Coronado Shores (12 km).
>

<sub>Live today: Imperial Beach is an exposed beach break in California. Its nearest wave buoy is the Point Loma South buoy (NDBC 46232), 28 km away, and its tides come from NOAA's Imperial Beach station, 2 km away. Nearby spots: Imperial Beach Pier (1 km), Tijuana Slough (3 km) and Coronado Shores (12 km).</sub>

<sub>Facts used: break type: beach (researched); from the research quote: exposed; our data: facing west, window south–west-northwest, best swell west-southwest, offshore east; buoy: NDBC 46232 Point Loma South, 28 km; nearby: 3 within 25 km</sub>

**2. Vero Pier** · Florida · full · 54 words

> Vero Pier is an exposed beach break over a sandy bottom on the Florida coast. The shore faces east-northeast, and swell reaches it from north to south-southeast.
>
> An east-northeast swell is the one to wait for, and a west-southwest wind is offshore. Aim for high tide. The nearest buoy is the Fort Pierce buoy.
>
> Nearby spots: Fort Pierce Inlet (23 km), North Jetty (23 km) and Sebastian Inlet (23 km).
>

<sub>Live today: Vero Pier is an exposed beach break in Florida over a sand bottom. It works best around high tide. Its nearest wave buoy is the Fort Pierce buoy (NDBC 41114), 19 km away, and its tides come from NOAA's Sebastian Inlet bridge station, 23 km away. Nearby spots: Fort Pierce Inlet (23 km), North Jetty (23 km) and Sebastian Inlet (23 km).</sub>

<sub>Facts used: break type: beach (researched); from the research quote: exposed; bottom: sand (researched); tide: high (researched); our data: facing east-northeast, window north–south-southeast, best swell east-northeast, offshore west-southwest; buoy: NDBC 41114 Fort Pierce, 19 km; nearby: 3 within 25 km</sub>

**3. Leucadia** · California · full · 54 words

> Leucadia is an exposed beach break over sand near Encinitas, California. Facing west-southwest, it is open to swell from south round to northwest.
>
> The best swell here comes from the west; the offshore wind is from the east-northeast. Any tide will do. Wave readings come from the Leucadia Nearshore buoy, just 1 km away.
>
> Nearby spots: Ponto Beach (2 km), Moonlight Beach (3 km) and D Street Encinitas (3 km).
>

<sub>Live today: Leucadia is an exposed beach break in California over a sand bottom. It works at all stages of the tide. Its nearest wave buoy is the Leucadia Nearshore buoy (NDBC 46274), 1 km away, and its tides come from NOAA's La Jolla (Scripps Institution Wharf) station, 23 km away. Nearby spots: Ponto Beach (2 km), Moonlight Beach (3 km) and D Street Encinitas (3 km).</sub>

<sub>Facts used: town: Encinitas (GeoNames within 5 km, a Census place); break type: beach (researched); from the research quote: exposed; bottom: sand (researched); tide: all (researched); our data: facing west-southwest, window south–northwest, best swell west, offshore east-northeast; buoy: NDBC 46274 Leucadia Nearshore, 1 km; nearby: 3 within 25 km</sub>

**4. Davis Park** · New York · short · 48 words

> Davis Park, on the New York coast, faces south-southeast and takes swell from east round to west-southwest.
>
> A south-southeast swell is the one to wait for, and a north-northwest wind is offshore. There's a live cam from FireIsland.com, and wave readings come from the Long Island buoy.
>
> Nearby spots: Ocean Bay Park (12 km), Smith Point Beach (13 km) and Saltaire (17 km).
>

<sub>Live today: Davis Park is a surf spot in New York. Its nearest wave buoy is the Long Island buoy (NDBC 44025), 49 km away, and its tides come from NOAA's Smith Point Bridge, Narrow Bay station, 13 km away. This page has a live cam from FireIsland.com. Nearby spots: Ocean Bay Park (12 km), Smith Point Beach (13 km) and Saltaire (17 km).</sub>

<sub>Facts used: our data: facing south-southeast, window east–west-southwest, best swell south-southeast, offshore north-northwest; buoy: NDBC 44025 Long Island, 49 km; cam: FireIsland.com (cam list); nearby: 3 within 25 km</sub>

**5. Oak Island Pier** · North Carolina · short · 45 words

> Oak Island Pier, in North Carolina, faces south-southwest and takes swell from southeast round to west-southwest.
>
> Swell from the south lines it up best; wind from the north-northeast blows offshore. There's a live cam from SurfChex, and wave readings come from the Wilmington Harbor buoy.
>
> Nearby spots: Fort Fisher (17 km), Kure Beach (18 km) and Holden Beach (22 km).
>

<sub>Live today: Oak Island Pier is a surf spot in North Carolina. Its nearest wave buoy is the Wilmington Harbor buoy (NDBC 41108), 21 km away, and its tides come from NOAA's Federal Point station, 18 km away. This page has a live cam from SurfChex. Nearby spots: Fort Fisher (17 km), Kure Beach (18 km) and Holden Beach (22 km).</sub>

<sub>Facts used: our data: facing south-southwest, window southeast–west-southwest, best swell south, offshore north-northeast; buoy: NDBC 41108 Wilmington Harbor, 21 km; cam: SurfChex (cam list); nearby: 3 within 25 km</sub>

**6. 30th Street Pier** · New Jersey · full · 50 words

> 30th Street Pier is an exposed beach break near Avalon, New Jersey. It faces east-southeast, with a swell window from northeast to south-southwest.
>
> Look for an east-southeast swell; the offshore wind is from the west-northwest. Any tide will do. The nearest buoy is the Bethany Beach buoy, 68 km away.
>
> Nearby spots: Avalon NJ (1 km), Avalon Jetty (2 km) and 56th Street (6 km).
>

<sub>Live today: 30th Street Pier is an exposed beach break in New Jersey. It works at all stages of the tide. Its nearest wave buoy is the Bethany Beach buoy (NDBC 44084), 68 km away, and its tides come from NOAA's Stone Harbor, Great Channel station, 6 km away. Nearby spots: Avalon NJ (1 km), Avalon Jetty (2 km) and 56th Street (6 km).</sub>

<sub>Facts used: town: Avalon (GeoNames within 5 km, a Census place); break type: beach (researched); from the research quote: exposed; tide: all (researched); our data: facing east-southeast, window northeast–south-southwest, best swell east-southeast, offshore west-northwest; buoy: NDBC 44084 Bethany Beach, 68 km; nearby: 3 within 25 km</sub>

**7. Laniakea** · Hawaii · full · 46 words

> Laniakea is a reef break on a rock bottom near Hale'iwa, Hawaii. It faces northwest, with a swell window from west to north-northeast.
>
> Wait for swell from the northwest and wind from the southeast, which is offshore here. The nearest buoy is the Waimea Bay buoy.
>
> Nearby spots: Chuns Reef (1 km), Puaena Point (3 km) and Haleiwa Ali'i Beach (3 km).
>

<sub>Live today: Laniakea is a reef break in Hawaii over a rock bottom. Its nearest wave buoy is the Waimea Bay buoy (NDBC 51201), 6 km away, and its tides come from NOAA's Haleiwa, Waialua Bay station, 3 km away. Nearby spots: Chuns Reef (1 km), Puaena Point (3 km) and Haleiwa Ali'i Beach (3 km).</sub>

<sub>Facts used: town: Hale'iwa (GeoNames within 5 km, a Census place); break type: reef (researched); bottom: rock (researched); our data: facing northwest, window west–north-northeast, best swell northwest, offshore southeast; buoy: NDBC 51201 Waimea Bay, 6 km; nearby: 3 within 25 km</sub>

**8. Cape Disappointment** · Washington · short · 43 words

> Cape Disappointment is on the Washington coast. Facing west-southwest, it is open to swell from south round to north-northwest.
>
> The swell it wants comes from the west, and the offshore wind is from the east-northeast. Wave readings come from the Clatsop Spit buoy.
>
> Nearby spots: Long Beach WA (9 km).
>

<sub>Live today: Cape Disappointment is a surf spot in Washington. Its nearest wave buoy is the Clatsop Spit buoy (NDBC 46243), 8 km away, and its tides come from NOAA's Columbia River entrance (N. Jetty) station, 2 km away. Nearby spots: Long Beach WA (9 km).</sub>

<sub>Facts used: our data: facing west-southwest, window south–north-northwest, best swell west, offshore east-northeast; buoy: NDBC 46243 Clatsop Spit, 8 km; nearby: 1 within 25 km</sub>

**9. Sea Island** · Georgia · full · 54 words

> Sea Island is an exposed beach break over sand on the Georgia coast. Facing southeast, it is open to swell from east-northeast round to south.
>
> The best swell here comes from the east-southeast; the offshore wind is from the northwest. Mid to high tide suits it. Wave readings come from the Grays Reef buoy.
>
> Nearby spots: St Simons Island (10 km) and Jekyll Island (18 km).
>

<sub>Live today: Sea Island is an exposed beach break in Georgia over a sand bottom. It works best from mid to high tide. Its nearest wave buoy is the Grays Reef buoy (NDBC 41008), 48 km away. Nearby spots: St Simons Island (10 km) and Jekyll Island (18 km).</sub>

<sub>Facts used: break type: beach (researched); from the research quote: exposed; bottom: sand (researched); tide: mid_high (researched); our data: facing southeast, window east-northeast–south, best swell east-southeast, offshore northwest; buoy: NDBC 41008 Grays Reef, 48 km; nearby: 2 within 25 km</sub>

**10. S-Turns** · North Carolina · short · 51 words

> S-Turns is on the North Carolina coast. It faces east-northeast, with a swell window from north round to south-southeast and from south-southwest to southwest. Between those, the swell window is closed.
>
> Look for an east swell; the offshore wind is from the west-southwest. The nearest buoy is the Oregon Inlet buoy.
>
> Nearby spots: Rodanthe (1 km), Salvo (8 km) and North Pea Island (18 km).
>

<sub>Live today: S-Turns is a surf spot in North Carolina. Its nearest wave buoy is the Oregon Inlet buoy (NDBC 44095), 20 km away, and its tides come from NOAA's Oregon Inlet (USCG Station) station, 19 km away. Nearby spots: Rodanthe (1 km), Salvo (8 km) and North Pea Island (18 km).</sub>

<sub>Facts used: our data: facing east-northeast, window north–south-southeast + south-southwest–southwest, best swell east, offshore west-southwest; buoy: NDBC 44095 Oregon Inlet, 20 km; nearby: 3 within 25 km</sub>

**11. Indicators** · Puerto Rico · full · 50 words

> Indicators, near Rincon in Puerto Rico, is a point break over a rocky bottom. The shore faces west, and swell reaches it from south round to north-northeast.
>
> Look for a north-northwest swell; the offshore wind is from the east. Wave readings come from the Rincon buoy, just 2 km away.
>
> Nearby spots: Maria's (1 km), Rincon Domes (1 km) and Steps Beach Rincon (1 km).
>

<sub>Live today: Indicators is a point break in Puerto Rico over a rock bottom. Its nearest wave buoy is the Rincon buoy (NDBC 41115), 2 km away, and its tides come from NOAA's Mayaguez station, 20 km away. Nearby spots: Maria's (1 km), Rincon Domes (1 km) and Steps Beach Rincon (1 km).</sub>

<sub>Facts used: town: Rincon (GeoNames within 5 km, a Census place); break type: point (researched); bottom: rock (researched); our data: facing west, window south–north-northeast, best swell north-northwest, offshore east; buoy: NDBC 41115 Rincon, 2 km; nearby: 3 within 25 km</sub>

**12. Kiahuna Beach** · Hawaii · short · 36 words

> Kiahuna Beach, near Koloa in Hawaii, faces southwest and takes swell from east round to west. Its bottom is sand.
>
> The swell it wants comes from the south, and the offshore wind is from the northeast.
>
> Nearby spots: Poipu Beach (1 km) and Pakala (21 km).
>

<sub>Live today: Kiahuna Beach is a surf spot in Hawaii over a sand bottom. Its tides come from NOAA's Nawiliwili station, 14 km away. Nearby spots: Poipu Beach (1 km) and Pakala (21 km).</sub>

<sub>Facts used: town: Koloa (GeoNames within 5 km, a Census place); bottom: sand (researched); our data: facing southwest, window east–west, best swell south, offshore northeast; nearby: 2 within 25 km</sub>

**13. Kiawah Island Beach** · South Carolina · short · 49 words

> Kiawah Island Beach, on the South Carolina coast, faces south-southeast and takes swell from east round to southwest.
>
> The swell it wants comes from the south-southeast, and the offshore wind is from the north-northwest. There's a live cam from EarthCam, and wave readings come from the nearest offshore buoy.
>
> Nearby spots: Folly Beach Pier (18 km), Edisto Beach (20 km) and Folly Beach Washout (22 km).
>

<sub>Live today: Kiawah Island Beach is a surf spot in South Carolina. Its nearest wave buoy is NDBC buoy 41076, 44 km away, and its tides come from NOAA's Kiawah River Bridge station, 1 km away. This page has a live cam from EarthCam. Nearby spots: Folly Beach Pier (18 km), Edisto Beach (20 km) and Folly Beach Washout (22 km).</sub>

<sub>Facts used: our data: facing south-southeast, window east–southwest, best swell south-southeast, offshore north-northwest; buoy: NDBC 41076, 44 km; cam: EarthCam (cam list); nearby: 3 within 25 km</sub>

**14. Stone Harbor** · New Jersey · full · 59 words

> Stone Harbor is a beach break on a sand bottom in New Jersey. It faces southeast, with a swell window from northeast round to south.
>
> It wants an east-southeast swell and a northwest wind, which blows offshore. There's a live cam from Stone Harbor Property Owners Association, and the nearest buoy is the Bethany Beach buoy, 61 km away.
>
> Nearby spots: North Wildwood (5 km), 30th Street Pier (7 km) and Avalon NJ (7 km).
>

<sub>Live today: Stone Harbor is a beach break in New Jersey over a sand bottom. Its nearest wave buoy is the Bethany Beach buoy (NDBC 44084), 61 km away, and its tides come from NOAA's Stone Harbor, Great Channel station, 1 km away. This page has a live cam from Stone Harbor Property Owners Association. Nearby spots: North Wildwood (5 km), 30th Street Pier (7 km) and Avalon NJ (7 km).</sub>

<sub>Facts used: break type: beach (researched); bottom: sand (researched); our data: facing southeast, window northeast–south, best swell east-southeast, offshore northwest; buoy: NDBC 44084 Bethany Beach, 61 km; cam: Stone Harbor Property Owners Association (cam list); nearby: 3 within 25 km</sub>

**15. Gordon Pond** · Delaware · short · 39 words

> Gordon Pond, near Rehoboth Beach in Delaware, faces east and takes swell from northeast round to south-southeast.
>
> It works best on an east-southeast swell, with an offshore wind from the west. The nearest buoy is the Bethany Beach buoy.
>
> Nearby spots: Rehoboth Beach (4 km), Dewey Beach (6 km) and Indian River Inlet (16 km).
>

<sub>Live today: Gordon Pond is a surf spot in Delaware. Its nearest wave buoy is the Bethany Beach buoy (NDBC 44084), 24 km away, and its tides come from NOAA's Rehoboth Beach station, 4 km away. Nearby spots: Rehoboth Beach (4 km), Dewey Beach (6 km) and Indian River Inlet (16 km).</sub>

<sub>Facts used: town: Rehoboth Beach (GeoNames within 5 km, a Census place); our data: facing east, window northeast–south-southeast, best swell east-southeast, offshore west; buoy: NDBC 44084 Bethany Beach, 24 km; nearby: 3 within 25 km</sub>

**16. Dania Beach Pier** · Florida · full · 67 words

> Dania Beach Pier, in Florida, is a beach break on a mixed bottom. The shore faces east, and swell reaches it from north-northeast round to east-southeast and from southeast to south. Swell from between those does not get in.
>
> Look for an east swell; the offshore wind is from the west. There's a live cam from Live Beaches, and wave readings come from the Hollywood Beach buoy.
>
> Nearby spots: Spoils (4 km), Fort Lauderdale Beach (10 km) and Sunny Isles (14 km).
>

<sub>Live today: Dania Beach Pier is a beach break in Florida over a mixed bottom. Its nearest wave buoy is the Hollywood Beach buoy (NDBC 41122), 7 km away, and its tides come from NOAA's Whiskey Creek, south entrance, ICWW station, 1 km away. This page has a live cam from Live Beaches. Nearby spots: Spoils (4 km), Fort Lauderdale Beach (10 km) and Sunny Isles (14 km).</sub>

<sub>Facts used: break type: beach (researched); bottom: mixed (researched); our data: facing east, window north-northeast–east-southeast + southeast–south, best swell east, offshore west; buoy: NDBC 41122 Hollywood Beach, 7 km; cam: Live Beaches (cam list); nearby: 3 within 25 km</sub>

**17. Matagorda Beach** · Texas · short · 43 words

> Matagorda Beach, on the Texas coast, faces south-southeast and takes swell from east-northeast round to southwest.
>
> The swell it wants comes from the south-southeast, and the offshore wind is from the north-northwest. Wave readings come from the nearest offshore buoy, 102 km away.
>

<sub>Live today: Matagorda Beach is a surf spot in Texas. Its nearest wave buoy is NDBC buoy 42032, 102 km away, and its tides come from NOAA's East Matagorda station, 11 km away.</sub>

<sub>Facts used: our data: facing south-southeast, window east-northeast–southwest, best swell south-southeast, offshore north-northwest; buoy: NDBC 42032, 102 km</sub>

**18. Pools** · Puerto Rico · full · 57 words

> Pools, near Rincon in Puerto Rico, is a reef break over a rocky bottom with lefts as well as rights. The shore faces north-northwest, and swell reaches it from south-southwest to north-northeast.
>
> It works best on a west-northwest swell, with an offshore wind from the south-southeast. Wave readings come from the Rincon buoy, just 2 km away.
>
> Nearby spots: Sandy Beach (1 km), Rincon Domes (1 km) and Indicators (1 km).
>

<sub>Live today: Pools is a reef break in Puerto Rico with both lefts and rights over a rock bottom. Its nearest wave buoy is the Rincon buoy (NDBC 41115), 2 km away, and its tides come from NOAA's Mayaguez station, 20 km away. Nearby spots: Sandy Beach (1 km), Rincon Domes (1 km) and Indicators (1 km).</sub>

<sub>Facts used: town: Rincon (GeoNames within 5 km, a Census place); break type: reef (researched); from the research quote: lefts and rights; bottom: rock (researched); our data: facing north-northwest, window south-southwest–north-northeast, best swell west-northwest, offshore south-southeast; buoy: NDBC 41115 Rincon, 2 km; nearby: 3 within 25 km</sub>

**19. Charlestown Town Beach** · Rhode Island · short · 65 words

> Charlestown Town Beach is in Rhode Island. It faces southeast, with a swell window from east to south-southeast and from south to southwest. Between those, the swell window is closed.
>
> Swell from the south-southeast lines it up best; wind from the northwest blows offshore. There's a live cam from Town of Charlestown RI, and the nearest buoy is the Block Island buoy, 61 km away.
>
> Nearby spots: Breachway (1 km), East Beach (1 km) and Moonstone Beach RI (6 km).
>

<sub>Live today: Charlestown Town Beach is a surf spot in Rhode Island. Its nearest wave buoy is the Block Island buoy (NDBC 44097), 61 km away, and its tides come from NOAA's Weekapaug Point, Block Island Sound station, 12 km away. This page has a live cam from Town of Charlestown RI. Nearby spots: Breachway (1 km), East Beach (1 km) and Moonstone Beach RI (6 km).</sub>

<sub>Facts used: our data: facing southeast, window east–south-southeast + south–southwest, best swell south-southeast, offshore northwest; buoy: NDBC 44097 Block Island, 61 km; cam: Town of Charlestown RI (cam list); nearby: 3 within 25 km</sub>

**20. La Push Second Beach** · Washington · short · 47 words

> La Push Second Beach sits on the Washington coast. Facing southwest, it is open to swell from south-southeast round to northwest.
>
> A southwest swell is the one to wait for, and a northeast wind is offshore. The nearest buoy is the Cape Elizabeth buoy, 60 km away.
>
> Nearby spots: La Push Third Beach (3 km), La Push First Beach (3 km) and Rialto Beach (4 km).
>

<sub>Live today: La Push Second Beach is a surf spot in Washington. Its nearest wave buoy is the Cape Elizabeth buoy (NDBC 46041), 60 km away, and its tides come from NOAA's La Push, Quillayute River station, 1 km away. Nearby spots: La Push Third Beach (3 km), La Push First Beach (3 km) and Rialto Beach (4 km).</sub>

<sub>Facts used: our data: facing southwest, window south-southeast–northwest, best swell southwest, offshore northeast; buoy: NDBC 46041 Cape Elizabeth, 60 km; nearby: 3 within 25 km</sub>

