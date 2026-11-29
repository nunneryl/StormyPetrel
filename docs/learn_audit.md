# Learn section audit (2026-11-29)

A read-only audit of `/learn` against how the site works, done before launch. It is the plan for
three PRs: **L** fixes the six existing pages, **M** adds "How to read a spot page" and "What the
stars mean", **N** adds "Surf height vs buoy height" and "Where our numbers come from" and retires
the forecasts article. Line references are to `main` at `ab37a06` (2026-11-29); PR L moves them.

Severity: **High** says something false about how this site works; **Medium** is outdated or
misleading; **Low** is wording.

**Bottom line.** The forecasts article and its star widget describe a different product: a human
overlay layer, star ratings scaled to each spot's potential, decimal stars. The swell-direction
calculator uses a direction rule the pipeline rejected, and it scores its own Rincon preset as
"Scraps" at Rincon's best direction. The wind article teaches knots, but the site shows mph, and
its HRRR paragraph misstates where the site's wind comes from. The buoys article teaches labels
and a freshness rule the site's buoy box doesn't follow. Every stated read time is about 1.6 to
2.3 times too long. No internal links are broken.

---

## 1. How the site works (from the code)

The roster has 648 spots (`pipeline/spots_enriched.json`, the same keys as
`pipeline/data/spot_descriptions.json`).

### Wave height

- **Where heights come from.** 600 spots use NWPS (`swell_window_source=nwps`) and 48 use
  `cdip_mop`.
  - The MOP spots are California spots, not all Southern California: 37 are south of 34.5°N, and
    they reach 40.77°N (Mavericks is one).
- **NWPS override.** `nwps_nearshore.py:1-28` and `:1091-1118`. It takes the height from the NWPS
  CG1 nearshore node out to f144 (`HORIZON_MAX_FH=144`, line 120).
  - Swell direction and period come from WW3 partitions. The hours are tagged
    `nwps_height_ww3_dir` (`:65-72`, `:1110-1111`).
  - The swell window only chooses which partition to use. It never cuts the NWPS height
    (`:1106-1108`).
- **WW3.** WW3 partitions are the default path inside `rate_spot` (`interpret.py:1590-1660`). WW3
  hours use the period factor of 1.0 to 1.25 (`interpret.py:112-119`).
- **MOP is nowcast only.** It covers hours near now (`mop.py:220-260`, `:486-487`).
  `heightBasis.ts:42-45` says "AS OF 2026-09-28 NO READER SEES A 'cdip' ROW", so the 48 MOP spots
  show model estimates.
- **Displayed height.** At uncalibrated spots on NWPS hours, the shown height is the NWPS height
  carried to its breaking point (breaks at 0.78 × depth) and scaled by 0.70 (`surf_height.py:1-24`,
  `SURF_K=0.70` at line 42). Display only; the stars never read `face_ft`.
- **Calibration.** 141 California spots have their displayed height divided by a per-spot factor
  measured against CDIP MOP (`face_correction.py:1-50`; `data/spot_face_factors.json` has 141
  entries). The raters size these spots on face × M / F.

### Labels and units

- **Height label.** `HEADLINE_HEIGHT_LABEL = 'Surf height'` and the column `'Surf (ft)'`
  (`heightBasis.ts:63-65`). It was "Swell height" until 2026-10-27.
  - Each height carries a basis badge: "Calibrated to CDIP's nearshore model", "CDIP nearshore
    height" or "Model estimate" (`:123-127`). It links to `/blog/methodology` (`:144`).
  - Heights are shown as ranges (`formatting.ts:59` `fmtHeightRange`).
- **Wind units.** Wind is shown in **mph** everywhere: the tile (`CurrentConditions.tsx:136-138`,
  `fmtMph` at `formatting.ts:78-81`), the grid (`ForecastGrid.tsx:142, 210`), the chart, the map and
  spot cards.
- **Spot page tiles.** Surf height, Swell, Wind, Tide, Conditions (`CurrentConditions.tsx:116-183`).
  The grid columns are Time, Rating, Surf (ft), Period, Swell, Wind, Tide (`ForecastGrid.tsx:118-126`).

### Wind

