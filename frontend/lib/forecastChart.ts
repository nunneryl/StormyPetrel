/**
 * THE SPOT PAGE'S COMPACT 5-DAY CHART (components/ForecastChart.tsx draws it; the hour-by-hour
 * table stays behind "Show table"). Everything the chart shows is worked out here, on the server,
 * from the rows the table reads:
 *
 *   columns   every third local hour (midnight, 3am, ... as the table samples them), grouped by
 *             local day, for the first five days; one shared time axis.
 *   rating    each column's rating colour and word (lib/design.ts scaleFor), never colour alone.
 *   surf      the surf height bar, coloured by the rating; scaled to the five days' biggest.
 *   wind      speed bar and direction arrow, coloured by the wind's quality at the spot.
 *   tide      the hourly tide curve, one scale for the five days, with its highs and lows and their
 *             times (lib/tideTiming.ts tideTurns). A spot shown by tide times only draws the tide's
 *             position (low to high) and never shows feet.
 *   readout   for each column: day and time, rating word, surf height, the shown swell's
 *             direction and period (lib/shownPeriod.ts), wind speed, direction and quality, tide
 *             height and rising/falling (the table's rule: to the next column, 0.05 ft).
 *
 * Import-free apart from the site's own pure helpers, so lib/forecastChart.test.mts runs on bare
 * Node.
 */
import { scaleFor, type ScaleKey } from './design.ts';
import { CLAIMED_FORECAST_DAYS } from './forecastClaim.ts';
import { degToCardinal, msToMph } from './formatting.ts';
import { classifyWind, windQualityLabel, type WindQuality } from './ratings.ts';
import { shownTrain, type ShownTrainRow, type WindowArc } from './shownPeriod.ts';
import { dayKey, fmtClock, fmtDay, fmtShortTime, isThreeHourMark } from './spotTime.ts';
import { tideTurns, timingTrend } from './tideTiming.ts';

/** As many days as the site claims (lib/forecastClaim.ts). */
export const CHART_DAYS = CLAIMED_FORECAST_DAYS;
const H = 3_600_000;
const STEP = 3 * H;

export type ChartRow = ShownTrainRow & {
  valid_time: string;
  stars?: number | null;
  face_ft?: number | null;
  wind_speed?: number | null;
  wind_dir?: number | null;
  tide_level_ft?: number | null;
  tide_norm?: number | null;
};

export type WindKind = 'offshore' | 'cross' | 'onshore' | 'unknown';

export type ChartCol = {
  t: number;
  /** "3a", "12p": the column's axis label. */
  label: string;
  scale: ScaleKey | 'none';
  /** The surf bar's height, 0 to 1 of the tallest; null when there is no height. */
  surf: number | null;
  surfText: string;
  /** The wind bar's height, 0 to 1 of the strongest; null when there is no wind. */
  wind: number | null;
  windText: string;
  windKind: WindKind;
  /** The wind's direction (from), degrees; null when unknown. */
  windDir: number | null;
  readout: Readout;
};

export type Readout = { when: string; rating: string; surf: string; swell: string; wind: string; tide: string };

export type ChartDay = {
  key: string;
  /** "Thu, Dec 3". */
  label: string;
  cols: ChartCol[];
  /** The tide curve across the day: x 0 to 1 of the day's width, y 0 (lowest) to 1 (highest). */
  tide: { x: number; y: number }[];
  turns: { x: number; y: number; kind: 'high' | 'low'; text: string }[];
};

export type ForecastChartData = { days: ChartDay[]; timingOnly: boolean; maxFt: number; maxMph: number };

/** Below these the bars are drawn against a floor, so a flat day does not fill the row. */
export const MIN_SCALE_FT = 3;
export const MIN_SCALE_MPH = 15;

function windKind(q: WindQuality): WindKind {
  if (q === 'offshore' || q === 'cross-offshore') return 'offshore';
  if (q === 'onshore' || q === 'cross-onshore') return 'onshore';
  if (q === 'cross') return 'cross';
  return 'unknown';
}

