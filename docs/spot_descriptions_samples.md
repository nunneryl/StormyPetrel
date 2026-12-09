# Spot descriptions: 12 samples (draft, nothing live)

Draft for review. No live description changes: the site's descriptions are still written by the template in `pipeline/descriptions.py` on every pipeline run.

## The rules these follow

- **Facts only from what we can stand behind:**
  - the roster's break type and bottom, only where their source is reviewed, researched or scraped (`descriptions.STATED_SOURCES`);
  - from that research, only a plain left/right and exposed/sheltered (`evidence_traits`), never its other details or wording;
  - a tide preference only where it is researched;
  - our own data: which way the beach faces, the swell window, the best swell direction, the offshore wind, the nearest buoy and tide station, and the cam.
- **Never stated:** hazards, crowds, localism, parking or history, a model-recall field, or an unattributed tide preference.
- **The town:**
  - from the spot's own name where it has one;
  - otherwise the nearest populated place in GeoNames (the `reverse_geocoder` package the pipeline already lists);
  - each sample says which.
- **Shape:** two short paragraphs, 80-140 words. Thin spots get less rather than padding.
- **Paragraph 2:** says the Optimal conditions card's swell, wind and tide in plain words, alongside the window and the buoy, not as its four rows.
- **Voice:** no marketing words. Each sample is checked for a list of them, and none is used.

## How many can have a full description

- **647 active spots** in the roster: 649 entries, less 2 marked not a surf spot.
- **Full description possible: 435.**
  - This needs a sourced break type plus a sourced bottom or a plain left/right or exposed/sheltered trait, so paragraph 1 can say what the break is.
  - 123 of these also have a researched tide preference.
- **Short: 212.**
  - 184 of these have no sourced break type at all; the rest have a break type with nothing more about it.
  - A short one says where the spot is, which way it faces, what swell reaches it, its best swell and wind, and its buoy and cam, in about 50-70 words.
  - 167 spots have no sourced fact beyond our own data, close to the 168 that now just repeat the card.

| Region | Full | Short |
|---|---|---|
| Delaware | 2 | 4 |
| Florida Atlantic | 32 | 26 |
| Georgia | 3 | 3 |
| Gulf | 9 | 27 |
| Hawaii | 52 | 3 |
| Long Island | 12 | 18 |
| Maryland | 2 | 1 |
| NC south | 5 | 12 |
| New England | 58 | 18 |
| New Jersey | 34 | 23 |
| NorCal | 60 | 15 |
| Oregon | 18 | 2 |
| Outer Banks | 2 | 20 |
| Puerto Rico | 20 | 4 |
| SoCal | 110 | 15 |
| South Carolina | 6 | 12 |
| Virginia | 3 | 2 |
| Washington | 7 | 7 |

## The samples

Richness: 3 rich (Deerfield Beach Pier, Leadbetter Beach, Davenport Landing), 3 thin (Duck Pier, Nye Beach, Queens), and 6 in between.

### 1. Manasquan Inlet (New Jersey): inlet (beach break), middle

**New** (90 words):

> Manasquan Inlet, by Point Pleasant Beach, is an exposed beach break over sand. The shore here faces east, and the swell window runs from east-northeast all the way round to south, so most Atlantic swells have a way in.
>
> The one to wait for comes out of the east-southeast, ideally with a west wind blowing straight offshore and the tide somewhere around the middle. The nearest wave buoy is New York Harbor Entrance, 41 km away; NOAA's tide station sits right at the inlet, and a SurfChex camera watches it.

**Current:**

> Manasquan Inlet is an exposed beach break in New Jersey over a sand bottom. It works best around mid tide. Its nearest wave buoy is the New York Harbor Entrance buoy (NDBC 44065), 41 km away, and its tides come from NOAA's Manasquan Inlet, USCG Station station, 1 km away. This page has a live cam from SurfChex. Nearby spots: Point Pleasant Beach (2 km), Bay Head (3 km) and Sea Girt (3 km).

**Facts used:**

