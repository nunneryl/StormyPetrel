/**
 * The spot page's compact 5-day chart (lib/forecastChart.ts, components/ForecastChart.tsx).
 *
 *     node --experimental-strip-types frontend/lib/forecastChart.test.mts
 */
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { axisLabel, buildForecastChart, readoutFor, readoutText, type ChartRow } from './forecastChart.ts';

let failed = 0;
function check(name: string, ok: boolean, detail = '') {
  if (ok) console.log(`  PASS  ${name}`);
  else { failed++; console.log(`  FAIL  ${name}${detail ? ` — ${detail}` : ''}`); }
}
function eq(name: string, got: unknown, want: unknown) {
  check(name, JSON.stringify(got) === JSON.stringify(want), `got ${JSON.stringify(got)}`);
}

const LA = 'America/Los_Angeles';
const H = 3_600_000;
// Hourly rows from Thu 3 Dec 2026 2pm PST (22:00Z) for 6.5 days: a 12.4 h tide, a building swell.
const T0 = Date.parse('2026-12-03T22:00:00Z');
const rows: ChartRow[] = Array.from({ length: 156 }, (_, i) => ({
  valid_time: new Date(T0 + i * H).toISOString(),
  stars: i < 60 ? 2.5 : 4,
  face_ft: 2 + i / 40,
  wind_speed: 4 + (i % 24) / 6,         // m/s
  wind_dir: (14 + i) % 24 < 12 ? 70 : 250, // local midnight to noon ENE (offshore at El Porto), then WSW
  tide_level_ft: 2 + 2 * Math.sin((2 * Math.PI * i) / 12.42),
  tide_norm: 0.5 + 0.5 * Math.sin((2 * Math.PI * i) / 12.42),
  swell_source: 'nwps', swell_tp: 13, swell_dp: 265, tp: 13, dp: 265,
}));
const opts = { timeZone: LA, offshoreDeg: 65, windowArcs: null, facingDeg: 245, timingOnly: false };
const chart = buildForecastChart(rows, opts);

// --- 1. the axis -------------------------------------------------------------------------------
eq('five local days', chart.days.map((d) => d.label), ['Thu, Dec 3', 'Fri, Dec 4', 'Sat, Dec 5', 'Sun, Dec 6', 'Mon, Dec 7']);
eq('3-hourly columns on local hours; the first day from the first one still ahead', chart.days[0].cols.map((c) => c.label), ['3p', '6p', '9p']);
eq('...whole days after it', chart.days[1].cols.map((c) => c.label), ['12a', '3a', '6a', '9a', '12p', '3p', '6p', '9p']);
eq('axis labels', [axisLabel('2026-12-04T08:00:00Z', LA), axisLabel('2026-12-04T20:00:00Z', LA)], ['12a', '12p']);

// --- 2. bars and bands -------------------------------------------------------------------------
const c0 = chart.days[0].cols[0];
eq('the rating band takes the scale colour', [c0.scale, chart.days[4].cols[0].scale], ['fair', 'good']);
check('surf bars scale to the five days\' tallest', chart.days.flatMap((d) => d.cols).every((c) => c.surf !== null && c.surf > 0 && c.surf <= 1)
  && Math.max(...chart.days.flatMap((d) => d.cols.map((c) => c.surf as number))) === 1);
eq('a flat week is not drawn full height (3 ft floor)', buildForecastChart(rows.map((r) => ({ ...r, face_ft: 1 })), opts).days[1].cols[0].surf, 1 / 3);
eq('wind quality at the spot: offshore by night, onshore by day', [chart.days[1].cols[0].windKind, chart.days[1].cols[5].windKind], ['offshore', 'onshore']);
check('the tide curve spans each day (hourly) on one scale', chart.days.every((d) => d.tide.length >= d.cols.length * 3 && d.tide.every((p) => p.y >= 0 && p.y <= 1)));
const turns = chart.days[1].turns;
check('the day\'s highs and lows alternate, with their times', turns.length >= 3 && turns.every((t, i) => i === 0 || t.kind !== turns[i - 1].kind)
  && turns.every((t) => /^[HL] \d{1,2}:\d{2}[ap]m$/.test(t.text)), JSON.stringify(turns.map((t) => t.text)));
check('...each marker on the curve (not clamped)', turns.every((t) => (t.kind === 'high' ? t.y > 0.9 : t.y < 0.1)), JSON.stringify(turns.map((t) => t.y.toFixed(2))));

// --- 3. the readout ----------------------------------------------------------------------------
const r = chart.days[1].cols[2].readout; // Fri 6am
eq('the readout', r, { when: 'Fri, Dec 4, 6am', rating: 'Fair', surf: '2.4 ft', swell: 'W 13s', wind: '15 mph ENE, offshore', tide: r.tide });
check('...tide height and its direction to the next column', /^\d\.\d ft, (rising|falling|slack)$/.test(r.tide), r.tide);
check('...as one sentence for screen readers', readoutText(r).startsWith('Fri, Dec 4, 6am. Fair. Surf 2.4 ft. Swell W 13s. Wind 15 mph ENE, offshore. Tide '));
const timing = buildForecastChart(rows, { ...opts, timingOnly: true });
check('tide times only: rising or falling, never feet', timing.days.flatMap((d) => d.cols).every((c) => /^(rising|falling|slack|—)$/.test(c.readout.tide)));
eq('no data: dashes, never zeros', readoutFor({ valid_time: rows[0].valid_time }, null, { tz: LA, offshoreDeg: 65, windowArcs: null, facingDeg: 245, timingOnly: false }),
  { when: 'Thu, Dec 3, 2pm', rating: 'No data', surf: '—', swell: '—', wind: '—', tide: '—' });

// --- 4. wiring ----------------------------------------------------------------------------------
const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const read = (p: string) => readFileSync(join(root, p), 'utf8');
const ui = read('components/ForecastChart.tsx');
check('the readout has a fixed height (no layout shift)', ui.includes('className="h-[66px] sm:h-[46px]'));
check('the chosen column is an overlay', ui.includes('pointer-events-none absolute bottom-0 bg-sea-navy/[0.08]'));
check('a day of one or two slots shows the weekday alone', ui.includes("n <= 2 ? day.label.split(',')[0] : day.label"));
check('phones swipe a day at a time, the next day peeking', ui.includes('snap-x snap-mandatory sm:snap-none') && ui.includes('snap-start basis-[calc((100%-28px)*var(--cols)/8)]'));
check('hover (mouse), tap (touch) and keys', ui.includes("e.pointerType === 'mouse'") && ui.includes("pressType.current !== 'mouse'")
  && ['ArrowRight', 'ArrowLeft', 'PageDown', 'Home', 'End', 'Escape'].every((k) => ui.includes(k)) && ui.includes('tabIndex={0}'));
const toggle = read('components/ForecastTableToggle.tsx');
check('the table behind "Show table", collapsed, still in the HTML', toggle.includes('useState(false)') && toggle.includes('hidden={!open}') && toggle.includes("'Show table'") && toggle.includes('aria-expanded={open}'));
const page = read('app/spot/[slug]/page.tsx');
const at = (s: string) => page.indexOf(s);
check('the page: the strip, then the chart, then the table toggle', at('<WeekStrip days={weekDays}') < at('<ForecastChart data={forecastChart} />')
  && at('<ForecastChart data={forecastChart} />') < at('<ForecastTableToggle>') && at('<ForecastTableToggle>') < at('<ForecastGrid '));

if (failed) { console.log(`${failed} failed`); process.exit(1); }
console.log('forecastChart: all passed');
