/**
 * THE SPOT PAGE'S TWO FRESHNESS STAMPS, READ OFF A RENDERED PAGE.
 *
 * /spot/[slug] carries two hidden tags for measuring how old a served copy is:
 *
 *   <meta name="sp-rendered-at"   content="…">   when this copy of the page was rendered
 *   <meta name="sp-headline-hour" content="…">   valid_time of the row its headline height is from
 *
 * They exist to be read from what a request gets back, so this reads them from exactly that: a
 * production `next build` against a stand-in Supabase, then `next start`, then HTTP. A check on
 * the component alone could not see whether the tags reach the served HTML, where they land, or
 * whether a cached copy keeps the time it was built.
 *
 * WHAT IS PINNED
 *   1. Both tags are in the served HTML, once each, inside <head>.
 *   2. Both parse as timestamps, in the one ISO 8601 UTC form toISOString writes.
 *   3. A prerendered copy carries its BUILD time: sp-rendered-at falls inside the build, and a
 *      later request gets the same value back.
 *   4. A regenerated copy carries ITS render time: after an on-demand revalidation the stamp
 *      moves to a moment after that revalidation was asked for.
 *   5. sp-headline-hour is the hour containing sp-rendered-at, and it is the row the Surf height
 *      tile shows: every fixture hour has its own height, so the tile's text names the row.
 *   6. With no row for the current hour the page says so, and sp-headline-hour is absent.
 *   7. The grep pattern given for reading the tags with curl finds exactly the two tags.
 *   8. Tide preference and break type follow their sources (lib/provenance) on the served page:
 *      a tide preference from an untrusted source drops the header chip and reads '—' in both
 *      cards; a break type from an untrusted source carries "(unverified)" in the header chip,
 *      both cards and the region list. Three spots are shaped like the roster's Banzai Pipeline
 *      (reef, researched; low tide, unattributed), Pensacola Beach (beach, model_recall; mid
 *      tide, unattributed) and Sunset Point (no break type, no tide), and a fourth carries a
 *      researched tide, so the chip is seen to render when it should.
 *  10. The surf-report card (components/SurfReport) is in the served HTML, not behind a link:
 *      the question "Surfed here today? How big were most waves?", the eleven body-scale chips
 *      each with its feet hint, and no "Was this right?" link. Neither a California spot nor
 *      Banzai Pipeline (Hawaii) carries a Hawaiian-scale note.
 *  24. The phone fixes, served. A spot named "Stamp Test Sea Cliff, California" in California is
 *      shown as "Stamp Test Sea Cliff" in its heading, title and region list, at its unchanged
 *      slug; its YouTube cam is in the cam block as a link (nothing embedded), which a phone places after the forecast block;
 *      the forecast table is the phone's scroll box; /map's container is dvh tall; and the
 *      not-found page says "Page not found" with a spot search.
 *  26. Pre-launch: this non-production build renders no analytics tag, and /map's Leaflet and
 *      marker-cluster styles are the site's own stylesheets, nothing from unpkg.
 *  25. A real 404 for a missing spot or region, and a page for a new spot. /spot/<no such slug> answers 404
 *      with the not-found page and its search in the HTML (no loading boundary streams the status
 *      out first: app/spot/[slug] has no loading.tsx, and the homepage's skeleton is scoped to
 *      the (home) route group). A spot added after the build (in no list the build read) answers
 *      200 with its own page on the first request, and again on the next.
 *  27. A spot whose tide station gives timing but not height (the Mendocino four): the chart is
 *      "Tide times", with the station, its distance and why there are no feet; the Tide tile says
 *      rising or falling with no feet; a spot with its height keeps "Tide (ft)" and the feet.
 *  11. The Nearest buoy box (lib/buoyDisplay): Pensacola Beach's buoy, 41.0 km away with a reading
 *      an hour old, reads "NDBC 42012 · 41 km away" with the reading; Sunset Point's, 380.99 km
 *      away, reads "No buoy within 150 km (nearest: NDBC 46221, 381 km)" with the station link
 *      and no reading; Jacksonville Beach Pier's has no distance on its row, reads "NDBC 41112",
 *      and its Oct 29 reading is "No recent wave reading"; a spot with no buoy says "No nearby buoy.".
 *      A buoy whose latest reading has no wave height shows its last one that did, three hours
 *      old, as "Last wave reading" (0.9 m reads "3.0 ft"). A spot whose buoy has had no wave
 *      height since Oct 13 shows its first fallback within 150 km with a recent one: of 51001
 *      (55.6 km, 30 hours old), 51002 (166.8 km, recent) and 51003 (111.2 km, recent), 51003:
 *      "Backup buoy NDBC 51003 · 111 km away", 2.0 m reading "6.6 ft", and 51003's station link.
 *  23. What the list pages send (lib/listSpot.ts, components/SpotSearchList.tsx). In the served
 *      HTML's React payload: /map carries no column of the spot or forecast rows it no longer
 *      sends (face_ft_raw, swell_window_arcs, break_type_source, nwps_cycle); /region/florida
 *      carries the sparklines of Florida's spots only, not every spot's; and the homepage carries
 *      the search list once, the nav's and the homepage search's together.
 *  12. A blank NWPS hour (the sample cell had no wave height, period or direction, so the rater
 *      filled it from a neighbouring hour, nwps_nearshore.series_hour): every row of one spot has
 *      hs, tp and dp empty and stars, face_ft and swell_hs/swell_tp/swell_dp set, period 11 s and
 *      direction 280 deg where every other fixture row has 12 s and 270 deg. The page shows it as
 *      any other hour: the Surf height tile and sp-headline-hour as in 5, and the grid's period
 *      "11s" and direction "280°" (W), from swell_tp/swell_dp. Nothing on the page says the hour
 *      was blank.
 *  22. The error routes (lib/siteErrors.ts), served. /api/health answers 200 with the last pipeline
 *      run's age when the stand-in's newest nwps_office_freshness row is an hour old, and 503
 *      "stale" when it is 13 hours old; with no GitHub token the alert check says "no-token".
 *      /api/client-error records a browser error through record_site_error with the route
 *      pattern, the path without its query string and the message normalised, and sends no
 *      address; it answers 413 to a body over 4 KB, and 400 to bad JSON or a body with no path,
 *      recording neither. /admin/errors answers 401 with no password or the wrong one, and 200
 *      with ADMIN_PASSWORD, listing the stand-in's site_errors row, noindex.
 *  13. "Wave model run is N h old" (lib/modelRunAge): every fixture row carries an NWPS cycle six
 *      hours before the hour the test starts in, and no page says anything about it; one spot's
 *      rows carry a cycle 30 hours before instead, and its page says "Wave model run is N h old"
 *      with N the whole hours from that cycle to the page's own sp-rendered-at (30, or 31 if the
 *      build crossed an hour), worked out here, and the run's time in Pacific time.
 *   9. A spot row's time_zone reaches the page's times (lib/spotTime): Pensacola Beach, stored as
 *      America/Chicago, shows Central abbreviations only; Jacksonville Beach Pier, whose row has
 *      no time_zone in the first build (the shape of a row read before migration 026), shows the
 *      Los Angeles fallback, labelled, with its buoy's last reading, 13:50Z on Oct 29, as
 *      "No recent wave reading (last: Oct 29, 6:50am PDT)" (more than a day old: item 11).
 *      Then the stand-in gains its time_zone and the site is built AGAIN WITHOUT CLEARING
 *      .next/cache: the second build must ask the stand-in for that spot's row rather than take
 *      the copy the first build cached, and show "(last: Oct 29, 9:50am EDT)" and Eastern
 *      abbreviations only. That second build is the 2026-10-29 preview: migration 026 applied, a redeploy
 *      without build cache, and still Los Angeles times, from a spot row the Data Cache held.
 *  19. The brand images on the served homepage (lib/brandImages.test.mts holds the files): the
 *      nav monogram and the homepage logo are requested through /_next/image at 1x and 2x of
 *      26x32 and 139x120, with those width/height on the <img>, never the full-size PNGs, and
 *      every srcSet entry answers 200 with an image the optimizer re-encoded, far smaller than the
 *      PNG it came from (sizes printed). <head> links /manifest.webmanifest and an
 *      apple-touch-icon; the manifest lists its three icons and each one answers 200 as a PNG.
 *  14. The list pages read the spots past the Data Cache as the spot page does: between the two
 *      builds Pensacola Beach's break type also turns researched (a backfill, the shape of
 *      migrations 020 to 022), and after the second build, .next/cache kept, /region/florida reads
 *      "beach" without "(unverified)". With the list read cached it kept "beach (unverified)".
 *  21. The legal pages and the contact address, served: /privacy and /terms answer 200 with
 *      their heading and are in /sitemap.xml; every page's footer links both and the address;
 *      a spot page's "Report incorrect data" is a mailto to hello@stormypetrel.surf with the
 *      spot's name in the subject, and nothing on it links GitHub's new-issue form.
 *  16. The swell compass in the Swell breakdown card (components/SwellPartitions.tsx and
 *      SwellWindowCompass.tsx) on served spot pages, from four fixture spots with the roster's
 *      slugs, positions, facings and windows, so each draws its own land from
 *      frontend/data/coastlines.json:
 *        - Haggarty's (one arc, 233-291): a 2.7 m 14 s swell from 285 (inside, blue) and a 1.0 m
 *          9 s swell from 215 (outside, grey), wind 3.1 m/s from 180: labels "8.9 ft · 14 s" and
 *          "3.3 ft · 9 s" (2.7 m = 8.86 ft, 1.0 m = 3.28 ft) and "S 7 mph" (6.93 mph), no "best"
 *          text; its land, the pin, the best notch and the wind marker; under it
 *          "Best swell W · Window SW–WNW";
 *        - only the two largest rows by share are labelled (Kanaha: P1 and P2; Hoʻokipa: P1 and
 *          the wind sea), with "Best swell N · Window NW–E" under both;
 *        - Kanaha Beach (315-90, across north): 2.4 m from 340 and a 0.15 m wind sea from 70
 *          inside (blue), 0.9 m from 120 outside (grey); its land;
 *        - C Street Ventura (two arcs): two swells (255 and 262) and the wind (268) within 13
 *          degrees: two open bands, two blue arrows, a leader line; its land;
 *        - Dillon Beach, Sharp Park (a flat day: 0.5 m) and Scarborough Beach: their land, blue
 *          arrows for swells inside the window and grey stubs for those outside;
 *        - Lovers Point (270-0): 300 inside, 200 outside; its land.
 *        - Arrows stop where their straight way in first meets the drawn land: at Kanaha the wind
 *          sea from 70 stops at Maui's coast, while 340 reaches the pin; Hoʻokipa is drawn too.
 *      The rows beside each compass are the breakdown's, each with a chip. Stamp Test Point (no
 *      arcs, no partitions, not in coastlines.json): no land but the pin, no band, no arrow, a
 *      dashed ring and "No swell window set".
 *  20. No rating is not FLAT (lib/ratings ratingState). The stand-in answers the list pages'
 *      one query for every spot's rows too (by valid_time window, as PostgREST would), so the
 *      homepage, map and region pages read the fixture's ratings. Washington has a rated spot (3
 *      stars), a FLAT one (every row 0 stars) and one with no rows at all; Alaska has one spot,
 *      with no rows.
 *        - the no-row spot's page: the hero reads "No data", not FLAT; the line above the tiles
 *          says there is no forecast for this spot right now, and nothing says "unaffected";
 *        - Stamp Test Gap (rows from 3 h ahead): "No data" in the hero, and the line says the
 *          charts and grid start at the next hour we have;
 *        - the FLAT spot's page still reads FLAT, with no "No data" anywhere;
 *        - /region/washington lists rated, FLAT, no data, in that order, the no-data spot last of
 *          all and reading "No data"; with item 11's Stamp Test Last Wave (Washington, 3 stars) its
 *          filters count All 4, FAIR+ 2, GOOD+ 0;
 *        - the homepage: neither no-data spot in "Good right now" (or "Best right now"); its
 *          region list counts each state's spots (Washington 4, Alaska 1).
 *  17. The hero's freshness label is the model run's age ("Model run 6 h ago"), not the time since
 *      the current hour began.
 *  18. The CDIP credit (lib/cdipCredit.ts) on the served page. "CDIP MOP data for this spot courtesy
 *      of CDIP, Scripps Institution of Oceanography", linked to https://cdip.ucsd.edu, is on a
 *      calibrated spot's page (every row's face_ft differs from its face_ft_raw, as at the 141 spots
 *      in spot_face_factors.json; none of them on the MOP tier) beside its "Calibrated to CDIP's
 *      nearshore model" label, and on a MOP-tier spot's page (swell_window_source 'cdip_mop') whose
 *      rows are model estimates. Stamp Test Point (model rows, not the MOP tier) has neither.
 *  15. The accuracy page (/accuracy, lib/accuracy.ts), listed, on the served HTML: no noindex,
 *      in /sitemap.xml and the footer, and its figures from the stand-in's per-buoy accuracy_daily
 *      rows, worked by hand below, each buoy under the state of the spots that use it (42012
 *      Florida, 46221 California). Two tables, NWPS then WAVEWATCH III; the spots against their
 *      buoy are not on the page (a spot row in the fixture must not show). NWPS at 42012, under
 *      24 h ahead, 60 hours yesterday, sum_e 1.8 m, sum_abs_e 15.0 m, sum_o 75.0 m: "+0.1 ft /
 *      0.8 ft" (0.03 m and 0.25 m) and "20% of 4.1 ft" (0.25 / 1.25 m; 1.25 m = 4.10 ft).
 *      California's 49 hours: "Too few hours". The summary: 2 NWPS buoys; a day ahead 18.0 / 90.0
 *      = 0.2 m of 1.5 m, 20%; three days ahead 24.0 / 90.0 = 0.267 m of 1.5 m, 27%. Between the
 *      two builds California gains 11 hours the day before (sum_e -0.6, sum_abs_e 2.2, sum_o
 *      11.0): 60 hours, sum_e -5.5 m, sum_abs_e 12.0 m, sum_o 60.0 m, so after the second build,
 *      .next/cache kept, "−0.3 ft / 0.7 ft" (-0.0917 m = -0.30 ft, 0.2 m = 0.66 ft) and "20% of
 *      3.3 ft". A cached read would keep "Too few hours".
 *  28. "My spots" (lib/mySpots.ts), served. The saved list lives only in the browser, so the
 *      HTML is the same for everyone: the spot page's heart is a button, unpressed, reading
 *      "Save"; a /region card's heart is unpressed, named for its spot, and outside the card's
 *      link; the homepage carries no saved list (its section is drawn by the client). /my-spots
 *      answers 200, noindex, follow, is out of the sitemap and in the menu, and its HTML holds no
 *      saved spot and no empty state, only every spot's row for the browser to pick from.
 *  29. The swell bulletins (lib/swellBulletin.ts), served from the stand-in's swell_bulletins rows:
 *      no best-swell card in the homepage's top band, "Swell outlook" (one row per zone with its
 *      best day's chip, the best zone first, its sentence with the height on the ladder and its
 *      basis mark), /spot-days.json (each spot's days from the state rows),
 *      /region/california's outlook above "Best right now" with its day strip, no outlook where
 *      there is no row (Florida), and none on a spot page.
 *  30. Surf news and NWS surf hazards (lib/news.ts, lib/hazards.ts), from the stand-in's feed and
 *      /alerts/active: the homepage's one-line hazard bar (the most severe kind counted, "Details"
 *      to its region), its sections in order (hazard bar, top band, best now, swell outlook,
 *      news, regions), the news cards (headline, source,
 *      date, a lazy fixed-size picture, a new tab, never the feed's text; the gift guide and the
 *      item with no picture left out), a feed that fails logged to site_errors under
 *      /feeds/news without breaking the page, /region/california's warning list beside its
 *      outlook with the NWS text linked, and no list in Florida, where none is active.
 *  31. The daily cam check's results (migration 037), served. Stamp Test Sea Cliff's cam last
 *      checked ok; Stamp Test Point's cam is down (two hard failures since it was last ok on
 *      30 November). Stamp Test Point's cam block is headed "Stamp Test Point surf cam" and says
 *      "Offline right now · Last seen working Nov 30", still links the owner's page in a new tab,
 *      and lists the one spot with a working cam, "Stamp Test Sea Cliff (10 km)" (36.95 N
 *      122.02 W to 36.97 N 121.91 W on the 6371 km sphere: 10.02 km). Sea Cliff's block is
 *      headed "Stamp Test Sea Cliff surf cam" and has no offline line. /cams has the title and
 *      H1 "Live surf cams across the US", "2 cams, 1 live now", a California section with the
 *      two spots A–Z, and "Offline" on Stamp Test Point's card only.
 *
 * NO EXPECTED VALUE COMES FROM THE CODE UNDER TEST. The expected hour is this file's own
 * arithmetic (the render time floored to the hour), the expected height is looked up in this
 * file's fixture, and the time bounds are this process's clock read around the build and around
 * each request.
 *
 *     cd frontend && npm run test:render      (builds the site into .next; a minute or two)
 */
import { spawn } from 'node:child_process';
import type { ChildProcess } from 'node:child_process';
import http from 'node:http';
import type { AddressInfo } from 'node:net';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const FRONTEND = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const NEXT_BIN = path.join(FRONTEND, 'node_modules', 'next', 'dist', 'bin', 'next');
const HOUR = 3_600_000;
const SECRET = 'stamp-test-secret';

