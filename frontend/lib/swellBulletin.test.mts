/**
 * Pins for the swell bulletin templates (lib/swellBulletin.ts).
 *
 *     node --experimental-strip-types frontend/lib/swellBulletin.test.mts
 *
 * Every expected sentence is written out literally. Heights render through the site's own ladder
 * (lib/formatting.ts fmtHeightRange: 0.8 -> "under 1ft", 2.4 -> "2-3ft", 4.25 -> "4-5ft",
 * 6 -> "6-8ft", 8.72 -> "8-10ft") and the basis word stands in for the basis mark.
 *
 * The clock: 2026-12-02T20:00Z is Wednesday 10:00 in Honolulu and 15:00 in New York; the
 * fixture's days are Wed 2 Dec to Sun 6 Dec.
 */
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { fmtHeightRange } from './formatting.ts';
import {
  STATE_ABBR, bulletinKind, dayStrip, firstDay, homepageLines, scopeSentence, upcomingDays, whenPhrase,
  type Bulletin, type BulletinDay, type Seg,
} from './swellBulletin.ts';

let failed = 0;
function check(name: string, ok: boolean, detail = '') {
  if (ok) console.log(`  PASS  ${name}`);
  else { failed++; console.log(`  FAIL  ${name}${detail ? ` — ${detail}` : ''}`); }
}
function eq(name: string, got: unknown, want: unknown) {
  check(name, JSON.stringify(got) === JSON.stringify(want), `got ${JSON.stringify(got)}`);
}
const txt = (segs: Seg[]) => segs.map((s) => (s.t === 'text' ? s.text : s.t === 'spot' ? s.name
  : `${fmtHeightRange(s.ft)} ${s.basis ?? ''}`.trim())).join('');

const NOW = Date.parse('2026-12-02T20:00:00Z');
const DATES = ['2026-12-02', '2026-12-03', '2026-12-04', '2026-12-05', '2026-12-06'];

function day(date: string, o: Partial<BulletinDay> = {}): BulletinDay {
  return { date, stars: 2, face_ft: 2.4, basis: 'model', part: 'morning', tp: 10, dp: 100, train: 'swell',
    spots: [{ slug: 'manasquan-inlet', name: 'Manasquan Inlet', state: 'New Jersey' }],
    rated_spots: 50, mean_face_ft: 2, ...o };
}
function bulletin(label: string, days: BulletinDay[], tz = 'America/New_York'): Bulletin {
  return { schema: 1, key: label.toLowerCase(), label, time_zone: tz, generated_at: '2026-12-02T19:30:00Z',
    horizon_days: 5, spots: 50, rated_spots: 50, days };
}

// --- 1. naming days ---------------------------------------------------------------------------
eq('this morning', whenPhrase('2026-12-02', 'morning', '2026-12-02'), 'this morning');
eq('this afternoon', whenPhrase('2026-12-02', 'afternoon', '2026-12-02'), 'this afternoon');
eq('all day today', whenPhrase('2026-12-02', 'all day', '2026-12-02'), 'all day today');
eq('tomorrow afternoon', whenPhrase('2026-12-03', 'afternoon', '2026-12-02'), 'tomorrow afternoon');
eq('Friday morning', whenPhrase('2026-12-04', 'morning', '2026-12-02'), 'Friday morning');
eq('all day Saturday', whenPhrase('2026-12-05', 'all day', '2026-12-02'), 'all day Saturday');
eq('17:59 in Honolulu: today is still day one', firstDay(Date.parse('2026-12-03T03:59:00Z'), 'Pacific/Honolulu'), '2026-12-02');
eq('18:00 in Honolulu: the five days start tomorrow', firstDay(Date.parse('2026-12-03T04:00:00Z'), 'Pacific/Honolulu'), '2026-12-03');
const withPast = bulletin('New Jersey', [day('2026-12-01'), ...DATES.map((d) => day(d))]);
eq('a day already past is dropped', upcomingDays(withPast, NOW).map((d) => d.date), DATES);

