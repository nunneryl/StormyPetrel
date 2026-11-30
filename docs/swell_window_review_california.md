# Swell windows: California wrap spots (2026-11-29)

The roster-wide sample (`docs/swell_window_roster_sample.md`) found the Santa Barbara pattern in
three more places:
- the north shore of Monterey Bay (Santa Cruz);
- the Central California bays: Moss Landing, Morro Rock and Pismo;
- El Porto in the South Bay.

At each, the straight-ray cast stops the window where a ray first meets a headland:
- Point Año Nuevo, 302° from Steamer Lane and 305° from Moss Landing;
- Point Estero, 311° from Morro Rock;
- Point San Luis, 283° from Pismo;
- Point Dume, 287° from El Porto.

The guides say W and NW swell wraps in past those headlands, and at several spots that it is the
best swell.

**What changes.** Each spot is held in `spot_swell_window_holds.json` with its sources:
- **Window:** the cast arc is kept by its true sector edges, with no pad. Only the W/NW side is
  extended. The south edges are unchanged, because summer S/SW swell is documented at the
  Pleasure Point reefs, The Hook, Pismo, Manhattan Beach and Morro Bay.
- **Best direction:** it moves where two or more sources disagree with the stored value, and is
  kept where they agree.

**Sources.**
- surf-forecast.com and surfnerd.com, which are template-written; where a surf-forecast page's
  stats line contradicts its guide sentence, the table says so;
- thesurfatlas.com, americansurfmagazine.com, worldbeachguide.com and quiversurf.app;
- Mustang News (SLO County) and Easy Reader (South Bay).

**Could not be read:** wannasurf (database error) and Surfline (403). The roster's santacruz.com
guide is now 404.

## Changed

| Spot | Best | Window before → after | Sources |
|---|---|---|---|
| Steamer Lane | 216 → **270** | 181–251 (true 179–253) → **179–315** | surfnerd Slot "SW - NW (Best from W)", Point and Indicators "S - NW (Best from W)", Middle Peak "Best from NW"; surf-forecast Slot "from the west", Middle Peak "from the northwest"; worldbeachguide "NW being better for Middle Peak and Indicators, W for the slot". 270 for the complex; Middle Peak alone would be 315. |
| Cowell's | 204 → **270** | 181–231 → **179–315** | surf-forecast Cowells Cove "from the west" (its stats line says SSW); surfnerd "S - NW (Best from W)"; American Surf Magazine "does like a south or west swell". |
| Mitchell's Cove | 216 → **290** | 181–251 → **179–335** | surf-forecast "from the northwest", winter; surfnerd "S - N (Best from W)"; Quiver "W and NW swells". |
| Natural Bridges | 224 → **315** | 177–271 → **175–345** | surf-forecast "from the northwest", winter; surfnerd "W - N (Best from NW)", "a winter-leaning wave"; The Surf Atlas "fall W swells". |
| Pleasure Point | 224 kept | 189–259 → **187–315** | best: surf-forecast First Peak SW, surfnerd "Best from SW". Window: surfnerd "S - NW"; The Surf Atlas "any W and NW swells that come in from September to March"; American Surf Magazine "Northwest swells are great for Pleasure Point". |
| Sewer Peak | 224 kept | 189–259 → **187–315** | surf-forecast SW; surfnerd "Sewer Peak… best on south and west swells", "S - NW". |
| First Peak | 220 kept | 189–255 → **187–315** | surf-forecast SW; surfnerd "holds a variety of swell angles", "S - NW". |
| Second Peak | 220 kept | 189–255 → **187–315** | surf-forecast SW; surfnerd "S - NW"; The Surf Atlas W and NW. |
| 38th Avenue (Jack's) | 220 kept | 189–251 → **187–315** | surf-forecast Insides SW; Quiver "south and west swells"; The Surf Atlas "smaller fall W and NW wrap ins". |
| The Hook | 220 kept | 189–251 → **187–315** | surf-forecast 41st Ave SSW; surfnerd "S - NW (Best from SW)"; The Surf Atlas "the usuall big NW pulse, but sometimes on S swells too". |
| Moss Landing | 256 → **290** | 221–295 → **219–335** | surf-forecast "from the northwest", winter; surfnerd "S - N (Best from W)"; The Surf Atlas "gnarly with winter NWerlies". 290 sits between the two. |
| Morro Rock | 248 → **290** (315 until 2026-11-30) | 201–299 → **199–330** | surf-forecast "from the northwest", autumn and winter; surfnerd "S - N (Best from NW)"; Mustang News "the best swells come from the west" (Morro Bay). |
| Pismo Beach Pier | 232 kept | 193–275 → **191–315** | best: surfnerd "S - NW (Best from SW)", Mustang News SW. Window: surfnerd "S - NW"; surf-forecast "from the west northwest", winter. |
| El Porto | 232 → **265** (290 until 2026-11-30) | 189–279 → **187–310** | surf-forecast "The best swell directions are from the NW to WNW… SW swells get mostly blocked by Palos Verdes Peninsula and the southern Channel Islands" (its stats line says SW); surfnerd "a northwest swell magnet", "S - NW"; Easy Reader "Everything from a 180 degree south to a 300 degree Northwest can get in here". |

## Softened after star preview run 91 (2026-11-30)

The guides for these two are split between NW and a south swell, so each best direction sits between the two, as at Moss Landing and Mitchell's Cove.

- **El Porto, 290 → 265.** At 290, run 91 had 76 hours down on S–SW swell, at −1 to −1.5. These sources list south and south-west swell as workable:
  - surfnerd, "S-WSW-NW";
  - Easy Reader, "Everything from a 180 degree south to a 300 degree Northwest";
  - surf-forecast's own stats line, "a Southwest swell";
  - The Surf Atlas, Manhattan Beach: "Works in SW and NW swells".
- **Morro Rock, 315 → 290.** At 315, run 91 had −2 on a 207° swell. These sources support a softer best:
  - worldbeachguide, Morro Bay: "Works best on summer S swells";
  - surfnerd's workable range, "S - N";
  - Mustang News, "the best swells come from the west".

The windows are unchanged.

## Not changed

- **Too few sources:** Wind and Sea, New Brighton Reef and Toes Over.
  - Wind and Sea and New Brighton Reef have no guide page under their names; only their
    neighbours do.
  - Toes Over's only text is the roster's santacruz.com quote, and that page is gone.
  - Each keeps its cast window.
- **Manhattan Beach Pier:** surf-forecast SW and surfnerd W agree closely enough with the stored
  236. Its window could reach about 305, but it was not in this PR's scope.

## Limits

- Very long-period W/NW swell is partly shadowed by the shelf off the headlands. As with Santa
  Barbara, the window can't express a period-dependent rule.
- Every source gives a deep-water direction, while the model direction rated at these NWPS spots
  is taken a few kilometres out. That frame difference is the caveat recorded in
  `spot_swell_windows.json`.
