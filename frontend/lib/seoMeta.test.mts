/**
 * Search titles and descriptions (lib/seoMeta.ts).
 *
 *     node --experimental-strip-types frontend/lib/seoMeta.test.mts
 */
import { TITLE_MAX, regionDescription, regionTitle, spotDescription, spotTitle } from './seoMeta.ts';
import { CLAIMED_FORECAST_DAYS, CLAIMED_FORECAST_LABEL } from './forecastClaim.ts';

let failed = 0;
function check(name: string, ok: boolean, detail = '') {
  if (ok) console.log(`  PASS  ${name}`);
  else { failed++; console.log(`  FAIL  ${name}${detail ? ` — ${detail}` : ''}`); }
}
const label = `${CLAIMED_FORECAST_DAYS}-Day`;

// --- the seven spots Search Console shows at positions 7-13 (2026-12-18), as the site names them,
// with whether each has a cam on the live page.
const SEVEN: [string, string, boolean, string][] = [
  ['Malibu Surfrider Beach', 'California', false, `Malibu Surfrider Beach Surf Report & ${label} Forecast`],
  ['Rockaway Beach', 'New York', false, `Rockaway Beach Surf Report & ${label} Forecast | Stormy Petrel`],
  ['Carlsbad State Beach', 'California', true, `Carlsbad State Beach Surf Report & ${label} Forecast`],
  ['South Padre Island', 'Texas', true, `South Padre Island Surf Report & ${label} Forecast`],
  ['Sandy Beach Oahu', 'Hawaii', false, `Sandy Beach Oahu Surf Report & ${label} Forecast`],
  ['Surf City NC', 'North Carolina', true, `Surf City NC Surf Report & ${label} Forecast | Stormy Petrel`],
  ['Rockaway 67th Street', 'New York', true, `Rockaway 67th Street Surf Report & ${label} Forecast`],
];
for (const [name, state, cam, want] of SEVEN) {
  const t = spotTitle(name);
  check(`title: ${t} (${t.length})`, t === want && t.length <= TITLE_MAX, want);
  const d = spotDescription(name, state, { hasCam: cam });
  const place = /\b(NC|NJ|MD|VB|WA)$/.test(name) ? name : `${name}, ${state}`;
  check(`description: ${d} (${d.length})`,
    d.startsWith(`Free surf report and ${CLAIMED_FORECAST_LABEL} forecast for ${place}: surf height, wind`)
    && d.endsWith('No ads, no paywall.') && d.includes('live cam') === cam && d.length <= 160);
}
check('the brand stays when the name leaves room', spotTitle('Mavericks') === `Mavericks Surf Report & ${label} Forecast | Stormy Petrel`);
const long = "Cowell's Beach Children's Surfing Area";
check('a long name keeps its name whole', spotTitle(long) === `${long} Surf Report`);
check('no numbers or "today" in a title or description: nothing to go stale',
  !/\d+-\d+ ft|today/i.test(spotTitle('Mavericks') + spotDescription('Mavericks', 'California', { hasCam: true })));
check('a name that holds its state is not followed by it again',
  spotDescription('Ocean City MD Inlet', 'Maryland', { hasCam: false }).includes('for Ocean City MD Inlet:')
  && spotDescription('Surf City NC', 'North Carolina', { hasCam: true }).includes('for Surf City NC:')
  && spotDescription('Long Beach New York', 'New York', { hasCam: false }).includes('for Long Beach New York:'));
check('no cadence claim', !/hourly|updated|every/i.test(spotDescription('X', 'Y', { hasCam: true })));

// --- regions --------------------------------------------------------------------------------
for (const s of ['New Jersey', 'North Carolina', 'New Hampshire', 'Massachusetts', 'Puerto Rico', 'Hawaii']) {
  const title = regionTitle(s);
  check(`region title fits: ${title}`, title === `${s} Surf Report & ${label} Forecast | Stormy Petrel` && title.length <= TITLE_MAX);
}
const rd = regionDescription('New Jersey', 47, 20);
check('region description', rd === `Free surf report and ${CLAIMED_FORECAST_LABEL} forecast for 47 New Jersey spots: surf height, wind, tide and live cams. No ads, no paywall.`, rd);
check('a region with no cam says none', !regionDescription('Maryland', 3, 0).includes('cam'));

if (failed) { console.log(`${failed} failed`); process.exit(1); }
console.log('seoMeta: all passed');
