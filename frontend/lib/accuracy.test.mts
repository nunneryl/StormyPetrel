/**
 * The accuracy page (/accuracy, lib/accuracy.ts): its figures from accuracy_daily's per-buoy sums,
 * the numbers its text states held to the pipeline's, and that it is listed.
 *
 * 1. FIGURES. bias = sum_e / n, typical miss = sum_abs_e / n and typical height = sum_o / n over
 *    the summed days and buoys, in feet, and the share = miss / height; a cell under MIN_PAIRS
 *    forecast hours shows no figures. Each buoy counts under every state whose spots use it
 *    (nearest or fallback) and ONCE in 'All regions'. Only the models at the buoys (NWPS, then
 *    WAVEWATCH III) are shown: the spots against their nearest buoy mix shelter with forecast
 *    error, and stay in the weekly report.
 * 2. PINNED. The page says hours are checked within 30 minutes and a cell needs 50. Each is held
 *    here to a number typed by hand AND to the pipeline's own (accuracy_score.py OBS_WINDOW,
 *    accuracy_report.py MIN_N), and the page's text must print the constant, not a typed copy of
 *    it. The lead-day definition the page gives is held to migration 030's, and its title, summary
 *    and the facts it states about the models to the wording agreed for them.
 * 3. LISTED. Indexed (no robots block), in the sitemap and the footer; robots.txt does not block it.
 *
 * NO EXPECTED VALUE COMES FROM THE CODE UNDER TEST: every figure below is worked by hand.
 *
 *     node --experimental-strip-types frontend/lib/accuracy.test.mts
 */
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import {
  ALL, MIN_PAIRS, PAIR_WINDOW_MINUTES, WINDOW_DAYS, buildTable, buoyStates, fmtBias, fmtCount,
  fmtFt, fmtRange, fmtShare, windowStart, type AccuracyRow,
} from './accuracy.ts';

let failures = 0;
function check(name: string, cond: boolean, detail = ''): void {
  if (cond) {
    console.log(`  PASS  ${name}`);
  } else {
    failures += 1;
    console.log(`  FAIL  ${name}${detail ? `  — ${detail}` : ''}`);
  }
}
const near = (a: number | null | undefined, b: number) => a != null && Math.abs(a - b) < 1e-6;

const FRONTEND = dirname(dirname(fileURLToPath(import.meta.url)));
const REPO = dirname(FRONTEND);
const read = (rel: string) => readFileSync(join(FRONTEND, rel), 'utf8');
const readRepo = (rel: string) => readFileSync(join(REPO, rel), 'utf8');

// --------------------------------------------------------------------------- //
// 1. Figures                                                                  //
// --------------------------------------------------------------------------- //
const row = (day: string, source: string, point: string, lead_day: number, n: number,
  sum_e: number, sum_abs_e: number, sum_o: number): AccuracyRow =>
  ({ day, source, point, lead_day, n, sum_e, sum_abs_e, sum_o });

// Buoy A is Florida's; buoy B is used by a New York spot as its nearest and a New Jersey spot as
// a fallback; buoy C by a California spot; buoy D by Maine and Hawaii (out of order); buoy Z by no
// spot at all. A spot with no state is ignored.
const STATES = buoyStates([
  { state: 'Florida', nearest_buoy_id: 'A', fallback_buoy_ids: null },
  { state: 'New York', nearest_buoy_id: 'B' },
  { state: 'New Jersey', nearest_buoy_id: 'X', fallback_buoy_ids: ['B'] },
  { state: 'California', nearest_buoy_id: 'C', fallback_buoy_ids: [] },
  { state: 'Maine', nearest_buoy_id: 'D' },
  { state: 'Hawaii', nearest_buoy_id: 'D' },
  { state: null, nearest_buoy_id: 'A' },
]);
check('buoyStates: B is New Jersey and New York, sorted; Z is no state\'s',
  JSON.stringify(STATES.get('B')) === JSON.stringify(['New Jersey', 'New York']) &&
  JSON.stringify(STATES.get('A')) === JSON.stringify(['Florida']) && !STATES.has('Z'),
  JSON.stringify([...STATES]));

