/**
 * THE HOMEPAGE'S WEEK STRIPS AND THE HEADLINE ABOVE THEM.
 *
 * WHERE THE DAYS COME FROM. pipeline/swell_bulletin.py stores, in each state's swell_bulletins
 * row, every spot's best daylight hour on each of the next six local days ([date, stars, face_ft,
 * basis]: rating first, then height, 06:00 to 18:00). app/spot-days.json serves them as one
 * cached file, read by a returning visitor's browser for their saved spots. No forecast rows are
 * read for this, and no table was added.
 *
 * A STRIP is five days from the first day still ahead in the spot's state's time zone (today until
 * 18:00, then tomorrow: lib/swellBulletin.ts firstDay, the pipeline's rule). A day the pipeline
 * had no rated hour for is an empty cell ("No data"), never a guess.
 *
 * THE HEADLINE is fixed wording from the strips of the spots shown (at most three), never written
 * by a model:
 *   no rated day at all       "No forecast for your spots yet."
 *   size                      the biggest best-hour height across the days:
 *                               under 1 ft or nothing above flat  "Flat or nearly flat all week."
 *                               under 3 ft                        "Small all week."
 *                               the biggest day is not the first, a foot or more above it
 *                                                                 "Building to <day>"
 *                               the first is the biggest, the last a foot or more below
 *                                                                 "Easing through the week."
 *                               otherwise                         "Steady all week."
 *   the pick                  the best day: highest rating, then height, then earliest, across
 *                             the spots:
 *                               below FAIR   "<Day> is the pick, but it's still <rating>."
 *                               otherwise    "<Day> is the pick, and it's <rating>."
 *                             After "Building to <day>" whose day is the pick, one sentence:
 *                               "Building to Saturday, and it's good." / "..., but it's still poor."
 * Days are "Today", "Tomorrow" or the weekday ("Saturday"), in the first spot's time zone.
 *
 * Import-free apart from the site's own pure helpers, so lib/spotWeek.test.mts runs on bare Node.
 */
import { heightBasis, type HeightBasis, type HeightBasisRow } from './heightBasis.ts';
import { tierFromStars } from './ratings.ts';
import { DAY_TO, addDays, firstDay, localDate, weekday } from './swellBulletin.ts';

export const STRIP_LEN = 5;
export const FLAT_FT = 1;
export const SMALL_FT = 3;
export const SHIFT_FT = 1;
export const FAIR_STARS = 2.5;

/** One day as the pipeline stores it: [date, stars, face_ft, basis]. */
export type SpotDayTuple = [string, number, number, HeightBasis | null];

/** /spot-days.json: each state's time zone, and each spot's days by slug. */
export type SpotDaysFile = {
  generated_at: string | null;
  tz: Record<string, string>;
  days: Record<string, SpotDayTuple[]>;
};

export type StripCell = {
  date: string;
  /** "Today", or the short weekday: "Thu". */
  label: string;
  /** Null when the pipeline had no rated hour that day. */
  stars: number | null;
  ft: number | null;
  basis: HeightBasis | null;
};

/** "Today", "Tomorrow", or the weekday, for the headline. */
export function dayName(date: string, today: string): string {
  if (date === today) return 'Today';
  if (date === addDays(today, 1)) return 'Tomorrow';
  return weekday(date, 'long');
}

/** "Today", or the short weekday, for a strip's column. */
export function columnLabel(date: string, today: string): string {
  return date === today ? 'Today' : weekday(date, 'short');
}

/** The spot's five days from the first still ahead in *tz*. */
export function weekStrip(days: readonly SpotDayTuple[] | undefined, nowMs: number, tz: string): StripCell[] {
  const first = firstDay(nowMs, tz);
  const today = localDate(nowMs, tz);
  const byDate = new Map((days ?? []).map((d) => [d[0], d] as const));
  return Array.from({ length: STRIP_LEN }, (_, i) => {
    const date = addDays(first, i);
    const d = byDate.get(date);
    return { date, label: columnLabel(date, today), stars: d ? d[1] : null, ft: d ? d[2] : null, basis: d ? d[3] : null };
  });
}

type Best = { i: number; stars: number; ft: number };

