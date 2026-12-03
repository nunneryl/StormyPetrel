/**
 * Pins for the homepage's week strips and headline (lib/spotWeek.ts), the swell outlook sentence
 * (lib/swellBulletin.ts compactSentence, zoneStrip), and the strips' wiring.
 *
 *     node --experimental-strip-types frontend/lib/spotWeek.test.mts
 *
 * Every expected value is written out. NOW is Wed 2 Dec 2026 20:00 UTC: 15:00 in New York, 10:00 in
 * Honolulu.
 */
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { daysFromRows, spotsLabel, weekHeadline, weekStrip, type SpotDayTuple, type StripCell } from './spotWeek.ts';
import { compactSentence, rankedZones, zoneStrip, type Bulletin, type BulletinDay, type Seg } from './swellBulletin.ts';
import { fmtHeightRange } from './formatting.ts';

let failed = 0;
function check(name: string, ok: boolean, detail = '') {
  if (ok) console.log(`  PASS  ${name}`);
  else { failed++; console.log(`  FAIL  ${name}${detail ? ` — ${detail}` : ''}`); }
}
function eq(name: string, got: unknown, want: unknown) {
  check(name, JSON.stringify(got) === JSON.stringify(want), `got ${JSON.stringify(got)}`);
}

const NOW = Date.parse('2026-12-02T20:00:00Z');
const NY = 'America/New_York';
const days = (rows: [number, number, number][]): SpotDayTuple[] =>
  rows.map(([d, stars, ft]) => [`2026-12-${String(d).padStart(2, '0')}`, stars, ft, 'model']);

// --- 1. the strip -----------------------------------------------------------------------------
const sea = weekStrip(days([[2, 1, 1.5], [3, 1, 1.5], [4, 1, 1.5], [5, 1.5, 3.2], [6, 1, 2.2], [7, 1, 1.5]]), NOW, NY);
eq('five days from today, labelled Today then the short weekday', sea.map((c) => [c.date, c.label]), [
  ['2026-12-02', 'Today'], ['2026-12-03', 'Thu'], ['2026-12-04', 'Fri'], ['2026-12-05', 'Sat'], ['2026-12-06', 'Sun']]);
eq('each day its stars, height and basis', sea[3], { date: '2026-12-05', label: 'Sat', stars: 1.5, ft: 3.2, basis: 'model' });
const evening = Date.parse('2026-12-02T23:30:00Z');   // 18:30 in New York
eq('from 18:00 the five start tomorrow, the spare sixth day filling the last', weekStrip(days([[2, 1, 1], [3, 1, 1], [4, 1, 1], [5, 1, 1], [6, 1, 1], [7, 2, 2]]), evening, NY).map((c) => [c.label, c.ft]),
  [['Thu', 1], ['Fri', 1], ['Sat', 1], ['Sun', 1], ['Mon', 2]]);
eq('a day with no rated hour is an empty cell, not a guess', weekStrip(days([[2, 1, 1]]), NOW, NY).slice(0, 2).map((c) => c.stars), [1, null]);
eq('no days at all: five empty cells', weekStrip(undefined, NOW, NY).filter((c) => c.ft === null).length, 5);
eq('Honolulu\'s own day', weekStrip(days([[2, 3, 6]]), NOW, 'Pacific/Honolulu')[0].label, 'Today');

// --- 2. the headline --------------------------------------------------------------------------
const strip = (rows: [number, number, number][]) => weekStrip(days(rows), NOW, NY);
const T = '2026-12-02';
const sandy = strip([[2, 1, 1.5], [3, 1, 1.5], [4, 1, 1.5], [5, 1.5, 3.2], [6, 1, 2.2]]);
eq('the mockup\'s week: small all week, Saturday the pick and still poor', weekHeadline([sea, sandy], T),
  'Building to Saturday, but it\'s still poor.');
const small = strip([[2, 1, 1.5], [3, 1, 1.5], [4, 1, 1.5], [5, 1.5, 2.6], [6, 1, 2.2]]);
eq('small all week (under 3 ft)', weekHeadline([small], T), 'Small all week. Saturday is the pick, but it\'s still poor.');
eq('building to a good day', weekHeadline([strip([[2, 2, 2], [3, 3, 3], [4, 4, 5.5], [5, 3, 4], [6, 2, 3]])], T),
  'Building to Friday, and it\'s good.');
eq('building to one day, the pick another', weekHeadline([strip([[2, 3, 3], [3, 3.5, 4.5], [4, 2, 6], [5, 2, 4], [6, 2, 3]])], T),
  'Building to Friday. Tomorrow is the pick, and it\'s fair to good.');