const ROWS: AccuracyRow[] = [
  // NWPS at A (Florida), under 24 h: two days of 30 hours.
  row('2026-11-15', 'nwps', 'A', 0, 30, 3.0, 9.0, 37.5),
  row('2026-11-16', 'nwps', 'A', 0, 30, -1.2, 6.0, 37.5),
  // B (New York and New Jersey), under 24 h: 50 hours.
  row('2026-11-16', 'nwps', 'B', 0, 50, -2.5, 10.0, 50.0),
  // C (California), under 24 h: 49 hours, one short.
  row('2026-11-16', 'nwps', 'C', 0, 49, -4.9, 9.8, 49.0),
  // Z (no state), under 24 h: in 'All regions' only.
  row('2026-11-16', 'nwps', 'Z', 0, 10, 1.0, 1.0, 10.0),
  // D (Maine and Hawaii), 3 days ahead: exactly 50 hours, shown.
  row('2026-11-16', 'nwps', 'D', 3, 50, 5.0, 10.0, 100.0),
  // WAVEWATCH III at A, 1 day ahead: in the ww3 table only.
  row('2026-11-16', 'ww3', 'A', 1, 100, 10.0, 20.0, 200.0),
  // A row with no hours is ignored.
  row('2026-11-17', 'nwps', 'A', 0, 0, 0, 0, 0),
];

const nwps = buildTable(ROWS, 'nwps', STATES);
// Florida, under 24 h: n 30 + 30 = 60; sum_e 3.0 - 1.2 = 1.8 m; sum_abs_e 15.0 m; sum_o 75.0 m.
//   bias 1.8 / 60 = 0.03 m = 0.03 x 3.28084 = 0.0984252 ft -> '+0.1 ft'
//   typical miss 15.0 / 60 = 0.25 m = 0.82021 ft -> '0.8 ft'
//   typical height 75.0 / 60 = 1.25 m = 4.101050 ft; share 0.25 / 1.25 = 0.2 -> '20%'
const fl = nwps.cells.Florida?.[0];
check('Florida day 0: 60 hours from 1 buoy', fl?.n === 60 && fl.buoys === 1, JSON.stringify(fl));
check('Florida day 0: bias 0.0984252 ft', near(fl?.biasFt, 0.0984252), String(fl?.biasFt));
check('Florida day 0: typical miss 0.82021 ft', near(fl?.maeFt, 0.82021), String(fl?.maeFt));
check('Florida day 0: typical height 4.10105 ft, share 0.2',
  near(fl?.heightFt, 4.10105) && near(fl?.share, 0.2), JSON.stringify(fl));
check("Florida day 0 prints '+0.1 ft' / '0.8 ft', '20%' of '4.1 ft'",
  fmtBias(fl!.biasFt!) === '+0.1 ft' && fmtFt(fl!.maeFt!) === '0.8 ft' &&
  fmtShare(fl!.share!) === '20%' && fmtFt(fl!.heightFt!) === '4.1 ft');
// B under both of its states: 50 hours; -2.5 / 50 = -0.05 m = -0.164042 ft; 10.0 / 50 = 0.2 m =
// 0.656168 ft; 50.0 / 50 = 1.0 m; share 0.2.
for (const st of ['New York', 'New Jersey']) {
  const c = nwps.cells[st]?.[0];
  check(`${st} day 0: buoy B's 50 hours, -0.164042 / 0.656168 ft, share 0.2`, c?.n === 50 &&
    near(c.biasFt, -0.164042) && near(c.maeFt, 0.656168) && near(c.share, 0.2), JSON.stringify(c));
}
// California: 49 hours, under 50: no figures.
const ca = nwps.cells.California?.[0];
check('California day 0: 49 hours, no figures', ca?.n === 49 && ca.biasFt === null &&
  ca.maeFt === null && ca.share === null, JSON.stringify(ca));
