/**
 * The spot page's picked hour (lib/chartScrub.ts, components/ChartScrub.tsx): the readout's words,
 * the tide's direction, which forecast-table row is highlighted, and the wiring that keeps it free
 * of layout shift.
 *
 *     node --experimental-strip-types frontend/lib/chartScrub.test.mts
 */
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { readoutLines, rowHolds, tideTrend, type ScrubPoint } from './chartScrub.ts';
import { COLORS, contrast } from './design.ts';

let failed = 0;
function check(name: string, ok: boolean, detail = '') {
  if (ok) console.log(`  PASS  ${name}`);
  else { failed++; console.log(`  FAIL  ${name}${detail ? ` — ${detail}` : ''}`); }
}
function eq(name: string, got: unknown, want: unknown) {
  check(name, JSON.stringify(got) === JSON.stringify(want), `got ${JSON.stringify(got)}`);
}

const H = 3_600_000;
const T0 = Date.parse('2026-12-03T17:00:00Z'); // 9 AM PST
const LA = 'America/Los_Angeles';
const pt = (i: number, p: Partial<ScrubPoint>): ScrubPoint => ({ t: T0 + i * H, face: null, mph: null, dir: null, tide: null, tideNorm: null, ...p });
// El Porto faces about 245°; its offshore wind blows from about 65° (ENE).
const OFF = 65;
const PTS: ScrubPoint[] = [
  pt(0, { face: 3.42, mph: 13.4, dir: 70, tide: 2.9, tideNorm: 0.6 }),
  pt(1, { face: 3.6, mph: 9.6, dir: 250, tide: 2.1, tideNorm: 0.4 }),
  pt(2, { face: 3.4, mph: 7, dir: 160, tide: 2.12, tideNorm: 0.405 }),
  pt(3, { face: null, mph: null, dir: null, tide: 3.0, tideNorm: 0.7 }),
];

// --- 1. the readout ---------------------------------------------------------------------------
eq('an offshore hour, tide falling', readoutLines(PTS, 0, OFF, LA, false),
  { time: 'Thu, Dec 3 9am PST', surf: '3.4 ft', wind: '13 mph ENE, offshore', tide: '2.9 ft, falling' });
eq('an onshore hour; the tide rising to the next hour', readoutLines(PTS, 1, OFF, LA, false).wind + ' | ' + readoutLines(PTS, 2, OFF, LA, false).tide,
  '10 mph WSW, onshore | 2.1 ft, rising');
eq('no surf or wind that hour: a dash, never a zero', readoutLines(PTS, 3, OFF, LA, false), { time: 'Thu, Dec 3 12pm PST', surf: '—', wind: '—', tide: '3.0 ft, rising' });
eq('the last hour reads the tide from the hour before', tideTrend(PTS, 3, 'tide'), 'rising');
eq('no offshore direction for the spot: speed and direction only', readoutLines(PTS, 0, null, LA, false).wind, '13 mph ENE');
eq('a spot shown by tide times only: rising or falling, no feet', [readoutLines(PTS, 0, OFF, LA, true).tide, readoutLines(PTS, 2, OFF, LA, true).tide],
  ['falling', 'rising']);

// --- 2. the table row -------------------------------------------------------------------------
eq('the 3-hour row that holds the hour', [rowHolds(T0, null, T0), rowHolds(T0, null, T0 + 2 * H), rowHolds(T0, null, T0 + 3 * H), rowHolds(T0, null, T0 - H), rowHolds(T0, null, null)],
  [true, true, false, false, false]);

// --- 3. wiring: no layout shift, every way in ------------------------------------------------
const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const read = (p: string) => readFileSync(join(root, p), 'utf8');
const ui = read('components/ChartScrub.tsx');
check('the hit area and the readout float over the chart (absolute), taking no space',
  ui.includes('className="absolute inset-0 z-[1]') && ui.includes('pointer-events-none absolute top-1'));
check('a sideways drag scrubs, a vertical drag still scrolls the page', ui.includes("touchAction: 'pan-y'") && ui.includes('setPointerCapture'));
check('keyboard: focusable slider, arrows, Page Up/Down, Home/End, Escape',
  ui.includes('role="slider"') && ui.includes('tabIndex={0}') && ['ArrowRight', 'ArrowLeft', 'PageUp', 'PageDown', "'Home'", "'End'", 'Escape'].every((k) => ui.includes(k)));
for (const [file, id] of [['components/SwellChart.tsx', 'surf'], ['components/WindChart.tsx', 'wind'], ['components/TideChart.tsx', 'tide']] as const) {
  const c = read(file);
  check(`${file}: a line at the picked hour and the hit area over the plot`,
    // R. is recharts, loaded near the screen (components/useNearRecharts.ts).
    c.includes('<R.ReferenceLine x={scrubT} stroke={SCRUB_LINE}') && c.includes(`<ScrubLayer id="${id}"`) && !/<(?:R\.)?Tooltip\s/.test(c));
}
const grid = read('components/ForecastGrid.tsx');
check('the table highlights the picked hour\'s row with a background only',
  grid.includes("const picked = rowHolds(new Date(r.valid_time).getTime(), null, scrubT);") && grid.includes("picked ? 'bg-[#E1EEF3]'"));
check('the highlighted row keeps 4.5:1 for its secondary text', contrast(COLORS.muted, '#E1EEF3') >= 4.5, contrast(COLORS.muted, '#E1EEF3').toFixed(2));
check('the readout\'s labels keep 4.5:1 on white', contrast(COLORS.muted, COLORS.white) >= 4.5);

const page = read('app/spot/[slug]/page.tsx');
const at = (s: string) => page.indexOf(s);
check('the spot page: tiles, then the 48-hour charts, then the info cards, then the 5-day strip and the table',
  at('data-forecast-block') < at('<ChartScrubProvider') && at('<ChartScrubProvider') < at('<SwellChart ')
  && at('<SwellChart ') < at('<WindChart ') && at('<WindChart ') < at('<TideChart')
  && at('<TideChart') < at('title="Spot info"') && at('title="Spot info"') < at('<OptimalConditions') && at('<OptimalConditions') < at('title="Nearest buoy"')
  && at('title="Nearest buoy"') < at('<WeekStrip days={weekDays}') && at('<WeekStrip days={weekDays}') < at('<ForecastGrid ')
  && at('<ForecastGrid ') < at('</ChartScrubProvider>'));

if (failed) { console.log(`${failed} failed`); process.exit(1); }
console.log('chartScrub: all passed');
