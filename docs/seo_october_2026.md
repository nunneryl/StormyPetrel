# Search traffic, October 2026: what changed on the site (read-only investigation, 2026-12-01)

Search Console (domain property, 30 May – 29 Nov 2026): 237 clicks, 63.8k impressions. Mobile drew 76% of clicks (position 10.9) against desktop's 21.3.

This document lists what the site changed between 15 Sep and 31 Oct, at scale, and sets it beside the weekly numbers. The aim is to tell lost demand from lost ranking.

## Weekly totals

From the Search Console chart export. Position is weighted by impressions.

| Week of | Impressions | Clicks | Position |
|---|---|---|---|
| 24 Aug | 3,497 | 8 | 15.2 |
| 31 Aug | 3,751 | 9 | 13.2 |
| 7 Sep | 4,029 | 18 | 14.8 |
| 14 Sep | 2,730 | 22 | 14.6 |
| 21 Sep | 3,953 | 13 | 13.0 |
| **28 Sep** | **1,830** | 8 | 15.5 |
| 5 Oct | 2,187 | 10 | 13.7 |
| **12 Oct** | **1,301** | 4 | **19.2** |
| **19 Oct** | 973 | 4 | **29.7** |
| 26 Oct | 817 | 4 | 23.5 |
| 2 Nov | 1,125 | 5 | 26.2 |
| 9 Nov | 1,850 | 8 | 15.6 |
| 16 Nov | 1,716 | 5 | 19.0 |
| 23 Nov | 1,856 | 7 | 16.8 |

### Two different drops

- **Week of 28 Sep: impressions halved while position held** (13.0, then 15.5, then 13.7). That reads as lost demand, not lost ranking.
  - Daily impressions had spiked on 24–26 Sep (585, 808 and 731), which looks like a swell event. The drop followed it.
  - It also matches the post-Labor Day fall in summer-beach searches.
- **From the week of 12 Oct: position fell, from about 14 to 19 and then about 30**, with impressions following it down. That is a ranking change. It recovered to 15–19 in November.

## What the site changed, 15 Sep to 31 Oct

All 63 first-parent merges to main were read; most were pipeline-only.

**Unchanged in the window:**
- `app/sitemap.ts`, robots, canonicals and redirects (except the two slug renames below);
- page titles;
- the spot roster: 646 valid spots throughout, so no URL disappeared.

**Changes that touched what search sees, at scale:**

| Date | PR | Change |
|---|---|---|
| 23 Sep | #224, #226 | Every spot page's meta description, from "Free 7-day surf forecast … updated every 6 hours" to "Free 5-day … updated several times a day". On-page headings went from "7-day" to "5-day". |
| 28 Sep | #234 | A height label (calibrated / CDIP / model estimate) beside every height on the spot, region, home, map, cams and report pages. The site-wide default description changed "~500" to the real spot count. |
| 28 Sep | #235 | A render stamp on every spot page (hidden metadata). |
| 12 Oct | #242 | Displayed heights changed on the 141 calibrated spots (face factors). |
| **13–20 Oct** | **#247, #248, #250, #256, #258, #264** | **Spot descriptions rebuilt four times in eight days.** 646 spots on 13–14 Oct, 416 on 15 Oct, 646 on 17–18 Oct and 94 on 20 Oct: most of the site's unique text, rewritten repeatedly. None were blank in the committed files; whether the database briefly held blanked text between generation and push was not checked. |
| 16 Oct | #253 | Tide preference hidden unless from a trusted source, and break type marked "unverified" where it is, on many spot pages. |
| 21 Oct | #271 | Two slugs renamed with 308s (Indiatlantic → Indialantic, Ventor Pier → Ventnor Pier). |

**Also ruled out:** on 13 Oct (#246) forecast-pipeline runs went from about 8 a day to about 38, when dispatch moved to an outside scheduler. Those were gate checks only. Full refreshes of the pages stayed at 3–5 a day (sampled 11, 14 and 18 Oct).

## Reading

The ranking fall from 12 Oct lines up most closely with the description rebuild of 13–20 Oct: four site-wide rewrites of the pages' unique text in one week.

The text is now deterministic. `db_import` renders it from the committed roster and data files only. The first full run after a roster change rewrites exactly the spots whose facts changed (13 on 1 Dec, run 3960). Later runs on the same commit rewrite none (runs 3969 and 3976), and `test_descriptions_current.py` pins the committed text to what `db_import` renders. So the churn of October cannot recur from the pipeline alone.

A Google core update in mid-October 2026 would affect pages evenly. That has not been checked against Google's published dates.

**To separate the two:** in Search Console, compare 5–11 Oct against 19–25 Oct by page.
- A loss concentrated on spot pages, and steepest where the description changed most, points to the rebuild.
- An even loss across page types points to a Google update.

## Also in the Pages export

72 `www.` spot URLs and 8 `www.` region URLs drew about 2,700 impressions: Google had indexed `www.` duplicates. Since 1 Dec, `www` 308-redirects to the apex, and every canonical already named the apex.

## Since then (December 2026)

- **#387:** spot and region titles and descriptions from today's forecast.
- **#388:** region pages at slug URLs, with 308s from the old spellings.
- **#389:** dated reports `noindex, follow` after 7 days, and the sitemap no longer capped at 1,000 rows.