- **Sources.** HRRR covers CONUS spots only. The site uses the newest long cycle, hourly f000–f048
  (`hrrr.py:1-25`).
  - NWPS wind is used past 48 h and for Hawaii and Puerto Rico throughout (`interpret.py:2054-2068`).
    NWPS covers `hfo` and `sju` (`config.py:652, 658`).
- **Wind score.** `wind_multiplier` ranges 0.44–1.2 (`interpret.py:381-471`). Its weight in the
  geometric mean is 0.35 (`:922-927`).
- **Wind caps.** `wind_star_cap` (`interpret.py:585-680`).
  - Onshore wind of 6 m/s or more caps at 2.5 stars. The ladder caps above 13, 15, 20 and 25 kt.
  - Offshore wind above 20 kt caps at 3 stars, and above 25 kt at 2.
  - Up to 20 kt, the wind is read one knot lighter per second of period above 8 s.
  - The code says it is built directly from `/learn/wind`'s ladder (`:585-590`, `:594-596`).

### Stars

- **How they're built.** `composite_stars` (`interpret.py:947-999`): size_score of the effective
  face × the weighted geometric mean of wind^0.35 × tide^0.15 × chop^0.25 × period^0.25.
  - The result is rounded to half stars and clamped to 1–5 (`:998-999`). Under 0.5 ft is 0, FLAT
    (`:987-988`).
  - Size score is absolute height: 1 ft → 1, 4 ft → 3, 6 ft → 4, 10 ft → 5 (`:559-566`).
  - Sand beach and jetty breaks get a closeout ceiling (`:681-700`).
- **Direction gain.** cos²(offset ÷ 2) from `optimal_swell_dir`, floored at 0.25 (`:369-378`).
  - Outside the window: 0.40 within 45°, 0.15 at 45–90°, 0 beyond (`:357-365`).
  - The full-angle cos²(offset) was explicitly rejected (`:300-307`).
- **Period quality.** 0.5 at 6 s or less, 1.0 at 13 s, 1.05 at 16 s and above (`:861-869`).
- **"No data" vs FLAT.** An hour with no height, or a spot with nothing to rate direction against,
  gets `stars=None` (`interpret.py:1703-1713`; `tests/test_unrated_hours.py:1-15`). The site shows
  that as "No data" (`ratings.ts:22-27, 50-55`; `StarRating.tsx:7, 38`). A real flat hour is 0,
  FLAT.
- **Rating names.** NO DATA, FLAT, POOR … EPIC (`ratings.ts:1-10, 57-68`).

### Tide, break type, buoys

- **Tide predictions.** NOAA CO-OPS, fetched in UTC (`config.py:564-567`; `tides.py:72-74`). The
  datum is chosen MLLW first, then STND, then MSL (`config.py:571`).
- **Verified tide preferences only.** A spot's tide preference affects the rating only when its
  source is reviewed, researched or scraped (`config.py:338`; `interpret.py:474-485`).
  - Unverified preferences are hidden on the page (`provenance.ts:19-23, 56-62`).
  - Only 126 of 648 spots qualify: all 57, low_mid 23, mid 15, mid_high 13, low 12, high 6.
- **Timing-only tides.** Four Mendocino spots use Arena Cove 9416841 and show tide times only, no
  heights (`tideTiming.ts:1-13`; `CurrentConditions.tsx:153-158`).
- **Break type.** Shown with "(unverified)" unless the source is trusted (`provenance.ts:24-25,
  39-53`). 185 of 648 spots are unverified.
  - The types are beach 423, reef 114, jetty 45, point 42, rivermouth 6. There is no "shorebreak"
    type.
- **Nearest buoy box.** `buoyDisplay.ts:1-31, 105-150`: a 150 km limit, readings count as recent
  for 24 h, and backup buoys are used.
  - The rows are labelled "Hs", "Tp", "Dir", "Water" and the reading time
    (`app/spot/[slug]/page.tsx:450-482`). APD is not shown.
  - 49 spots have no nearest buoy.

### Cadence, horizon, people and other sources

- **Update cadence.** "updated several times a day" and buoys "throughout the day"
  (`updateCadence.ts:21-22`). Forecast runs are dispatched at 01:45, 08:15, 13:45 and 20:15 UTC
  (`docs/scheduling.md:40, 110, 120`).