/** The headline over the visitor's strips (this file's header). *today* is the first spot's. */
export function weekHeadline(strips: readonly (readonly StripCell[])[], today: string): string {
  const cols = Array.from({ length: STRIP_LEN }, (_, i) => strips.map((s) => s[i]).filter((c) => c && c.stars !== null && c.ft !== null));
  const perDay: (Best | null)[] = cols.map((cells, i) => {
    let best: Best | null = null;
    for (const c of cells) {
      const b = { i, stars: c.stars as number, ft: c.ft as number };
      if (!best || b.stars > best.stars || (b.stars === best.stars && b.ft > best.ft)) best = b;
    }
    return best;
  });
  const days = perDay.filter((d): d is Best => d !== null);
  if (days.length === 0) return 'No forecast for your spots yet.';
  // The biggest height each day (any rating), for the size words.
  const tallest = cols.map((cells) => (cells.length ? Math.max(...cells.map((c) => c.ft as number)) : null));
  const sized = tallest.map((ft, i) => ({ ft, i })).filter((x): x is { ft: number; i: number } => x.ft !== null);
  const peak = sized.reduce((a, b) => (b.ft > a.ft ? b : a));
  const firstFt = sized[0];
  const lastFt = sized[sized.length - 1];
  let pick = days[0];
  for (const d of days) if (d.stars > pick.stars || (d.stars === pick.stars && d.ft > pick.ft)) pick = d;

  if (peak.ft < FLAT_FT || pick.stars <= 0) return 'Flat or nearly flat all week.';
  const dateOf = (i: number) => strips.find((s) => s[i])?.[i]?.date ?? today;
  const name = (i: number) => dayName(dateOf(i), today);
  const rating = ratingWord(pick.stars);
  const tail = pick.stars < FAIR_STARS ? `but it's still ${rating}` : `and it's ${rating}`;
  const pickSentence = `${name(pick.i)} is the pick, ${tail}.`;

  if (peak.ft < SMALL_FT) return `Small all week. ${pickSentence}`;
  if (peak.i !== firstFt.i && peak.ft - firstFt.ft >= SHIFT_FT) {
    if (peak.i === pick.i) return `Building to ${name(peak.i)}, ${tail}.`;
    return `Building to ${name(peak.i)}. ${pickSentence}`;
  }
  if (peak.i === firstFt.i && peak.ft - lastFt.ft >= SHIFT_FT) return `Easing through the week. ${pickSentence}`;
  return `Steady all week. ${pickSentence}`;
}

/** The rating's word in lower case, as the headline says it: "poor to fair" (lib/ratings.ts). */
function ratingWord(stars: number): string {
  return tierFromStars(stars).label.toLowerCase();
}

/** "Your spots, New Jersey" when every spot shown is in one state, else "Your spots". */
export function spotsLabel(states: readonly (string | null | undefined)[]): string {
  const set = new Set(states.filter(Boolean));
  return set.size === 1 ? `Your spots, ${[...set][0]}` : 'Your spots';
}

/** Daylight, as the pipeline and the spot titles count it: 06:00 to 18:00 local, both included. */
export const DAY_FROM = 6;

function localParts(ms: number, tz: string): { date: string; hour: number } {
  const p = new Intl.DateTimeFormat('en-CA', { timeZone: tz, year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', hourCycle: 'h23' })
    .formatToParts(new Date(ms));
  const get = (k: string) => p.find((x) => x.type === k)?.value ?? '';
  return { date: `${get('year')}-${get('month')}-${get('day')}`, hour: Number(get('hour')) };
}

/**
 * A spot page's own days, from the hourly rows it already has: for each of the next STRIP_LEN
 * local days, the best daylight hour still ahead (rating, then height), exactly as
 * pipeline/swell_bulletin.py spot_days picks it for the homepage strips, so a spot reads the same
 * on its page and on the homepage. Hours already past, outside 06:00-18:00, or with no rating or
 * height are skipped.
 */
export function daysFromRows(
  rows: readonly (HeightBasisRow & { valid_time: string; stars?: number | null })[],
  nowMs: number,
  tz: string,
): SpotDayTuple[] {
  const first = firstDay(nowMs, tz);
  const last = addDays(first, STRIP_LEN - 1);
  const fromHour = Math.floor(nowMs / 3_600_000) * 3_600_000;
  const best = new Map<string, { stars: number; ft: number; basis: HeightBasis | null }>();
  for (const r of rows) {
    const t = Date.parse(r.valid_time);
    const stars = r.stars;
    const ft = r.face_ft;
    if (!Number.isFinite(t) || t < fromHour || stars === null || stars === undefined || ft === null || ft === undefined) continue;
    const { date, hour } = localParts(t, tz);
    if (date < first || date > last || hour < DAY_FROM || hour > DAY_TO) continue;
    const cur = best.get(date);
    if (!cur || stars > cur.stars || (stars === cur.stars && ft > cur.ft)) best.set(date, { stars, ft, basis: heightBasis(r) });
  }
  return [...best].sort((a, b) => a[0].localeCompare(b[0])).map(([d, v]) => [d, v.stars, v.ft, v.basis]);
}