// --- 2. the templates, in order ---------------------------------------------------------------
eq('no rated hours', txt(scopeSentence(bulletin('X', []), NOW)), 'No rated forecast hours right now.');
const flat = bulletin('New Jersey', DATES.map((d) => day(d, { stars: 0, face_ft: 0.8 })));
eq('flat: kind', bulletinKind(flat.days), 'flat');
eq('flat', txt(scopeSentence(flat, NOW)), 'Flat or nearly flat through Sunday.');
eq('flat when nothing is rated above flat, whatever the height',
  bulletinKind(DATES.map((d) => day(d, { stars: 0, face_ft: 1.6 }))), 'flat');
const small = bulletin('New Jersey', DATES.map((d, i) => day(d, i === 3 ? { stars: 2, face_ft: 2.4 } : { stars: 1, face_ft: 1.6 })));
eq('small', txt(scopeSentence(small, NOW)),
  'Small all week; the best is Saturday morning at Manasquan Inlet (2-3ft model, Poor to fair).');
const smallWind = bulletin('Texas', DATES.map((d, i) => day(d, { stars: i === 1 ? 2 : 1.5, face_ft: 2.4, tp: 6, train: i === 0 ? 'wind_sea' : 'swell', part: 'all day',
  spots: [{ slug: 'port-a-beach', name: 'Port A Beach', state: 'Texas' }] })), 'America/Chicago');
eq('small and wind swell only', txt(scopeSentence(smallWind, NOW)),
  'Small, short-period wind swell all week; the best is all day tomorrow at Port A Beach (2-3ft model, Poor to fair).');
const poor = bulletin('California', DATES.map((d, i) => day(d, { stars: i === 2 ? 2 : 1.5, face_ft: 6, basis: 'calibrated', part: 'afternoon',
  spots: [{ slug: 'point-arena', name: 'Point Arena', state: 'California' }] })), 'America/Los_Angeles');
eq('poor: size without a fair rating is not called small', txt(scopeSentence(poor, NOW)),
  'Nothing rated fair or better this week; the best is Friday afternoon at Point Arena (6-8ft calibrated, Poor to fair).');
const poorWind = bulletin('Texas', DATES.map((d, i) => day(d, { stars: i === 1 ? 2 : 1.5, face_ft: i === 1 ? 4.25 : 2.4, tp: 6.5, part: 'all day',
  spots: [{ slug: 'port-a-beach', name: 'Port A Beach', state: 'Texas' }] })), 'America/Chicago');
eq('poor and wind swell only', txt(scopeSentence(poorWind, NOW)),
  'Short-period wind swell all week, nothing rated fair or better; the best is all day tomorrow at Port A Beach (4-5ft model, Poor to fair).');
const wind = bulletin('Puerto Rico', DATES.map((d) => day(d, { stars: 3, face_ft: 4.25, tp: 6.6, train: 'wind_sea', part: 'all day',
  spots: [{ slug: 'jobos-beach-isabela', name: 'Jobos Beach Isabela', state: 'Puerto Rico' }] })), 'America/Puerto_Rico');
eq('wind swell only', txt(scopeSentence(wind, NOW)),
  'Short-period wind swell only; best all day today at Jobos Beach Isabela (4-5ft model, Fair).');
const builds = bulletin('Hawaii', DATES.map((d, i) => day(d, {
  stars: [4, 4.5, 5, 5, 4.5][i], face_ft: [6, 6, 8, 8.72, 6][i], mean_face_ft: [4, 4.5, 5.5, 5.2, 4][i],
  tp: 16, dp: 320, part: i === 3 ? 'all day' : 'afternoon',
  spots: [{ slug: 'tunnels-beach', name: 'Tunnels Beach', state: 'Hawaii' }, { slug: 'backdoor-pipeline', name: 'Backdoor Pipeline', state: 'Hawaii' }],
})), 'Pacific/Honolulu');
eq('swell that builds, long period, best day by rating then height', txt(scopeSentence(builds, NOW)),
  'Long-period NW swell builds, best all day Saturday at Tunnels Beach and Backdoor Pipeline (8-10ft model, Epic).');