- **Forecast horizon.** `CLAIMED_FORECAST_DAYS = 5`, i.e. "5-day" (`forecastClaim.ts:23-26`).
- **No human overlay.** Visitor surf reports are validation only
  (`tests/test_reports_never_feed_forecasts.py:1-6`).
  - The About page says "No one's selling you a 'forecaster's insight' upgrade"
    (`about/page.tsx:96-98`).
  - Daily `/reports` are AI-written summaries of the computed ratings (`daily_report.py:1-13`). They
    don't feed the ratings.
- **ECMWF.** `ecmwf_wam.py:1-20` stores raw `source='ecmwf'` rows: not rated, and filtered out of
  the page (`spot/[slug]/page.tsx:81-88`). It is never shown to visitors.
- **Routes under `frontend/app`.** (home), about, accuracy ("Every night we check each forecast hour
  against what the buoys measured"), admin, api, blog (+[slug]), cams, learn, map, privacy,
  region/[state], regions, reports (+[date], [date]/[region]), spot/[slug], terms.
  - There is no `/methodology` route. The methodology is the blog post `/blog/methodology`
    (`content/blog/methodology.md`, about 5,150 words, current to 27 Oct 2026).
  - `/blog/understanding-forecasts` (910 words, dated 2026-04-28) is a stale overlapping primer. It
    says "this site says 3 ft face" and "We track each spot's tide preference and reduce the rating
    outside its window".

---

## 2. The six articles

Word counts were estimated by stripping JSX from the `<article>` body, excluding References and
diagram text. Read times are hard-coded twice: in `lib/learn.ts` and again in each page header
(e.g. `swell-period/page.tsx:37`).

| Article | Lines | Prose words | Stated | @230 wpm | Plausible? |
|---|---|---|---|---|---|
| swell-period | 228 | ~810 | 8 min | 3.5 | No (2.3×) |
| swell-direction | 283 | ~1,020 | 7 min | 4.4 | No |
| wind | 371 | ~1,360 (+150 refs) | 9 min | 5.9 | No |
| tides | 316 | ~1,160 (+115 refs) | 8 min | 5.0 | No |
| buoys | 443 | ~1,470 (+155 refs) | 10 min | 6.4 | No |
| forecasts | 484 | ~1,580 (+100 refs) | 11 min | 6.9 | No |

Even adding about a minute per diagram, every stated read time is high.

None of the 16 diagrams uses live spot data. `fetchSpotsBySlug` (`lib/queries.ts:37`) is defined but
not called anywhere. The two Leaflet spot maps use the hard-coded `lib/learn-spots.ts`; `BuoyMap`
has its own hard-coded list.

### 2.1 Understanding swell period — `/learn/swell-period`

**What it covers.** Period as a sign of where a swell came from (wind swell vs groundswell,
dispersion), why period raises wave power, and why long-period swell breaks bigger (shoaling,
Komar–Gaughan). It ends with reading DPD/APD on a buoy.

**Diagrams.** None use spot data.
- `PeriodThresholds`: a static four-band period card.
- `BreakerComparison`: Komar–Gaughan breaker-height sliders.
- `SpectrumViewer`: a stylised clean vs messy spectrum with DPD/APD.

**Out of date or wrong**
- **Medium.** "Most surfers check wave height first. Period tells you more…" (`:48-50`), plus the
  deep-water vs breaking comparison (`:153-164`).
  - On this site the "Surf height" number already includes period.
    - On NWPS hours it is shoaled to its breaking point at the hour's period
      (`surf_height.py:14-24`).
    - On WW3 hours it carries the period factor (`interpret.py:112-119`).
  - A reader who applies the article's amplification to the site's number double-counts. The
    article never says so.
- **Low.** The site's shoaling is linear shoaling, breaking at 0.78 × depth, × 0.70
  (`surf_height.py`). The article's calculator uses Komar–Gaughan.
- **Low.** Internal period bands disagree.
  - The text says wind swell is "5–9 seconds" (`:70`) and groundswell "14 seconds and above"
    (`:77-78`).
  - The `PeriodThresholds` card says 5–8 s / 9–11 / 12–15 / 16+ (`PeriodThresholds.tsx:17-46`).
  - The site splits swell from wind sea at 8 s (`ndbc_spectral.py:79`) and scores period quality as
    full at 13 s, plateauing at 16 s (`interpret.py:861-866`).
- **Low.** "labeled Tp on a buoy report" (`:54`; also `lib/learn.ts:19`). NDBC labels it DPD, as
  the buoys article teaches.
  - The site's buoy box does label it "Tp" (`spot/[slug]/page.tsx:469`). The two Learn articles
    contradict each other.
- **Low (physics).** "1.56 times the period … A 16-second swell travels at about 56 mph" (`:83-86`)
  is phase speed. Swell energy arrives at group speed, 0.78·T, which the buoys article uses
  (`buoys:278`).

### 2.2 Why swell direction matters — `/learn/swell-direction`

**What it covers.** A spot's best swell angle and the energy falloff off-axis, the swell window,
refraction of long-period swell, points focusing energy vs bays spreading it, and "how to use
this".

**Diagrams.** No live data.
- `SwellDirectionMap`: a Leaflet map of six hard-coded presets (`learn-spots.ts`) plus
  `SWELL_EXTRAS` (`page.tsx:29-36`), with an off-axis energy calculator.
- `PointVsBay`: a stylised SVG ray diagram.

**Out of date or wrong**
- **Medium–High.** The energy falloff and the calculator use cos² of the angle off the spot's facing
  direction: "20 degrees off-axis: about 88%… 45 degrees: about 50%… 90 degrees: zero" (`:119-131`;
  `SwellDirectionMap.tsx:90-99`). The page then adds "Past 60 degrees is leftovers" (`:227-228`)
  and "The star rating already factors in…" (`:232-234`).
  - The site rates direction as cos²(offset ÷ 2) from the **best swell direction**, floored at 0.25
    (`interpret.py:369-378`). That gives 85% at 45°, 75% at 60° and 50% at 90°.
  - The full-angle form was rejected because it correlated less than half as well against MOP
    (`interpret.py:300-307`).
- **Medium.** Outside the window counts as zero. The text says "won't see much of it" (`:164-167`)
  and "A swell outside your window won't produce waves" (`:244`). The calculator shows 0% energy
  and "Outside the spot's swell window — blocked by land" (`SwellDirectionMap.tsx:119-120, 181,
  409`).
  - The site gives 0.40 within 45° outside and 0.15 at 45–90° (`interpret.py:357-365`).
  - At the 600 NWPS spots the window doesn't cut the height at all (`nwps_nearshore.py:1106-1108`).
- **Medium (diagram bug).** The Rincon preset faces 210° with a best swell of 290°
  (`learn-spots.ts:21`; `page.tsx:34`).
  - The calculator opens at the best direction but measures from the facing direction, 80° off, so
    it shows "Scraps", about 3% energy, at Rincon's own best swell.
- **Medium.** Preset geometry disagrees with the spot pages. The article itself says "each spot page
  shows the optimal swell direction and the swell window" (`:232-233`, true per
  `spotInfo.ts:153-161` and `SwellWindowCompass.tsx:62-66`).

  | Spot | Preset | Roster |
  |---|---|---|
  | Rincon | best 290°, window 180–300 | best 192°, window 145–192 / 228–267 |
  | Huntington | best 245° | best 204° |
  | Narragansett | faces 170°, best 150° | faces 130°, best 130° |
  | Hatteras | faces 110°, best 110° | faces 161°, best 140° |
  | Sebastian | best 55° | best 72° |

  - The presets are decoupled from the database on purpose (`page.tsx:38-43`), but readers will
    compare.
