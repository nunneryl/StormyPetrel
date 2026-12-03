/**
 * Pins for the NWS surf hazard parser (lib/hazardsCore.ts).
 *
 *     node --experimental-strip-types frontend/lib/hazardsCore.test.mts
 *
 * The alerts are shaped like the live /alerts/active body of 2 Dec 2026 (a High Surf Advisory for
 * San Diego and Orange County coastal zones CAZ043 and CAZ552, AWIPS id CFWSGX). Every expected
 * value is written out.
 */
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import {
  forState, hazardTitle, hazardTitleParts, parseAlerts, productLink, stateList, statesByZone, stillActive, untilText, type ZoneIndex,
} from './hazardsCore.ts';

let failed = 0;
function check(name: string, ok: boolean, detail = '') {
  if (ok) console.log(`  PASS  ${name}`);
  else { failed++; console.log(`  FAIL  ${name}${detail ? ` — ${detail}` : ''}`); }
}
function eq(name: string, got: unknown, want: unknown) {
  check(name, JSON.stringify(got) === JSON.stringify(want), `got ${JSON.stringify(got)}`);
}

const SPOTS: ZoneIndex = {
  swamis: { state: 'California', zones: ['CAZ043', 'CAC073'] },
  'huntington-beach': { state: 'California', zones: ['CAZ552', 'CAC059'] },
  'banzai-pipeline': { state: 'Hawaii', zones: ['HIZ007', 'HIC003'] },
  'ocean-city-nj': { state: 'New Jersey', zones: ['NJZ024', 'NJC009'] },
  'no-state': { state: null, zones: ['XXZ001'] },
};
const BY_ZONE = statesByZone(SPOTS);
eq('the zone index', [...BY_ZONE.keys()].sort(), ['CAC059', 'CAC073', 'CAZ043', 'CAZ552', 'HIC003', 'HIZ007', 'NJC009', 'NJZ024']);

const NOW = Date.parse('2026-12-02T14:00:00Z');
type P = Record<string, unknown>;
const alert = (p: P) => ({ type: 'Feature', properties: {
  '@id': `https://api.weather.gov/alerts/${p.id}`, status: 'Actual', messageType: 'Alert',
  sent: '2026-12-02T01:33:00-08:00', parameters: {}, geocode: { UGC: [] }, affectedZones: [], ...p,
} });
const SOCAL = alert({
  id: 'urn:sgx', event: 'High Surf Advisory', messageType: 'Update',
  headline: 'High Surf Advisory issued December 2 at 1:33AM PST until December 2 at 10:00PM PST by NWS San Diego CA',
  areaDesc: 'San Diego County Coastal Areas; Orange County Coastal',
  expires: '2026-12-02T14:30:00-08:00', ends: '2026-12-02T22:00:00-08:00',
  geocode: { SAME: ['006073', '006059'], UGC: ['CAZ043', 'CAZ552'] },
  affectedZones: ['https://api.weather.gov/zones/forecast/CAZ043', 'https://api.weather.gov/zones/forecast/CAZ552'],
  parameters: { AWIPSidentifier: ['CFWSGX'] },
});
const HAWAII = alert({
  id: 'urn:hfo', event: 'High Surf Warning', headline: 'High Surf Warning issued by NWS Honolulu HI',
  areaDesc: 'Oahu North Shore', ends: '2026-12-03T18:00:00-10:00', geocode: { UGC: ['HIZ007'] },
  parameters: { AWIPSidentifier: ['CFWHFO'] },
});
const RIP = alert({
  id: 'urn:phi', event: 'Rip Current Statement', headline: 'Rip Current Statement by NWS Mount Holly NJ',
  areaDesc: 'Atlantic Coastal Cape May', expires: '2026-12-02T20:00:00-05:00', ends: null,
  affectedZones: ['https://api.weather.gov/zones/forecast/NJZ024/'],
});
const BODY = { features: [
  RIP, SOCAL, HAWAII,
  alert({ id: 'urn:wind', event: 'Wind Advisory', ends: '2026-12-03T00:00:00Z', geocode: { UGC: ['CAZ043'] } }),
  alert({ id: 'urn:test', event: 'High Surf Warning', status: 'Test', ends: '2026-12-03T00:00:00Z', geocode: { UGC: ['CAZ043'] } }),
  alert({ id: 'urn:cancel', event: 'High Surf Warning', messageType: 'Cancel', ends: '2026-12-03T00:00:00Z', geocode: { UGC: ['CAZ043'] } }),
  alert({ id: 'urn:over', event: 'High Surf Advisory', ends: '2026-12-02T13:00:00Z', geocode: { UGC: ['CAZ043'] } }),
  alert({ id: 'urn:elsewhere', event: 'High Surf Advisory', ends: '2026-12-03T00:00:00Z', geocode: { UGC: ['ORZ001'] } }),
  alert({ id: 'urn:marine', event: 'High Surf Advisory', ends: '2026-12-03T00:00:00Z', geocode: { UGC: ['PZZ750'] } }),
  SOCAL,
  null, { properties: null }, 'junk',
] };