/** "3a" from "3am": the axis label, short enough for a 26 px column. */
export function axisLabel(iso: string, tz: string): string {
  return fmtShortTime(iso, tz).replace(/([ap])m$/, '$1');
}

export function buildForecastChart(
  rows: readonly ChartRow[],
  opts: { timeZone: string; offshoreDeg: number | null; windowArcs: readonly WindowArc[] | null | undefined; facingDeg: number | null | undefined; timingOnly: boolean;
    /** Now. When given, the columns start from now (as before, from the rows at or after it), and
     *  EVERY high and low from now on is drawn: the tide is also read one hour back, so a turn in
     *  the first hour is found, and a turn before today's first three-hour column (Galveston's
     *  5:20pm high on a page built at 3:05pm) is drawn at the left edge of today, with its own
     *  time. Without it, only turns inside the columns are drawn (the chart before 2026-12-10). */
    nowMs?: number },
): ForecastChartData {
  const { timeZone: tz, offshoreDeg, windowArcs, facingDeg, timingOnly, nowMs } = opts;
  const sorted = [...rows].filter((r) => Number.isFinite(Date.parse(r.valid_time))).sort((a, b) => Date.parse(a.valid_time) - Date.parse(b.valid_time));
  const hourly = nowMs === undefined ? sorted : sorted.filter((r) => Date.parse(r.valid_time) >= nowMs);
  // The tide's own rows: from one hour before now when now is given, so a turn just after now has
  // the point before it.
  const tideRows = nowMs === undefined ? sorted : sorted.filter((r) => Date.parse(r.valid_time) >= nowMs - H);
  const sampled = hourly.filter((r) => isThreeHourMark(r.valid_time, tz));
  const byDay = new Map<string, ChartRow[]>();
  for (const r of sampled) {
    const k = dayKey(r.valid_time, tz);
    if (!byDay.has(k) && byDay.size >= CHART_DAYS) break;
    if (!byDay.has(k)) byDay.set(k, []);
    byDay.get(k)!.push(r);
  }
  const shown = [...byDay.values()].flat();
  const maxFt = Math.max(MIN_SCALE_FT, ...shown.map((r) => r.face_ft ?? 0));
  const maxMph = Math.max(MIN_SCALE_MPH, ...shown.map((r) => msToMph(r.wind_speed) ?? 0));

  // The tide, hourly, on one scale for all five days.
  const tideOf = (r: ChartRow) => (timingOnly ? r.tide_norm : r.tide_level_ft);
  const end = shown.length ? Date.parse(shown[shown.length - 1].valid_time) + STEP : 0;
  const tidePts = tideRows
    .map((r) => ({ t: Date.parse(r.valid_time), v: tideOf(r) }))
    .filter((p): p is { t: number; v: number } => p.v !== null && p.v !== undefined && Number.isFinite(p.v) && p.t <= end);
  // The curve and its scale from now on, as before (the hour read back only finds a turn).
  const scalePts = nowMs === undefined ? tidePts : tidePts.filter((p) => p.t >= nowMs);
  const tLo = Math.min(...scalePts.map((p) => p.v));
  const tHi = Math.max(...scalePts.map((p) => p.v));
  const ty = (v: number) => (tHi > tLo ? (v - tLo) / (tHi - tLo) : 0.5);
  const turns = tideTurns(tidePts.map((p) => ({ t: p.t, iso: new Date(p.t).toISOString(), norm: p.v })))
    .filter((tr) => nowMs === undefined || tr.t >= nowMs);
  // The first column's time: a turn from now until then is drawn at the left edge of today.
  const firstStart = sampled.length ? Date.parse(sampled[0].valid_time) : Infinity;

  const days: ChartDay[] = [];
  for (const [key, dayRows] of byDay) {
    const start = Date.parse(dayRows[0].valid_time);
    const span = dayRows.length * STEP;
    const xOf = (t: number) => (t - start) / span;
    const cols = dayRows.map((r, i): ChartCol => {
      const next = dayRows[i + 1] ?? sampled[sampled.indexOf(r) + 1] ?? null;
      const step = scaleFor(r.stars);
      const mph = msToMph(r.wind_speed);
      const q = classifyWind(r.wind_dir, offshoreDeg);
      const face = r.face_ft ?? null;
      return {
        t: Date.parse(r.valid_time),
        label: axisLabel(r.valid_time, tz),
        scale: step.key,
        surf: face === null ? null : Math.max(0, Math.min(1, face / maxFt)),
        surfText: face === null ? '—' : face.toFixed(1),
        wind: mph === null ? null : Math.max(0, Math.min(1, mph / maxMph)),
        windText: mph === null ? '—' : String(Math.round(mph)),
        windKind: windKind(q),
        windDir: r.wind_dir ?? null,
        readout: readoutFor(r, next, { tz, offshoreDeg, windowArcs, facingDeg, timingOnly }),
      };
    });
    days.push({
      key,
      label: fmtDay(dayRows[0].valid_time, tz),
      cols,
      tide: scalePts.filter((p) => p.t >= start - H && p.t <= start + span + H).map((p) => ({ x: xOf(p.t), y: ty(p.v) })),
      turns: turns
        .filter((tr) => (tr.t >= start && tr.t < start + span)
          || (nowMs !== undefined && start === firstStart && tr.t < start))
        .map((tr) => ({
          x: Math.max(0, xOf(tr.t)),
          // tideTurns clamps its level to 0..1 (it is written for tide positions), so the marker
          // sits on the nearest hourly point of the curve instead; a turn before today's first
          // column, drawn at its left edge, sits on the curve at that edge.
          y: ty(tidePts.reduce((m, p) => (Math.abs(p.t - Math.max(tr.t, start)) < Math.abs(m.t - Math.max(tr.t, start)) ? p : m)).v),
          kind: tr.kind,
          text: `${tr.kind === 'high' ? 'H' : 'L'} ${fmtClock(new Date(tr.t).toISOString(), tz)}`,
        })),
    });
  }
  return { days, timingOnly, maxFt, maxMph };
}