- **Low.** The `SwellDirectionMap.tsx:8-11` comment says presets come "from Supabase". They don't.
- **Low.** "We'll cover how bottom contours shape waves in a future guide" (`:99-100`): no such guide
  exists. Hatteras is "045 to 200 degrees" in the text (`:151-152`) but 30–200 in the preset and
  53–231 on the roster.

### 2.3 How Wind Makes or Breaks a Surf Session — `/learn/wind`

**What it covers.** Offshore vs onshore effects on the breaking wave, wind sea, the wind speed
ladder, cross-shore wind, period tolerance, why dawn patrol works (sea breeze), regional winds
(Santa Ana, Diablo, Sundowner, trades, Kona), how to use this, and HRRR.

**Diagrams.**
- `WindDirectionMap`: Leaflet with the same six `learn-spots.ts` presets, wind direction and speed
  sliders in **kt**, and a verdict.
- `SeaBreezeCycle`: a static 24 h SVG.

**Out of date or wrong**
- **High.** "The forecast you get from NOAA's … HRRR … updates every hour out to 18 hours"
  (`:302-306`).
  - The site uses HRRR only for CONUS, from the long cycles' f000–f048 (`hrrr.py:1-25`).
  - It uses NWPS wind after 48 h, and for Hawaii and Puerto Rico throughout
    (`interpret.py:2054-2068`). That matters because the article's trade-wind section is about
    Hawaii (`:264-272`).
  - The site refreshes several times a day, not hourly (`updateCadence.ts:21`).