// --- 1. parsing -------------------------------------------------------------------------------
const got = parseAlerts(BODY, BY_ZONE, NOW);
eq('ours only, most severe first: warning, advisory, rip current', got.map((h) => h.id), ['urn:hfo', 'urn:sgx', 'urn:phi']);
eq('the SoCal advisory as shown', got[1], {
  id: 'urn:sgx', event: 'High Surf Advisory',
  headline: 'High Surf Advisory issued December 2 at 1:33AM PST until December 2 at 10:00PM PST by NWS San Diego CA',
  area: 'San Diego County Coastal Areas; Orange County Coastal',
  until: '2026-12-03T06:00:00.000Z',
  link: 'https://forecast.weather.gov/product.php?site=SGX&issuedby=SGX&product=CFW',
  states: ['California'], zones: ['CAZ043', 'CAZ552'],
});
eq('ends when given, else expires', got[2].until, '2026-12-03T01:00:00.000Z');
eq('a zone from affectedZones alone (trailing slash too)', got[2].zones, ['NJZ024']);
eq('no AWIPS id: the alert\'s own page', got[2].link, 'https://api.weather.gov/alerts/urn:phi');
eq('not a body: nothing', [parseAlerts(null, BY_ZONE, NOW), parseAlerts({ features: 'x' }, BY_ZONE, NOW), parseAlerts('<html>', BY_ZONE, NOW)], [[], [], []]);
const update = alert({ ...SOCAL.properties, id: 'urn:sgx-2', sent: '2026-12-02T09:10:00-08:00', ends: '2026-12-03T04:00:00-08:00' });
eq('an update replaces what it updates (same event and zones, later sent), whichever comes first',
  [parseAlerts({ features: [SOCAL, update] }, BY_ZONE, NOW).map((h) => h.id), parseAlerts({ features: [update, SOCAL] }, BY_ZONE, NOW).map((h) => h.id)],
  [['urn:sgx-2'], ['urn:sgx-2']]);

// --- 2. helpers -------------------------------------------------------------------------------
eq('productLink', [productLink(['CFWSGX'], 'f'), productLink('SRFMFL', 'f'), productLink([], 'f'), productLink('bad id', 'f')],
  ['https://forecast.weather.gov/product.php?site=SGX&issuedby=SGX&product=CFW',
    'https://forecast.weather.gov/product.php?site=MFL&issuedby=MFL&product=SRF', 'f', 'f']);
eq('forState', [forState(got, 'California').map((h) => h.id), forState(got, 'Oregon')], [['urn:sgx'], []]);
eq('expired since the page was built: hidden', stillActive(got, Date.parse('2026-12-03T02:00:00Z')).map((h) => h.id), ['urn:hfo', 'urn:sgx']);
eq('until text, in the spot\'s time zone', [untilText('2026-12-03T06:00:00.000Z', 'America/Los_Angeles'), untilText('2026-12-03T06:30:00.000Z', 'America/Los_Angeles'),
  untilText('2026-12-04T04:00:00.000Z', 'Pacific/Honolulu')], ['until 10 PM Wed', 'until 10:30 PM Wed', 'until 6 PM Thu']);