export function readoutFor(
  r: ChartRow,
  next: ChartRow | null,
  o: { tz: string; offshoreDeg: number | null; windowArcs: readonly WindowArc[] | null | undefined; facingDeg: number | null | undefined; timingOnly: boolean },
): Readout {
  const { tp, dp } = shownTrain(r, o.windowArcs ?? null, o.facingDeg);
  const mph = msToMph(r.wind_speed);
  const q = windQualityLabel(classifyWind(r.wind_dir, o.offshoreDeg));
  const swell = [dp !== null ? degToCardinal(dp) : null, tp !== null ? `${Math.round(tp)}s` : null].filter(Boolean).join(' ') || '—';
  const wind = mph === null ? '—'
    : [`${Math.round(mph)} mph`, r.wind_dir !== null && r.wind_dir !== undefined ? degToCardinal(r.wind_dir) : null].filter(Boolean).join(' ') + (q ? `, ${q}` : '');
  let tide = '—';
  if (o.timingOnly) {
    tide = timingTrend(r.tide_norm, next?.tide_norm) ?? '—';
  } else if (r.tide_level_ft !== null && r.tide_level_ft !== undefined) {
    const a = r.tide_level_ft;
    const b = next?.tide_level_ft;
    const trend = b === null || b === undefined ? null : b > a + 0.05 ? 'rising' : b < a - 0.05 ? 'falling' : 'slack';
    tide = `${a.toFixed(1)} ft${trend ? `, ${trend}` : ''}`;
  }
  return {
    when: `${fmtDay(r.valid_time, o.tz)}, ${fmtShortTime(r.valid_time, o.tz)}`,
    rating: scaleFor(r.stars).word,
    surf: r.face_ft === null || r.face_ft === undefined ? '—' : `${r.face_ft.toFixed(1)} ft`,
    swell,
    wind,
    tide,
  };
}

/** The readout as one sentence, for the chart's spoken value. */
export function readoutText(r: Readout): string {
  return `${r.when}. ${r.rating}. Surf ${r.surf}. Swell ${r.swell}. Wind ${r.wind}. Tide ${r.tide}.`;
}