- **Medium.** The ladder (`:158-183`), the period rule (`:288-291`) and the map sliders are all in
  knots. The site shows wind only in mph (`formatting.ts:78-81`; `ForecastGrid.tsx:210`;
  `CurrentConditions.tsx:136-138`).
- **Medium (missed fact).** This ladder *is* the site's star cap (`interpret.py:585-680` cites
  `/learn/wind`). The article never says so, never gives the caps (2.5 stars at 6 m/s onshore, 3
  stars offshore above 20 kt, etc.), and never mentions the "Clean / Mixed / Choppy / Blown out"
  Conditions tile.
- **Low–Medium.** "(We'll go deep on reading buoy reports in an upcoming article.)" (`:150-151`) is
  stale. `/learn/buoys` exists and isn't linked.
- **Low.** "Pipeline (which faces about 340°)" (`:266`). The map preset directly above uses 315
  (`learn-spots.ts:17`), and so does the roster.
- **Low.** The map labels the on/offshore wind component as "cross-shore"
  (`WindDirectionMap.tsx:84, 97`). Its "Blown out" threshold is 12 kt at more than 150° off; the
  site's label uses 6 m/s (11.7 kt) at 120° or more.

### 2.4 Tides and Surfing — `/learn/tides`

**What it covers.** What tides are and the semidiurnal/diurnal/mixed types, how depth reshapes a
breaking wave (McCowan 0.78), tide preference by break type (reef/point/beach/shorebreak), spring,
neap and king tides and the rule of twelfths, and how to use this.

**Diagrams.** All static or synthetic; no spot data.
- `TideBreakerVisualizer`: a reef cross-section with a tide slider.
- `BreakTypeTideWindows`: static bands for reef, point, beach and shorebreak.
- `TideSessionWindow`: an idealised curve with a preset tide band.

**Out of date or wrong**
- **Medium.** "Find your spot's tide preference first" (`:236-239`).
  - On the site, a preference is shown, and affects the stars, only at the 126 spots with a verified
    source.
  - The other 522 spot pages show "—" and their tide is rating-neutral (`provenance.ts:19-23`;
    `interpret.py:474-485`). The article never says this.
- **Medium.** The article's examples contradict the site's own verified data.
  - "Malibu works through almost any tide" (`:165`; `BreakTypeTideWindows.tsx:7`). The roster's
    *researched* preference for `malibu-surfrider-beach` is **mid_high**, which lowers the rating at
    low tide.
  - "current-driven spots like Sebastian Inlet are strongest mid-cycle" (`:226-227`).
    `sebastian-inlet` is researched as **all** tides.
- **Low.** "Shorebreak slabs" (`:183-186`) and the "Shorebreak" preset aren't a site break type.
  Jetty (45 spots) and rivermouth (6), which the site uses, aren't covered. Neither are the
  "(unverified)" marker or the four timing-only Mendocino spots.
- **Low.** The NOAA tip (`:242-253`) doesn't say the site's own tides *are* NOAA CO-OPS predictions
  (`config.py:564-567`).
- **Low.** Rincon is "mid-to-low" in the text (`:166-167`) but the diagram band spans low-mid to
  mid-high (`BreakTypeTideWindows.tsx:7`). "This session is about why…" (`:77`) should say article.

### 2.5 How to Read a Buoy Report — `/learn/buoys`

**What it covers.** What a buoy measures, the four numbers (WVHT, DPD, APD, MWD), the DPD–APD gap,
spectral breakdown, reading two buoys (with regional pairs), lead time (Cg ≈ 0.78·T), caveats, and
how to use this.

