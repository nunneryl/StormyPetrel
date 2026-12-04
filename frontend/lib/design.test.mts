/**
 * The 2026 design's tokens (lib/design.ts): every text/background pairing the homepage uses meets
 * 4.5:1 (docs/ux_principles.md), the rating scale maps every rating to a colour AND its word,
 * and the Tailwind config holds the same values.
 *
 *     node --experimental-strip-types frontend/lib/design.test.mts
 */
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { COLORS, SCALE, WIND_SOFT, contrast, luminance, scaleFor } from './design.ts';

let failed = 0;
function check(name: string, ok: boolean, detail = '') {
  if (ok) console.log(`  PASS  ${name}`);
  else { failed++; console.log(`  FAIL  ${name}${detail ? ` — ${detail}` : ''}`); }
}

// --- 1. the contrast maths -------------------------------------------------------------------
check('black on white is 21:1', Math.abs(contrast('#000000', '#FFFFFF') - 21) < 0.01);
check('a colour on itself is 1:1', contrast('#6FB3C6', '#6FB3C6') === 1);

// --- 2. every pairing in use ------------------------------------------------------------------
const PAIRS: [string, string, string][] = [
  ['text on the ground', COLORS.text, COLORS.ground],
  ['secondary text on the ground', COLORS.muted, COLORS.ground],
  ['secondary text on white (the lists)', COLORS.muted, COLORS.white],
  ['links on the ground', COLORS.link, COLORS.ground],
  ['links on white', COLORS.link, COLORS.white],
  ['white on the navy header', COLORS.white, COLORS.navy],
  ['soft text on the navy header', COLORS.navySoft, COLORS.navy],
  ['soft text on a navy card', COLORS.navySoft, COLORS.navyCard],
  ['hazard text on the hazard bar', COLORS.hazardText, COLORS.hazardBg],
  ...Object.entries(SCALE).map(([k, v]) => [`the ${k} chip's text`, v.text, v.hex] as [string, string, string]),
];
for (const [name, fg, bg] of PAIRS) {
  const r = contrast(fg, bg);
  check(`${name}: ${r.toFixed(2)}:1, at least 4.5`, r >= 4.5);
}

// --- 3. the scale ----------------------------------------------------------------------------
const words = [null, 0, 1, 2, 3, 3.75, 4, 4.5, 5].map((s) => scaleFor(s));
check('every rating has its word, in sentence case', JSON.stringify(words.map((w) => w.word)) === JSON.stringify(
  ['No data', 'Flat', 'Poor', 'Poor to fair', 'Fair', 'Fair to good', 'Good', 'Good to epic', 'Epic']), JSON.stringify(words.map((w) => w.word)));
check('...and its colour: flat takes poor\'s, fair to good takes fair\'s, no rating none',
  JSON.stringify(words.map((w) => w.key)) === JSON.stringify(['none', 'poor', 'poor', 'poorfair', 'fair', 'fair', 'good', 'goodepic', 'epic']));
check('the short words for a narrow chip', JSON.stringify(words.map((w) => w.short)) === JSON.stringify(
  ['No data', 'Flat', 'Poor', 'Poor+', 'Fair', 'Fair+', 'Good', 'Good+', 'Epic']));
check('Good is the one step with white text', words.filter((w) => w.className.includes('text-white')).every((w) => w.key === 'good')
  && scaleFor(4).className.includes('text-white'));
check('no rating is an outline, never a fill', scaleFor(null).className.includes('border-dashed') && !scaleFor(null).className.includes('bg-scale'));

