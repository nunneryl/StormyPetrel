/**
 * Tap targets at least 44 px (docs/ux_principles.md, Fitts's law), for the three controls that
 * were under it: the save heart, the region page's rating filter pills and the homepage's region
 * pills.
 *
 *     node --experimental-strip-types frontend/lib/tapTargets.test.mts
 *
 * The heart is sized 44 px outright (h-11 = 2.75rem = 44 px). The pills keep their size and look
 * and carry `.tap-44`, an invisible box centred on the pill that is at least 44 x 44 px; the
 * homepage's pills wrap onto more than one row on a phone, so their rows are 10 px apart: a pill is
 * 34 px tall, its box reaches 5 px past it above and below, and two neighbouring boxes meet without
 * overlapping. The PR that added this measured the boxes in a phone-sized browser too.
 */
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

let failed = 0;
function check(name: string, ok: boolean, detail = '') {
  if (ok) console.log(`  PASS  ${name}`);
  else { failed++; console.log(`  FAIL  ${name}${detail ? ` — ${detail}` : ''}`); }
}
const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const read = (p: string) => readFileSync(join(root, p), 'utf8');

const css = read('app/globals.css');
const rule = /\.tap-44::after\s*\{([^}]*)\}/.exec(css)?.[1] ?? '';
check('.tap-44 is positioned, so its box centres on it', /\.tap-44\s*\{[^}]*position:\s*relative/.test(css));
check('.tap-44\'s box is at least 44 x 44 px and centred',
  /width:\s*max\(100%,\s*44px\)/.test(rule) && /height:\s*max\(100%,\s*44px\)/.test(rule)
  && /top:\s*50%/.test(rule) && /left:\s*50%/.test(rule) && /translate\(-50%,\s*-50%\)/.test(rule) && /content:\s*''/.test(rule));

const heart = read('components/SaveSpotButton.tsx');
check('the save heart (icon) is 44 px square', heart.includes('justify-center h-11 w-11 rounded-full') && !/\bh-10\b|\bw-10\b/.test(heart));
check('the labelled save button is 44 px tall', heart.includes('gap-1.5 h-11 px-3.5'));

const region = read('components/RegionList.tsx');
const filter = /<button[\s\S]*?onClick=\{\(\) => setFilter\(f\.id\)\}[\s\S]*?className=\{`([^`$]*)/.exec(region)?.[1] ?? '';
check('the region page\'s filter pills carry .tap-44', /\btap-44\b/.test(filter), filter);
check('...in a single row, 8 px apart', /<div className="flex items-center gap-2">\s*\{FILTERS\.map/.test(region));
check('the card\'s link keeps room for the 44 px heart (pr-14 = 56 px, the heart sits 8 px in)',
  region.includes('p-3 pr-14 group') && region.includes('className="absolute right-2 top-1/2 -translate-y-1/2"'));

// The 2026 homepage has no region pills (the approved design lists the states instead); its own
// targets are each at least 44 px.
const home = read('app/(home)/page.tsx');
check('the homepage\'s region list rows are 44 px', /data-region-card[\s\S]{0,40}|min-h-\[44px\] group"\s*\n\s*data-region-card/.test(home)
  && home.includes('className="flex items-center justify-between gap-2 min-h-[44px] group"'));
check('"Good right now" rows are at least 64 px', home.includes('min-h-[64px] lg:min-h-[69px]'));
check('the first visit\'s region buttons are 44 px (h-11)', (home.slice(home.indexOf('data-popular-regions')).match(/inline-flex items-center h-11 px-3.5/g) ?? []).length === 2);
check('the hazard bar\'s "Details" carries .tap-44', /tap-44[^"]*"\s*>\s*Details/.test(read('components/home/HazardBar.tsx')));
const nav = read('components/SiteNav.tsx');
check('the header\'s links and buttons are 44 px', nav.includes("px-3.5 min-h-[44px] flex items-center")
  && (nav.match(/w-11 h-11/g) ?? []).length === 2);
const heading = read('components/home/HomeHeading.tsx');
check('a section heading\'s link is 44 px', heading.includes('min-h-[44px]'));
const footer = read('components/SiteFooter.tsx');
check('every footer link is 44 px', (footer.match(/min-h-\[44px\]/g) ?? []).length === 3);

if (failed) { console.log(`${failed} failed`); process.exit(1); }
console.log('tapTargets: all passed');