**Diagrams.**
- `BuoyReportDecoder`: a static 46086 sample.
- `SeaStateTriad`: three synthetic spectra.
- `BuoyMap`: Leaflet with 12 hard-coded stations; no site data.

**Out of date or wrong**
- **Medium.** The article teaches WVHT/DPD/APD/MWD and calls the DPD–APD gap "the most useful thing
  on the page" (`:147`).
  - The site's Nearest buoy box shows "Hs / Tp / Dir / Water" and no APD
    (`spot/[slug]/page.tsx:466-479`). It never maps those labels to the NDBC names.
- **Medium.** "Anything older than an hour, don't trust" (`:329-331`). The site's box shows a reading
  as current for up to 24 h, plus backup buoys (`buoyDisplay.ts:1-14, 30-31`).
- **Medium.** "when an app says '4 ft @ 14 s,' you can now go straight to the buoy and verify it"
  (`:380-382`).
  - The site's Surf height is a breaking height estimated at the break and scaled, or calibrated
    (`heightBasis.ts:8-16`). It isn't comparable to an offshore buoy's Hs, and the article invites
    exactly that comparison.
- **Low.** "Most surf apps display feet and knots" (`:334-336`). This site uses feet and mph.
- **Low (external, unverified against code).** These station facts look wrong and should be
  checked:
  - "CDIP 067 (Harvest, off Pt Conception)" (`:247-248`; `BuoyMap.tsx:25`): Harvest is CDIP 071
    (NDBC 46218).
  - "CDIP 029 (Mavericks)" (`:251-252`; `BuoyMap.tsx:27`): 029 is Point Reyes.
  - 41010 is labelled "nearshore" (`BuoyMap.tsx:33`), but it is about 120 nm offshore.
  - "Every 20 minutes" (`:87-88`): NDBC's standard reports are hourly or every 30 minutes.
  - None of the seven deep-water buoys recommended is ever a spot's nearest buoy on the roster.

### 2.6 How a Surf Forecast Actually Works — `/learn/forecasts`

**What it covers.** Five layers: the weather model, the global wave model, the nearshore
transformation, the wind and tide blend, and the human overlay. Then what star ratings mean, why
skill drops with lead time, a note on AI, and how to use this.

**Diagrams.** None use live data.
- `ForecastPipelineDiagram`: a static five-layer stack ending in "⭐ 'Head-high, 3.2 stars'".
- `StarRatingDecomposition`: 5.0 × wind × tide × direction multipliers.
- `ForecastSkillCurve`: a 0–14 day skill curve.

**Out of date or wrong**
- **High.** The human overlay. The header says "a forecaster nudging the star rating" (`:68-69`).
  The page also has "a forecaster who knows your break nudged the rating" (`:82-83`), all of "Layer
  5: The human overlay" (`:251-282`), and "at the very center, a human … nudging the score"
  (`:414-421`). The diagram calls layer 5 "Human overlay … (Surfline LOTUS)"
  (`ForecastPipelineDiagram.tsx:95-101`), and `lib/learn.ts:54` repeats it.
  - Nothing human feeds the stars here. The rating is fully computed (`interpret.py:947-999`),
    visitor reports are validation only (`test_reports_never_feed_forecasts.py:1-6`), and the About
    page says so explicitly (`about/page.tsx:96-98`).
- **High.** "Wave height relative to the spot's potential, not absolute size" (`:295-297`). Also
  "The score is normalized to each spot's own potential. A 5-star at Trestles is 'perfect
  Trestles,' meaning head-high…" (`:317-323`).
  - Size score is absolute height at every spot (`interpret.py:559-566`). A head-high wave, about
    5–6 ft, can't reach 5 stars: 6 ft scores 4.0, and the best quality factors take it to about 4.3,
    which rounds to 4.5. Five stars needs about 10 ft.
  - Note (added in PR L): these feet are the RATED face (`face_ft_raw` × direction gain), not the
    Surf height the page shows, which is a separate, more conservative breaking-wave estimate
    (`surf_height.py`, × 0.70) or a calibrated one. Copy must not equate "N ft on the page" with a
    star count.