// The pattern the PR gives for reading the tags off the live site with `curl … | grep -oE`,
// verbatim. Held here so the command handed over is one this test has run against a real page.
const CURL_GREP = 'name="sp-(rendered-at|headline-hour)" content="[^"]*"';

// What toISOString writes, and nothing looser: a timestamp in the one form both tags promise.
const ISO_UTC = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$/;

let failures = 0;

function check(name: string, cond: boolean, detail = ''): void {
  if (cond) {
    console.log(`  PASS  ${name}`);
  } else {
    failures += 1;
    console.log(`  FAIL  ${name}${detail ? `  — ${detail}` : ''}`);
  }
}

function eq(name: string, got: unknown, want: unknown): void {
  check(name, got === want, `got ${JSON.stringify(got)}, want ${JSON.stringify(want)}`);
}

const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

// --------------------------------------------------------------------------------------------
// Fixture: two spots, and a stand-in for the Supabase REST API that serves them.
// --------------------------------------------------------------------------------------------

// The hour this run starts in. Every fixture hour is an offset from it, so the rows are always
// around "now" whenever the test runs.
const T0 = Math.floor(Date.now() / HOUR) * HOUR;

const SPOT_FIELDS = {
  lat: 36.95, lng: -122.02, state: 'California', region: 'Santa Cruz',
  orientation_deg: 180, offshore_wind_deg: 0, optimal_swell_dir: 270, swell_window_arcs: null,
  break_type: 'reef', break_type_source: 'researched', tide_preference: null,
  tide_preference_source: null, crowd_factor: null, hazards: null,
  nearest_buoy_id: null, nearest_buoy_dist_km: null, nearest_tide_station_id: null,
  description: null, swell_window_source: null,
};
// A row for every hour from 12 back to 48 ahead, so whatever hour the page renders in has one.
// 28: its description names two nearby spots: one inside the box the page asks the spots table
// for (Stamp Test Gap, same point), one far outside it (Stamp Test Tide Times, 39.36 N).
const WITH_ROW = { ...SPOT_FIELDS, id: 990001, slug: 'stamp-test-point', name: 'Stamp Test Point',
  description: 'Stamp Test Point is a reef break in California. It faces south.\n\nWind from the north blows '
    + 'offshore here.\n\nNearby spots: Stamp Test Gap (1 km) and Stamp Test Tide Times (268 km).' };
// Rows only from 3 hours ahead, so no row covers the hour the page renders in.
const NO_ROW = { ...SPOT_FIELDS, id: 990002, slug: 'stamp-test-gap', name: 'Stamp Test Gap' };
// 8: the sources. Fields from the committed roster; coordinates rounded.
const PIPELINE = {
  ...SPOT_FIELDS, id: 990003, slug: 'banzai-pipeline', name: 'Banzai Pipeline',
  lat: 21.664, lng: -158.054, state: 'Hawaii', region: 'Oahu',
  break_type: 'reef', break_type_source: 'researched',
  tide_preference: 'low', tide_preference_source: 'unattributed',
};
const PENSACOLA = {
  ...SPOT_FIELDS, id: 990004, slug: 'pensacola-beach', name: 'Pensacola Beach',
  lat: 30.329, lng: -87.140, state: 'Florida', region: 'Panhandle',
  break_type: 'beach', break_type_source: 'model_recall',
  tide_preference: 'mid', tide_preference_source: 'unattributed',
  nearest_buoy_id: '42012', nearest_buoy_dist_km: 41.0,
};
const SUNSET_POINT = {
  ...SPOT_FIELDS, id: 990005, slug: 'sunset-point', name: 'Sunset Point',
  lat: 34.037, lng: -118.554, state: 'California', region: 'Malibu',
  break_type: null, break_type_source: null, tide_preference: null, tide_preference_source: null,
  nearest_buoy_id: '46221', nearest_buoy_dist_km: 380.99,
};
const VERIFIED_TIDE = {
  ...SPOT_FIELDS, id: 990006, slug: 'stamp-test-verified-tide', name: 'Stamp Test Verified Tide',
  break_type: 'point', break_type_source: 'reviewed',
  tide_preference: 'low_mid', tide_preference_source: 'researched',
};
// 9: time zones. Pensacola carries its zone from the start; Jacksonville's is added between the
// two builds (`delete`d until then, as a row read before the column existed has no such key).
Object.assign(PENSACOLA, { time_zone: 'America/Chicago' });
const JACKSONVILLE: typeof SPOT_FIELDS & Record<string, unknown> = {
  ...SPOT_FIELDS, id: 990007, slug: 'jacksonville-beach-pier', name: 'Jacksonville Beach Pier',
  lat: 30.294, lng: -81.388, state: 'Florida', region: 'Northeast Florida',
  break_type: null, break_type_source: null, nearest_buoy_id: '41112',
};
// A fixed reading, so its local time is worked by hand: 2026-10-29 13:50Z is 9:50am EDT (UTC-4,
// before the 1 Nov change) and 6:50am PDT (UTC-7).
const BUOY = {
  buoy_id: '41112', observed_at: '2026-10-29T13:50:00+00:00', hs: 1.1, tp: 9, dp: 95,
  wind_speed: 4, wind_dir: 250, water_temp: 22.5,
};
// 11: a reading an hour before this run's hour, so it is never more than a day old.
const FRESH_BUOY = {
  buoy_id: '42012', observed_at: new Date(T0 - HOUR).toISOString(), hs: 0.8, tp: 6, dp: 160,
  wind_speed: 5, wind_dir: 180, water_temp: 24.0,
};
// 11: case 2. 46041's latest reading, an hour back, has no wave height; the one two hours
// before it does (0.9 m, 2.9528 ft, "3.0 ft").
const LAST_WAVE = {
  ...SPOT_FIELDS, id: 990008, slug: 'stamp-test-last-wave', name: 'Stamp Test Last Wave',
  lat: 47.59, lng: -124.368, state: 'Washington', region: 'Olympic Peninsula',
  time_zone: 'America/Los_Angeles', nearest_buoy_id: '46041', nearest_buoy_dist_km: 38.51,
};
// 11: case 3. 51205's last wave height is Oct 13; its fallbacks lie due north of the spot, one
// degree of latitude being 111.1949 km: 51001 0.5 deg (55.6 km) with only a 30-hour-old reading,
// 51002 1.5 deg (166.8 km), 51003 1.0 deg (111.2 km, "111 km") with a 2.0 m reading
// (6.5617 ft, "6.6 ft") two hours back.
const BACKUP = {
  ...SPOT_FIELDS, id: 990009, slug: 'stamp-test-backup', name: 'Stamp Test Backup',
  lat: 20.0, lng: -156.0, state: 'Hawaii', region: 'Maui', time_zone: 'Pacific/Honolulu',
  nearest_buoy_id: '51205', nearest_buoy_dist_km: 12.81, fallback_buoy_ids: ['51001', '51002', '51003'],
};
const obs = (buoy_id: string, at: number | string, hs: number | null) => ({
  buoy_id, observed_at: typeof at === 'string' ? at : new Date(at).toISOString(), hs, tp: 10, dp: 300,
  wind_speed: 3, wind_dir: 60, water_temp: 25.0,
});
// Every buoy's readings. The stand-in filters and orders them as PostgREST would.
const OBS: Record<string, Record<string, unknown>[]> = {
  [BUOY.buoy_id]: [BUOY],
  [FRESH_BUOY.buoy_id]: [FRESH_BUOY],
  '46041': [obs('46041', T0 - HOUR, null), obs('46041', T0 - 3 * HOUR, 0.9)],
  '51205': [obs('51205', '2026-10-13T18:56:00+00:00', 1.5)],
  '51001': [obs('51001', T0 - 30 * HOUR, 1.0)],
  '51002': [obs('51002', T0 - HOUR, 1.4)],
  '51003': [obs('51003', T0 - 2 * HOUR, 2.0)],
};
const BUOY_POSITIONS = [
  { id: '51001', lat: 20.5, lng: -156.0 },
  { id: '51002', lat: 21.5, lng: -156.0 },
  { id: '51003', lat: 21.0, lng: -156.0 },
];
// 12: a spot whose every hour is a blank NWPS hour, filled by the rater.
const BLANK_HOUR = {
  ...SPOT_FIELDS, id: 990010, slug: 'stamp-test-blank-hour', name: 'Stamp Test Blank Hour',
  time_zone: 'America/Los_Angeles',
};
// 13: a spot whose rows come from an NWPS cycle 30 hours before the test's hour.
const OLD_RUN = {
  ...SPOT_FIELDS, id: 990011, slug: 'stamp-test-old-run', name: 'Stamp Test Old Run',
  time_zone: 'America/Los_Angeles',
};
const OLD_CYCLE_MS = T0 - 30 * HOUR;
// 16: four spots for the swell compass, with the roster's slugs, positions, facings and windows,
// so the page finds their land in frontend/data/coastlines.json.
const COMPASS = {
  ...SPOT_FIELDS, id: 990012, slug: 'haggarty-s', name: "Haggarty's",
  region: 'South Bay', time_zone: 'America/Los_Angeles', lat: 33.802401, lng: -118.402576,
  orientation_deg: 322, offshore_wind_deg: 142, optimal_swell_dir: 270,
  swell_window_arcs: [{ min: 233, max: 291, span: 62 }],
};
const KANAHA = {
  ...SPOT_FIELDS, id: 990013, slug: 'kanaha-beach', name: 'Kanaha Beach',
  state: 'Hawaii', region: 'Maui', time_zone: 'Pacific/Honolulu', lat: 20.900553, lng: -156.442587,
  orientation_deg: 337, offshore_wind_deg: 157, optimal_swell_dir: 4,
  swell_window_arcs: [{ min: 315, max: 90, span: 135 }],
};
const RINCON = {
  ...SPOT_FIELDS, id: 990014, slug: 'c-street-ventura', name: 'C Street Ventura',
  region: 'Ventura', time_zone: 'America/Los_Angeles', lat: 34.275216, lng: -119.293349,
  orientation_deg: 193, offshore_wind_deg: 13, optimal_swell_dir: 255,
  swell_window_arcs: [{ min: 165, max: 224, span: 63 }, { min: 248, max: 267, span: 23 }],
};
const LOVERS = {
  ...SPOT_FIELDS, id: 990015, slug: 'lovers-point', name: 'Lovers Point',
  region: 'Monterey', time_zone: 'America/Los_Angeles', lat: 36.626343, lng: -121.914897,
  orientation_deg: 29, offshore_wind_deg: 209, optimal_swell_dir: 315,
  swell_window_arcs: [{ min: 270, max: 0, span: 90 }],
};
const HOOKIPA = {
  ...SPOT_FIELDS, id: 990019, slug: 'ho-okipa', name: 'Hoʻokipa',
  state: 'Hawaii', region: 'Maui', time_zone: 'Pacific/Honolulu', lat: 20.933945, lng: -156.358216,
  orientation_deg: 340, offshore_wind_deg: 160, optimal_swell_dir: 0,
  swell_window_arcs: [{ min: 315, max: 90, span: 135 }],
};
const DILLON = {
  ...SPOT_FIELDS, id: 990016, slug: 'dillon-beach', name: 'Dillon Beach',
  region: 'Marin', time_zone: 'America/Los_Angeles', lat: 38.250263, lng: -122.968919,
  orientation_deg: 276, offshore_wind_deg: 96, optimal_swell_dir: 272,
  swell_window_arcs: [{ min: 253, max: 295, span: 46 }],
};
const SHARP_PARK = {
  ...SPOT_FIELDS, id: 990017, slug: 'sharp-park', name: 'Sharp Park',
  region: 'San Mateo', time_zone: 'America/Los_Angeles', lat: 37.633092, lng: -122.49485,
  orientation_deg: 269, offshore_wind_deg: 89, optimal_swell_dir: 260,
  swell_window_arcs: [{ min: 217, max: 303, span: 90 }],
};
const SCARBOROUGH = {
  ...SPOT_FIELDS, id: 990018, slug: 'scarborough-beach', name: 'Scarborough Beach',
  state: 'Maine', region: 'Southern Maine', time_zone: 'America/New_York', lat: 43.541658, lng: -70.308487,
  orientation_deg: 121, offshore_wind_deg: 301, optimal_swell_dir: 121,
  swell_window_arcs: [{ min: 41, max: 201, span: 160 }],
};
const NO_PARTS = {
  swell_1_hs: null, swell_1_tp: null, swell_1_dp: null, swell_2_hs: null, swell_2_tp: null,
  swell_2_dp: null, swell_3_hs: null, swell_3_tp: null, swell_3_dp: null,
  wind_wave_hs: null, wind_wave_tp: null, wind_wave_dp: null,
};
const COMPASS_HOURS: Record<number, Record<string, unknown>> = {
  [COMPASS.id]: { ...NO_PARTS, swell_source: 'ww3', swell_tp: 14, swell_dp: 285,
    swell_1_hs: 2.7, swell_1_tp: 14, swell_1_dp: 285, swell_2_hs: 1.0, swell_2_tp: 9, swell_2_dp: 215,
    wind_dir: 180, wind_speed: 3.1 },
  [KANAHA.id]: { ...NO_PARTS, swell_source: 'ww3', swell_tp: 13, swell_dp: 340,
    swell_1_hs: 2.4, swell_1_tp: 13, swell_1_dp: 340, swell_2_hs: 0.9, swell_2_tp: 10, swell_2_dp: 120,
    wind_wave_hs: 0.15, wind_wave_tp: 5, wind_wave_dp: 70, wind_dir: 70, wind_speed: 8 },
  [RINCON.id]: { ...NO_PARTS, swell_source: 'ww3', swell_tp: 15, swell_dp: 255,
    swell_1_hs: 1.8, swell_1_tp: 15, swell_1_dp: 255, swell_2_hs: 0.7, swell_2_tp: 12, swell_2_dp: 262,
    wind_dir: 268, wind_speed: 4 },
  // Hoʻokipa: 2.4 m 14 s from 330 and a 0.3 m 6 s wind sea from 60, both inside its 315-90
  // window; 0.8 m 10 s from 150 outside it; trade wind from 70.
  [HOOKIPA.id]: { ...NO_PARTS, swell_source: 'ww3', swell_tp: 14, swell_dp: 330,
    swell_1_hs: 2.4, swell_1_tp: 14, swell_1_dp: 330, swell_2_hs: 0.8, swell_2_tp: 10, swell_2_dp: 150,
    wind_wave_hs: 0.3, wind_wave_tp: 6, wind_wave_dp: 60, wind_dir: 70, wind_speed: 9 },
  // Dillon Beach: 2.6 m 15 s from 285 inside its 253-295 window; 0.6 m 9 s from 200 outside it.
  [DILLON.id]: { ...NO_PARTS, swell_source: 'ww3', swell_tp: 15, swell_dp: 285,
    swell_1_hs: 2.6, swell_1_tp: 15, swell_1_dp: 285, swell_2_hs: 0.6, swell_2_tp: 9, swell_2_dp: 200,
    wind_dir: 315, wind_speed: 7 },
  // Sharp Park, a flat day: 0.5 m (1.6 ft) 11 s from 280 and a 0.3 m wind sea from 300, both inside.
  [SHARP_PARK.id]: { ...NO_PARTS, swell_source: 'ww3', swell_tp: 11, swell_dp: 280,
    swell_1_hs: 0.5, swell_1_tp: 11, swell_1_dp: 280, wind_wave_hs: 0.3, wind_wave_tp: 6, wind_wave_dp: 300,
    wind_dir: 330, wind_speed: 5 },
  // Scarborough Beach: 1.2 m 8 s from 150 inside its 41-201 window; 0.8 m 6 s from 30 outside it.
  [SCARBOROUGH.id]: { ...NO_PARTS, swell_source: 'ww3', swell_tp: 8, swell_dp: 150,
    swell_1_hs: 1.2, swell_1_tp: 8, swell_1_dp: 150, swell_2_hs: 0.8, swell_2_tp: 6, swell_2_dp: 30,
    wind_dir: 10, wind_speed: 3 },
  [LOVERS.id]: { ...NO_PARTS, swell_source: 'ww3', swell_tp: 15, swell_dp: 300,
    swell_1_hs: 2.2, swell_1_tp: 15, swell_1_dp: 300, swell_2_hs: 0.8, swell_2_tp: 8, swell_2_dp: 200,
    wind_dir: 315, wind_speed: 6 },
};
// 18: the CDIP credit. A calibrated spot that is not on the MOP tier (the shape of all 141), and a
// MOP-tier spot whose rows are model estimates.
const CALIBRATED = { ...SPOT_FIELDS, id: 990020, slug: 'stamp-test-calibrated', name: 'Stamp Test Calibrated',
  swell_window_source: 'nwps' };
const MOP_TIER = { ...SPOT_FIELDS, id: 990021, slug: 'stamp-test-mop', name: 'Stamp Test Mop',
  swell_window_source: 'cdip_mop' };
// 20: no rating is not FLAT. Three Washington spots a few tenths of a degree apart, and one in Alaska.
// Washington, not Oregon: the accuracy fixture's spot row is Oregon's, and item 15 checks the word
// Oregon is nowhere on /accuracy, whose nav search lists every spot's state.
const OREGON = { ...SPOT_FIELDS, state: 'Washington', region: 'Pacific Coast' };
const RATED_OR = { ...OREGON, id: 990022, slug: 'stamp-test-rated', name: 'Stamp Test Rated',
  lat: 46.3, lng: -124.06 };
