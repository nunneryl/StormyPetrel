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

const home = read('app/(home)/page.tsx');
const pills = [...home.matchAll(/<Link[^>]*href=\{?[`"]\/region[s]?[^>]*className="([^"]*rounded-full[^"]*)"/g)].map((m) => m[1]);
check('the homepage\'s region pills and "All regions" carry .tap-44', pills.length === 2 && pills.every((c) => /\btap-44\b/.test(c)), JSON.stringify(pills));
check('...their rows are 10 px apart, so the 44 px boxes of a 34 px pill do not overlap',
  home.includes('className="flex items-center gap-x-2 gap-y-2.5 flex-wrap justify-center"'));

if (failed) { console.log(`${failed} failed`); process.exit(1); }
console.log('tapTargets: all passed');