- **High.** The `StarRatingDecomposition` widget (`StarRatingDecomposition.tsx:13-17, 56-59, 90`).
  - It multiplies raw factors with wind 1/0.62/0.28, tide 1/0.55 and direction 1/0.42, shows
    one-decimal ratings down to 0.3, and uses verdicts "Don't miss it / Worth checking / Marginal /
    Don't drive / Skip it" (`:19-25`).
  - The site uses a weighted geometric mean with wind 0.44–1.2 and tide 0.6–1.0, half-star steps, a
    1-star floor unless FLAT, and wind caps (`interpret.py:922-927, 993-999, 585-680`). Its names are
    FLAT/POOR…EPIC (`ratings.ts:57-68`).
  - The widget's "4 ft @ 14 s" at 5.0 stars would be **3 stars** on this site (size score 3.0 ×
    about 1.07).
  - It omits size, period, chop, the wind caps, FLAT and "No data".
- **Medium.** "head-high, 3.2 stars" (`:75-76`; `ForecastPipelineDiagram.tsx:145`). The site shows
  half stars only (`interpret.py:998`) and heights as foot ranges like "3–4 ft", never "head-high".
- **Medium.** Tide is listed as a rating factor without saying it only counts at the 126 verified
  spots (`:311-312`, `:239`).
- **Medium.** "Local wind forecast (HRRR in the US, or ECMWF for global)" (`:238`).
  - The site uses NWPS wind outside CONUS and past 48 h (`interpret.py:2054-2068`).
  - ECMWF WAM is stored as a raw comparison and never shown or rated (`ecmwf_wam.py:1-20`;
    `spot/[slug]/page.tsx:81-88`).
- **Medium.** The CDIP MOP paragraph (`:222-228`) implies MOP drives the forecast. Here it only
  covers past hours at 48 spots, and no reader sees a MOP height (`heightBasis.ts:42-45`;
  `mop.py:486-487`).
  - The article never names NWPS, the site's primary height source, or the calibrated/model-estimate
    badges.
- **Medium.** "When a buoy reports '4 ft of 14-second NW swell + 2 ft of 6-second wind sea,' those
  are partitions of a model spectrum" (`:184-191`).
  - Buoy swell and wind sea are split from the buoy's *measured* spectrum (the buoys article says
    so; the site splits at 8 s, `ndbc_spectral.py:79`).
- **Low.** The skill bullets and curve run to 14 days (`:346-369`; `ForecastSkillCurve.tsx:82`), but
  the site claims a 5-day forecast (`forecastClaim.ts:23-26`; feed to f144).
  - The curve labels 0–2 days "Fact" but the text says 24 h (`ForecastSkillCurve.tsx:62-65` vs
    `:347-352`).
  - "Look at ensemble spread" (`:396-400`): the site shows none.
- **Low.** "The five layers" (`:114`), but the meta description lists six steps (`:15`;
  `lib/learn.ts:54`).
- **Low.** The page explains forecasting through Surfline's LOTUS and says free apps skip the human
  step and are less accurate at well-known spots (`:276-282`). Stormy Petrel is itself a free,
  model-only site.

---

### 2.7 The presets against surf guides (added 2026-11-29, before #372 merged)

The presets match the roster, but the roster can be wrong, and the page teaches it. Each preset's
stored best direction and window was checked against surf guides (surfnerd, surf-forecast,
wannasurf, socalforecast):

| Spot | Stored best | Guides | Verdict |
|---|---|---|---|
| Pipeline | 324 | surfnerd "Best from NW"; surf-forecast WNW; wannasurf NW, W | Agrees; workable W-N inside the window |
| Huntington Beach Pier | 204 | surfnerd S-NW workable, south side best SW; surf-forecast WSW | Close; WSW falls between the two arcs |
| Narragansett | 130 | surf-forecast SE; surfnerd E | Close |
| Sebastian Inlet | 72 | surfnerd "Best from NE"; surf-forecast NE | Close (27 deg off) |
| Malibu (Surfrider) | 196 | surfnerd "Best from S", exposure SE-WSW; surf-forecast SW; socalforecast S-SW, takes W to 285 | Agrees; window ends 247, guides workable to W |
| Waimea Bay | 312 | surfnerd "Best from NW"; surf-forecast NW | Agrees; window ends 7, guides to NNE |
| Rincon | 192 | W-WNW (socalforecast 260-280) | **Disagrees**: taken out, data fix in its own PR |
| Cape Hatteras Lighthouse | 140 | surf-forecast E; surfnerd NNE-S workable, NE swell turns on the First; wannasurf N to E | **Disagrees**: best and window (misses N-NE); taken out |

