/**
 * The spot page's picked-hour readout and table highlight, as pure functions
 * (components/ChartScrub.tsx draws them; lib/chartScrub.test.mts pins them).
 *
 * Import-free apart from the site's own pure helpers, so the test runs on bare Node.
 */
import { degToCardinal } from './formatting.ts';
import { classifyWind, windQualityLabel } from './ratings.ts';
import { fmtTooltipTime } from './spotTime.ts';

export type ScrubPoint = {
  t: number;
  /** Surf height, feet (the headline height the Surf height chart plots). */
  face: number | null;
  mph: number | null;
  dir: number | null;
  /** Tide height, feet; null where there is none. */
  tide: number | null;
  /** The tide's position from low (0) to high (1), for a spot shown by tide times only. */
  tideNorm: number | null;
};

/** The tide's direction at point i: from the next hour (the table's rule), else the hour before. */
export function tideTrend(points: readonly ScrubPoint[], i: number, key: 'tide' | 'tideNorm'): 'rising' | 'falling' | 'slack' | null {
  const here = points[i]?.[key];
  if (here === null || here === undefined) return null;
  const nextV = points[i + 1]?.[key];
  const prevV = points[i - 1]?.[key];
  const eps = key === 'tide' ? 0.05 : 0.01;
  let d: number | null = null;
  if (nextV !== null && nextV !== undefined) d = nextV - here;
  else if (prevV !== null && prevV !== undefined) d = here - prevV;
  if (d === null) return null;
  return d > eps ? 'rising' : d < -eps ? 'falling' : 'slack';
}

/** The readout's lines for point i (pure, for the tests and for the slider's spoken value). */
export function readoutLines(
  points: readonly ScrubPoint[],
  i: number,
  offshoreDeg: number | null,
  timeZone: string,
  timingOnly: boolean,
): { time: string; surf: string; wind: string; tide: string } {
  const p = points[i];
  const surf = p.face === null ? '—' : `${p.face.toFixed(1)} ft`;
  let wind = '—';
  if (p.mph !== null) {
    const q = windQualityLabel(classifyWind(p.dir, offshoreDeg));
    wind = [`${Math.round(p.mph)} mph`, p.dir !== null ? degToCardinal(p.dir) : null].filter(Boolean).join(' ') + (q ? `, ${q}` : '');
  }
  let tide = '—';
  if (timingOnly) {
    const tr = tideTrend(points, i, 'tideNorm');
    if (tr) tide = tr;
  } else if (p.tide !== null) {
    const tr = tideTrend(points, i, 'tide');
    tide = `${p.tide.toFixed(1)} ft${tr ? `, ${tr}` : ''}`;
  }
  return { time: fmtTooltipTime(new Date(p.t).toISOString(), timeZone), surf, wind, tide };
}

/** The forecast table's test: is row [rowT, nextT) the one holding the selected hour? */
export function rowHolds(rowT: number, nextT: number | null, t: number | null): boolean {
  if (t === null) return false;
  return t >= rowT && (nextT === null ? t < rowT + 3 * 3_600_000 : t < nextT);
}