- town: GeoNames nearest place (Point Pleasant Beach)
- break type: beach (researched: surf-forecast.com)
- bottom: sand (researched: swell-intel.com)
- exposed (research text, evidence_traits)
- tide: mid (researched)
- faces 80° E (manual)
- swell window 57°-183° (NWPS)
- best swell 120° ESE
- offshore wind 260° W
- buoy NDBC 44065, 41 km
- tide station: Manasquan Inlet, USCG Station, 0.1 km
- cam: SurfChex (cam_seed.json)

### 2. Turtle Cove Montauk (Long Island, NY): point, middle

**New** (87 words):

> Turtle Cove is a right-hand point break over rock in Montauk, New York. Its shore faces east-southeast, and it takes swell from a wide arc, east-northeast through to southwest.
>
> Southeast swell lines it up best. When that comes with a west-northwest wind, the wind is blowing offshore and the faces stay clean. The closest wave reading is the Block Island buoy, 63 km away, so allow for the distance when you read it. Tide times come from NOAA's Fort Pond Bay station in Montauk, 8 km away.

**Current:**

> Turtle Cove Montauk is a right-hand point break in New York over a rock bottom. Its nearest wave buoy is the Block Island buoy (NDBC 44097), 63 km away, and its tides come from NOAA's Montauk, Fort Pond Bay station, 8 km away. Nearby spots: Radars (1 km), Montauk Point (1 km) and Ditch Plains (5 km).

**Facts used:**

- town: GeoNames nearest place (Montauk), also in the spot's name
- break type: point (researched: swell-intel.com)
- bottom: rock (researched: swell-intel.com)
- right-hand (research text, evidence_traits)
- faces 121° ESE (manual)
- swell window 77°-215° (NWPS)
- best swell 144° SE
- offshore wind 301° WNW
- buoy NDBC 44097, 63 km
- tide station: Montauk, Fort Pond Bay, 8 km
- tide preference NOT used (unattributed)

### 3. Duck Pier (Outer Banks, NC): pier (type not sourced), thin

**New** (66 words):

> Duck Pier is on the North Carolina shore at Duck, where the beach faces east-northeast. Swell can reach it from due north round to south-southeast.
>
> It is at its best when the swell comes from the east-northeast, square to the beach, and the wind is from the west-southwest, offshore. The Duck FRF buoy is only 4 km away, close enough to read as the spot's own.

**Current:**

> Duck Pier is a surf spot in North Carolina. Its nearest wave buoy is the Duck FRF buoy (NDBC 44056), 4 km away, and its tides come from NOAA's Duck Pier station, 1 km away. Nearby spots: Kitty Hawk Pier (10 km), Black Pelican (14 km) and Avalon Pier (17 km).

**Facts used:**

- town: from the spot's name (GeoNames gives Southern Shores)
- faces 72° ENE (manual)
- swell window 353°-147° (NWPS)
- best swell 68° ENE
- offshore wind 252° WSW
- buoy NDBC 44056, 4 km
- break type and bottom NOT used (model recall)
- tide preference NOT used (unattributed)

### 4. Deerfield Beach Pier (Florida Atlantic): pier (beach break), rich

**New** (100 words):

> The beach break beside Deerfield Beach Pier is exposed, sand-bottomed and throws both lefts and rights. The beach faces almost due east. It is open from north-northeast to south, apart from a narrow slice to the southeast, between 127° and 145°, that swell does not get through.
>
> An east swell running straight onto the sand is the one it wants, and a west wind is offshore. The tide is not a factor: it works at every stage. The City of Deerfield Beach has a live cam on the water, and the nearest buoy is off Hollywood Beach, 35 km away.

**Current:**

> Deerfield Beach Pier is an exposed beach break in Florida with both lefts and rights over a sand bottom. It works at all stages of the tide. Its nearest wave buoy is the Hollywood Beach buoy (NDBC 41122), 35 km away, and its tides come from NOAA's Deerfield Beach, Hillsboro River station, 1 km away. This page has a live cam from City of Deerfield Beach. Nearby spots: Hillsboro Beach (1 km), Boca Raton Inlet (2 km) and Palmetto Pavilion (4 km).

**Facts used:**

- town: from the spot's name (GeoNames gives Hillsboro Beach)
- break type: beach (researched: surfguru.com)
- bottom: sand (researched: surfguru.com)
- exposed; lefts and rights (research text, evidence_traits)
- tide: all (researched)
- faces 89° E (manual)
- swell window 17°-127° and 145°-175° (NWPS)
- best swell 96° E
- offshore wind 269° W
- buoy NDBC 41122, 35 km
- cam: City of Deerfield Beach