// D, 3 days ahead, under Maine and Hawaii: 5.0 / 50 = 0.1 m = 0.328084 ft; 10.0 / 50 = 0.2 m =
// 0.656168 ft; 100 / 50 = 2.0 m; share 0.1.
for (const st of ['Maine', 'Hawaii']) {
  const c = nwps.cells[st]?.[3];
  check(`${st} day 3: exactly 50 hours is shown, share 0.1`, near(c?.biasFt, 0.328084) &&
    near(c?.maeFt, 0.656168) && near(c?.share, 0.1), JSON.stringify(c));
}
// All regions, under 24 h: A, B, C and Z, each ONCE (B is not counted twice).
//   n 60 + 50 + 49 + 10 = 169; sum_e 1.8 - 2.5 - 4.9 + 1.0 = -4.6; sum_abs_e 15.0 + 10.0 + 9.8
//   + 1.0 = 35.8; sum_o 75 + 50 + 49 + 10 = 184.
//   bias -4.6 / 169 = -0.0272189 m = -0.0893009 ft -> '−0.1 ft'
//   typical miss 35.8 / 169 = 0.2118343 m = 0.6949945 ft -> '0.7 ft'
//   share 35.8 / 184 = 0.1945652 -> '19%'
const all0 = nwps.cells[ALL]?.[0];
check('All regions day 0: 169 hours from 4 buoys, B once', all0?.n === 169 && all0.buoys === 4,
  JSON.stringify(all0));
check('All regions day 0: bias -0.0893009 ft', Math.abs((all0?.biasFt ?? 0) + 0.0893009) < 1e-6, String(all0?.biasFt));
check('All regions day 0: typical miss 0.6949945 ft', Math.abs((all0?.maeFt ?? 0) - 0.6949945) < 1e-6, String(all0?.maeFt));
check('All regions day 0: share 0.1945652, printed 19%', Math.abs((all0?.share ?? 0) - 0.1945652) < 1e-6 &&
  fmtShare(all0!.share!) === '19%', String(all0?.share));
check("All regions day 0 prints '−0.1 ft' / '0.7 ft'",
  fmtBias(all0!.biasFt!) === '−0.1 ft' && fmtFt(all0!.maeFt!) === '0.7 ft');
// What the table covers: buoys A, B, C, D, Z = 5; the shown state cells (not All) hold 60, 50,
// 50, 50, 50 hours (California's 49 is not shown): 50 to 60; days 15-16 Nov (the 17 Nov row has
// no hours).
check('the NWPS table: 5 buoys, 50 to 60 hours, 15-16 Nov', nwps.buoys === 5 && nwps.minN === 50 &&
  nwps.maxN === 60 && nwps.first === '2026-11-15' && nwps.last === '2026-11-16',
  JSON.stringify({ b: nwps.buoys, minN: nwps.minN, maxN: nwps.maxN, f: nwps.first, l: nwps.last }));
check('the NWPS table has no WAVEWATCH III rows', nwps.cells.Florida?.[1] === undefined);
check('states in coast order (Maine, New York, New Jersey, Florida, California, Hawaii), then All regions',
  JSON.stringify(nwps.regions) ===
    JSON.stringify(['Maine', 'New York', 'New Jersey', 'Florida', 'California', 'Hawaii', ALL]),
  JSON.stringify(nwps.regions));

// WAVEWATCH III: 10.0 / 100 = 0.1 m = 0.328084 ft; 20.0 / 100 = 0.2 m = 0.656168 ft; 200 / 100 =
// 2.0 m = 6.56168 ft; share 0.1.
const ww3 = buildTable(ROWS, 'ww3', STATES);
check('WAVEWATCH III Florida day 1: 100 hours, +0.328084 / 0.656168 ft, 10% of 6.6 ft',
  ww3.cells.Florida?.[1]?.n === 100 && near(ww3.cells.Florida[1].biasFt, 0.328084) &&
  near(ww3.cells.Florida[1].maeFt, 0.656168) && fmtShare(ww3.cells.Florida[1].share!) === '10%' &&
  fmtFt(ww3.cells.Florida[1].heightFt!) === '6.6 ft', JSON.stringify(ww3.cells.Florida));
check('WAVEWATCH III has no NWPS rows', ww3.cells.Florida?.[0] === undefined &&
  ww3.cells.California === undefined && ww3.buoys === 1);
check('NWPS zero... a bias that rounds to zero prints 0.0 ft', fmtBias(0.04) === '0.0 ft');
check('an empty table has no regions and covers nothing', (() => {
  const t = buildTable([], 'nwps', STATES);
  return t.regions.length === 0 && t.buoys === 0 && t.minN === null && t.first === null;
})());