const steady = bulletin('Southern California', DATES.map((d, i) => day(d, {
  stars: i === 0 ? 4.5 : 3, face_ft: 6, basis: 'calibrated', tp: 11.7, dp: 217, part: 'all day', mean_face_ft: 4,
  spots: [{ slug: 'imperial-beach-california', name: 'Imperial Beach, California', state: 'California' }],
})), 'America/Los_Angeles');
eq('swell on the first day: no "builds"; the state is dropped from the name', txt(scopeSentence(steady, NOW)),
  'SW swell, best all day today at Imperial Beach (6-8ft calibrated, Good to epic).');
eq('a mean rise under a foot is not "builds"', txt(scopeSentence(bulletin('Hawaii',
  DATES.map((d, i) => day(d, { stars: i === 2 ? 4 : 3, face_ft: 6, tp: 14, dp: 320, mean_face_ft: i === 2 ? 4.9 : 4 })), 'Pacific/Honolulu'), NOW)),
  'Long-period NW swell, best Friday morning at Manasquan Inlet (6-8ft model, Good).');

const mixed = bulletin('Northern California and Oregon', DATES.map((d) => day(d, { stars: 5, face_ft: 6, tp: 15, dp: 290, part: 'all day',
  spots: [{ slug: 'lincoln-city-beach', name: 'Lincoln City Beach', state: 'Oregon' }, { slug: 'point-arena', name: 'Point Arena', state: 'California' }] })), 'America/Los_Angeles');
eq('spots in two states carry their abbreviations', txt(scopeSentence(mixed, NOW)),
  'Long-period WNW swell, best all day today at Lincoln City Beach, OR and Point Arena, CA (6-8ft model, Epic).');
eq('spots in one state do not', txt(scopeSentence(builds, NOW)).includes('Tunnels Beach and Backdoor Pipeline ('), true);
const odd = bulletin('X', DATES.map((d) => day(d, { stars: 5, face_ft: 6, tp: 15, dp: 290, part: 'all day',
  spots: [{ slug: 'a', name: 'A', state: 'Guam' }, { slug: 'b', name: 'B', state: 'Hawaii' }] })), 'Pacific/Honolulu');
eq('a state with no abbreviation is written out', txt(scopeSentence(odd, NOW)).includes('at A, Guam and B, HI ('), true);
check('every roster state has an abbreviation', JSON.parse(readFileSync(join(dirname(fileURLToPath(import.meta.url)), '..', '..', 'pipeline', 'spots_enriched.json'), 'utf8'))
  .every((s: { region_hint?: string }) => !s.region_hint || s.region_hint in STATE_ABBR));

// --- 3. the homepage --------------------------------------------------------------------------
const lines = (zs: Bulletin[]) => homepageLines(zs, NOW).map(txt);
const zone = (label: string, stars: number) => bulletin(label, DATES.map((d) => day(d, { stars, face_ft: 4.25, tp: 12, dp: 270, part: 'all day' })));
eq('best zones first; three even when only two are fair or better',
  lines([zone('Gulf', 1.5), zone('Hawaii', 4), zone('Florida', 2), zone('Puerto Rico', 3)]).map((l) => l.split(':')[0]),
  ['Hawaii', 'Puerto Rico', 'Florida']);
eq('no more than five', lines(['A', 'B', 'C', 'D', 'E', 'F'].map((l) => zone(l, 3))).length, 5);
eq('a zone line keeps its direction capitalised',
  lines([zone('Hawaii', 4), zone('Florida', 3), zone('Gulf', 2.5)])[0],
  'Hawaii: W swell, best all day today at Manasquan Inlet (4-5ft model, Good).');