// --- 4. the Tailwind config holds the same values --------------------------------------------
const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const tw = readFileSync(join(root, 'tailwind.config.js'), 'utf8');
for (const [k, v] of Object.entries(SCALE)) check(`tailwind scale.${k} is ${v.hex}`, new RegExp(`${k}:\\s*'${v.hex}'`).test(tw));
for (const [name, hex] of [['navy', COLORS.navy], ['ground', COLORS.ground], ['link', COLORS.link], ['rule', COLORS.rule]] as const) {
  check(`tailwind ${name} is ${hex}`, new RegExp(`${name}:\\s*'${hex}'`).test(tw));
}
const layout = readFileSync(join(root, 'app/layout.tsx'), 'utf8');
check('Barlow and Barlow Condensed come from next/font',
  layout.includes("import { Barlow, Barlow_Condensed } from 'next/font/google';") && layout.includes('--font-barlow-condensed'));
check('...never swapped in after the first paint (no layout shift)',
  (layout.match(/display: 'optional'/g) ?? []).length === 2 && !layout.includes("display: 'swap'"));

// --- 5. navy is the site header's alone (3 Dec 2026): the homepage's top band sits on the page ---
const home = readFileSync(join(root, 'app/(home)/page.tsx'), 'utf8');
const band = ['components/home/MyWeek.tsx', 'components/home/BestSwellCard.tsx', 'components/home/SegText.tsx', 'components/home/DayChip.tsx']
  .map((p) => readFileSync(join(root, p), 'utf8')).join('\n') + home;
check('the top band is on the light ground with dark text', home.includes('<section className="bg-ground text-ink2" data-top-band>'));
check('...with no navy, navy-band text or inverse marks left in it', !/sea-navy|sea-soft|sea-line|sea-field|text-white|\binverse\b/.test(band));
check('the best-swell card is a white card with a thin border', /className="rounded-\[4px\] border border-rule bg-white px-4 py-3\.5 lg:px-5 lg:py-4" data-best-swell/.test(band));

// --- 6. the 5-day chart's wind colours, and the table's rating cells ----------------------------
// Chroma (max minus min channel, 0 to 1): how far from grey. HSL saturation reads every pale
// colour as saturated, so it is the wrong measure here. The old colours were 0.42 to 0.78.
function chroma(hex: string): number {
  const n = parseInt(hex.slice(1), 16);
  const c = [(n >> 16) & 255, (n >> 8) & 255, n & 255];
  return (Math.max(...c) - Math.min(...c)) / 255;
}
for (const kind of ['bar', 'arrow'] as const) {
  const w = WIND_SOFT[kind];
  check(`wind ${kind}s step dark to light: offshore, cross, onshore`, luminance(w.offshore) < luminance(w.cross) && luminance(w.cross) < luminance(w.onshore));
  check(`...each step at least 1.35:1 from the next, so they part by lightness alone (${kind})`,
    contrast(w.offshore, w.cross) >= 1.35 && contrast(w.cross, w.onshore) >= 1.35,
    `${contrast(w.offshore, w.cross).toFixed(2)} ${contrast(w.cross, w.onshore).toFixed(2)}`);
  check(`...and soft: chroma at most 0.40 (${kind})`, [w.offshore, w.cross, w.onshore].every((h) => chroma(h) <= 0.4));
}
check('...the old loud wind colours are gone from the chart', !/#15803D|#CA8A04|#DC2626|WIND_HEX/.test(readFileSync(join(root, 'components/ForecastChart.tsx'), 'utf8')));
for (const [k, v] of Object.entries(SCALE)) {
  const star = k === 'good' ? '#FFFFFF' : '#10212C';
  check(`table stars read on the ${k} cell (3:1 for a graphic)`, contrast(star, v.hex) >= 3, contrast(star, v.hex).toFixed(2));
}
const grid = readFileSync(join(root, 'components/ForecastGrid.tsx'), 'utf8');
check('table rating cells use the rating scale, not the old tints', grid.includes('scaleFor(r.stars).className') && !grid.includes('ratingCellBg'));
check('table day headers read "Thu, Dec 3, PST"', grid.includes("{', '}") && !grid.includes("{' · '}"));

if (failed) { console.log(`${failed} failed`); process.exit(1); }
console.log('design: all passed');