const FLAT_OR = { ...OREGON, id: 990023, slug: 'stamp-test-flat', name: 'Stamp Test Flat', lat: 46.65, lng: -124.07 };
const NO_DATA_OR = { ...OREGON, id: 990024, slug: 'stamp-test-no-data', name: 'Stamp Test No Data',
  lat: 47.0, lng: -124.17 };
const NO_DATA_AK = { ...SPOT_FIELDS, id: 990025, slug: 'stamp-test-alaska', name: 'Stamp Test Alaska',
  state: 'Alaska', region: 'Southeast', lat: 57.05, lng: -135.35 };
// 24: a roster name that carries its own state, with a cam.
const SEA_CLIFF = { ...SPOT_FIELDS, id: 990027, slug: 'stamp-test-sea-cliff-california',
  name: 'Stamp Test Sea Cliff, California', lat: 36.97, lng: -121.91 };
const SEA_CLIFF_CAM = {
  id: 9901, spot_slug: SEA_CLIFF.slug, cam_name: 'Sea Cliff Test Cam', provider: 'youtube', channel_id: 'UCtest',
  iframe_url: null, resolved_video_id: 'stampvid01', embed_url: 'https://www.youtube-nocookie.com/embed/stampvid01',
  attribution: 'Test Cams', attribution_url: 'https://example.com/cam', display_mode: 'link', status: 'active',
  last_resolved_at: null, last_checked_at: '2026-12-09T18:00:00Z',
  // 31: checked ok.
  check_state: 'ok', check_detail: '200', fail_streak: 0, failing_since: null,
  last_ok_at: '2026-12-09T18:00:00Z', is_down: false,
};
// 31: a cam that is down: two hard failures since it was last ok on 30 November.
const POINT_CAM = {
  id: 9902, spot_slug: 'stamp-test-point', cam_name: 'Point Test Cam', provider: 'webcam', channel_id: null,
  iframe_url: null, resolved_video_id: null, embed_url: null,
  attribution: 'Point Owner', attribution_url: 'https://example.com/point-cam', display_mode: 'link', status: 'active',
  last_resolved_at: null, last_checked_at: '2026-12-09T18:00:00Z',
  check_state: 'failed', check_detail: '404', fail_streak: 2, failing_since: '2026-12-08T18:00:00Z',
  last_ok_at: '2026-11-30T18:00:00Z', is_down: true,
};
const CAMS = [SEA_CLIFF_CAM, POINT_CAM];
// 25: a spot added to the roster after the build: the build's list never names it, so it has no
// page until someone asks for it; a lookup by its slug finds it.
const LATE_ARRIVAL = { ...SPOT_FIELDS, id: 990028, slug: 'stamp-test-late-arrival',
  name: 'Stamp Test Late Arrival', lat: 36.95, lng: -122.02 };
// 27: a spot whose tide station gives the tide's timing but not its height (spots.tide_height_suppressed),
// as the four Mendocino spots on Arena Cove: its rows carry tide_norm and no tide_level_ft.
const TIDE_TIMES = { ...SPOT_FIELDS, id: 990029, slug: 'stamp-test-tide-times', name: 'Stamp Test Tide Times',
  lat: 39.36, lng: -123.82, nearest_tide_station_id: '9416841', nearest_tide_station_dist_km: 50.5,
  tide_height_suppressed: true };
const SOURCE_SPOTS = [PIPELINE, PENSACOLA, SUNSET_POINT, VERIFIED_TIDE, JACKSONVILLE, LAST_WAVE, BACKUP,
  BLANK_HOUR, OLD_RUN];
const SPOTS = [WITH_ROW, NO_ROW, ...SOURCE_SPOTS, COMPASS, KANAHA, RINCON, LOVERS, DILLON, SHARP_PARK,
  SCARBOROUGH, HOOKIPA, CALIBRATED, MOP_TIER, RATED_OR, FLAT_OR, NO_DATA_OR, NO_DATA_AK, SEA_CLIFF, TIDE_TIMES];

// The Surf height tile shows the reading range, the standard step the height falls in
// (lib/formatting.ts fmtHeightRange), so the heights cycle through five 1 ft steps: 1.5, 2.5,
// 3.5, 4.5, 5.5 ft from twelve hours back, reading "1-2ft" ... "5-6ft". Neighbouring hours
// always read differently, so the tile still says which row it shows, to within five hours.
function heightAt(offsetHours: number): number {
  return 1.5 + ((offsetHours + 12) % 5);
}
function tileText(offsetHours: number): string {
  const n = 1 + ((offsetHours + 12) % 5);
  return `${n}-${n + 1}ft`;
}

function row(spotId: number, offsetHours: number): Record<string, unknown> {
  const face = heightAt(offsetHours);
  return {
    spot_id: spotId,
    // timestamptz as PostgREST returns it from the real table.
    valid_time: new Date(T0 + offsetHours * HOUR).toISOString().replace('.000Z', '+00:00'),
    source: 'nwps',
    hs: 1.2, swell_hs: 1.2, tp: 12, dp: 270, swell_tp: 12, swell_dp: 270,
    swell_1_hs: null, swell_1_tp: null, swell_1_dp: null,
    swell_2_hs: null, swell_2_tp: null, swell_2_dp: null,
    swell_3_hs: null, swell_3_tp: null, swell_3_dp: null,
    wind_wave_hs: null, wind_wave_tp: null, wind_wave_dp: null,
    swell_source: 'nwps', wind_speed: 4, wind_dir: 0,
    face_ft: face, face_ft_raw: face,
    dir_gain: 1, wind_mult: 1, tide_mult: 1, chop_ratio: 0.1, chop_mult: 1,
    period_quality: 1, effective_size_ft: face, stars: 3, tide_level_ft: 2.5,
    // 13: an NWPS cycle six hours before the test's hour, too young for the note.
    nwps_cycle: new Date(T0 - 6 * HOUR).toISOString().replace('.000Z', '+00:00'),
  };
}

function hours(from: number, to: number): number[] {
  const out: number[] = [];
  for (let h = from; h <= to; h += 1) out.push(h);
  return out;
}

const BLANK = { hs: null, tp: null, dp: null, swell_hs: 1.1, swell_tp: 11, swell_dp: 280,
  swell_source: 'nwps_height_ww3_dir' };
const ROWS = new Map<number, Record<string, unknown>[]>([
  [WITH_ROW.id, hours(-12, 48).map((h) => row(WITH_ROW.id, h))],
  // 18: the raw height 1.25 times the published one, as a factor of 1.25 leaves it.
  [CALIBRATED.id, hours(-12, 48).map((h) => ({ ...row(CALIBRATED.id, h), face_ft_raw: heightAt(h) * 1.25 }))],
  [MOP_TIER.id, hours(-12, 48).map((h) => row(MOP_TIER.id, h))],
  [SEA_CLIFF.id, hours(-12, 48).map((h) => row(SEA_CLIFF.id, h))],
  [LATE_ARRIVAL.id, hours(-12, 48).map((h) => row(LATE_ARRIVAL.id, h))],
  // 27: a semidiurnal tide position (period 12 h 25 min), no tide height.
  [TIDE_TIMES.id, hours(-12, 48).map((h) => ({ ...row(TIDE_TIMES.id, h), tide_level_ft: null,
    tide_norm: Math.round((0.5 + 0.5 * Math.cos((2 * Math.PI * h) / 12.4167)) * 1000) / 1000 }))],
  // 20: a rated spot (the fixture's 3 stars) and a FLAT one; the two no-data spots have no rows.
  [RATED_OR.id, hours(-12, 48).map((h) => row(RATED_OR.id, h))],
  [FLAT_OR.id, hours(-12, 48).map((h) => ({ ...row(FLAT_OR.id, h), stars: 0 }))],
  [NO_ROW.id, hours(3, 48).map((h) => row(NO_ROW.id, h))],
  ...[COMPASS, KANAHA, RINCON, LOVERS, DILLON, SHARP_PARK, SCARBOROUGH, HOOKIPA].map((sp) => [sp.id,
    hours(-12, 48).map((h) => ({ ...row(sp.id, h), ...COMPASS_HOURS[sp.id] }))] as
    [number, Record<string, unknown>[]]),
  ...SOURCE_SPOTS.map((sp) => [sp.id, hours(-12, 48).map((h) =>
    (sp.id === BLANK_HOUR.id ? { ...row(sp.id, h), ...BLANK }
      : sp.id === OLD_RUN.id
        ? { ...row(sp.id, h), nwps_cycle: new Date(OLD_CYCLE_MS).toISOString().replace('.000Z', '+00:00') }
        : row(sp.id, h)))] as
    [number, Record<string, unknown>[]]),
]);

// 22: how old the stand-in's newest pipeline run is (the health check flips it to 13), and one
// recorded error for /admin/errors.
let freshnessAgeHours = 1;
const SITE_ERRORS = [{
  fingerprint: '0123456789abcdef0123456789abcdef', source: 'server', route: '/spot/[slug]',
  message: 'Stamp test boom', sample_path: '/spot/stamp-test-point', digest: null, count: 7,
  first_seen: new Date(T0 - 2 * HOUR).toISOString(), last_seen: new Date(T0).toISOString(),
}];
const ADMIN_PASSWORD = 'stamp-admin-password';

// Every request the stand-in answers, as "table?query", so a check can see what a build asked.
const asked: string[] = [];

// Item 15: accuracy_daily's per-buoy wave-height rows (lib/accuracy.ts reads point <> '' and
// measure 'hs' for the 28 days before today), filed by the page under every state whose spots use
// the buoy: 42012 is Stamp Test Pensacola's (Florida), 46221 a California spot's.
const isoDay = (offsetDays: number) => new Date(Date.now() + offsetDays * 86_400_000).toISOString().slice(0, 10);
// 29: the swell bulletins (lib/swellBulletin.ts), as pipeline/swell_bulletin.py writes them: days
// from tomorrow, UTC, so every one is still ahead whenever the build runs.
function bulletinDay(offset: number, o: Record<string, unknown>) {
  return { date: isoDay(offset), stars: 3, face_ft: 4.25, basis: 'model', part: 'morning', tp: 15, dp: 320,
    train: 'swell', rated_spots: 2, mean_face_ft: 3, ...o };
}
const BULLETIN_BASE = { schema: 1, time_zone: 'UTC', generated_at: new Date().toISOString(), horizon_days: 5, spots: 2, rated_spots: 2 };
const BULLETINS = [
  { scope: 'zone:hawaii', payload: { ...BULLETIN_BASE, key: 'hawaii', label: 'Hawaii', days: [1, 2, 3, 4, 5].map((n) => bulletinDay(n, {
    stars: n === 3 ? 4 : 3, face_ft: n === 3 ? 6 : 4.25, mean_face_ft: n === 3 ? 4.5 : 3, part: n === 3 ? 'all day' : 'morning',
    spots: [{ slug: 'banzai-pipeline', name: 'Banzai Pipeline', state: 'Hawaii' }] })) } },
  { scope: 'state:California', payload: { ...BULLETIN_BASE, key: 'California', label: 'California', days: [1, 2, 3, 4, 5].map((n) => bulletinDay(n, {
    stars: n === 1 ? 2 : 1.5, face_ft: 2.4, part: 'afternoon',
    spots: [{ slug: 'stamp-test-point', name: 'Stamp Test Point', state: 'California' }] })),
    // The homepage strips (pipeline/swell_bulletin.py spot_days): six days per spot.
    strip_days: 6,
    spot_days: { 'stamp-test-point': [0, 1, 2, 3, 4, 5].map((n) => [isoDay(n), n === 3 ? 4 : 2, n === 3 ? 5.5 : 2.4, 'model']) } } },
];
const acc = (day: string, kind: string, source: string, point: string, lead_day: number,
  n: number, sum_e: number, sum_abs_e: number, sum_o: number) =>
  ({ day, kind, source, region: 'Ignored', point, lead_day, n, sum_e, sum_abs_e, sum_o });
const ACCURACY = [
  acc(isoDay(-1), 'buoy', 'nwps', '42012', 0, 60, 1.8, 15.0, 75.0),
  acc(isoDay(-1), 'buoy', 'nwps', '42012', 1, 60, 0, 18.0, 90.0),
  acc(isoDay(-1), 'buoy', 'nwps', '42012', 3, 60, 0, 24.0, 90.0),
  acc(isoDay(-1), 'buoy', 'nwps', '46221', 0, 49, -4.9, 9.8, 49.0),
  acc(isoDay(-1), 'buoy', 'ww3', '42012', 1, 100, 10.0, 20.0, 200.0),
  acc(isoDay(-1), 'spot', 'spot', 'stamp-test-oregon', 0, 200, -487.7, 493.8, 400.0),
];

// Enough of PostgREST for this site: the spots, their rows, the one buoy reading, and an empty
// list for anything else (every other page then renders its empty state, which is all the build
// needs).
function answer(table: string, q: URLSearchParams): unknown[] {
  // 22: the health check's newest pipeline run, and the admin page's error list.
  if (table === 'nwps_office_freshness') {
    return [{ fetched_at: new Date(Date.now() - freshnessAgeHours * HOUR).toISOString() }];
  }
  if (table === 'site_errors') return SITE_ERRORS;
  // 24: the one cam, for its spot (fetchCamsForSpot) and in the cam lists (fetchCamSlugSet).
  if (table === 'cams') {
    // 31: by spot (fetchCamsForSpot), every active cam (/cams), or those last checked ok
    // (fetchWorkingCamSpots).
    const slug = q.get('spot_slug');
    const state = q.get('check_state');
    return CAMS.filter((c) => (slug === null || slug === 'not.is.null' || slug === `eq.${c.spot_slug}`)
      && (state === null || state === `eq.${c.check_state}`));
  }
  if (table === 'buoy_observations') {
    let rows = [...(OBS[(q.get('buoy_id') ?? '').replace(/^eq\./, '')] ?? [])];
    if (q.get('hs') === 'not.is.null') rows = rows.filter((r) => r.hs !== null);
    const since = q.get('observed_at');
    if (since?.startsWith('gte.')) {
      rows = rows.filter((r) => Date.parse(String(r.observed_at)) >= Date.parse(since.slice(4)));
    }
    rows.sort((a, b) => Date.parse(String(b.observed_at)) - Date.parse(String(a.observed_at)));
    return rows.slice(0, Number(q.get('limit') ?? rows.length));
  }
  if (table === 'buoys') {
    const ids = (/^in\.\((.*)\)$/.exec(q.get('id') ?? '')?.[1] ?? '').split(',').map((v) => v.replace(/^"|"$/g, ''));
    return BUOY_POSITIONS.filter((b) => ids.includes(b.id));
  }
  if (table === 'spots') {
    const slug = q.get('slug');
    // 31: slug=in.(a,b), as fetchWorkingCamSpots asks.
    const inList = /^in\.\((.*)\)$/.exec(slug ?? '')?.[1]?.split(',').map((v) => v.replace(/^"|"$/g, ''));
    if (inList) return SPOTS.filter((s) => inList.includes(s.slug));
    if (slug !== null) return [...SPOTS, LATE_ARRIVAL].filter((s) => slug === `eq.${s.slug}`);
    // 28: the page's box around a spot (lib/spotDescription nearbyBox), as PostgREST filters it.
    const box: [string, string][] = [...q.getAll('lat').map((c): [string, string] => ['lat', c]),
      ...q.getAll('lng').map((c): [string, string] => ['lng', c])];
    if (box.length > 0) {
      return SPOTS.filter((s) => box.every(([k, c]) => {
        const v = Number((s as Record<string, unknown>)[k]);
        const lim = Number(c.slice(4));
        return c.startsWith('gte.') ? v >= lim : c.startsWith('lte.') ? v <= lim : true;
      }));
    }
    // Keyset paging (lib/keyset.ts): the fixture is one short page, so a request for the rows
    // after a cursor (id=gt.N) has none.
    return (q.get('id') ?? '').startsWith('gt.') ? [] : SPOTS;
  }
  if (table === 'swell_bulletins') {
    // 29: one zone (the homepage box) and California's state row (its region page outlook).
    const scope = q.get('scope') ?? '';
    // /spot-days.json (lib/bulletins.ts fetchSpotDays): the state rows' time zone and spot_days.
    if (scope === 'like.state:%') {
      return BULLETINS.filter((b) => b.scope.startsWith('state:')).map((b) => ({
        scope: b.scope, generated_at: b.payload.generated_at,
        time_zone: b.payload.time_zone, spot_days: (b.payload as { spot_days?: unknown }).spot_days ?? null }));
    }
    return BULLETINS.filter((b) => (scope === 'like.zone:%' && b.scope.startsWith('zone:'))
      || scope === `eq.${b.scope}`);
  }
  if (table === 'accuracy_daily') {
    const wanted = q.get('point') === 'neq.' && q.get('measure') === 'eq.hs';
    const kind = q.get('kind');
    const rows = ACCURACY.filter((r) => kind === null || kind === `eq.${r.kind}`);
    return wanted && q.get('or') === null ? rows : [];
  }
  if (table === 'forecasts') {
    const id = q.get('spot_id');
    if (id === null) {
      // 20: the list pages' one query for every spot (lib/queries fetchLatestForecastPerSpot and
      // fetchSparklineData): every spot's rows inside the valid_time window, by time. The fixture
      // is one short page, so a request for the rows after a keyset cursor (or=...) has none.
      if (q.get('or') !== null) return [];
      let all = [...ROWS.values()].flat();
      for (const cond of q.getAll('valid_time')) {
        const at = Date.parse(cond.slice(4));
        if (cond.startsWith('gte.')) all = all.filter((r) => Date.parse(String(r.valid_time)) >= at);
        if (cond.startsWith('lte.')) all = all.filter((r) => Date.parse(String(r.valid_time)) <= at);
      }
      return all.sort((a, b) => Date.parse(String(a.valid_time)) - Date.parse(String(b.valid_time)));
    }
    const spot = [...SPOTS, LATE_ARRIVAL].find((s) => id === `eq.${s.id}`);
    return spot ? ROWS.get(spot.id) ?? [] : [];
  }
  return [];
}