### 5. Madeira Beach (Gulf (Florida)): beach, middle

**New** (88 words):

> Madeira Beach is an exposed beach break on the Gulf, over sand, with peaks that go left and right. The shore faces southwest and is open to swell from due south round to west-northwest.
>
> It lines up best on a southwest swell, and the offshore wind is a northeasterly. The Egmont Channel Entrance buoy, 26 km away, is the closest wave reading, and a USGS camera from its St. Petersburg coastal science center looks over the beach. Tide times come from NOAA's Long Key station, 6 km away.

**Current:**

> Madeira Beach is an exposed beach break in Florida with both lefts and rights over a sand bottom. Its nearest wave buoy is the Egmont Channel Entrance buoy (NDBC 42098), 26 km away, and its tides come from NOAA's Long Key, 0.5mi N. of Corey Causeway station, 6 km away. This page has a live cam from USGS St. Petersburg Coastal & Marine Science Center. Nearby spots: Redington Pier (2 km), Treasure Island FL (6 km) and St. Pete Beach (8 km).

**Facts used:**

- town: GeoNames nearest place (Madeira Beach), also the spot's name
- break type: beach (researched: surfguru.com)
- bottom: sand (researched: surfguru.com)
- exposed; lefts and rights (research text, evidence_traits)
- faces 225° SW (manual)
- swell window 169°-299° (NWPS)
- best swell 232° SW
- offshore wind 45° NE
- buoy NDBC 42098, 26 km
- tide station: Long Key, 0.5mi N. of Corey Causeway, 6 km
- cam: USGS St. Petersburg Coastal & Marine Science Center
- tide preference: none held

### 6. Destin Jetty (Gulf (Florida panhandle)): jetty, middle (thin side)

**New** (82 words):

> Destin Jetty is a jetty break in Destin, on a south-facing stretch of the Florida panhandle. It is open to swell from east-southeast round to west.
>
> A straight south swell is ideal, with a north wind blowing offshore. The nearest wave buoy, off Orange Beach, is 106 km away, so treat it as a read on the Gulf rather than on this jetty. NOAA's East Pass station, 2 km away, gives the tide times, and the Destin Chamber runs a live cam.

**Current:**

> Destin Jetty is a jetty break in Florida. Its nearest wave buoy is the Orange Beach buoy (NDBC 42012), 106 km away, and its tides come from NOAA's East Pass (Destin) station, 2 km away. This page has a live cam from Destin Chamber. Nearby spots: Okaloosa Island Pier (8 km).

**Facts used:**

- town: GeoNames nearest place (Destin), also in the spot's name
- break type: jetty (reviewed)
- faces 184° S (manual)
- swell window 104°-264° (NWPS)
- best swell 184° S
- offshore wind 4° N
- buoy NDBC 42012, 106 km
- tide station: East Pass (Destin), 2 km
- cam: Destin Chamber
- bottom NOT used (model recall)
- tide preference NOT used (unattributed)

### 7. Leadbetter Beach (SoCal): point, rich

**New** (101 words):

> Leadbetter Beach, in Santa Barbara, is a right-hand point break over a mixed bottom. The beach itself faces southeast, yet its best swell arrives from the west, well round from straight on, so the waves come to it along the point rather than square to the sand.
>
> Its swell window has two openings: a narrow one from the southeast and a wider one from south-southwest to west-northwest. Swell from due south, between them, does not reach it. Look for a west swell, a northwest wind offshore and a low to mid tide. The East Santa Barbara buoy is 22 km away.

**Current:**

> Leadbetter Beach is a right-hand point break in California over a mixed bottom. It works best from low to mid tide. Its nearest wave buoy is the East Santa Barbara buoy (NDBC 46053), 22 km away, and its tides come from NOAA's Santa Barbara station, 1 km away. Nearby spots: Sandspit (1 km), Mesa Lane (3 km) and Hammonds (6 km).

**Facts used:**

