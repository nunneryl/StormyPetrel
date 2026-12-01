# Best swell direction: Rincón, Puerto Rico (2026-11-29)

Rincón's breaks face west but are best on N–NW swell bending round Punta Higüero. The ray-cast's
best direction pointed WNW (272–284). The windows already run to 7–31°, so they hold N and stay
unchanged. Only the best direction moves.

These are optimal overrides in `pipeline/data/spot_swell_windows.json` (Algo 2d), not holds,
because only one bearing is authored. Each entry quotes its sources. Pruning drops no arc.

**Location check.** Several guide pages share these names but are for other places, and none was
used:
- surfnerd `/steps` is in Australia.
- surf-forecast `/breaks/Indicators` is in Santa Cruz.
- surf-forecast `/breaks/Pools` is in Mexico.
- thesurfatlas's `/puerto-rico/rincon/` is California's Rincon Point.

## Changed

| Spot | Best | Sources |
|---|---|---|
| Rincon Domes | 284 → **0** | surf-forecast "from the north" (stats line NNW); surfnerd "NW - NE. Best from NE"; wannasurf "North, NorthWest"; Lush Palm "N, NW, and NE swells"; trvlcollective "North West, North, North East"; The Surf Atlas "N-NW swells" |
| Indicators | 284 → **340** | surfnerd "NW - NE. Best from N"; surf-forecast "Rincon (Indicators)" "from the north" (stats line NW); wannasurf "North, NorthWest, West"; easternlines "Best on a Northwest swell". The sources split between N and NW, so I took NNW. |
| Maria's | 284 → **315** | surfnerd "NW - NE. Best from NW"; surf-forecast "from the northwest"; wannasurf "North, NorthWest, West"; Lush Palm "Best on a NW swell"; easternlines "Works best on a Northwest swell" |
| Dogman's | 244 → **290** | surf-forecast Dogmans "the ideal swell direction is from the west northwest" (its stats line agrees); wannasurf "NorthWest, West". Both centre on WNW (292.5). Added 2026-11-30 because the two sources agree. |
| Tres Palmas | 272 → **315** | surfnerd "W - N. Best from NW"; surf-forecast "from the west northwest"; wannasurf "NorthWest, West"; easternlines "a very large Northwest swell"; Topologica "huge NW swells". The circular mean of the six sources is about 311. |

## Not changed

- **Steps Beach Rincon (284): too few sources.**
  - No guide page gives it a direction: surfnerd and surf-forecast have no Puerto Rico Steps page, and Surfline returned 403.
  - puertorico.com says the name refers to the Tres Palmas Marine Reserve. If Steps is meant as the Tres Palmas wave, it would take Tres Palmas's 315. That is a naming question, so I've left it.
- **Neighbours, noticed in passing and outside this PR:**
  - **Pools (stored 300) and Sandy Beach (stored 316):** the guides say about N.
  - **Antonio's (stored 320):** "Facing north… the full hit of the N swell systems".
