/**
 * Search titles and descriptions (lib/seoMeta.ts).
 *
 *     node --experimental-strip-types frontend/lib/seoMeta.test.mts
 */
import {
  DAY_FROM, DAY_TO, TITLE_MAX, dayRange, regionDescription, regionTitle, spotDescription,
  spotTitle, stepOf, todaySummary, type MetaRow,
} from './seoMeta.ts';
import { CLAIMED_FORECAST_DAYS, CLAIMED_FORECAST_LABEL } from './forecastClaim.ts';

let failed = 0;
function check(name: string, ok: boolean, detail = '') {
  if (ok) console.log(`  PASS  ${name}`);
  else { failed++; console.log(`  FAIL  ${name}${detail ? ` — ${detail}` : ''}`); }
}

// --- the height ladder ----------------------------------------------------------------------
check('a boundary goes to the higher step', JSON.stringify(stepOf(6.0)) === '[6,8]' && JSON.stringify(stepOf(5.99)) === '[5,6]');
check('under 1 ft is [0,1]', JSON.stringify(stepOf(0.4)) === '[0,1]');
check('above 30 ft, 5 ft steps', JSON.stringify(stepOf(33)) === '[30,35]');
check('one step', dayRange(4.2, 4.9) === '4-5 ft', dayRange(4.2, 4.9));
check('two steps join', dayRange(4.2, 5.4) === '4-6 ft', dayRange(4.2, 5.4));
check('all under a foot', dayRange(0.3, 0.8) === 'under 1 ft', dayRange(0.3, 0.8));
check('from under a foot', dayRange(0.6, 2.4) === 'up to 3 ft', dayRange(0.6, 2.4));

// --- today's daylight summary ----------------------------------------------------------------
// Honolulu has no DST: local = UTC - 10. 2026-12-01 06:00 HST = 16:00Z; 18:00 HST = 04:00Z next day.
const TZ = 'Pacific/Honolulu';
const NOW = Date.parse('2026-12-01T20:00:00Z');   // 10am HST
const row = (iso: string, face: number, stars: number, extra: Partial<MetaRow> = {}): MetaRow =>
  ({ valid_time: iso, face_ft: face, stars, tp: 9, dp: 300, swell_tp: 12.9, swell_dp: 322, ...extra });
const rows: MetaRow[] = [
  row('2026-12-01T15:00:00Z', 20, 5),                  // 5am: before daylight, ignored
  row('2026-12-01T16:00:00Z', 6.5, 3.5),               // 6am
  row('2026-12-01T22:00:00Z', 7.9, 4.5),               // noon, the day's best
  row('2026-12-02T04:00:00Z', 6.1, 3),                 // 6pm, still today
  row('2026-12-02T05:00:00Z', 15, 5),                  // 7pm: after daylight, ignored
  row('2026-12-02T20:00:00Z', 2, 1),                   // tomorrow, ignored
];
const t = todaySummary(rows, TZ, NOW);
check('daylight window is 6am to the 6pm hour', DAY_FROM === 6 && DAY_TO === 18);
check('range from the daylight hours only', t?.range === '6-8 ft', t?.range);
check('best rating of the day', t?.stars === 4.5 && t?.tier === 'good to epic', JSON.stringify(t));
check('swell at the best hour, swell fields first', t?.periodS === 13 && t?.dir === 'NW', JSON.stringify(t));
check('no daylight hour today -> null', todaySummary([rows[0], rows[5]], TZ, NOW) === null);
check('heights but no rating -> null',
  todaySummary([row('2026-12-01T22:00:00Z', 4, 0, { stars: null })], TZ, NOW) === null);

// --- titles ---------------------------------------------------------------------------------
const label = `${CLAIMED_FORECAST_DAYS}-Day`;
const examples: [string, string][] = [
  ['Banzai Pipeline', '6-8 ft'], ['Malibu Surfrider Beach', '5-6 ft'], ['Rockaway Beach', '2-3 ft'],
  ['Carlsbad State Beach', '4-5 ft'], ['Sandy Beach Oahu', '6-8 ft'], ['South Padre Island', '2-3 ft'],
  ['Mavericks', '6-8 ft'], ['Ocean Beach SF', '6-8 ft'], ['Cape Hatteras Lighthouse', '3-4 ft'],
];
for (const [name, range] of examples) {
  const title = spotTitle(name, { range });
  check(`title fits: ${title}`, title.length <= TITLE_MAX && title.startsWith(`${name} Surf Report Today: ${range}`));
}
check('the longest rung that fits is chosen',
  spotTitle('Mavericks', { range: '6-8 ft' }) === `Mavericks Surf Report Today: 6-8 ft · ${label} Forecast`);
check('the brand comes back when it fits',
  spotTitle('South Padre Island', { range: '2-3 ft' }) === 'South Padre Island Surf Report Today: 2-3 ft | Stormy Petrel');
check('no data: forecast title without a range',
  spotTitle('Higgins Beach', null) === `Higgins Beach Surf Report & ${label} Forecast | Stormy Petrel`);
const long = "Cowell's Beach Children's Surfing Area";
check('a long name keeps its name whole', spotTitle(long, null) === `${long} Surf Report`);
check('the forecast length comes from the claim, never a literal',
  spotTitle('Mavericks', { range: '6-8 ft' }).includes(`${label} Forecast`));

// --- descriptions ---------------------------------------------------------------------------
const d = spotDescription('Banzai Pipeline', 'Hawaii', t);
check('description says today and the day best, never now',
  d.startsWith('Banzai Pipeline, Hawaii surf today: 6-8 ft, good to epic (4.5/5) at best. 13s NW swell.') && !/\bnow\b/i.test(d), d);
check('description: hour-by-hour, no cadence claim',
  d.includes(`Free hour-by-hour ${CLAIMED_FORECAST_LABEL} surf forecast.`) && !/hourly|updated/i.test(d), d);
check('description length for a snippet (<= 160)', d.length <= 160, String(d.length));
check('flat day', spotDescription('X', null, { ...t!, stars: 0 }).startsWith('X surf today: 6-8 ft, flat.'));
const nd = spotDescription('Higgins Beach', 'Maine', null);
check('no data description', nd.startsWith('Higgins Beach, Maine: Free hour-by-hour') && !/\bnow\b|today/i.test(nd), nd);

// --- regions --------------------------------------------------------------------------------
for (const s of ['New Jersey', 'North Carolina', 'New Hampshire', 'Massachusetts', 'Puerto Rico', 'Hawaii']) {
  const title = regionTitle(s);
  check(`region title fits: ${title}`, title === `${s} Surf Report & ${label} Forecast | Stormy Petrel` && title.length <= TITLE_MAX);
}
const rd = regionDescription('New Jersey', 47);
check('region description', rd === `New Jersey surf report: free hour-by-hour ${CLAIMED_FORECAST_LABEL} surf forecasts for 47 spots, with wave height, swell, wind, tide and live buoys.`, rd);

if (failed) { console.log(`${failed} failed`); process.exit(1); }
console.log('seoMeta: all passed');