eq('...and lowers an ordinary first word', lines([zone('Hawaii', 4), zone('Florida', 3), zone('Gulf', 2)])[2],
  'Gulf: nothing rated fair or better this week; the best is all day today at Manasquan Inlet (4-5ft model, Poor to fair).');
eq('a quiet week: one line naming the best of it, then the next zones',
  lines([zone('Florida', 2), zone('Gulf', 1.5), zone('Mid-Atlantic', 1)]),
  ['A quiet week: nothing rated fair or better anywhere. The best of it is Manasquan Inlet (Florida) all day today (4-5ft model, Poor to fair).',
    'Gulf: nothing rated fair or better this week; the best is all day today at Manasquan Inlet (4-5ft model, Poor).',
    'Mid-Atlantic: nothing rated fair or better this week; the best is all day today at Manasquan Inlet (4-5ft model, Poor).']);
eq('flat everywhere: one line', lines([flat, bulletin('Gulf', DATES.map((d) => day(d, { stars: 0, face_ft: 0.5 })))]),
  ['Flat or nearly flat everywhere through Sunday.']);
eq('no bulletin with rated hours', lines([bulletin('Gulf', [])]),
  ['No rated forecast hours anywhere right now. Check back after the next forecast run.']);

// --- 4. the region strip ----------------------------------------------------------------------
eq('the day strip: Today, Tomorrow, then short weekdays, each day\'s best',
  dayStrip(builds, NOW).map((d) => `${d.label} ${fmtHeightRange(d.ft)} ${d.rating}`),
  ['Today 6-8ft Good', 'Tomorrow 6-8ft Good to epic', 'Fri 8-10ft Epic', 'Sat 8-10ft Epic', 'Sun 6-8ft Good to epic']);

// --- 5. the wiring ----------------------------------------------------------------------------
const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const read = (p: string) => readFileSync(join(root, p), 'utf8');
const home = read('app/(home)/page.tsx');
// The homepage: every zone in "Swell outlook" beside "Good right now"; no best-swell card in the
// top band (4 Dec 2026: it repeated the outlook's first row).
check('the homepage has no best-swell card', !home.includes('BestSwellCard') && !home.includes('bestZone'));
check('...and the swell outlook beside "Good right now"', home.indexOf('data-right-now') > 0
  && home.indexOf('data-right-now') < home.indexOf('<SwellOutlook zones={bulletins} reports={reports}'));
check('"Good right now" and "Swell outlook" show five rows each', home.includes('const RIGHT_NOW_MAX = 5;')
  && read('components/home/SwellOutlook.tsx').includes('export const SWELL_OUTLOOK_MAX = 5;'));
check('the top band holds one side only: the saved spots, or the first visit\'s search, at full width',
  !/lg:grid-cols-2[^"]*"[^>]*>\s*<div className="min-w-0">\s*<div className="band-first"/.test(home)
  && home.indexOf('<div className="band-first" data-first-visit>') < home.indexOf('<div className="band-mine">')
  && home.indexOf('<SavePrompt') > home.indexOf('data-popular-regions') && (home.match(/<SavePrompt /g) ?? []).length === 1);
const region = read('app/region/[state]/page.tsx');
check('the region page shows its outlook above "Best right now"',
  region.indexOf('<RegionOutlook') > 0 && region.indexOf('<RegionOutlook') < region.indexOf('id="best-now"'));
check('the bulletin reads are fresh (past the Data Cache)', /supabaseUncached/.test(read('lib/bulletins.ts')) && !/\bsupabase\b(?!Uncached)/.test(read('lib/bulletins.ts').replace(/\/\*[\s\S]*?\*\//g, '').replace(/from '\.\/supabase'/, '')));
check('nothing in the spot descriptions reads the bulletins',
  !/swellBulletin|bulletins/.test(read('lib/spotDescription.ts')) && !/swell_bulletins|Bulletin/.test(read('app/spot/[slug]/page.tsx')));

if (failed) { console.log(`${failed} failed`); process.exit(1); }
console.log('swellBulletin: all passed');