eq('easing', weekHeadline([strip([[2, 4.5, 8], [3, 4, 7], [4, 3, 6], [5, 3, 5], [6, 2, 4]])], T),
  'Easing through the week. Today is the pick, and it\'s good to epic.');
eq('steady (3.5 stars is fair to good)', weekHeadline([strip([[2, 3, 4], [3, 3, 4.2], [4, 3.5, 4.5], [5, 3, 4], [6, 3, 4]])], T),
  'Steady all week. Friday is the pick, and it\'s fair to good.');
eq('flat', weekHeadline([strip([[2, 0, 0.5], [3, 0, 0.6], [4, 0, 0.4]])], T), 'Flat or nearly flat all week.');
eq('no forecast at all', weekHeadline([weekStrip(undefined, NOW, NY)], T), 'No forecast for your spots yet.');
eq('the best across spots: rating, then height, then the earliest', weekHeadline([
  strip([[2, 2, 3.5], [3, 3, 3.5], [4, 3, 3.5], [5, 2, 3.5], [6, 2, 3.5]]),
  strip([[2, 2, 3.5], [3, 2, 3.5], [4, 3, 3.6], [5, 2, 3.5], [6, 2, 3.5]]),
], T), 'Steady all week. Friday is the pick, and it\'s fair.');
eq('spots label: one state', spotsLabel(['New Jersey', 'New Jersey']), 'Your spots, New Jersey');
eq('spots label: two states', spotsLabel(['New Jersey', 'New York']), 'Your spots');

// --- 3. the swell outlook sentence and the best-swell strip -----------------------------------
const day = (date: string, o: Partial<BulletinDay> = {}): BulletinDay => ({
  date, stars: 2, face_ft: 3, basis: 'model', part: 'all day', tp: 14, dp: 315, train: 'swell',
  spots: [{ slug: 'tunnels-beach', name: 'Tunnels Beach', state: 'Hawaii' }, { slug: 'backdoor-pipeline', name: 'Backdoor Pipeline', state: 'Hawaii' }],
  rated_spots: 10, mean_face_ft: 3, ...o,
});
const zone = (key: string, label: string, tz: string, d: BulletinDay[]): Bulletin => ({
  schema: 1, key, label, time_zone: tz, generated_at: '2026-12-02T13:45:00Z', horizon_days: 5, spots: 10, rated_spots: 10, days: d,
});
const words = (segs: Seg[]) => segs.map((s) => s.t === 'text' ? s.text : s.t === 'spot' ? s.name : fmtHeightRange(s.ft)).join('');
const hi = zone('hawaii', 'Hawaii', 'Pacific/Honolulu', [
  day('2026-12-02', { stars: 4.5, face_ft: 6.5, mean_face_ft: 4 }), day('2026-12-03', { stars: 5, face_ft: 7, mean_face_ft: 5 }),
  day('2026-12-04', { stars: 5, face_ft: 8.5, mean_face_ft: 6 }), day('2026-12-05', { stars: 5, face_ft: 9, mean_face_ft: 6.5 }),
  day('2026-12-06', { stars: 5, face_ft: 8.4, mean_face_ft: 6 })]);
eq('the mockup\'s Hawaii line', words(compactSentence(hi, NOW)),
  'Long-period NW swell builds. Best all day Saturday at Tunnels Beach and Backdoor Pipeline, 8-10ft.');
const nj = zone('mid_atlantic', 'New Jersey', NY, [day('2026-12-02', { stars: 1, face_ft: 1.5, tp: 6, train: 'wind_sea' }),
  day('2026-12-05', { stars: 1.5, face_ft: 3.2, tp: 7, train: 'wind_sea', spots: [{ slug: 'long-beach-township', name: 'Long Beach Township', state: 'New Jersey' }, { slug: 'ship-bottom', name: 'Ship Bottom', state: 'New Jersey' }] })]);
eq('a poor wind-swell week', words(compactSentence(nj, NOW)),
  'Short-period wind swell all week. Best all day Saturday at Long Beach Township and Ship Bottom, 3-4ft.');
eq('the rating is left to the chip', /Epic|Poor|Good/.test(words(compactSentence(hi, NOW)) + words(compactSentence(nj, NOW))), false);
eq('flat', words(compactSentence(zone('f', 'F', NY, [day('2026-12-02', { stars: 0, face_ft: 0.5 }), day('2026-12-04', { stars: 0, face_ft: 0.5 })]), NOW)),
  'Flat or nearly flat through Friday.');
