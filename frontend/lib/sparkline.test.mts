/**
 * lib/sparkline.ts draws what recharts drew. Each case renders recharts' own AreaChart on the
 * server, at the region list's size, and compares its curve with sparkPaths' point by point.
 *
 *     node --experimental-strip-types frontend/lib/sparkline.test.mts
 */
import { createRequire } from 'node:module';
import { monotonePath, niceMax, sparkPaths } from './sparkline.ts';

const require = createRequire(import.meta.url);
const React = require('react');
const { renderToStaticMarkup } = require('react-dom/server');
const { Area, AreaChart } = require('recharts');

let failures = 0;
function check(name: string, ok: boolean, detail = '') {
  if (!ok) failures++;
  console.log(`  ${ok ? 'PASS' : 'FAIL'}  ${name}${ok || !detail ? '' : `  — ${detail}`}`);
}

const W = 112;
const H = 32;
function rechartsCurve(values: number[]): string {
  const data = values.map((v, i) => ({ i, v }));
  const html = renderToStaticMarkup(React.createElement(AreaChart, { width: W, height: H, data, margin: { top: 2, right: 0, bottom: 0, left: 0 } },
    React.createElement(Area, { type: 'monotone', dataKey: 'v', stroke: '#000', strokeWidth: 1.5, fill: '#ccc', isAnimationActive: false })));
  return html.match(/class="recharts-curve recharts-area-curve" d="([^"]+)"/)?.[1] ?? '';
}
const nums = (d: string) => (d.match(/-?\d+(\.\d+)?(e-?\d+)?/g) ?? []).map(Number);
function same(a: string, b: string): boolean {
  const x = nums(a);
  const y = nums(b);
  return x.length === y.length && x.every((v, i) => Math.abs(v - y[i]) < 0.01)
    && a.replace(/[-\d.e]+/g, '#') === b.replace(/[-\d.e]+/g, '#');
}

const CASES: [string, number[]][] = [
  ['a rising and falling week', [1.2, 1.5, 2.3, 2.0, 1.1, 0.8, 1.6, 3.4]],
  ['two points', [1, 2]],
  ['a small max (0.5 tops out at 0.6)', [0.5, 0]],
  ['flat at zero', [0, 0, 0, 0]],
  ['level', [2, 2, 2]],
  ['big surf', [6.1, 8.4, 9.0, 12.3, 11.0, 7.7, 5.2]],
  ['a hundred-odd hourly values', Array.from({ length: 40 }, (_, i) => Math.round((2 + 1.5 * Math.sin(i / 4) + (i % 3) * 0.1) * 10) / 10)],
  ['tiny', [0.1, 0.2, 0.1, 0.3]],
];
for (const [name, values] of CASES) {
  const want = rechartsCurve(values);
  const got = sparkPaths(values, W, H).line;
  check(`${name}: the same curve as recharts`, want !== '' && same(want, got), `\n      recharts ${want.slice(0, 160)}\n      ours     ${got.slice(0, 160)}`);
}
check('niceMax follows recharts-scale (3.4 → 3.4, 0.5 → 0.6, 9 → 12, 0 → 4)',
  niceMax(3.4) === 3.4 && Math.abs(niceMax(0.5) - 0.6) < 1e-9 && niceMax(9) === 12 && niceMax(0) === 4);
check('one value draws nothing', sparkPaths([3], W, H).line === '');
check('the area closes along the bottom', sparkPaths([1, 2, 3], W, H).area.endsWith(`L${W},${H}L0,${H}Z`));
check('two points are a straight line', monotonePath([[0, 0], [10, 5]]) === 'M0,0L10,5');
const region = require('node:fs').readFileSync(new URL('../components/Sparkline.tsx', import.meta.url), 'utf8');
check('the sparkline no longer imports recharts', !region.includes("from 'recharts'"));

if (failures) {
  console.log(`\n${failures} failure(s)`);
  process.exit(1);
}
console.log('\nall sparkline checks passed');