Rincon and Cape Hatteras were replaced by Malibu and Waimea Bay. lib/learnSpots.test.mts keeps
the two out until their data is fixed. (surfnerd's `/malibu` page is Malibu, Chiba, Japan; the
California page is `/malibu-first-point`.)

## 3. Cross-cutting issues

- **Height vocabulary.** No article uses "Surf height", the site's only headline name
  (`heightBasis.ts:63`). Articles say "wave height", "offshore height", "breaking height", WVHT and
  "head-high"; the buoy box says "Hs".
  - Nothing explains the three bases (calibrated / CDIP / model estimate) or the foot ranges.
  - The overlapping `/blog/understanding-forecasts` still says "3 ft face".
- **Stars.** No article mentions FLAT (0), "No data" (`ratings.ts:50`), half-star steps, the 1–5
  floor, wind caps, closeout ceilings, verified-only tide, or "(unverified)" break types.
- **Units.** The wind article and its map use knots; the site uses mph. The buoys article says "feet
  and knots".
- **Read times.** All six are inflated, and each is duplicated in `lib/learn.ts` and the page
  header.
  - `lib/learn.ts:3-4` promises "next article" navigation that doesn't exist.
  - Title casing is mixed: sentence case for the first two titles, title case for the rest.
- **Links.** All internal hrefs resolve (`/learn` and five `/learn/*`). There are no broken links.
  - No article links to a spot page, `/blog/methodology`, `/accuracy` or the spot-page features it
    describes.
  - Spots mentioned without links all exist on the roster: lower-trestles, mavericks-california,
    malibu-surfrider-beach, the-wedge, sandy-beach-oahu, waimea-bay, honolua-bay, steamer-lane,
    ocean-beach-sf, canoes-, publics- and queens-waikiki, ala-moana-bowls.
  - Teahupoo and Cloudbreak aren't on the roster; they're named only, which is fine.
- **Diagram data.**
  - The six `learn-spots.ts` presets all exist on the roster, but their geometry differs from the
    roster (see 2.2).
  - `BuoyMap` lists stations the site never displays.
  - No diagram reflects real site numbers: the star widget, the direction falloff and the period
    bands all diverge from `interpret.py`.
- **Methodology post.** `/blog/methodology` is accurate and current but 5,150 words. The Learn
  section never points to it, while the forecasts article tells a contradictory story.

## 4. Missing pages for a first-time visitor (priority order)

1. **How to read a spot page.** Walk through the five tiles (Surf height range + basis badge,
   Swell, Wind in mph + quality badge, Tide, Conditions + "swell mix"), the grid columns, the Optimal
   conditions box ("—" tide, "(unverified)" break), the swell window compass and the Nearest buoy
   box rules (150 km, 24 h, backup). Every first visit lands here, and nothing explains it.
2. **What the stars mean.** FLAT vs "No data", half stars 1–5 and the tier names, size × weighted
   quality, wind caps, verified-only tide and beach-break closeouts. The current star widget
   actively teaches the wrong model, so this should replace it, mirroring `composite_stars`.
3. **Surf height vs buoy height (vs face, Hs and Surfline sizes).** Why the tile and the buoy box
   differ, and what "Calibrated to CDIP's nearshore model" vs "Model estimate" means. The visitor
   sees both numbers on the same page, and the buoys article invites a wrong comparison.
4. **Where our numbers come from.** NWPS / WW3 / MOP nowcast; HRRR for the first 48 h in CONUS, NWPS
   wind elsewhere; CO-OPS tides; NDBC buoys; "several times a day"; 5-day horizon; no human overlay;
   AI daily reports kept separate. Link it to `/accuracy`. This is the honest replacement for the
   forecasts article's five-layer story.
5. **Spot facts and how sure we are.** Why tide preference shows "—" at most spots, what
   "(unverified)" means, and timing-only tides at the four Mendocino spots. These marks appear
   site-wide and invite questions.