check("fmtBias(0.25) is '+0.3 ft'", fmtBias(0.25) === '+0.3 ft');
check("fmtBias(-0.04) is '0.0 ft', no sign", fmtBias(-0.04) === '0.0 ft');
check("fmtRange one day: '16 Nov'", fmtRange('2026-11-16', '2026-11-16') === '16 Nov');
check("fmtRange one month: '13–16 Nov'", fmtRange('2026-11-13', '2026-11-16') === '13–16 Nov');
check("fmtRange two months: '28 Nov – 3 Dec'",
  fmtRange('2026-11-28', '2026-12-03') === '28 Nov – 3 Dec');
check("fmtCount: '50', '1,986', '12,345'",
  fmtCount(50) === '50' && fmtCount(1986) === '1,986' && fmtCount(12345) === '12,345');
check('the window is 28 days', WINDOW_DAYS === 28);
check('window starts 28 days before 17 Nov: 20 Oct', windowStart('2026-11-17') === '2026-10-20');

// --------------------------------------------------------------------------- //
// 2. Pinned                                                                   //
// --------------------------------------------------------------------------- //
const score = readRepo('pipeline/accuracy_score.py');
const report = readRepo('pipeline/accuracy_report.py');
check('MIN_PAIRS is 50', MIN_PAIRS === 50);
check('accuracy_report.py MIN_N is 50', /^MIN_N = 50$/m.test(report));
check('PAIR_WINDOW_MINUTES is 30', PAIR_WINDOW_MINUTES === 30);
check('accuracy_score.py OBS_WINDOW is 30 minutes',
  /^OBS_WINDOW = timedelta\(minutes=30\)$/m.test(score));
check("migration 030's lead day is floor((valid_time - issued_at) / 24 h)",
  readRepo('pipeline/migrations/030_accuracy_capture.sql')
    .includes('lead_day = floor((valid_time - issued_at) / 24 h)'));
check('the bias and MAE are the report\'s: sum_e / n and sum_abs_e / n',
  report.includes('"bias": s["sum_e"] / n, "mae": s["sum_abs_e"] / n'));

const page = read('app/accuracy/page.tsx');
check('the page prints the pairing window from the constant',
  page.includes('{PAIR_WINDOW_MINUTES} minutes') && !/\b30 minutes\b/.test(page));
check('the page prints the minimum hours from the constant',
  page.includes('{MIN_PAIRS} forecast hours') && !/\b50 (pairs|forecast hours)\b/.test(page));
check('the page says "forecast hours", never "pairs"', !/\bpairs?\b/i.test(page.replace(/^\s*\/\/.*$/gm, '')));
const flat = page.replace(/\s+/g, ' ');
check('the title is "How close are the wave models behind our forecast?", in <title> and the heading',
  page.includes("const TITLE = 'How close are the wave models behind our forecast?';") &&
  page.includes('title: { absolute: `${TITLE} | Stormy Petrel` }') && page.includes('{TITLE}\n          </h1>'));
check('the summary comes before the tables, and says what it is: NWPS, all buoys, a day and three days ahead',
  flat.indexOf('<Summary table={tables[0].table} />') < flat.indexOf('tables.map((t) =>') &&
  flat.includes('NWPS, the model behind most of our wave heights, was on average within') &&
  page.includes('table.cells[ALL]?.[1]') && page.includes('table.cells[ALL]?.[3]'));
check('the opening says this scores the models offshore, not our surf heights or stars',
  flat.includes('This scores the wave models at the buoys, offshore: not the surf heights or star ratings on our spot pages.'));
const caveat = flat.indexOf('Buoys measure waves offshore, not surf at the beach.');
check('the offshore-not-beach caveat is on the page', caveat > 0);
check("the page says what WAVEWATCH III does, and that MOP's 48 California spots aren't scored",
  flat.includes("It gives each swell's direction and period, and the wave height \" + \"wherever NWPS doesn't cover a spot or an hour.") &&
  flat.includes('At 48 California spots, the hours already past come from CDIP&rsquo;s MOP model'));
check('the page says a model upgrade mixes old and new in the window',
  flat.includes('the{\' \'} {WINDOW_DAYS}-day window mixes forecasts from the old and new versions for a few weeks.'));