- town: GeoNames nearest place (Santa Barbara)
- break type: point (researched: surfnerd.com)
- bottom: mixed (researched: surfnerd.com)
- right-hand (research text, evidence_traits)
- tide: low to mid (researched)
- faces 144° SE (manual)
- swell window 127°-166° and 202°-290° (NWPS)
- best swell 265° W
- offshore wind 324° NW
- buoy NDBC 46053, 22 km
- inferred, not sourced: the best swell (265°) is 121° round from the way the beach faces (144°), hence 'along the point rather than square to the sand'

### 8. The Wedge (SoCal): jetty, middle

**New** (91 words):

> The Wedge is a jetty break over sand at the entrance to Newport Bay. The beach faces south-southwest, and the swell window comes in two parts: south-southeast to southwest, and a narrow slot from west-southwest to west.
>
> Its best swell comes from the south-southwest, almost straight on. A north-northeast wind is the offshore one. Its swell window is read from CDIP's nearshore MOP model rather than from NWPS. San Pedro South, 28 km away, is the nearest wave buoy, and NOAA's tide station sits at the harbour entrance, 1 km off.

**Current:**

> The Wedge is a jetty break in California over a sand bottom. Its nearest wave buoy is the San Pedro South buoy (NDBC 46253), 28 km away, and its tides come from NOAA's Newport Bay Entrance, Corona del Mar station, 1 km away. Nearby spots: Corona Del Mar (1 km), Newport Beach (3 km) and Newport Point (4 km).

**Facts used:**

- town: the NOAA tide station's name, Newport Bay Entrance (GeoNames gives the San Joaquin Hills census area)
- break type: jetty (researched: mondo.surf)
- bottom: sand (researched: mondo.surf)
- faces 210° SSW (manual)
- swell window 153°-232° and 256°-279° (CDIP MOP)
- best swell 212° SSW
- offshore wind 30° NNE
- buoy NDBC 46253, 28 km
- tide station: Newport Bay Entrance, Corona del Mar, 1 km
- tide preference NOT used (unattributed)

### 9. Davenport Landing (NorCal): reef, rich

**New** (87 words):

> Davenport Landing is a left-hand reef break over rock near Davenport, on the Santa Cruz County coast. The coast here faces southwest, open to swell from due south round to west-northwest.
>
> A southwest swell lines it up best, and the wind you want is from the northeast, blowing offshore. This is a low-tide spot, so plan your session around the low. The Monterey buoy, 31 km away, gives the nearest wave reading; tide times come from NOAA's Año Nuevo Island station, 15 km up the coast.

**Current:**

> Davenport Landing is a left-hand reef break in California over a rock bottom. It works best around low tide. Its nearest wave buoy is the Monterey buoy (NDBC 46042), 31 km away, and its tides come from NOAA's Ano Nuevo Island station, 15 km away. Nearby spots: Scotts Creek (5 km), 4 Mile (8 km) and 3 Mile (9 km).

**Facts used:**

- town: from the spot's name (GeoNames gives Bonny Doon); county from GeoNames
- break type: reef (researched: yeeew.com)
- bottom: rock (researched: yeeew.com)
- left-hand (research text, evidence_traits)
- tide: low (researched)
- faces 225° SW (manual)
- swell window 169°-295° (NWPS)
- best swell 232° SW
- offshore wind 45° NE
- buoy NDBC 46042, 31 km
- tide station: Año Nuevo Island, 15 km

### 10. Nye Beach (Oregon): (type not sourced), thin

**New** (54 words):

> Nye Beach is in Newport, Oregon, on a shore that faces due west. It is open to swell from south-southwest round to north-northwest.
>
> A west swell suits it best, and an east wind blows offshore. The OOI Newport Shelf buoy, 19 km away, is the nearest wave reading, and NANOOS runs a live cam.

**Current:**

> Nye Beach is a surf spot in Oregon. Its nearest wave buoy is the OOI Newport Shelf buoy (NDBC 46097), 19 km away, and its tides come from NOAA's Yaquina Uscg Sta, Newport station, 2 km away. This page has a live cam from NANOOS. Nearby spots: Agate Beach Newport (2 km), South Beach Newport (5 km) and Otter Rock (17 km).

**Facts used:**