// --- 2b. the homepage bar's words: the most severe kind counted, the states named, no areas -------
eq('one kind in one state', hazardTitle([got[1]]), '1 high surf advisory in California');
eq('several kinds and states, most severe first', hazardTitle(got), '1 high surf warning and 2 more in Hawaii, California and New Jersey');
eq('four of one kind', hazardTitle([got[1], got[1], got[1], got[1]]), '4 high surf advisories in California');
eq('the bar\'s count apart, for bold', hazardTitleParts([got[1], got[1], got[1], got[1]]), [4, 'high surf advisories in California']);
eq('state lists', [stateList(['California']), stateList(['California', 'Hawaii']), stateList(['A', 'B', 'C', 'D'])],
  ['California', 'California and Hawaii', 'A, B, C and D']);
const bar = readFileSync(join(dirname(fileURLToPath(import.meta.url)), '..', 'components/home/HazardBar.tsx'), 'utf8');
check('the bar names no areas (they were cut off on a wide screen)', !/\.area\b/.test(bar) && bar.includes('<strong className="font-semibold">{count}</strong> {words}, {until}.'));

// --- 3. wiring --------------------------------------------------------------------------------
const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const read = (p: string) => readFileSync(join(root, p), 'utf8');
const lib = read('lib/hazards.ts');
check('hourly, with a timeout; a failure is logged and shows nothing',
  lib.includes('HAZARDS_REVALIDATE_S = 3_600') && lib.includes('AbortSignal.timeout(ALERTS_TIMEOUT_MS)') && lib.includes("'/feeds/nws'") && lib.includes('return [];'));
check('one request for the three kinds', lib.includes('event=${HAZARD_EVENTS.map(encodeURIComponent)'));
const ui = read('components/Hazards.tsx');
check('the homepage bar and the region list recheck expiry at render',
  /stillActive\(hazards, nowMs\)/.test(ui) && /stillActive\(hazards, nowMs\)/.test(read('components/home/HazardBar.tsx')));
check('the NWS text opens in a new tab', ui.includes('target="_blank"') && ui.includes('rel="noopener noreferrer"'));
// The region list (components/Hazards.tsx): kind and end in bold, the areas, the NWS link; not the
// long NWS headline; two shown, the rest behind a native "Show all N".
check('each warning: "<kind> until <end>" in bold, then the areas, then the link',
  ui.includes('<div className="font-semibold">{EVENT_SHORT[h.event]} {untilText(h.until, tz)}</div>')
  && ui.includes('<div className="mt-0.5 text-amber-900">{h.area}</div>') && ui.includes('Read the NWS statement\n'));
check('...never NWS\'s long headline', !ui.includes('h.headline'));
check('two shown, the rest behind "Show all N" (a <details>, no script)', ui.includes('export const REGION_HAZARDS_SHOWN = 2;')
  && ui.includes('<details') && ui.includes('Show all {active.length}') && !ui.includes("'use client'"));
check('the link and the button are 44px', ui.includes('tap-44 inline-block') && ui.includes('min-h-[44px] px-4'));
const zones = JSON.parse(read('data/nws_zones.json')) as { spots: ZoneIndex; unresolved: string[] };
const roster = Object.keys(zones.spots);
check('the zone map covers the roster', roster.length > 600, `${roster.length} spots`);
check('every mapped spot has a land zone and a county, never a marine zone',
  Object.values(zones.spots).every((s) => s.zones.length === 2 && /^[A-Z]{2}Z\d{3}$/.test(s.zones[0]) && /^[A-Z]{2}C\d{3}$/.test(s.zones[1])
    && !/^(?:AM|AN|GM|PZ|PH|PK|PM|PS|LM|LE|LH|LO|LS|SL)Z/.test(s.zones[0])));

if (failed) { console.log(`${failed} failed`); process.exit(1); }
console.log('hazardsCore: all passed');