// 30: a surf news feed and the NWS alerts, served by the stand-in. Dates are relative to now, as
// the real ones are; the zones are real ones from data/nws_zones.json (CAZ043 is San Diego's
// coast, HIZ007 Oahu's north shore; KSZ001 is in Kansas, where we have no spot).
const NEWS_T0 = Date.now();
const hoursFromNow = (h: number) => new Date(NEWS_T0 + h * 3_600_000);
const NEWS_FEED = `
<?xml version="1.0" encoding="UTF-8"?><rss xmlns:media="http://search.yahoo.com/mrss/" version="2.0"><channel>
<item><title><![CDATA[Stamp Test Swell Lights Up the Point]]></title><link>https://news.example/stamp-swell</link>
<pubDate>${hoursFromNow(-5).toUTCString()}</pubDate><description><![CDATA[<p>Feed body text never shown.</p>]]></description>
<media:thumbnail url="https://news.example/stamp-swell.jpg"/></item>
<item><title>Holiday Gift Guide for Stamp Testers</title><link>https://news.example/gifts</link>
<pubDate>${hoursFromNow(-6).toUTCString()}</pubDate><media:thumbnail url="https://news.example/gifts.jpg"/></item>
<item><title>A Story With No Picture</title><link>https://news.example/no-picture</link>
<pubDate>${hoursFromNow(-7).toUTCString()}</pubDate></item>
<item><title>Second Stamp &amp; Story</title><link>https://news.example/second</link>
<pubDate>${hoursFromNow(-30).toUTCString()}</pubDate><enclosure url="https://news.example/second.jpg" type="image/jpeg" length="1"/></item>
</channel></rss>`;
const nwsAlert = (id: string, event: string, ugc: string[], endsH: number, extra: Record<string, unknown> = {}) => ({
  type: 'Feature', properties: {
    '@id': `https://api.weather.gov/alerts/${id}`, id, event, status: 'Actual', messageType: 'Alert',
    sent: hoursFromNow(-2).toISOString(), ends: hoursFromNow(endsH).toISOString(), expires: hoursFromNow(endsH).toISOString(),
    headline: `${event} issued by NWS stamp test`, areaDesc: `${ugc.join(', ')} Coastal Areas`,
    geocode: { UGC: ugc }, affectedZones: ugc.map((z) => `https://api.weather.gov/zones/forecast/${z}`), parameters: {}, ...extra,
  },
});
const NWS_ALERTS = { type: 'FeatureCollection', features: [
  nwsAlert('urn:stamp-ca', 'High Surf Advisory', ['CAZ043'], 30, { parameters: { AWIPSidentifier: ['CFWSGX'] }, areaDesc: 'San Diego County Coastal Areas' }),
  // Two more in California (Orange County, Ventura), so its region page shows two and "Show all 3".
  nwsAlert('urn:stamp-ca2', 'High Surf Advisory', ['CAZ552'], 32, { areaDesc: 'Orange County Coastal' }),
  nwsAlert('urn:stamp-ca3', 'High Surf Advisory', ['CAZ354'], 34, { areaDesc: 'Ventura County Beaches' }),
  nwsAlert('urn:stamp-hi', 'High Surf Warning', ['HIZ007'], 20, { areaDesc: 'Oahu North Shore' }),
  nwsAlert('urn:stamp-ks', 'High Surf Warning', ['KSZ001'], 20),
  nwsAlert('urn:stamp-over', 'High Surf Warning', ['CAZ043'], -1),
] };
const nwsAsked: string[] = [];

// 22: RPC calls are POSTs to /rest/v1/rpc/<name>; each one's name and body is kept here.
const rpcCalls: { fn: string; body: Record<string, unknown> }[] = [];
const stub = http.createServer((req, res) => {
  const url = new URL(req.url ?? '/', 'http://stub');
  if (url.pathname === '/alerts/active') {
    nwsAsked.push(url.search);
    res.writeHead(200, { 'content-type': 'application/geo+json' });
    res.end(JSON.stringify(NWS_ALERTS));
    return;
  }
  if (url.pathname === '/feeds/news.xml') {
    res.writeHead(200, { 'content-type': 'application/rss+xml' });
    res.end(NEWS_FEED);
    return;
  }
  if (url.pathname === '/feeds/broken.xml') {
    res.writeHead(503, { 'content-type': 'text/plain' });
    res.end('down');
    return;
  }
  const rpc = /^\/rest\/v1\/rpc\/([a-z_]+)$/.exec(url.pathname)?.[1];
  if (rpc) {
    let raw = '';
    req.on('data', (c) => { raw += c; });
    req.on('end', () => {
      let body: Record<string, unknown> = {};
      try { body = JSON.parse(raw); } catch { /* keep {} */ }
      rpcCalls.push({ fn: rpc, body });
      asked.push(`rpc/${rpc}`);
      res.writeHead(200, { 'content-type': 'application/json; charset=utf-8' });
      res.end(JSON.stringify(rpc === 'record_site_error' ? [{ window_count: 1, accepted: true }]
        : rpc === 'try_site_alert_lease' ? false : null));
    });
    return;
  }
  const table = /^\/rest\/v1\/([a-z_]+)$/.exec(url.pathname)?.[1];
  asked.push(`${table}?${url.searchParams.toString()}`);
  res.writeHead(200, { 'content-type': 'application/json; charset=utf-8' });
  res.end(JSON.stringify(table ? answer(table, url.searchParams) : []));
});

// --------------------------------------------------------------------------------------------
// Reading a served page.
// --------------------------------------------------------------------------------------------

type Tag = { content: string; index: number };

/** Every <meta> with this name, in document order, with where it sits in the HTML. */
function metaTags(html: string, name: string): Tag[] {
  const out: Tag[] = [];
  for (const m of html.matchAll(/<meta\b[^>]*>/g)) {
    const attrs = new Map<string, string>();
    for (const a of m[0].matchAll(/([A-Za-z_:][-A-Za-z0-9_:.]*)="([^"]*)"/g)) {
      attrs.set(a[1].toLowerCase(), a[2]);
    }
    if (attrs.get('name') === name) out.push({ content: attrs.get('content') ?? '', index: m.index ?? -1 });
  }
  return out;
}

/** The value in the Surf height tile: the page's headline height. */
function surfHeightTile(html: string): string | null {
  const m = /Surf height<\/span>[\s\S]*?<span class="font-cond text-\[28px\][^"]*">([^<]*)<\/span>/.exec(html);
  return m ? m[1] : null;
}

/** What the page states about a spot's break and tide, read off the served HTML. React puts an
 *  empty comment between adjacent text nodes ("tide: <!-- -->low"), so those are removed. */
function sourcedFacts(html: string) {
  const text = (v: string | undefined) => (v === undefined ? null : v.replace(/<!-- -->/g, ''));
  const chip = /<span class="inline-flex items-center px-2 py-0\.5 rounded-\[3px\] bg-white border border-rule text-ink2 text-\[13px\]">([^<]*)<\/span>/.exec(html);
  const tideChip = /<span>tide: (?:<!-- -->)?([^<]*)<\/span>/.exec(html);
  const infoRow = (k: string) => new RegExp(
    `<span class="text-ink2-muted shrink-0">${k}</span><span class="text-ink2 text-right truncate">([^<]*)</span>`,
  ).exec(html)?.[1];
  const optimalRow = (k: string) => new RegExp(
    `<span class="text-ink2-muted">${k}</span><span class="text-ink2 text-right truncate tabular-nums">([^<]*)</span>`,
  ).exec(html)?.[1];
  return {
    breakChip: text(chip?.[1]) ?? '(none)',
    tideChip: text(tideChip?.[1]) ?? '(none)',
    infoBreak: text(infoRow('Break')), infoTide: text(infoRow('Tide preference')),
    optimalTide: text(optimalRow('Tide')), optimalBreak: text(optimalRow('Break')),
  };
}

/** Every US zone abbreviation the page shows, sorted: which zone its times are in. */
function zonesOn(html: string): string {
  return [...new Set(html.replace(/<!-- -->/g, '').match(/\b(PDT|PST|MDT|MST|CDT|CST|EDT|EST|HST|AST)\b/g) ?? [])]
    .sort().join(',');
}

/** The Nearest buoy card's Reading row. */
function buoyReading(html: string): string | null {
  return /<span class="text-ink2-muted shrink-0">Reading<\/span><span class="text-ink2 text-right truncate">([^<]*)<\/span>/
    .exec(html)?.[1] ?? null;
}

/** The Nearest buoy card's Buoy row. */
function buoyTitle(html: string): string | null {
  return /<span class="text-ink2-muted shrink-0">Buoy<\/span><span class="text-ink2 text-right truncate">([^<]*)<\/span>/
    .exec(html)?.[1] ?? null;
}

/** The Nearest buoy card's "No recent wave reading (last: ...)" date. */
function buoyLast(html: string): string | null {
  return /No recent wave reading \(last: ([^)]*)\)/.exec(html)?.[1] ?? null;
}

/** A Nearest buoy card row by its label: "Hs", "Last wave reading", ... */
function buoyRow(html: string, k: string): string | null {
  return new RegExp(`<span class="text-ink2-muted shrink-0">${k}</span><span class="text-ink2 text-right truncate">([^<]*)</span>`)
    .exec(html)?.[1] ?? null;
}

/** Checks one tag is there exactly once, inside <head>, and returns its content. */
function oneTagInHead(label: string, html: string, name: string): string | undefined {
  const tags = metaTags(html, name);
  eq(`${label}: ${name} is in the served HTML exactly once`, tags.length, 1);
  const headEnd = html.indexOf('</head>');
  check(`${label}: ${name} is inside <head>`,
    tags.length > 0 && headEnd > 0 && tags.every((t) => t.index < headEnd),
    `tag at ${tags[0]?.index}, </head> at ${headEnd}`);
  return tags[0]?.content;
}

/** Checks a tag's content is a timestamp in toISOString's form, and returns it in ms. */
function asTimestamp(label: string, value: string | undefined): number {
  check(`${label} is ISO 8601 UTC, YYYY-MM-DDTHH:MM:SS.sssZ (${value})`,
    value !== undefined && ISO_UTC.test(value));
  const ms = value === undefined ? Number.NaN : Date.parse(value);
  check(`${label} parses as a timestamp`, Number.isFinite(ms), String(value));
  check(`${label} reads back unchanged`,
    Number.isFinite(ms) && new Date(ms).toISOString() === value);
  return ms;
}

/**
 * sp-headline-hour against sp-rendered-at and against the tile: the hour that contains the render
 * time, and the fixture row whose height the Surf height tile shows.
 */
function checkHeadline(label: string, html: string, renderedMs: number): string | undefined {
  const headline = oneTagInHead(label, html, 'sp-headline-hour');
  const headlineMs = asTimestamp(`${label}: sp-headline-hour`, headline);
  const containingHour = Math.floor(renderedMs / HOUR) * HOUR;
  eq(`${label}: sp-headline-hour is the hour containing sp-rendered-at`,
    headline, new Date(containingHour).toISOString());
  const offset = (headlineMs - T0) / HOUR;
  eq(`${label}: the Surf height tile shows that hour's row (${tileText(offset)})`,
    surfHeightTile(html), tileText(offset));
  return headline;
}

// --------------------------------------------------------------------------------------------
// Build, serve, read.
// --------------------------------------------------------------------------------------------

let env: NodeJS.ProcessEnv = process.env;
let server: ChildProcess | null = null;
let serverLog = '';

function nextCommand(args: string[]): Promise<{ code: number | null; log: string }> {
  return new Promise((resolve) => {
    const child = spawn(process.execPath, [NEXT_BIN, ...args], {
      cwd: FRONTEND, env, stdio: ['ignore', 'pipe', 'pipe'],
    });
    let log = '';
    child.stdout?.on('data', (d) => { log += d; });
    child.stderr?.on('data', (d) => { log += d; });
    child.on('close', (code) => resolve({ code, log }));
  });
}

async function freePort(): Promise<number> {
  const probe = http.createServer();
  await new Promise<void>((resolve) => probe.listen(0, '127.0.0.1', resolve));
  const { port } = probe.address() as AddressInfo;
  await new Promise<void>((resolve) => probe.close(() => resolve()));
  return port;
}

