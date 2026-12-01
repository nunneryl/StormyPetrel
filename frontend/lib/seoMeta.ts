/**
 * SEARCH TITLES AND DESCRIPTIONS for spot and region pages, built from the page's own forecast.
 *
 * WHY. Search Console (6 months to 2026-11-29) showed spot pages with thousands of impressions and
 * almost no clicks: the title was "<Spot> Surf Forecast — Wave Height, Swell & Wind | Stormy
 * Petrel", about 85 characters, cut off in results and saying nothing about today. Searchers type
 * "<spot> surf report"; the title now leads with that and today's size.
 *
 * THE RULES.
 *  - Title: the first of these that fits in TITLE_MAX characters:
 *      "<Spot> Surf Report Today: <range> · <N>-Day Forecast | Stormy Petrel"
 *      "<Spot> Surf Report Today: <range> · <N>-Day Forecast"
 *      "<Spot> Surf Report Today: <range> | Stormy Petrel"
 *      "<Spot> Surf Report Today: <range>"
 *    and with no rated daylight hour today, the same ladder without the range
 *    ("<Spot> Surf Report & <N>-Day Forecast | Stormy Petrel" ...). The last rung is used even if
 *    it is long: a title is never cut mid-name.
 *  - <range> is TODAY's daylight surf height (DAY_FROM to DAY_TO local, the spot's own zone) on
 *    the page's height ladder (lib/formatting HEIGHT_STEPS_FT), so the title and the page agree:
 *    one step ("3-4 ft"), or the lowest step's bottom to the highest step's top ("4-6 ft").
 *  - Description: today's range, the day's best rating and the swell at that hour; never "now"
 *    (Google can show a cached description for days) and no cadence claim (lib/updateCadence).
 *  - The forecast length comes from CLAIMED_FORECAST_LABEL (lib/forecastClaim), never a literal.
 */
import { HEIGHT_STEPS_FT, degToCardinal } from './formatting.ts';
import { CLAIMED_FORECAST_DAYS, CLAIMED_FORECAST_LABEL } from './forecastClaim.ts';
import { tierFromStars } from './ratings.ts';
import { dayKey, localHour } from './spotTime.ts';

export const TITLE_MAX = 60;
export const BRAND = 'Stormy Petrel';
/** Daylight, local: 6am through the 6pm hour. */
export const DAY_FROM = 6;
export const DAY_TO = 18;

const FORECAST = `${CLAIMED_FORECAST_DAYS}-Day Forecast`;

export type MetaRow = {
  valid_time: string;
  face_ft?: number | null;
  stars?: number | null;
  tp?: number | null;
  dp?: number | null;
  swell_tp?: number | null;
  swell_dp?: number | null;
};

export type Today = {
  range: string;         // "4-6 ft"
  stars: number;         // the best rating in today's daylight hours
  tier: string;          // "fair"
  periodS: number | null;
  dir: string | null;    // "WNW"
};

/** The height ladder step a face height falls in, as [low, high] feet (boundary goes up). */
export function stepOf(ft: number): [number, number] {
  const s = HEIGHT_STEPS_FT;
  if (ft < s[0]) return [0, s[0]];
  const top = s[s.length - 1];
  if (ft >= top) {
    const lo = top + 5 * Math.floor((ft - top) / 5);
    return [lo, lo + 5];
  }
  let i = 0;
  while (ft >= s[i + 1]) i++;
  return [s[i], s[i + 1]];
}

/** The range string for a day's lowest and highest face heights. */
export function dayRange(minFt: number, maxFt: number): string {
  const [lo] = stepOf(minFt);
  const [, hi] = stepOf(maxFt);
  if (hi <= HEIGHT_STEPS_FT[0]) return `under ${HEIGHT_STEPS_FT[0]} ft`;
  if (lo === 0) return `up to ${hi} ft`;
  return `${lo}-${hi} ft`;
}

/** Today's daylight summary for a spot, or null when no daylight hour today has a height. */
export function todaySummary(rows: readonly MetaRow[], tz: string, nowMs: number): Today | null {
  const today = dayKey(new Date(nowMs).toISOString(), tz);
  const day = rows.filter((r) => {
    if (r.face_ft === null || r.face_ft === undefined || !Number.isFinite(r.face_ft)) return false;
    if (dayKey(r.valid_time, tz) !== today) return false;
    const h = localHour(r.valid_time, tz);
    return h >= DAY_FROM && h <= DAY_TO;
  });
  if (day.length === 0) return null;
  const faces = day.map((r) => r.face_ft as number);
  const rated = day.filter((r) => r.stars !== null && r.stars !== undefined && Number.isFinite(r.stars));
  if (rated.length === 0) return null;
  const best = rated.reduce((a, b) => ((b.stars as number) > (a.stars as number) ? b : a));
  const stars = best.stars as number;
  const tp = best.swell_tp ?? best.tp ?? null;
  const dp = best.swell_dp ?? best.dp ?? null;
  return {
    range: dayRange(Math.min(...faces), Math.max(...faces)),
    stars,
    tier: tierFromStars(stars).label.toLowerCase(),
    periodS: tp === null ? null : Math.round(tp),
    dir: dp === null ? null : degToCardinal(dp),
  };
}

function firstFitting(candidates: string[]): string {
  return candidates.find((c) => c.length <= TITLE_MAX) ?? candidates[candidates.length - 1];
}

export function spotTitle(name: string, today: Pick<Today, 'range'> | null): string {
  if (!today) {
    return firstFitting([
      `${name} Surf Report & ${FORECAST} | ${BRAND}`,
      `${name} Surf Report & ${FORECAST}`,
      `${name} Surf Report & Forecast`,
      `${name} Surf Report`,
    ]);
  }
  const head = `${name} Surf Report Today: ${today.range}`;
  return firstFitting([
    `${head} · ${FORECAST} | ${BRAND}`,
    `${head} · ${FORECAST}`,
    `${head} | ${BRAND}`,
    head,
  ]);
}

const TAIL = `Free hour-by-hour ${CLAIMED_FORECAST_LABEL} surf forecast.`;

export function spotDescription(name: string, state: string | null | undefined, today: Today | null): string {
  const where = state ? `${name}, ${state}` : name;
  if (!today) {
    return `${where}: ${TAIL.replace(/\.$/, '')} with wave height, swell, wind and tide, from NOAA's wave models.`;
  }
  const rating = today.stars <= 0 ? 'flat' : `${today.tier} (${fmtStars(today.stars)}/5) at best`;
  const swell = today.periodS !== null && today.dir
    ? ` ${today.periodS}s ${today.dir} swell.`
    : '';
  return `${where} surf today: ${today.range}, ${rating}.${swell} ${TAIL} Wind, tide and buoys.`;
}

function fmtStars(s: number): string {
  return Number.isInteger(s) ? String(s) : s.toFixed(1);
}

export function regionTitle(stateLabel: string): string {
  return firstFitting([
    `${stateLabel} Surf Report & ${FORECAST} | ${BRAND}`,
    `${stateLabel} Surf Report & ${FORECAST}`,
    `${stateLabel} Surf Report`,
  ]);
}

export function regionDescription(stateLabel: string, spotCount: number): string {
  const spots = spotCount > 0 ? `${spotCount} spots` : 'every spot';
  return `${stateLabel} surf report: ${TAIL.replace(/^Free /, 'free ').replace(/\.$/, '')}s for ${spots}, with wave height, swell, wind, tide and live buoys.`;
}
