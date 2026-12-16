/**
 * THE REGION LIST'S SPARKLINE, AS PLAIN SVG: the geometry recharts drew, without recharts.
 *
 * The region page used recharts (about 100 KiB of script) for one 32 px area chart per spot.
 * This reproduces what its <AreaChart margin={{ top: 2 }}><Area type="monotone" /></AreaChart>
 * drew, so the picture is the same:
 *
 *   x      the values evenly spaced from the left edge to the right (recharts' point scale)
 *   y      0 at the bottom, and at the top recharts' "nice" maximum for a 5-tick axis from 0
 *          (niceMax, a port of recharts-scale's getNiceTickValues), under a 2 px top margin
 *   curve  d3's curveMonotoneX (monotonePath), the curve recharts' "monotone" names
 *
 * lib/sparkline.test.mts checks the path against recharts' own, rendered on the server.
 */

/** The smallest number of digits before the point, as recharts-scale counts them. */
function digitCount(v: number): number {
  return v === 0 ? 1 : Math.floor(Math.log10(Math.abs(v))) + 1;
}

/** recharts-scale's getFormatStep for a rough step, decimals allowed, no correction. */
function formatStep(rough: number): number {
  if (rough <= 0) return 0;
  const digits = digitCount(rough);
  const unit = 10 ** digits;
  const scale = digits !== 1 ? 0.05 : 0.1;
  // The library works in exact decimals; a hair of tolerance stands in for that here.
  const k = Math.ceil(rough / unit / scale - 1e-9);
  return Math.round(k * scale * unit * 1e9) / 1e9;
}

/** The top of recharts' default axis for values from 0 to *max* (5 ticks, decimals allowed). */
export function niceMax(max: number): number {
  if (!(max > 0)) return 4; // a single value of 0: ticks 0..4
  const step = formatStep(max / 4);
  return step * 4;
}

const sign = (x: number) => (x < 0 ? -1 : 1);

/** An SVG path through *pts* with d3's curveMonotoneX (straight line for two points). */
export function monotonePath(pts: [number, number][]): string {
  const n = pts.length;
  if (n === 0) return '';
  const f = (v: number) => String(Math.round(v * 1000) / 1000);
  if (n === 1) return `M${f(pts[0][0])},${f(pts[0][1])}`;
  if (n === 2) return `M${f(pts[0][0])},${f(pts[0][1])}L${f(pts[1][0])},${f(pts[1][1])}`;
  // Tangents as d3 computes them: slope3 inside, slope2 at the two ends.
  const t: number[] = new Array(n);
  for (let i = 1; i < n - 1; i++) {
    const [x0, y0] = pts[i - 1];
    const [x1, y1] = pts[i];
    const [x2, y2] = pts[i + 1];
    const h0 = x1 - x0;
    const h1 = x2 - x1;
    const s0 = (y1 - y0) / (h0 || (h1 < 0 ? -0 : 0));
    const s1 = (y2 - y1) / (h1 || (h0 < 0 ? -0 : 0));
    const p = (s0 * h1 + s1 * h0) / (h0 + h1);
    t[i] = (sign(s0) + sign(s1)) * Math.min(Math.abs(s0), Math.abs(s1), 0.5 * Math.abs(p)) || 0;
  }
  const slope2 = (i0: number, i1: number, tt: number) => {
    const h = pts[i1][0] - pts[i0][0];
    return h ? (3 * (pts[i1][1] - pts[i0][1])) / h / 2 - tt / 2 : tt;
  };
  t[0] = slope2(0, 1, t[1]);
  t[n - 1] = slope2(n - 2, n - 1, t[n - 2]);
  let d = `M${f(pts[0][0])},${f(pts[0][1])}`;
  for (let i = 0; i < n - 1; i++) {
    const [x0, y0] = pts[i];
    const [x1, y1] = pts[i + 1];
    const dx = (x1 - x0) / 3;
    d += `C${f(x0 + dx)},${f(y0 + dx * t[i])},${f(x1 - dx)},${f(y1 - dx * t[i + 1])},${f(x1)},${f(y1)}`;
  }
  return d;
}

/** The sparkline's two paths in a *width* x *height* box: the line, and the area under it. */
export function sparkPaths(values: number[], width: number, height: number, top = 2): { line: string; area: string } {
  const n = values.length;
  if (n < 2) return { line: '', area: '' };
  const max = niceMax(Math.max(...values));
  const plot = height - top;
  const pts: [number, number][] = values.map((v, i) => [(i * width) / (n - 1), top + (1 - v / max) * plot]);
  const line = monotonePath(pts);
  const f = (v: number) => String(Math.round(v * 1000) / 1000);
  return { line, area: `${line}L${f(width)},${f(height)}L0,${f(height)}Z` };
}