async function main(): Promise<void> {
  await new Promise<void>((resolve) => stub.listen(0, '127.0.0.1', resolve));
  const stubUrl = `http://127.0.0.1:${(stub.address() as AddressInfo).port}`;
  env = {
    ...process.env,
    SUPABASE_URL: stubUrl,
    NEXT_PUBLIC_SUPABASE_URL: stubUrl,
    SUPABASE_SERVICE_KEY: 'stamp-test-key',
    REVALIDATE_SECRET: SECRET,
    ADMIN_PASSWORD,
    NEXT_TELEMETRY_DISABLED: '1',
    // 30: news and NWS alerts from the stand-in, never the real services.
    NWS_API_BASE: stubUrl,
    NEWS_FEEDS_JSON: JSON.stringify([
      { id: 'stamp', name: 'Stamp News', url: `${stubUrl}/feeds/news.xml`, images: true },
      { id: 'broken', name: 'Broken News', url: `${stubUrl}/feeds/broken.xml`, images: true },
    ]),
    NO_PROXY: '127.0.0.1,localhost',
    no_proxy: '127.0.0.1,localhost',
  };

  // 9 needs the first build to start with no fetch cache, so the spot rows it caches are the
  // ones this fixture serves now; the second build then keeps what the first one left.
  fs.rmSync(path.join(FRONTEND, '.next', 'cache', 'fetch-cache'), { recursive: true, force: true });

  async function buildSite(label: string): Promise<{ buildStart: number; buildEnd: number }> {
    console.log(`Building the site against the stand-in Supabase (${label})…`);
    const buildStart = Date.now();
    const build = await nextCommand(['build']);
    const buildEnd = Date.now();
    if (build.code !== 0) {
      console.log(build.log.split('\n').slice(-80).join('\n'));
      throw new Error(`next build exited ${build.code}`);
    }
    console.log(`Built in ${((buildEnd - buildStart) / 1000).toFixed(0)} s.\n`);
    return { buildStart, buildEnd };
  }

  let site = '';
  async function startSite(): Promise<void> {
    const port = await freePort();
    site = `http://127.0.0.1:${port}`;
    server = spawn(process.execPath, [NEXT_BIN, 'start', '-p', String(port), '-H', '127.0.0.1'], {
      cwd: FRONTEND, env, stdio: ['ignore', 'pipe', 'pipe'], detached: true,
    });
    server.stdout?.on('data', (d) => { serverLog += d; });
    server.stderr?.on('data', (d) => { serverLog += d; });
    const upBy = Date.now() + 60_000;
    for (;;) {
      try {
        if ((await fetch(`${site}/robots.txt`)).ok) break;
      } catch {
        // not listening yet
      }
      if (Date.now() > upBy) throw new Error(`next start never answered:\n${serverLog}`);
      await sleep(250);
    }
  }

  const { buildStart, buildEnd } = await buildSite('first build');
  await startSite();

  async function load(slug: string) {
    const res = await fetch(`${site}/spot/${slug}`);
    const html = await res.text();
    return { status: res.status, html, doneAt: Date.now(), cache: res.headers.get('x-nextjs-cache') };
  }

  // 1-3, 5, 7: the copy the build prerendered.
  const first = await load(WITH_ROW.slug);
  eq('the spot page answers 200', first.status, 200);
  const builtStamp = oneTagInHead('prerendered copy', first.html, 'sp-rendered-at');
  const builtMs = asTimestamp('prerendered copy: sp-rendered-at', builtStamp);
  check('prerendered copy: sp-rendered-at falls inside the build, not at the request',
    builtMs >= buildStart && builtMs <= buildEnd,
    `${builtStamp} vs build ${new Date(buildStart).toISOString()}..${new Date(buildEnd).toISOString()}`);
  const builtHeadline = checkHeadline('prerendered copy', first.html, builtMs);
  console.log(`        (x-nextjs-cache: ${first.cache}; sp-rendered-at ${builtStamp}; `
    + `sp-headline-hour ${builtHeadline})`);

  const hits = [...first.html.matchAll(new RegExp(CURL_GREP, 'g'))].map((m) => m[0]);
  eq('the curl grep pattern finds exactly two tags', hits.length, 2);
  eq('...sp-rendered-at first', hits[0], `name="sp-rendered-at" content="${builtStamp}"`);
  eq('...then sp-headline-hour', hits[1], `name="sp-headline-hour" content="${builtHeadline}"`);

  const again = await load(WITH_ROW.slug);
  eq('a later request gets the same cached copy: same sp-rendered-at',
    metaTags(again.html, 'sp-rendered-at')[0]?.content, builtStamp);
  eq('...and the same sp-headline-hour',
    metaTags(again.html, 'sp-headline-hour')[0]?.content, builtHeadline);

  // 6: no row for the current hour.
  const gap = await load(NO_ROW.slug);
  eq('the no-current-row spot page answers 200', gap.status, 200);
  check('no current row: the page says there is no forecast for the current hour',
    gap.html.includes('No forecast published for the current hour'));
  const gapStamp = oneTagInHead('no current row', gap.html, 'sp-rendered-at');
  const gapMs = asTimestamp('no current row: sp-rendered-at', gapStamp);
  check('no current row: sp-rendered-at falls inside the build',
    gapMs >= buildStart && gapMs <= buildEnd, String(gapStamp));
  eq('no current row: sp-headline-hour is absent, not a neighbouring hour',
    metaTags(gap.html, 'sp-headline-hour').length, 0);
  eq('no current row: the curl grep pattern finds just sp-rendered-at',
    [...gap.html.matchAll(new RegExp(CURL_GREP, 'g'))].length, 1);

  // 8: the break type and tide, by source, on four spot pages and two region lists.
  const EXPECTED: [string, ReturnType<typeof sourcedFacts>][] = [
    [PIPELINE.slug, { breakChip: 'reef', tideChip: '(none)', infoBreak: 'reef', infoTide: '—',
                      optimalTide: '—', optimalBreak: 'reef' }],
    [PENSACOLA.slug, { breakChip: 'beach (unverified)', tideChip: '(none)',
                       infoBreak: 'beach (unverified)', infoTide: '—',
                       optimalTide: '—', optimalBreak: 'beach (unverified)' }],
    [SUNSET_POINT.slug, { breakChip: '(none)', tideChip: '(none)', infoBreak: '—', infoTide: '—',
                          optimalTide: '—', optimalBreak: '—' }],
    [VERIFIED_TIDE.slug, { breakChip: 'point', tideChip: 'Low to mid', infoBreak: 'point',
                           infoTide: 'Low to mid', optimalTide: 'Low to mid', optimalBreak: 'point' }],
  ];
  for (const [slug, want] of EXPECTED) {
    const page = await load(slug);
    eq(`${slug}: the spot page answers 200`, page.status, 200);
    const got = sourcedFacts(page.html);
    console.log(`        ${slug}: ${JSON.stringify(got)}`);
    eq(`${slug}: header chip, both cards' Break and Tide rows`, JSON.stringify(got), JSON.stringify(want));
  }
  check('no served spot page says "tide: mid" or "tide: low" for an unattributed preference',
    !(await load(PIPELINE.slug)).html.includes('>tide: ')
    && !(await load(PENSACOLA.slug)).html.includes('>tide: '));
  for (const [state, has, hasNot] of [
    ['florida', '>beach (unverified)<', '>beach<'],
    ['hawaii', '>reef<', 'reef (unverified)'],
  ] as const) {
    const res = await fetch(`${site}/region/${state}`);
    const html = (await res.text()).replace(/<!-- -->/g, '');
    eq(`/region/${state} answers 200`, res.status, 200);
    const list = /<span class="text-xs text-text-muted">([^<]*)<\/span>/.exec(html)?.[1]?.trim();
    console.log(`        /region/${state} break label: ${JSON.stringify(list)}`);
    check(`/region/${state}: the list's break label is ${has.slice(1, -1)}`,
      html.replace(/>\s+/g, '>').replace(/\s+</g, '<').includes(has)
      && !html.replace(/>\s+/g, '>').replace(/\s+</g, '<').includes(hasNot));
  }

  // Region slugs (lib/regionSlug.ts, 2026-12-01): any other spelling is a 308 to the slug, and the
  // page names itself as the report for its state.
  for (const spelling of ['Hawaii', 'HAWAII', 'hawaii%20', 'Hawaii/']) {
    const res = await fetch(`${site}/region/${spelling}`, { redirect: 'manual' });
    const to = res.headers.get('location') ?? '';
    console.log(`        /region/${spelling} -> ${res.status} ${to}`);
    if (spelling.endsWith('/')) continue;      // Next's own trailing-slash redirect, not ours
    check(`/region/${spelling} is a 308 to /region/hawaii`,
      res.status === 308 && new URL(to, site).pathname === '/region/hawaii', `${res.status} ${to}`);
  }
  {
    const html = (await (await fetch(`${site}/region/hawaii`)).text()).replace(/<!-- -->/g, '');
    check('/region/hawaii: the H1 names the report', /<h1[^>]*>Hawaii Surf Report &amp; Forecast<\/h1>/.test(html));
    check('/region/hawaii: the canonical is the slug',
      html.includes('<link rel="canonical" href="https://stormypetrel.surf/region/hawaii"'));
    check('/region/hawaii: an intro and a best-right-now section',
      html.includes('Pick a spot for its full forecast') && html.includes('>Best right now<'));
    check('/region/hawaii: the title is the region report title',
      /<title>Hawaii Surf Report &amp; \d+-Day Forecast \| Stormy Petrel<\/title>/.test(html));
  }

  // 4: a regenerated copy.
  const revalidatedAt = Date.now();
  const reval = await fetch(`${site}/api/revalidate`, {
    method: 'POST',
    headers: { authorization: `Bearer ${SECRET}`, 'content-type': 'application/json' },
    body: JSON.stringify({ paths: [`/spot/${WITH_ROW.slug}`] }),
  });
  eq('the revalidation endpoint accepts the spot path', reval.status, 200);
  let fresh: { html: string; doneAt: number; stamp: string } | null = null;
  for (let i = 0; i < 40 && fresh === null; i += 1) {
    const page = await load(WITH_ROW.slug);
    const stamp = metaTags(page.html, 'sp-rendered-at')[0]?.content;
    if (stamp !== undefined && stamp !== builtStamp) fresh = { html: page.html, doneAt: page.doneAt, stamp };
    else await sleep(250);
  }
  check('after revalidation a request gets a regenerated copy with a new sp-rendered-at',
    fresh !== null);
  if (fresh !== null) {
    oneTagInHead('regenerated copy', fresh.html, 'sp-rendered-at');
    const freshMs = asTimestamp('regenerated copy: sp-rendered-at', fresh.stamp);
    check('regenerated copy: rendered after the revalidation was asked for',
      freshMs >= revalidatedAt, `${fresh.stamp} vs ${new Date(revalidatedAt).toISOString()}`);
    check('regenerated copy: rendered no later than the request that returned it',
      freshMs <= fresh.doneAt, `${fresh.stamp} vs ${new Date(fresh.doneAt).toISOString()}`);
    const freshHeadline = checkHeadline('regenerated copy', fresh.html, freshMs);
    console.log(`        (sp-rendered-at ${fresh.stamp}; sp-headline-hour ${freshHeadline})`);
  }

  // 10: the surf-report card, server-rendered.
  const CHIPS: Array<[string, string]> = [
    ['Ankle', 'under 1 ft'], ['Knee', '1–2 ft'], ['Thigh', '2–2.5 ft'], ['Waist', '2.5–3.5 ft'],
    ['Chest', '3.5–4.5 ft'], ['Shoulder', '4.5–5.5 ft'], ['Head high', '5.5–6.5 ft'],
    ['Overhead', '6.5–8 ft'], ['Well overhead', '8–10 ft'], ['Double overhead', '10–13 ft'],
    ['Triple overhead +', '13 ft +'],
  ];
  for (const slug of [WITH_ROW.slug, PIPELINE.slug]) {
    const html = (await load(slug)).html.replace(/<!-- -->/g, '');
    check(`${slug}: the card asks "Surfed here today? How big were most waves?"`,
      html.includes('Surfed here today? How big were most waves?'));
    const chips = [...html.matchAll(
      /<span class="block">([^<]*)<\/span><span class="block text-\[10px\] text-text-muted">([^<]*)<\/span>/g,
    )].map((m) => [m[1], m[2]]);
    eq(`${slug}: the eleven chips with their feet hints, in order`, JSON.stringify(chips),
      JSON.stringify(CHIPS));
    check(`${slug}: no "Was this right?" link`, !html.includes('Was this right?'));
    check(`${slug}: no Hawaiian-scale note`, !html.includes('Hawaiian scale'));
  }

  // 24: the phone fixes.
  {
    const res = await load(SEA_CLIFF.slug);
    eq(`${SEA_CLIFF.slug}: answers 200 at its unchanged slug`, res.status, 200);
    const html = res.html.replace(/<!-- -->/g, '');
    check('the heading is the name without its state', /<h1[^>]*>Stamp Test Sea Cliff<\/h1>/.test(html));
    check('...and so is the title', html.includes('<title>Stamp Test Sea Cliff Surf Report') && !html.includes('Sea Cliff, California Surf'));
    const camAt = html.indexOf('data-cam-block');
    const fcAt = html.indexOf('data-forecast-block');
    const camLink = html.indexOf('href="https://example.com/cam"');
    check('the cam is in the cam block, as a link to its owner\'s page', camAt >= 0 && camLink > camAt && camLink < fcAt
      && html.slice(camLink, camLink + 200).includes('target="_blank"'));
    check('...credited to its owner', html.slice(camAt, fcAt).includes('Live cam from Test Cams'));
    check('...and nothing embedded: no iframe and no image in the cam block, no player anywhere',
      !/<iframe|<img/.test(html.slice(camAt, fcAt)) && !html.includes('youtube-nocookie.com/embed'));
    check('...which a phone places after the forecast block (order-2), and lg before it',
      /class="order-2 lg:order-1 empty:hidden" data-cam-block/.test(html) && /class="order-1 lg:order-2 space-y-6" data-forecast-block/.test(html));
    check('...and the surf-report card is in the forecast block', html.indexOf('Surfed here today?') > fcAt);
    check('the forecast table is the phone\'s scroll box', /class="overflow-auto max-h-\[70vh\][^"]*" data-forecast-scroll/.test(html));
    // 31: the daily cam check's results, served.
    check('the cam block is headed "<Spot> surf cam"', html.slice(camAt, fcAt).includes('Stamp Test Sea Cliff surf cam'));
    check('...a cam checked ok has no offline line', !html.slice(camAt, fcAt).includes('Offline right now'));
    const pt = (await (await fetch(`${site}/spot/${WITH_ROW.slug}`)).text()).replace(/<!-- -->/g, '');
    const ptCam = pt.slice(pt.indexOf('data-cam-block'), pt.indexOf('data-forecast-block'));
    check('a cam that is down: "Stamp Test Point surf cam", "Offline right now · Last seen working Nov 30"',
      ptCam.includes('Stamp Test Point surf cam') && ptCam.includes('data-cam-offline')
      && ptCam.includes('Offline right now') && ptCam.includes('Last seen working Nov 30'), ptCam.slice(0, 600));
    check('...still links the owner\'s page in a new tab, credited',
      /href="https:\/\/example\.com\/point-cam" target="_blank" rel="noopener noreferrer"[^>]*>Live cam from Point Owner</.test(ptCam));
    check('...and the nearest spot with a working cam, 10 km away',
      ptCam.includes('Working cams nearby:') && /href="\/spot\/stamp-test-sea-cliff-california"[^>]*>Stamp Test Sea Cliff<\/a> \(10 km\)/.test(ptCam),
      (ptCam.match(/Working cams nearby:.{0,300}/) ?? [''])[0]);
    const camsPage = (await (await fetch(`${site}/cams`)).text()).replace(/<!-- -->/g, '');
    check('/cams: title and H1 "Live surf cams across the US"',
      camsPage.includes('<title>Live Surf Cams Across the US | Stormy Petrel</title>')
      && /<h1[^>]*>\s*Live surf cams across the US\s*<\/h1>/.test(camsPage));
    check('...then "2 cams, 1 live now"', /data-cam-counts[^>]*>2 cams, 1 live now</.test(camsPage),
      (camsPage.match(/data-cam-counts[^>]*>[^<]*/) ?? [''])[0]);
    const caSection = camsPage.slice(camsPage.indexOf('data-cam-region="California"'));
    check('...a California section, spots A–Z',
      caSection.indexOf('>Stamp Test Point<') > 0 && caSection.indexOf('>Stamp Test Point<') < caSection.indexOf('>Stamp Test Sea Cliff<'));
    const offlineBadges = camsPage.match(/>Offline</g) ?? [];
    check('..."Offline" on the down cam\'s card only', offlineBadges.length === 1
      && caSection.indexOf('>Offline<') > caSection.indexOf('>Stamp Test Point<')
      && caSection.indexOf('>Offline<') < caSection.indexOf('>Stamp Test Sea Cliff<'));
    const ca = (await (await fetch(`${site}/region/california`)).text()).replace(/<!-- -->/g, '');
    check('/region/california lists it under its shown name', ca.includes('>Stamp Test Sea Cliff<') && !ca.includes('Sea Cliff, California'));
    const mapHtml = await (await fetch(`${site}/map`)).text();
    check('/map is dvh tall', mapHtml.includes('supports-[height:100dvh]:h-[calc(100dvh-3.5rem)]'));
    // 25: a missing spot is a real 404 (was a noindexed 200 while a loading.tsx streamed it).
    const nf = await fetch(`${site}/spot/no-such-spot-anywhere`);
    const nfHtml = await nf.text();
    eq('a missing spot answers 404', nf.status, 404);
    check('...with "Page not found" and a spot search', nfHtml.includes('Page not found') && nfHtml.includes('data-404-search'));
    check('...noindex', nfHtml.includes('<meta name="robots" content="noindex"/>'));
    for (const attempt of ['first', 'second']) {
      const late = await fetch(`${site}/spot/${LATE_ARRIVAL.slug}`);
      const lateHtml = (await late.text()).replace(/<!-- -->/g, '');
      eq(`a spot added after the build answers 200 on the ${attempt} request`, late.status, 200);
      check(`...with its own page (${attempt})`, /<h1[^>]*>Stamp Test Late Arrival<\/h1>/.test(lateHtml)
        && !lateHtml.includes('<meta name="robots" content="noindex"/>'), (lateHtml.match(/<h1[^>]*>.{0,80}/) ?? [lateHtml.slice(0, 300)])[0]);
    }
    // 26: the build is not production (VERCEL_ENV unset), so no page carries the analytics tag;
    // and /map's Leaflet and marker-cluster styles come from the site's own stylesheets.
    check('a non-production build carries no analytics tag', !mapHtml.includes('googletagmanager.com')
      && !mapHtml.includes('G-S7Y5BXQ125') && !html.includes('googletagmanager.com'));
    check('/map loads nothing from unpkg', !mapHtml.includes('unpkg.com'));
    const cssHrefs = [...mapHtml.matchAll(/<link rel="stylesheet" href="([^"]+\.css)"/g)].map((m) => m[1]);
    const css = (await Promise.all(cssHrefs.map(async (h) => (await fetch(new URL(h, site))).text()))).join('\n');
    check('/map links its stylesheets from the site itself', cssHrefs.length > 0 && cssHrefs.every((h) => h.startsWith('/_next/')),
      cssHrefs.join(' '));
    check('...which carry Leaflet\'s and the marker clusters\' styles', css.includes('.leaflet-container')
      && css.includes('.marker-cluster-small'));
    // 25: a missing region is a real 404 too; a region with spots still answers 200.
    const nr = await fetch(`${site}/region/no-such-region-anywhere`);
    const nrHtml = await nr.text();
    eq('a missing region answers 404', nr.status, 404);
    check('...with "Page not found" and a spot search', nrHtml.includes('Page not found') && nrHtml.includes('data-404-search'));
    eq('a region with spots answers 200', (await fetch(`${site}/region/california`)).status, 200);
    const nf2 = await fetch(`${site}/no-such-page-anywhere`);
    eq('a path that matches no route answers 404', nf2.status, 404);
    check('...with the same page and search', (await nf2.text()).includes('data-404-search'));
  }

  // 27: the tide's times where its height is withheld (lib/tideTiming.ts).
  {
    const html = (await load(TIDE_TIMES.slug)).html.replace(/<!-- -->/g, '');
    check(`${TIDE_TIMES.slug}: the chart is titled for tide times`, html.includes('Tide times · next 48h') && !html.includes('Tide (ft) · next 48h'));
    check('...says which station, how far, and why there are no feet', html.includes(
      'Tide times from NOAA&#x27;s Arena Cove station, 51 km away. Close enough for when high and low tide come; too far to give this spot&#x27;s tide height, so heights aren&#x27;t shown.'));
    check('...and no longer says there is no tide data', !html.includes('No tide data for this spot.'));
    const tile = html.slice(html.indexOf('>Tide<'), html.indexOf('>Tide<') + 1500);
    check('the Tide tile says rising or falling, with no feet', /(Rising|Falling|Slack)/.test(tile) && tile.includes('height not shown')
      && !/\d ft/.test(tile), tile.slice(0, 400));
    const plain = (await load(WITH_ROW.slug)).html.replace(/<!-- -->/g, '');
    check('a spot with its tide height keeps the feet chart and tile', plain.includes('Tide (ft) · next 48h') && plain.includes('2.5 ft')
      && !plain.includes('data-tide-timing-caption'));
  }

  // 28: the description's nearby spots link to their pages (lib/spotDescription.ts).
  {
    const html = (await load(WITH_ROW.slug)).html.replace(/<!-- -->/g, '');
    const desc = html.slice(html.indexOf('data-spot-description'), html.indexOf('</div>', html.indexOf('data-spot-description')));
    eq(`${WITH_ROW.slug}: the description's two paragraphs and its nearby line, one <p> each`,
      (desc.match(/<p>/g) ?? []).length, 3);
    check('...the paragraphs as written', desc.includes('<p>Stamp Test Point is a reef break in California. It faces south.</p>')
      && desc.includes('<p>Wind from the north blows offshore here.</p>') && desc.includes('<p>Nearby spots: '), desc);
    check(`${WITH_ROW.slug}: a nearby spot inside the box is a link to its page`,
      /<a [^>]*href="\/spot\/stamp-test-gap"[^>]*>Stamp Test Gap<\/a> \(1 km\) and /.test(desc), desc);
    check('...one the box does not hold stays plain text', desc.includes(' and Stamp Test Tide Times (268 km).')
      && !desc.includes('href="/spot/stamp-test-tide-times"'), desc);
    check('...and the page links no spot to itself', !desc.includes('href="/spot/stamp-test-point"'));
  }

  // 11: the Nearest buoy box (lib/buoyDisplay).
  const pens = (await load(PENSACOLA.slug)).html.replace(/<!-- -->/g, '');
  eq(`${PENSACOLA.slug}: the buoy with its distance`, buoyTitle(pens), 'NDBC 42012 · 41 km away');
  check(`${PENSACOLA.slug}: an hour-old reading is shown`, buoyReading(pens) !== null);
  const sunset = (await load(SUNSET_POINT.slug)).html.replace(/<!-- -->/g, '');
  check(`${SUNSET_POINT.slug}: past 150 km, no reading, the nearest named`,
    sunset.includes('No buoy within 150 km (nearest: NDBC 46221, 381 km)'));
  eq(`${SUNSET_POINT.slug}: no Buoy or Reading row`,
    JSON.stringify([buoyTitle(sunset), buoyReading(sunset)]), '[null,null]');
  check(`${SUNSET_POINT.slug}: the station link`,
    sunset.includes('https://www.ndbc.noaa.gov/station_page.php?station=46221'));
  const jax11 = (await load(JACKSONVILLE.slug)).html.replace(/<!-- -->/g, '');
  eq(`${JACKSONVILLE.slug}: no distance on the row, so the id alone`, buoyTitle(jax11), 'NDBC 41112');
  eq(`${JACKSONVILLE.slug}: an Oct 29 reading is not shown as current`, buoyReading(jax11), null);
  check(`${JACKSONVILLE.slug}: "No recent wave reading" with the last one's date`, buoyLast(jax11) !== null);
  const last = (await load(LAST_WAVE.slug)).html.replace(/<!-- -->/g, '');
  eq(`${LAST_WAVE.slug}: the main buoy`, buoyTitle(last), 'NDBC 46041 · 39 km away');
  eq(`${LAST_WAVE.slug}: the last reading with a wave height`, buoyRow(last, 'Hs'), '3.0 ft');
  check(`${LAST_WAVE.slug}: labelled "Last wave reading", in Pacific time`,
    /^[A-Z][a-z]{2} \d{1,2}, \d{1,2}:\d{2}(am|pm) P[DS]T$/.test(buoyRow(last, 'Last wave reading') ?? ''),
    String(buoyRow(last, 'Last wave reading')));
  eq(`${LAST_WAVE.slug}: no plain Reading row`, buoyReading(last), null);
  const backup = (await load(BACKUP.slug)).html.replace(/<!-- -->/g, '');
  eq(`${BACKUP.slug}: the first fallback within 150 km with a recent wave height`,
    buoyTitle(backup), 'Backup buoy NDBC 51003 · 111 km away');
  eq(`${BACKUP.slug}: its reading`, buoyRow(backup, 'Hs'), '6.6 ft');
  check(`${BACKUP.slug}: its time, in Hawaii time`, /HST$/.test(buoyReading(backup) ?? ''), String(buoyReading(backup)));
  check(`${BACKUP.slug}: its station link`,
    backup.includes('https://www.ndbc.noaa.gov/station_page.php?station=51003'));
  check(`${BACKUP.slug}: not the main buoy's Oct 13 date`, !backup.includes('No recent wave reading'));
  // 23: what the list pages send.
  {
    // The React payload in a served page: every self.__next_f.push string, unescaped.
    const payloadOf = (html: string) => [...html.matchAll(/self\.__next_f\.push\(\[1,("(?:[^"\\]|\\.)*")\]\)/g)]
      .map((m) => JSON.parse(m[1]) as string).join('');
    const mapPayload = payloadOf(await (await fetch(`${site}/map`)).text());
    check('/map sends its spots', mapPayload.includes('"slug":"stamp-test-point"'));
    for (const col of ['face_ft_raw', 'swell_window_arcs', 'break_type_source', 'nwps_cycle', 'offshore_wind_deg']) {
      check(`/map no longer sends ${col}`, !mapPayload.includes(`"${col}"`));
    }
    const flPayload = payloadOf(await (await fetch(`${site}/region/florida`)).text());
    check('/region/florida sends its own spots\' sparklines', flPayload.includes(`"${PENSACOLA.id}":[`));
    check('...and not another state\'s', !flPayload.includes(`"${WITH_ROW.id}":[`) && !flPayload.includes(`"${PIPELINE.id}":[`));
    check('/region/florida no longer sends swell_window_arcs', !flPayload.includes('"swell_window_arcs"'));
    const homePayload = payloadOf(await (await fetch(`${site}/`)).text());
    const listed = (homePayload.match(/"slug":"stamp-test-verified-tide"/g) ?? []).length;
    eq('the homepage sends the search list once', listed, 1);
  }

  // 28: "My spots", served.
  {
    const saveButton = (html: string, slug: string) =>
      html.match(new RegExp(`<button[^>]*data-save-spot="${slug}"[^>]*>`))?.[0] ?? '';
    const spotHtml = (await load(WITH_ROW.slug)).html.replace(/<!-- -->/g, '');
    const b = saveButton(spotHtml, WITH_ROW.slug);
    check('the spot page has its heart: a button, unpressed in the served HTML',
      b.includes('type="button"') && b.includes('aria-pressed="false"'), b);
    check('...reading "Save"', /data-save-spot="stamp-test-point"[^>]*>(?:(?!<\/button>)[\s\S])*<span>Save<\/span>/.test(spotHtml));
    const ca = (await (await fetch(`${site}/region/california`)).text()).replace(/<!-- -->/g, '');
    const cb = saveButton(ca, SEA_CLIFF.slug);
    check('a /region card has a heart, unpressed, named for its spot',
      cb.includes('aria-pressed="false"') && cb.includes('aria-label="Save Stamp Test Sea Cliff to My spots"'), cb);
    check('...outside the card\'s link',
      ca.includes(`data-save-spot="${SEA_CLIFF.slug}"`)
      && !new RegExp(`<a [^>]*href="/spot/${SEA_CLIFF.slug}"[^>]*>(?:(?!</a>)[\\s\\S])*data-save-spot`).test(ca));
    const home = await (await fetch(`${site}/`)).text();
    check('the served homepage carries no saved list, only the empty placeholder the browser fills',
      !home.includes('data-my-week-spot=') && home.includes('data-my-week-placeholder') && !home.includes('data-my-week='));
    check('...and the first-visit side, with the search and how to save a spot',
      home.includes('data-first-visit') && home.includes('Tap the heart on any spot to save it.'));
    const popular = home.slice(home.indexOf('data-popular-regions'), home.indexOf('</ul>', home.indexOf('data-popular-regions')));
    check('...and the popular region buttons under the search, 44px, then "All regions"',
      popular.includes('href="/region/california"') && popular.includes('href="/region/hawaii"') && popular.includes('href="/region/florida"')
      && popular.includes('href="/regions"') && (popular.match(/h-11 px-3.5/g) ?? []).length >= 4, popular.slice(0, 300));
    // /my-spots: served, noindex, out of the sitemap, in the menu, and its HTML holds no saved
    // spot (the list is drawn by the browser) but does carry every spot's row for it to pick from.
    const mine = await fetch(`${site}/my-spots`);
    const mineHtml = (await mine.text()).replace(/<!-- -->/g, '');
    eq('/my-spots answers 200', mine.status, 200);
    check('/my-spots is noindex, follow', /<meta name="robots" content="noindex, follow"/.test(mineHtml));
    check('...and has its heading', mineHtml.includes('>My spots</h1>'));
    check('...and no saved spot or empty state in its HTML (both are the browser\'s)',
      !mineHtml.includes('data-my-spot=') && !mineHtml.includes('data-my-spots-empty'));
    check('...but every spot\'s row for the browser to pick from', mineHtml.includes(WITH_ROW.slug));
    check('the menu links /my-spots', home.includes('href="/my-spots"'));
    const sitemapXml = await (await fetch(`${site}/sitemap.xml`)).text();
    check('/my-spots is not in the sitemap', !sitemapXml.includes('/my-spots'));
  }

  // 29: the swell bulletins, served from the stand-in's swell_bulletins rows.
  {
    const home = (await (await fetch(`${site}/`)).text()).replace(/<!-- -->/g, '');
    // The sentence is split across spans (a spot name, a height); its words are read with the
    // tags taken out.
    const words = (html: string) => html.replace(/<[^>]+>/g, '').replace(/&#x27;|&#39;/g, "'").replace(/\s+/g, ' ');
    // 4 Dec 2026: the top band has no best-swell card; Hawaii, the best zone, leads "Swell outlook".
    check('the top band has no best-swell card', !home.includes('data-best-swell') && !words(home).includes('Best swell in the country this week'));
    const ahead = home.slice(home.indexOf('data-swell-outlook'), home.indexOf('</section>', home.indexOf('data-swell-outlook')));
    check('"Swell outlook" lists each zone with a rated day: Hawaii, its best day\'s chip and sentence',
      ahead.includes('data-week-zone="hawaii"') && ahead.indexOf('data-week-zone=') === ahead.indexOf('data-week-zone="hawaii"')
      && words(ahead).includes('Long-period NW swell builds. Best all day ')
      && /aria-label="Best [A-Za-z]+: good"/.test(ahead));
    const days = await (await fetch(`${site}/spot-days.json`)).json() as { tz: Record<string, string>; days: Record<string, unknown[]> };
    check('/spot-days.json serves each spot\'s six days from the state rows, with the state\'s time zone',
      days.tz.California === 'UTC' && Array.isArray(days.days['stamp-test-point']) && days.days['stamp-test-point'].length === 6
      && JSON.stringify(days.days['stamp-test-point'][3]) === JSON.stringify([isoDay(3), 4, 5.5, 'model']));
    const ca = (await (await fetch(`${site}/region/california`)).text()).replace(/<!-- -->/g, '');
    check('/region/california has its outlook above "Best right now"',
      ca.includes('data-region-outlook') && ca.indexOf('data-region-outlook') < ca.indexOf('id="best-now"'));
    check('...a small week, worded so',
      words(ca).includes('Small all week; the best is tomorrow afternoon at Stamp Test Point (2-3ft model, Poor to fair).'));
    check('...and the day strip from tomorrow', ca.includes('>Tomorrow<'));
    const fl = await (await fetch(`${site}/region/florida`)).text();
    check('a region with no bulletin row shows no outlook', !fl.includes('data-region-outlook'));
    const spotHtml = (await load(WITH_ROW.slug)).html;
    check('spot pages carry no bulletin', !spotHtml.includes('data-swell-bulletin') && !spotHtml.includes('data-region-outlook'));
  }

  // 30: surf news and NWS surf hazards.
  {
    const home = (await (await fetch(`${site}/`)).text()).replace(/<!-- -->/g, '');
    const words = (html: string) => html.replace(/<[^>]+>/g, ' ').replace(/&#x27;|&#39;/g, "'").replace(/&amp;/g, '&').replace(/\s+/g, ' ');
    check('the stand-in was asked for the three hazard kinds, once',
      nwsAsked.length >= 1 && nwsAsked.every((q) => q.includes('High%20Surf%20Warning') && q.includes('Rip%20Current%20Statement')), nwsAsked.join(' | '));
    const bar = home.slice(home.indexOf('data-hazard-bar'), home.indexOf('</section>', home.indexOf('data-hazard-bar')));
    check('the homepage shows the one-line hazard bar', home.includes('data-hazard-bar'));
    check('...the short form: the most severe kind counted, the states, until when: "1 high surf warning and 3 more in Hawaii and California, until ..."',
      /1 high surf warning and 3 more in Hawaii and California ?, until \d+(?::\d\d)? [AP]M [A-Z][a-z]{2}\./.test(words(bar)), words(bar).slice(0, 200));
    check('...no area names, and "Details" to the warning\'s region',
      !words(bar).includes('Oahu North Shore') && !words(bar).includes('Coastal Areas') && bar.includes('href="/region/hawaii#hazards"') && words(bar).includes('Details'));
    check('...and not the Kansas warning or the one that has ended', !home.includes('KSZ001') && !/\b3 high surf/.test(words(bar)));
    const order = ['data-site-header', 'data-hazard-bar', 'data-top-band', 'data-right-now', 'data-swell-outlook', 'data-surf-news', 'data-browse-regions']
      .map((m) => home.indexOf(m));
    check('the homepage order: header, hazard bar, top band, good right now, swell outlook, news, regions',
      order.every((i, k) => i > -1 && (k === 0 || i > order[k - 1])), order.join(','));
    check('no all-caps section labels, no mascot hero, no "Today\'s surf reports" cards',
      !home.includes('uppercase') && !home.includes('logo-home.png" alt="Stormy Petrel"') && !home.includes('Today&#x27;s surf reports'));
    const news = home.slice(home.indexOf('data-surf-news'));
    const cards = news.match(/<a\b[^>]*\bdata-news-item\b/g) ?? [];
    check('two news cards: the gift guide and the item with no picture left out', cards.length === 2
      && words(news).includes('Stamp Test Swell Lights Up the Point') && words(news).includes('Second Stamp & Story')
      && !news.includes('Gift Guide') && !news.includes('No Picture'), `${cards.length} cards`);
    check('...headline, source and date, never the feed\'s text', words(news).includes('Stamp News,') && !home.includes('Feed body text'));
    check('...each opening in a new tab', news.includes('href="https://news.example/stamp-swell" target="_blank" rel="noopener noreferrer"'));
    check('...with a lazy, fixed-size picture sent no referrer',
      /<img src="https:\/\/news\.example\/stamp-swell\.jpg"[^>]*width="320"[^>]*height="180"[^>]*loading="lazy"/.test(news) && /referrerpolicy="no-referrer"/i.test(news));
    check('the failing feed was logged under /feeds/news and the page still answered',
      rpcCalls.some((c) => c.fn === 'record_site_error' && c.body.p_route === '/feeds/news' && String(c.body.p_message).includes('news feed broken: HTTP 503')));
    const ca = (await (await fetch(`${site}/region/california`)).text()).replace(/<!-- -->/g, '');
    const list = ca.slice(ca.indexOf('data-region-hazards'), ca.indexOf('data-region-outlook'));
    check('/region/california lists its warnings just above the outlook',
      ca.includes('data-region-hazards') && ca.indexOf('data-region-hazards') < ca.indexOf('data-region-outlook'));
    const firstTwo = list.slice(0, list.indexOf('data-region-hazards-more'));
    check('...each one: "High surf advisory until <end>" in bold, its areas, the NWS statement linked in a new tab',
      /<div class="font-semibold">High surf advisory until \d+(?::\d\d)? [AP]M [A-Z][a-z]{2}<\/div>/.test(firstTwo)
      && words(firstTwo).includes('San Diego County Coastal Areas')
      && /href="https:\/\/forecast\.weather\.gov\/product\.php\?site=SGX&amp;issuedby=SGX&amp;product=CFW" target="_blank"[^>]*>Read the NWS statement</.test(firstTwo));
    check('...never NWS\'s long headline', !list.includes('issued by NWS stamp test'));
    check('...two shown, then "Show all 3" opening the third (not the ended one)',
      (firstTwo.match(/data-region-hazard(?!s)/g) ?? []).length === 2 && list.includes('<details') && words(list).includes('Show all 3')
      && (list.match(/data-region-hazard(?!s)/g) ?? []).length === 3 && words(list).includes('Ventura County Beaches'));
    const flHtml = await (await fetch(`${site}/region/florida`)).text();
    check('/region/florida, with no active warning, shows no list', !flHtml.includes('data-region-hazards'));
  }

  // 12: a blank NWPS hour, filled by the rater.
  const blankPage = await load(BLANK_HOUR.slug);
  const blankHtml = blankPage.html.replace(/<!-- -->/g, '');
  const blankStamp = oneTagInHead(BLANK_HOUR.slug, blankPage.html, 'sp-rendered-at');
  checkHeadline(BLANK_HOUR.slug, blankPage.html, asTimestamp(`${BLANK_HOUR.slug}: sp-rendered-at`, blankStamp));
  check(`${BLANK_HOUR.slug}: the grid's period is swell_tp's, 11s`, blankHtml.includes('>11s<'));
  check(`${BLANK_HOUR.slug}: the grid's direction is swell_dp's, 280°`, blankHtml.includes('280°'));
  check(`${BLANK_HOUR.slug}: no 12 s period from anywhere`, !blankHtml.includes('>12s<'));
  // The page's visible text: scripts, styles and tags out, the fixture's own name too.
  const blankText = blankHtml.replace(/<script[\s\S]*?<\/script>|<style[\s\S]*?<\/style>/g, ' ')
    .replace(/<[^>]+>/g, ' ').replace(/Stamp Test Blank Hour/g, '');
  const said = /\b(blank|filled|missing|estimated|interpolated)\b|neighbou?ring hour/i.exec(blankText);
  check(`${BLANK_HOUR.slug}: nothing in the page's text says the hour was blank or filled`, said === null,
    said ? blankText.slice(Math.max(0, said.index - 60), said.index + 60) : '');
  const plain = (await load(WITH_ROW.slug)).html.replace(/<!-- -->/g, '');
  check(`${WITH_ROW.slug}: no buoy, "No nearby buoy."`, plain.includes('No nearby buoy.'));
  // 22: the error routes.
  {
    const h = await fetch(`${site}/api/health`);
    const hj = await h.json() as { status?: string; age_hours?: number; alerts?: string };
    eq('/api/health answers 200 with a run an hour old', h.status, 200);
    eq('...status ok', hj.status, 'ok');
    check('...the run\'s age, about an hour', typeof hj.age_hours === 'number' && hj.age_hours >= 0.9 && hj.age_hours <= 1.2, String(hj.age_hours));
    eq('...no GitHub token, so the alert check does nothing', hj.alerts, 'no-token');
    eq('...and it is never cached', h.headers.get('cache-control'), 'no-store');
    freshnessAgeHours = 13;
    const stale = await fetch(`${site}/api/health`);
    const sj = await stale.json() as { status?: string };
    eq('/api/health answers 503 when the last run is 13 h old', stale.status, 503);
    eq('...status stale', sj.status, 'stale');
    freshnessAgeHours = 1;

    const post = (body: string) => fetch(`${site}/api/client-error`, {
      method: 'POST', headers: { 'content-type': 'application/json', 'x-forwarded-for': '203.0.113.7' }, body,
    });
    const before = rpcCalls.length;
    const ok = await post(JSON.stringify({ message: 'TypeError: stamp 1234567 broke', path: '/spot/rincon?email=a@b.c', digest: 'd1' }));
    eq('/api/client-error answers 204 to a good report', ok.status, 204);
    const rec = rpcCalls.slice(before).filter((c) => c.fn === 'record_site_error');
    eq('...and records it once', rec.length, 1);
    const b = rec[0]?.body ?? {};
    eq('...as a browser error', b.p_source, 'browser');
    eq('...on the route pattern', b.p_route, '/spot/[slug]');
    eq('...with the path, no query string', b.p_path, '/spot/rincon');
    eq('...the message normalised', b.p_message, 'TypeError: stamp <n> broke');
    eq('...the digest', b.p_digest, 'd1');
    check('...a 32-hex fingerprint', /^[0-9a-f]{32}$/.test(String(b.p_fingerprint)), String(b.p_fingerprint));
    check('...and no address or query string anywhere in it', !JSON.stringify(b).includes('203.0.113.7') && !JSON.stringify(b).includes('email'));
    const n = rpcCalls.length;
    eq('a body over 4 KB: 413', (await post(JSON.stringify({ message: 'x'.repeat(5000), path: '/' }))).status, 413);
    eq('bad JSON: 400', (await post('{not json')).status, 400);
    eq('no path: 400', (await post(JSON.stringify({ message: 'x' }))).status, 400);
    eq('...none of the three recorded', rpcCalls.length, n);

    const admin = (auth?: string) => fetch(`${site}/admin/errors`, { headers: auth ? { authorization: auth } : {} });
    const none = await admin();
    eq('/admin/errors with no password: 401', none.status, 401);
    check('...asking for basic auth', (none.headers.get('www-authenticate') ?? '').startsWith('Basic'));
    eq('/admin/errors with the wrong password: 401',
      (await admin(`Basic ${Buffer.from('me:wrong').toString('base64')}`)).status, 401);
    const yes = await admin(`Basic ${Buffer.from(`me:${ADMIN_PASSWORD}`).toString('base64')}`);
    eq('/admin/errors with ADMIN_PASSWORD: 200', yes.status, 200);
    const ah = await yes.text();
    check('...listing the recorded error', ah.includes('Stamp test boom') && ah.includes('/spot/stamp-test-point'));
    check('...noindex', /<meta name="robots" content="noindex, nofollow"/.test(ah));
  }

  // 13: the model-run note, only on the spot whose cycle is 30 hours old.
  check(`${WITH_ROW.slug}: a cycle six hours old, no model-run note`,
    !plain.includes('Wave model run') && !plain.includes('data-model-run-age'));
  const oldPage = await load(OLD_RUN.slug);
  const oldHtml = oldPage.html.replace(/<!-- -->/g, '');
  const oldRendered = asTimestamp(`${OLD_RUN.slug}: sp-rendered-at`,
    oneTagInHead(OLD_RUN.slug, oldPage.html, 'sp-rendered-at'));
  const wantHours = Math.floor((oldRendered - OLD_CYCLE_MS) / HOUR);
  check(`${OLD_RUN.slug}: the cycle is 30 h old, 31 if the build crossed an hour`,
    wantHours === 30 || wantHours === 31, String(wantHours));
  check(`${OLD_RUN.slug}: "Wave model run is ${wantHours} h old"`,
    oldHtml.includes(`data-model-run-age="${wantHours}"`)
      && oldHtml.includes(`Wave model run is ${wantHours} h old`));
  check(`${OLD_RUN.slug}: the run's time, in Pacific time`,
    /Wave model run is \d+ h old · NOAA NWPS run of [A-Z][a-z]{2} \d{1,2}, \d{1,2}:\d{2}(am|pm) P[DS]T/
      .test(oldHtml), (/Wave model run[^<]*/.exec(oldHtml) ?? [''])[0]);
  for (const sp of [PIPELINE, PENSACOLA, BLANK_HOUR]) {
    const other = (await load(sp.slug)).html;
    check(`${sp.slug}: a cycle six hours old, no model-run note`, !other.includes('Wave model run'));
  }

  // 18: the CDIP credit.
  const CDIP_CREDIT = /CDIP MOP data for this spot courtesy of <a href="https:\/\/cdip\.ucsd\.edu"[^>]*>CDIP, Scripps Institution of Oceanography<\/a>/;
  const creditHtml = async (slug: string) => (await load(slug)).html.replace(/<!-- -->/g, '');
  const calHtml = await creditHtml(CALIBRATED.slug);
  check(`${CALIBRATED.slug}: the height is labelled calibrated to CDIP`,
    calHtml.includes('Calibrated to CDIP&#x27;s nearshore model'));
  check(`${CALIBRATED.slug}: a calibrated spot carries the CDIP credit, linked to the homepage`,
    CDIP_CREDIT.test(calHtml), (/CDIP MOP data[^\n]{0,200}/.exec(calHtml) ?? ['(no credit)'])[0]);
  check(`${MOP_TIER.slug}: a MOP-tier spot carries the CDIP credit`, CDIP_CREDIT.test(await creditHtml(MOP_TIER.slug)));
  const modelHtml = await creditHtml(WITH_ROW.slug);
  check(`${WITH_ROW.slug}: a model-estimate spot off the MOP tier has no CDIP credit`,
    !modelHtml.includes('CDIP MOP data for this spot'));
  check(`${WITH_ROW.slug}: ...and no calibrated label`, !modelHtml.includes('Calibrated to CDIP'));

  // 20: no rating is not FLAT.
  {
    const NONE_NOTE = 'No forecast is available for this spot right now.';
    const LATER_NOTE = 'No forecast published for the current hour. The charts and the 5-day grid below start at the next hour we have.';
    const heroOf = (html: string) => html.slice(html.indexOf('<h1'), html.indexOf('data-absent-note') > -1
      ? html.indexOf('data-absent-note') : html.indexOf('<h1') + 4000);
    const noteOf = (html: string) => (/data-absent-note[^>]*>([^<]*)</.exec(html) ?? [])[1] ?? null;

    const nd = (await load(NO_DATA_OR.slug)).html.replace(/<!-- -->/g, '');
    check(`${NO_DATA_OR.slug}: the hero reads "No data"`, heroOf(nd).includes('data-rating="none"') && heroOf(nd).includes('No data'));
    check(`${NO_DATA_OR.slug}: the hero does not read FLAT`, !heroOf(nd).includes('>FLAT<'));
    eq(`${NO_DATA_OR.slug}: the line above the tiles`, noteOf(nd), NONE_NOTE);
    check(`${NO_DATA_OR.slug}: nothing says the charts or grid are "unaffected"`, !nd.includes('unaffected'));
    check(`${NO_DATA_OR.slug}: the grid says it has no forecast`, nd.includes('No forecast data in the next'));

    const gp = (await load(NO_ROW.slug)).html.replace(/<!-- -->/g, '');
    check(`${NO_ROW.slug}: the hero reads "No data"`, heroOf(gp).includes('data-rating="none"'));
    eq(`${NO_ROW.slug}: the line above the tiles`, noteOf(gp), LATER_NOTE);
    check(`${NO_ROW.slug}: nothing says "unaffected"`, !gp.includes('unaffected'));

    const fl = (await load(FLAT_OR.slug)).html.replace(/<!-- -->/g, '');
    check(`${FLAT_OR.slug}: a 0-star hour still reads FLAT in the hero`, heroOf(fl).includes('>FLAT<'));
    check(`${FLAT_OR.slug}: and nothing on the page reads "No data"`, !fl.includes('data-rating="none"'));

    const waRes = await fetch(`${site}/region/washington`);
    eq('/region/washington answers 200', waRes.status, 200);
    const waHtml = (await waRes.text()).replace(/<!-- -->/g, '');
    const order = [...waHtml.matchAll(/href="\/spot\/(stamp-test-[a-z-]+)"/g)].map((m) => m[1]);
    const listed = [...new Set(order)];
    const mine = [RATED_OR.slug, FLAT_OR.slug, NO_DATA_OR.slug];
    eq('/region/washington: rated, then FLAT, then no data',
      listed.filter((slug) => mine.includes(slug)).join(','), mine.join(','));
    eq('/region/washington: the no-data spot is last of all', listed[listed.length - 1], NO_DATA_OR.slug);
    const ndRow = (new RegExp(`href="/spot/${NO_DATA_OR.slug}"[\\s\\S]*?</a>`).exec(waHtml) ?? [''])[0];
    check('/region/washington: the no-data spot reads "No data"', ndRow.includes('data-rating="none"') && !ndRow.includes('>FLAT<'));
    const counts = Object.fromEntries(['All', 'FAIR\\+', 'GOOD\\+'].map((label) => [label.replace(/\\/g, ''),
      (new RegExp(`>${label}\\s*<span[^>]*>(\\d+)</span>`).exec(waHtml) ?? [])[1]]));
    // Four spots: these three and Stamp Test Last Wave (3 stars). FAIR+ is the two rated ones;
    // neither FLAT nor the no-data spot passes it.
    eq('/region/washington: filter counts All 4, FAIR+ 2, GOOD+ 0', JSON.stringify(counts),
      JSON.stringify({ All: '4', 'FAIR+': '2', 'GOOD+': '0' }));

    const akHtml = (await (await fetch(`${site}/region/alaska`)).text()).replace(/<!-- -->/g, '');
    check('/region/alaska: its one spot reads "No data"', akHtml.includes('data-rating="none"') && !akHtml.includes('>FLAT<'));

    const home = (await (await fetch(`${site}/`)).text()).replace(/<!-- -->/g, '');
    const best = home.slice(home.indexOf('data-right-now'), home.indexOf('data-swell-outlook'));
    check('homepage: "Good right now" has rows', /data-right-now-spot="/.test(best));
    check('homepage: no spot without a rating in "Good right now"',
      !best.includes(NO_DATA_OR.slug) && !best.includes(NO_DATA_AK.slug) && !best.includes('No data'));
    const card = (state: string) => (new RegExp(`href="/region/${state}"[\\s\\S]*?</a>`).exec(home.slice(home.indexOf('data-browse-regions'))) ?? [''])[0];
    const plain = (h: string) => h.replace(/<[^>]+>/g, '');
    check('homepage: the region list counts Washington\'s four spots and Alaska\'s one',
      plain(card('washington')).endsWith('>Washington4 spots') && plain(card('alaska')).endsWith('>Alaska1 spot'),
      `${plain(card('washington'))} | ${plain(card('alaska'))}`);
  }

  // 9: time zones. The zone abbreviations depend on the date the test runs (daylight or standard
  // time), so they are held to the zone's pair; the buoy reading is a fixed instant.
  const centralZones = new Set(['CDT', 'CST', 'CDT,CST']);
  const easternZones = new Set(['EDT', 'EST', 'EDT,EST']);
  const pacificZones = new Set(['PDT', 'PST', 'PDT,PST']);
  const pensacola = await load(PENSACOLA.slug);
  console.log(`        ${PENSACOLA.slug} zones: ${zonesOn(pensacola.html)}`);
  check(`${PENSACOLA.slug} (America/Chicago): Central time only`, centralZones.has(zonesOn(pensacola.html)),
    zonesOn(pensacola.html));
  const jaxBefore = await load(JACKSONVILLE.slug);
  console.log(`        ${JACKSONVILLE.slug}, no time_zone: ${zonesOn(jaxBefore.html)}; `
    + `last reading ${JSON.stringify(buoyLast(jaxBefore.html))}`);
  check(`${JACKSONVILLE.slug} with no time_zone: the Los Angeles fallback, labelled`,
    pacificZones.has(zonesOn(jaxBefore.html)), zonesOn(jaxBefore.html));
  eq(`${JACKSONVILLE.slug} with no time_zone: buoy's last reading`, buoyLast(jaxBefore.html), 'Oct 29, 6:50am PDT');

  // 17: the hero's freshness label is the model run's age. Every fixture row's NWPS cycle is six
  // hours before the hour the test started in, and the page was built within the next hour or so:
  // "Model run 6 h ago" (or 7, if an hour boundary passed during the build). Not "Updated".
  const heroText = first.html.replace(/<!-- -->/g, '');
  check('the hero label says the model run\'s age',
    /Model run [67] h ago/.test(heroText) && !/Updated \d+ (min|h) ago/.test(heroText),
    (/Model run[^<]*|Updated[^<]*/.exec(heroText) ?? ['none'])[0]);

  // 21: the legal pages and the contact address.
  {
    const sitemapXml = await (await fetch(`${site}/sitemap.xml`)).text();
    for (const [path, heading] of [['/privacy', 'Privacy'], ['/terms', 'Terms']] as const) {
      const res = await fetch(`${site}${path}`);
      eq(`${path} answers 200`, res.status, 200);
      const html = await res.text();
      check(`${path}: its heading`, new RegExp(`<h1[^>]*>${heading}</h1>`).test(html));
      check(`${path} is in /sitemap.xml`, sitemapXml.includes(`${path}</loc>`));
    }
    const spotHtml = (await load(WITH_ROW.slug)).html.replace(/&amp;/g, '&');
    check('every page\'s footer links /privacy and /terms',
      spotHtml.includes('href="/privacy"') && spotHtml.includes('href="/terms"'));
    check('...and shows the contact address', spotHtml.includes('>hello@stormypetrel.surf</a>'));
    const report = (/<a href="(mailto:[^"]*)"[^>]*>Report incorrect data<\/a>/.exec(spotHtml) ?? [])[1] ?? '';
    check('"Report incorrect data" is a mailto to the contact address',
      report.startsWith('mailto:hello@stormypetrel.surf?subject='), report || '(no such link)');
    check('...with the spot\'s name in the subject',
      report.includes(`subject=${encodeURIComponent(`Spot data: ${WITH_ROW.name}`)}`), report);
    check('no GitHub new-issue link on the spot page', !spotHtml.includes('issues/new'));
  }

  // 16: the swell compass.
  const count = (html: string, attr: string) =>
    (html.match(new RegExp(attr.replace(/[[\]]/g, '\\$&'), 'g')) ?? []).length;
  const dc = (what: string) => `data-compass="${what}"`;
  const eqj = (name: string, got: unknown, want: unknown) =>
    check(name, JSON.stringify(got) === JSON.stringify(want), `got ${JSON.stringify(got)}, want ${JSON.stringify(want)}`);
  const labelText = (html: string, id: string) => {
    const m = new RegExp(`data-compass-label="${id}">(?:<line[^>]*>)?<text[^>]*>([^<]*)</text>`).exec(html);
    return m ? m[1] : null;
  };
  const captionText = (html: string) => /data-compass="caption">([^<]*)</.exec(html)?.[1] ?? null;
  const labelled = (html: string) => [...html.matchAll(/data-labelled="(yes|no)"/g)].map((m) => m[1]);
  const cp = await load(COMPASS.slug);
  const cpHtml = cp.html.replace(/<!-- -->/g, '');
  eq(`${COMPASS.slug} answers 200`, cp.status, 200);
  eq("Haggarty's: one open band", count(cpHtml, dc('open')), 1);
  eqj("Haggarty's: 285 inside (blue), 215 outside (grey)", [count(cpHtml, dc('swell-in')), count(cpHtml, dc('swell-out'))], [1, 1]);
  eqj("Haggarty's: labels (no \"best\" text: the notch stays, the line under the compass says it)",
    [labelText(cpHtml, 'swell-0'), labelText(cpHtml, 'swell-1'), labelText(cpHtml, 'wind'),
      count(cpHtml, 'data-compass-label="best"')], ['8.9 ft · 14 s', '3.3 ft · 9 s', 'S 7 mph', 0]);
  // The line under the compass from the stored values: best 270 (W); window 233 to 291 (233 / 22.5
  // = 10.36: SW; 291 / 22.5 = 12.93: WNW).
  eq("Haggarty's: the line under the compass", captionText(cpHtml), 'Best swell W · Window SW–WNW');
  eqj("Haggarty's: its land, the pin, the best tick and the wind marker",
    [count(cpHtml, dc('land')), count(cpHtml, dc('pin')), count(cpHtml, dc('best')), count(cpHtml, dc('wind'))], [1, 1, 1, 1]);
  check("Haggarty's card: the rows beside it are the primary and secondary swell, each with a chip",
    cpText(cpHtml).includes('Primary swell') && cpText(cpHtml).includes('Secondary swell') &&
    !cpText(cpHtml).includes('Wind sea') && count(cpHtml, 'data-chip="#') === 2);
  const cpCard = cpHtml.slice(cpHtml.indexOf('Swell breakdown'), cpHtml.indexOf('</section>', cpHtml.indexOf('Swell breakdown')));
  check("Haggarty's card: no legend in the card", cpCard.length > 0 && !/Arrows point|<ul[\s>]|<li[\s>]/.test(cpCard));

  const kn = (await load(KANAHA.slug)).html.replace(/<!-- -->/g, '');
  eq('Kanaha: one open band across north', count(kn, dc('open')), 1);
  eqj('Kanaha: two arrows inside (340, the wind sea from 70), one outside (120)',
    [count(kn, dc('swell-in')), count(kn, dc('swell-out'))], [2, 1]);
  eq('Kanaha: its land is drawn', count(kn, dc('land')), 1);
  // Arrows stop at the first land: the tips in breakdown order (2.4 m from 340, 0.9 m from 120,
  // the 0.15 m wind sea from 70). From 340 the way in is open water, so the tip is by the pin
  // (12.0); 120 is outside the window, a stub (77.0); from 70 the way in crosses Maui's coast
  // east of Kahului, so the wind sea stops short of the pin, somewhere between 12 and 77.
  const tips = [...kn.matchAll(/data-tip-r="([\d.]+)"/g)].map((m) => Number(m[1]));
  check('Kanaha: 340 reaches the pin, 120 is a stub, the wind sea from 70 stops at the coast',
    tips.length === 3 && tips[0] === 12 && tips[1] === 77 && tips[2] > 12 && tips[2] < 77, JSON.stringify(tips));
  // Only the two largest by share are labelled. Kanaha's hour has chop_ratio 0.1, so the wind sea
  // is 10%; the swells split 90% by energy, 2.4² = 5.76 and 0.9² = 0.81 of 6.57: P1 78.9%, P2
  // 11.1%. P1 and P2 labelled, the wind sea thin. Best 4 (N), window 315-90 (NW-E).
  eqj('Kanaha: P1 and P2 labelled, the wind sea (10%) not', labelled(kn), ['yes', 'yes', 'no']);
  eq('Kanaha: the line under the compass', captionText(kn), 'Best swell N · Window NW–E');
  const hk = (await load(HOOKIPA.slug)).html.replace(/<!-- -->/g, '');
  // Hoʻokipa: 2.4² = 5.76 and 0.8² = 0.64 of 6.40: P1 81%, P2 9%; the wind sea 10%. So P1 and the
  // wind sea are labelled, and the 0.8 m stub from 150 is thin and unlabelled.
  eqj('Hoʻokipa: P1 and the wind sea labelled, P2 (9%) not', labelled(hk), ['yes', 'no', 'yes']);
  eq('Hoʻokipa: the line under the compass', captionText(hk), 'Best swell N · Window NW–E');
  eqj('Hoʻokipa: land, one band, two arrows inside (330, the wind sea from 60), one stub (150)',
    [count(hk, dc('land')), count(hk, dc('open')), count(hk, dc('swell-in')), count(hk, dc('swell-out'))],
    [1, 1, 2, 1]);
  eqj('Kanaha: chips blue, grey, blue (2.4 m from 340 inside, 0.9 m from 120 outside, 0.15 m from 70 inside)',
    [...kn.matchAll(/data-chip="([^"]*)"/g)].map((m) => m[1]), ['#0284C7', '#94A3B8', '#0284C7']);

  const rc = (await load(RINCON.slug)).html.replace(/<!-- -->/g, '');
  eq('C Street: two open bands', count(rc, dc('open')), 2);
  eq('C Street: its land is drawn', count(rc, dc('land')), 1);
  const lp = (await load(LOVERS.slug)).html.replace(/<!-- -->/g, '');
  eqj('Lovers Point: land, one band, 300 inside and 200 outside',
    [count(lp, dc('land')), count(lp, dc('open')), count(lp, dc('swell-in')), count(lp, dc('swell-out'))], [1, 1, 1, 1]);
  eq('C Street: two blue arrows', count(rc, dc('swell-in')), 2);
  check('C Street: swells at 255 and 262 and the wind at 268 get a leader line', count(rc, dc('leader')) >= 1);

  for (const [sp, inn, out] of [[DILLON, 1, 1], [SHARP_PARK, 2, 0], [SCARBOROUGH, 1, 1]] as const) {
    const h = (await load(sp.slug)).html.replace(/<!-- -->/g, '');
    eqj(`${sp.name}: its land, ${inn} blue arrow(s), ${out} grey stub(s)`,
      [count(h, dc('land')), count(h, dc('swell-in')), count(h, dc('swell-out'))], [1, inn, out]);
  }

  const plainCompass = (await load(WITH_ROW.slug)).html.replace(/<!-- -->/g, '');
  eq('Stamp Test Point (not in coastlines.json): no land, still the pin',
    count(plainCompass, dc('land')) * 10 + count(plainCompass, dc('pin')), 1);
  eq('Stamp Test Point: no band, no arrow',
    count(plainCompass, dc('open')) + count(plainCompass, dc('swell-in')) + count(plainCompass, dc('swell-out')), 0);
  eq('Stamp Test Point: no window, so the line names the best direction only (270: W)',
    captionText(plainCompass), 'Best swell W');
  eqj('Stamp Test Point: a dashed ring and "No swell window set"',
    [count(plainCompass, dc('no-window')), count(plainCompass, 'data-compass="no-window-note">No swell window set<')], [1, 1]);

  // 19: the brand images and the app icons, on the served homepage.
  const homePage = await fetch(`${site}/`);
  eq('the homepage answers 200', homePage.status, 200);
  const homeHtml = await homePage.text();
  const head = homeHtml.slice(0, homeHtml.indexOf('</head>'));
  const imgTag = (file: string) =>
    (new RegExp(`<img[^>]*url=%2Fbrand%2F${file.replace('.', '\\.')}[^>]*>`).exec(homeHtml) ?? [''])[0];
  const attr = (tag: string, name: string) => (new RegExp(` ${name}="([^"]*)"`).exec(tag) ?? [])[1];
  const ACCEPT = { accept: 'image/avif,image/webp,image/png,*/*' };
  // The 2026 header's petrel (logo-home.png on a white tile, 37x32); the homepage has no mascot hero.
  for (const [file, w, h, pngBytes] of [['logo-home.png', '37', '32', 90903]] as const) {
    const tag = imgTag(file);
    check(`homepage: the ${file} <img> goes through the optimizer`, tag !== '', '(no such <img>)');
    eq(`homepage: ${file} width`, attr(tag, 'width'), w);
    eq(`homepage: ${file} height`, attr(tag, 'height'), h);
    const srcSet = (attr(tag, 'srcSet') ?? '').replace(/&amp;/g, '&');
    const urls = srcSet.split(', ').map((e) => e.split(' ')[0]).filter(Boolean);
    eq(`homepage: ${file} has a 1x and a 2x`, urls.length, 2);
    for (const u of urls) {
      const r = await fetch(`${site}${u}`, { headers: ACCEPT });
      const bytes = (await r.arrayBuffer()).byteLength;
      const type = r.headers.get('content-type') ?? '';
      console.log(`        (${u} -> ${r.status} ${type} ${bytes} bytes)`);
      eq(`${u}: 200`, r.status, 200);
      check(`${u}: re-encoded by the optimizer, not the PNG`, type === 'image/webp' || type === 'image/avif', type);
      check(`${u}: smaller than the ${pngBytes}-byte source`, bytes < pngBytes, String(bytes));
    }
  }
  check('homepage: the full-size logo PNGs are not loaded',
    !homeHtml.includes('"/logo.png"') && !homeHtml.includes('%2Fbrand%2Fsp-initials.png')
      && !homeHtml.includes('"/brand/sp-initials.png"'));
  check('homepage <head>: the web manifest is linked', head.includes('<link rel="manifest" href="/manifest.webmanifest"'));
  const touch = (/<link rel="apple-touch-icon" href="([^"]+)"[^>]*>/.exec(head) ?? [])[1];
  check('homepage <head>: an apple-touch-icon is linked', Boolean(touch));
  if (touch) {
    const r = await fetch(`${site}${touch.replace(/&amp;/g, '&')}`);
    eq('the apple-touch-icon answers 200', r.status, 200);
    eq('...as a PNG', r.headers.get('content-type'), 'image/png');
  }
  const manifestRes = await fetch(`${site}/manifest.webmanifest`);
  eq('/manifest.webmanifest answers 200', manifestRes.status, 200);
  const manifestJson = await manifestRes.json() as { icons?: { src: string; sizes: string }[]; start_url?: string };
  eq('the manifest starts at /', manifestJson.start_url, '/');
  eq('the manifest lists three icons', manifestJson.icons?.length, 3);
  for (const icon of manifestJson.icons ?? []) {
    const r = await fetch(`${site}${icon.src}`);
    eq(`manifest icon ${icon.src} answers 200`, r.status, 200);
    eq(`manifest icon ${icon.src} is a PNG`, r.headers.get('content-type'), 'image/png');
  }

  // 15: the accuracy page, first build.
  const acc1 = await accuracyPage();
  eq('/accuracy answers 200', acc1.status, 200);
  check('/accuracy carries no noindex',
    !/<meta name="robots"[^>]*noindex/.test(acc1.html),
    (/<meta name="robots"[^>]*>/.exec(acc1.html) ?? ['no robots tag'])[0]);
  check('/accuracy is in /sitemap.xml', (await (await fetch(`${site}/sitemap.xml`)).text())
    .includes('/accuracy</loc>'));
  check('the footer links /accuracy as "Forecast accuracy"',
    /href="\/accuracy"[^>]*>Forecast accuracy</.test(acc1.html));
  const yd = new Date(Date.now() - 86_400_000);
  const ydText = `${yd.getUTCDate()} ${['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep',
    'Oct', 'Nov', 'Dec'][yd.getUTCMonth()]}`;
  eq('/accuracy has two tables, NWPS then WAVEWATCH III, then how to read them and what is measured',
    JSON.stringify(acc1.sections.map((x) => x.slice(x.indexOf('>') + 1, x.indexOf('</h2>')))),
    JSON.stringify(['NWPS', 'WAVEWATCH III', 'How to read the tables', 'What is measured']));
  eq('/accuracy title', /<title>([^<]*)<\/title>/.exec(acc1.html)?.[1],
    'How close are the wave models behind our forecast? | Stormy Petrel');
  const accText = acc1.html.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ');
  check('/accuracy opens with the summary: 2 buoys, 20% a day ahead, 27% three days ahead',
    accText.includes('Across 2 buoys over the last 28 days, NWPS, the model behind most of our wave '
      + 'heights, was on average within 20% of the wave height the buoys measured a day ahead, and '
      + 'within 27% three days ahead.'), (accText.match(/Across .{0,220}/) ?? [''])[0]);
  check('...before the first table', accText.indexOf('Across 2 buoys') < accText.indexOf(' NWPS NOAA'));
  eq('/accuracy NWPS table, Florida, under 24 h', acc1.cell(0, 'Florida', 0),
    '+0.1 ft / 0.8 ft 20% of 4.1 ft');
  eq('/accuracy NWPS table, California, under 24 h: 49 hours', acc1.cell(0, 'California', 0),
    'Too few hours');
  check('/accuracy NWPS table says once what its figures cover: 2 buoys, 60 hours, yesterday',
    accText.includes(`2 buoys. Each figure comes from 60 forecast hours, ${ydText}.`));
  eq('/accuracy WAVEWATCH III table, Florida, 1 day ahead (0.1 m / 0.2 m of 2.0 m)', acc1.cell(1, 'Florida', 1),
    '+0.3 ft / 0.7 ft 10% of 6.6 ft');
  check('/accuracy region column is pinned on a phone, with a scroll hint',
    /<th class="sticky left-0 z-10 bg-white[^"]*">Florida<\/th>/.test(acc1.html)
    && acc1.html.includes('Swipe the table sideways for 1 to 3 days ahead'));
  eq('/accuracy WAVEWATCH III table has no NWPS rows', acc1.cell(1, 'California', 0), null);
  check('/accuracy shows no spot-against-buoy figures (the fixture has Oregon at -8.0 ft)',
    !acc1.html.includes('Oregon') && !acc1.html.includes('8.0 ft'));

  // Migration 026 applied between deploys; the second build keeps the first one's .next/cache.
  const pid = server?.pid;
  if (pid !== undefined) {
    const closed = new Promise((resolve) => server?.on('close', resolve));
    process.kill(-pid, 'SIGTERM');
    await closed;
  }
  server = null;
  JACKSONVILLE.time_zone = 'America/New_York';
  // And a backfill on another column the list pages show (item 14): Pensacola Beach's break type
  // turns researched, so the region list must drop its "(unverified)".
  PENSACOLA.break_type_source = 'researched';
  // Item 15: California gains 11 pairs the day before yesterday.
  ACCURACY.push(acc(isoDay(-2), 'buoy', 'nwps', '46221', 0, 11, -0.6, 2.2, 11.0));
  const askedBefore = asked.length;
  await buildSite('second build, Jacksonville Beach Pier now has its time_zone, .next/cache kept');
  const rowRead = `spots?select=*&slug=eq.${JACKSONVILLE.slug}`;
  check('the second build asked the stand-in for accuracy_daily, not the fetch cache',
    asked.slice(askedBefore).some((a) => a.startsWith('accuracy_daily?')));
  check(`the second build asked the stand-in for ${rowRead}, not the fetch cache`,
    asked.slice(askedBefore).includes(rowRead), `${asked.length - askedBefore} requests`);
  await startSite();
  const jaxAfter = await load(JACKSONVILLE.slug);
  console.log(`        ${JACKSONVILLE.slug}, America/New_York: ${zonesOn(jaxAfter.html)}; `
    + `last reading ${JSON.stringify(buoyLast(jaxAfter.html))}`);
  eq(`${JACKSONVILLE.slug} after the second build: answers 200`, jaxAfter.status, 200);
  check(`${JACKSONVILLE.slug} (America/New_York) after the second build: Eastern time only`,
    easternZones.has(zonesOn(jaxAfter.html)), zonesOn(jaxAfter.html));
  eq(`${JACKSONVILLE.slug} (America/New_York) after the second build: buoy's last reading`,
    buoyLast(jaxAfter.html), 'Oct 29, 9:50am EDT');

  // 14: the list pages read the spots past the Data Cache too (lib/queries.ts fetchAllSpots).
  const fl = await fetch(`${site}/region/florida`);
  const flHtml = (await fl.text()).replace(/<!-- -->/g, '').replace(/>\s+/g, '>').replace(/\s+</g, '<');
  eq('/region/florida after the second build answers 200', fl.status, 200);
  check('/region/florida after the second build: Pensacola Beach reads "beach", no longer unverified',
    flHtml.includes('>beach<') && !flHtml.includes('>beach (unverified)<'));

  // 15, after the second build: California's 60 pairs, read past the Data Cache.
  const acc2 = await accuracyPage();
  eq('/accuracy after the second build: NWPS California shows -0.3 ft / 0.7 ft over 60 hours',
    acc2.cell(0, 'California', 0), '\u22120.3 ft / 0.7 ft 20% of 3.3 ft');

  /** The text of a page, tags removed. */
function cpText(html: string): string {
  return html.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ');
}

/** The served /accuracy page: its HTML, its sections (one per table, in page order), and a
   *  cell's text (tags to spaces) by table, region and lead day, or null when the row is absent. */
  async function accuracyPage() {
    const res = await fetch(`${site}/accuracy`);
    const html = (await res.text()).replace(/<!-- -->/g, '');
    const sections = html.split('<h2').slice(1);
    const cell = (table: number, region: string, lead: number): string | null => {
      const tr = (sections[table] ?? '').split('<tr').find((r) => r.includes(`>${region}</th>`));
      if (!tr) return null;
      const tds = [...tr.matchAll(/<td[^>]*>(.*?)<\/td>/gs)].map((m) => m[1]);
      return (tds[lead] ?? '').replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
    };
    return { status: res.status, html, sections, cell };
  }
}

// A hung build or server fails the run instead of holding CI open.
const watchdog = setTimeout(() => {
  console.log('spotPageStamps: timed out after 10 minutes');
  process.exit(1);
}, 10 * 60_000);
watchdog.unref();

try {
  await main();
} finally {
  if (server?.pid !== undefined) {
    try {
      process.kill(-server.pid, 'SIGTERM');
    } catch {
      // already gone
    }
  }
  stub.closeAllConnections();
  stub.close();
}

if (failures > 0) {
  console.log(`\nnext start log:\n${serverLog.split('\n').slice(-40).join('\n')}`);
  throw new Error(`spotPageStamps: ${failures} FAILURE(S)`);
}
console.log('\nspotPageStamps: ALL PASS');