- town: GeoNames nearest place (Newport)
- faces 270° W (manual)
- swell window 193°-327° (NWPS)
- best swell 260° W
- offshore wind 90° E
- buoy NDBC 46097, 19 km
- cam: NANOOS
- break type and bottom NOT used (model recall)
- tide preference NOT used (unattributed)

### 11. Queens Waikiki (Hawaii (Oahu)): (type not sourced), thin

**New** (63 words):

> Queens breaks over a mixed bottom off Waikiki, in Honolulu. The shore faces southwest, and swell reaches it from south-southeast round to west.
>
> Its best swell comes from the south-southwest, and a northeast wind blows offshore. The Pearl Harbor Entrance buoy, 14 km away, is the closest wave reading, and a live cam from the Waikiki Beach Marriott looks out over the water.

**Current:**

> Queens Waikiki is a surf spot in Hawaii over a mixed bottom. Its nearest wave buoy is the Pearl Harbor Entrance buoy (NDBC 51211), 14 km away, and its tides come from NOAA's Honolulu station, 5 km away. This page has a live cam from Waikiki Beach Marriott. Nearby spots: Canoes Waikiki (1 km), Publics Waikiki (1 km) and Kaisers (2 km).

**Facts used:**

- town: Waikiki from the spot's name; Honolulu from GeoNames
- bottom: mixed (researched: mondo.surf)
- faces 233° SW (manual)
- swell window 157°-267° (NWPS)
- best swell 212° SSW
- offshore wind 53° NE
- buoy NDBC 51211, 14 km
- cam: Waikiki Beach Marriott
- break type NOT used (model recall)
- tide preference NOT used (unattributed)

### 12. Matunuck (New England (Rhode Island)): reef, middle

**New** (86 words):

> Matunuck, on the Rhode Island shore, is a sheltered reef break over a mixed bottom. It faces south, with a swell window that runs from east round to west-southwest.
>
> Straight south swell suits it, with a north wind blowing offshore, and it works at every stage of the tide. Ocean Mist runs a live cam here. The closest wave reading is the Block Island buoy, 57 km away, and tide times come from NOAA's station at Point Judith's Harbor of Refuge, 5 km along the shore.

**Current:**

> Matunuck is a sheltered reef break in Rhode Island over a mixed bottom. It works at all stages of the tide. Its nearest wave buoy is the Block Island buoy (NDBC 44097), 57 km away, and its tides come from NOAA's Point Judith, Harbor of Refuge station, 5 km away. This page has a live cam from Ocean Mist. Nearby spots: Deep Hole (1 km), Marys (1 km) and East Matunuck State Beach (1 km).

**Facts used:**

- town: the spot's own name (Matunuck is the village); GeoNames gives Wakefield-Peacedale
- break type: reef (researched: surf-forecast.com)
- bottom: mixed (researched: yeeew.com)
- sheltered (research text, evidence_traits)
- tide: all (researched)
- faces 175° S (manual)
- swell window 95°-255° (NWPS)
- best swell 175° S
- offshore wind 355° N
- buoy NDBC 44097, 57 km
- tide station: Point Judith, Harbor of Refuge, 5 km
- cam: Ocean Mist

## Before any of this goes live: questions for you

1. **Nearby spots.** Today every description ends with "Nearby spots: A (n km), B (n km)". The spot page turns those names into links (`frontend/lib/spotDescription.ts`), and nothing else on the page lists them. The samples leave the sentence out, which would lose those links. Options:
   - keep it as a short third line;
   - or give nearby spots their own small list on the page.
2. **How to write 435 full and 212 short ones.** These 12 were written by hand from the facts listed. The pipeline writes descriptions from a template on every run, and a model was tried in 2026-10 and dropped because it produced self-talk on the thinnest spots (`pipeline/descriptions.py`, "Why a template, not a model"). Two ways forward:
   - a richer template with several phrasings per fact, chosen per spot, so neighbours don't read alike. It stays checkable and needs no new process;
   - written once per spot from the same facts (by hand or with a model), each checked against its fact list and stored with it, and rewritten only when a fact changes.
3. **Inferences.** A few lines reason from our numbers rather than state them, such as Leadbetter's swell coming "along the point". They are marked in the fact lists. Say whether that kind of line is welcome or should go.