check('cells carry no repeated counts or dates; the table says them once',
  !/fmtRange\(c\./.test(page) && !/fmtCount\(c\./.test(page) && page.includes('fmtRange(table.first, table.last)'));
check('the tables are NWPS, then WAVEWATCH III, and no spot table',
  page.indexOf("key: 'nwps'") > page.indexOf('const TABLES') &&
  page.indexOf("key: 'ww3'") > page.indexOf("key: 'nwps'") && !page.includes("key: 'spot'") &&
  !/nearest buoy/i.test(page.replace(/^\/\/.*$/gm, '')));
check('the page prints the window from the constant',
  page.includes('{WINDOW_DAYS} days') && !/\b28 days\b/.test(page));
check("the page's lead labels say 24 to 48 hours for 1 day ahead",
  page.includes('&ldquo;1 day ahead&rdquo; was made 24 to 48 hours before'));
const lib = read('lib/accuracy.ts');
check('the read is the models at the buoys, per buoy, wave height only, with the observed sum',
  lib.includes(".eq('kind', 'buoy')") && lib.includes(".neq('point', '')") &&
  lib.includes(".eq('measure', 'hs')") && lib.includes("'day,source,point,lead_day,n,sum_e,sum_abs_e,sum_o'"));
check("the pipeline's buoy rule is nearest or fallback, as buoyStates reads it",
  score.includes('ids = [s.get("nearest_buoy_id")] + list(s.get("fallback_buoy_ids") or [])'));
check('both reads are the uncached client, by that name, and nothing else from lib/supabase',
  (lib.match(/const \{ supabaseUncached \} = await import\('\.\/supabase'\);/g) ?? []).length === 2 &&
  (lib.match(/['"]\.\/supabase['"]|@\/lib\/supabase/g) ?? []).length === 2);
check("migration 031: source 'spot' is kind 'spot', and ww3 and nwps are kind 'buoy'",
  readRepo('pipeline/migrations/031_accuracy_daily.sql').includes(
    "kind 'buoy', source 'ww3' or 'nwps'") &&
  readRepo('pipeline/migrations/031_accuracy_daily.sql').includes("kind 'spot', source 'spot'"));
// Keyset paging since 2026-12-01 (lib/keyset.ts; lib/keyset.test.mts pins the cursor).
check('the read pages past 1,000 rows', lib.includes('.limit(PAGE)') && lib.includes('q.or(keysetAfter(after))'));

// --------------------------------------------------------------------------- //
// 3. Listed                                                                   //
// --------------------------------------------------------------------------- //
check('the page carries no robots block (indexed and followed)', !/\brobots\s*:/.test(page) &&
  !/noindex/.test(page));
check('the page is in the sitemap',
  read('app/sitemap.ts').includes("{ url: `${SITE_URL}/accuracy`, lastModified: now, changeFrequency: 'daily', priority: 0.5 },"));
check('robots.txt does not block it', !read('app/robots.ts').includes('accuracy'));
check('the footer links it as "Forecast accuracy"',
  read('components/SiteFooter.tsx').includes("{ href: '/accuracy', label: 'Forecast accuracy' },"));
check('the forecasts, wind and buoys guides still link to it', ['app/learn/buoys/page.tsx',
  'app/learn/forecasts/page.tsx', 'app/learn/wind/page.tsx'].every((p) => read(p).includes('href="/accuracy"')));
const wind = read('app/learn/wind/page.tsx').replace(/\s+/g, ' ');
check('the page credits CDIP, linked to its homepage, for the MOP data the weekly check reads',
  page.includes("import { CDIP_HOMEPAGE } from '@/lib/cdipCredit';") &&
  page.replace(/\s+/g, ' ').includes("CDIP MOP data courtesy of{' '} <a href={CDIP_HOMEPAGE}") &&
  page.includes('CDIP, Scripps Institution of Oceanography'));
check("the wind guide says the page scores the wave models, not wind",
  wind.includes("We don&rsquo;t score wind forecasts yet; our{' '} <Link href=\"/accuracy\"") &&
  wind.includes('scores the wave models against what the buoys measured.') &&
  !wind.includes('how our forecasts compare with what the buoys measured on our'));

if (failures) {
  console.log(`\n${failures} check(s) failed`);
  process.exit(1);
}
console.log('\naccuracy: ALL PASS');