eq('ranked: Hawaii before New Jersey', rankedZones([nj, hi], NOW).map((z) => z.b.key), ['hawaii', 'mid_atlantic']);
eq('the best-swell strip: Today then the short weekday', zoneStrip(hi, NOW).map((d) => `${d.label} ${fmtHeightRange(d.ft)} ${d.stars}`),
  ['Today 6-8ft 4.5', 'Thu 6-8ft 5', 'Fri 8-10ft 5', 'Sat 8-10ft 5', 'Sun 8-10ft 5']);

// --- 3b. a spot page's own days (daysFromRows): the homepage strips' rule on the page's rows ----
{
  // New York is UTC-5 in December. NOW is 15:00 there on Wed 2 Dec.
  const row = (utc: string, stars: number | null, face: number | null, raw?: number) =>
    ({ valid_time: utc, stars, face_ft: face, face_ft_raw: raw ?? face, swell_source: 'nwps', face_correction_version: null });
  const rows = [
    row('2026-12-02T19:00:00Z', 5, 9),            // 14:00, already past: skipped
    row('2026-12-02T20:00:00Z', 2, 2.5),          // 15:00, this hour
    row('2026-12-02T23:00:00Z', 3, 3.1),          // 18:00, still daylight: the day's best
    row('2026-12-03T00:00:00Z', 5, 8),            // 19:00, dark: skipped
    row('2026-12-03T14:00:00Z', 3, 4, 5),         // Thu 09:00, calibrated (raw differs)
    row('2026-12-03T17:00:00Z', 3, 4.2, 5),       // Thu 12:00, same stars, bigger: the best
    row('2026-12-03T18:00:00Z', null, 9),         // no rating: skipped
    row('2026-12-04T15:00:00Z', 1, 1.2),          // Fri
  ];
  eq('the best daylight hour still ahead, by rating then height, each day', daysFromRows(rows, NOW, NY),
    [['2026-12-02', 3, 3.1, 'model'], ['2026-12-03', 3, 4.2, 'calibrated'], ['2026-12-04', 1, 1.2, 'model']]);
  eq('...as the homepage strip reads it', weekStrip(daysFromRows(rows, NOW, NY), NOW, NY).map((c) => [c.label, c.ft]),
    [['Today', 3.1], ['Thu', 4.2], ['Fri', 1.2], ['Sat', null], ['Sun', null]]);
}

// --- 4. wiring --------------------------------------------------------------------------------
const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const read = (p: string) => readFileSync(join(root, p), 'utf8');
const route = read('app/spot-days.json/route.ts');
check('/spot-days.json is static, on the homepage\'s period', route.includes("export const dynamic = 'force-static';") && route.includes('export const revalidate = 900;'));
const bulletins = read('lib/bulletins.ts');
check('it reads only the state rows\' time zone and spot_days, not the forecasts',
  bulletins.includes(".select('scope, generated_at, time_zone:payload->>time_zone, spot_days:payload->spot_days')")
  && bulletins.includes(".like('scope', 'state:%')"));
const revalidate = readFileSync(join(root, '..', 'pipeline', 'revalidate.py'), 'utf8');
check('the full run revalidates it with the homepage', revalidate.includes('paths: list[str] = ["/", "/spot-days.json", "/map", "/regions"]'));
const week = read('components/home/MyWeek.tsx');
check('the browser asks for it once, reusing the pre-paint request', week.includes("w.__spotDays ??= fetch('/spot-days.json')"));
check('the placeholder and the rows are the same height (44 px)', (week.match(/h-\[44px\]/g) ?? []).length === 2);

const spotPage = read('app/spot/[slug]/page.tsx');
check('the spot page: the five-day strip right above the hour-by-hour grid, both straight after the current conditions',
  spotPage.indexOf('<WeekStrip days={weekDays}') > 0 && spotPage.indexOf('<WeekStrip days={weekDays}') < spotPage.indexOf('<ForecastGrid ')
  && spotPage.indexOf('data-forecast-block') < spotPage.indexOf('<WeekStrip days={weekDays}')
  && spotPage.indexOf('<ForecastGrid ') < spotPage.indexOf('<SwellChart '));
check('...from the page\'s own rows (no extra read)', spotPage.includes('weekStrip(daysFromRows(forecasts, nowMs, timeZone), nowMs, timeZone)'));
check('the region outlook uses the same strip', read('components/SwellBulletin.tsx').includes('<WeekStrip days={strip.map('));

if (failed) { console.log(`${failed} failed`); process.exit(1); }
console.log('spotWeek: all passed');
