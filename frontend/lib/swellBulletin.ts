/**
 * SWELL BULLETINS: the homepage's "This week's swell" box and the outlook at the top of each
 * region page, worded with FIXED TEMPLATES from the facts pipeline/swell_bulletin.py stores
 * (swell_bulletins, migration 036). No model writes any of it.
 *
 * WHAT THE FACTS ARE. For a scope (a zone such as "Southern California", or a state), each of the
 * next five local days: the best daylight hour across its spots (stars, surf height, the height's
 * basis, morning / afternoon / all day, the shown swell train) and the spots that reach it.
 *
 * HOW A SCOPE IS WORDED (scopeSentence), in this order:
 *   no day with a rated hour   "no rated forecast hours right now."
 *   flat                       best height under 1 ft, or nothing rated above flat:
 *                              "flat or nearly flat through <last day>."
 *   small                      best rating under FAIR (2.5 stars) and best height under 3 ft:
 *                              "small all week; the best is <when> at <spots> (<height>, <rating>)."
 *                              ("small, short-period wind swell all week; ..." when it is also
 *                              wind swell only, below)
 *   poor                       best rating under FAIR, at 3 ft or more (size, but nothing good):
 *                              "nothing rated fair or better this week; the best is <when> ..."
 *                              ("short-period wind swell all week, nothing rated fair or better;
 *                              ..." when it is also wind swell only)
 *   wind swell only            every day's best hour is wind sea, or under 8 s:
 *                              "short-period wind swell only; best <when> at <spots> (...)."
 *   otherwise                  "<long-period ><DIR> swell< builds>, best <when> at <spots> (...)."
 *     long-period: 13 s or more on the best day. builds: the best day's mean height across the
 *     scope's rated spots is a foot or more above the first day's, and the best day is not the
 *     first.
 * The best day is the highest rating, then the biggest height, then the earliest.
 *
 * Heights, ratings and basis marks are the site's own: the height is a segment the page prints
 * with fmtHeightRange and a HeightBasisMark beside it; the rating is tierFromStars' label.
 * Days are named in the scope's time zone at render time ("this morning", "tomorrow afternoon",
 * "all day Friday"), and a day already past is dropped, so a bulletin read hours after its run
 * still speaks of the right days.
 *
 * Import-free apart from the site's own pure helpers, so lib/swellBulletin.test.mts runs on bare
 * Node.
 */
import { tierFromStars } from './ratings.ts';
import { displaySpotName } from './spotName.ts';
import { degToCardinal } from './formatting.ts';
import type { HeightBasis } from './heightBasis.ts';

export type BulletinSpot = { slug: string; name: string; state: string | null };
export type BulletinDay = {
  date: string;                 // YYYY-MM-DD, local to the spots
  stars: number;
  face_ft: number;
  basis: HeightBasis | null;
  part: 'morning' | 'afternoon' | 'all day';
  tp: number | null;
  dp: number | null;
  train: 'swell' | 'wind_sea';
  spots: BulletinSpot[];
  rated_spots: number;
  mean_face_ft: number;
};
export type Bulletin = {
  schema: number;
  key: string;
  label: string;
  time_zone: string;
  generated_at: string;
  horizon_days: number;
  spots: number;
  rated_spots: number;
  days: BulletinDay[];
};

/** A piece of a sentence: words, a height the page prints with its basis mark, or a spot link. */
export type Seg =
  | { t: 'text'; text: string }
  | { t: 'height'; ft: number; basis: HeightBasis | null }
  | { t: 'spot'; slug: string; name: string };

export const FLAT_FT = 1;
export const SMALL_BELOW_STARS = 2.5;
export const SMALL_FT = 3;
export const WIND_SWELL_TP = 8;
export const LONG_PERIOD_TP = 13;
export const BUILDS_FT = 1;
export const HOMEPAGE_MIN = 3;
export const HOMEPAGE_MAX = 5;

const text = (s: string): Seg => ({ t: 'text', text: s });

/** YYYY-MM-DD of *ms* in *tz*. */
export function localDate(ms: number, tz: string): string {
  const p = new Intl.DateTimeFormat('en-CA', { timeZone: tz, year: 'numeric', month: '2-digit', day: '2-digit' })
    .formatToParts(new Date(ms));
  const get = (k: string) => p.find((x) => x.type === k)?.value ?? '';
  return `${get('year')}-${get('month')}-${get('day')}`;
}

export function addDays(date: string, n: number): string {
  const d = new Date(`${date}T12:00:00Z`);
  d.setUTCDate(d.getUTCDate() + n);
  return d.toISOString().slice(0, 10);
}

export function weekday(date: string, style: 'long' | 'short'): string {
  return new Intl.DateTimeFormat('en-US', { weekday: style, timeZone: 'UTC' }).format(new Date(`${date}T12:00:00Z`));
}

/** "this morning", "tomorrow afternoon", "all day Friday", ... */
export function whenPhrase(date: string, part: BulletinDay['part'], today: string): string {
  const name = date === today ? 'today' : date === addDays(today, 1) ? 'tomorrow' : weekday(date, 'long');
  if (part === 'all day') return `all day ${name}`;
  if (name === 'today') return `this ${part}`;
  return `${name} ${part}`;
}

/** "Today", "Tomorrow", or the short weekday, for the region page's day strip. */
export function dayLabel(date: string, today: string): string {
  if (date === today) return 'Today';
  if (date === addDays(today, 1)) return 'Tomorrow';
  return weekday(date, 'short');
}

/** "Good", "Fair to good", ...: the site's rating label in sentence case. */
export function ratingWords(stars: number): string {
  const l = tierFromStars(stars).label.toLowerCase();
  return l.charAt(0).toUpperCase() + l.slice(1);
}

export const DAY_TO = 18;   // lib/seoMeta.ts DAY_TO; pipeline/swell_bulletin.py

function localHour(ms: number, tz: string): number {
  return Number(new Intl.DateTimeFormat('en-US', { timeZone: tz, hour: '2-digit', hourCycle: 'h23' }).format(new Date(ms)));
}

/** The first of the five days: today until 18:00 local, then tomorrow (the pipeline's rule). */
export function firstDay(nowMs: number, tz: string): string {
  const today = localDate(nowMs, tz);
  return localHour(nowMs, tz) >= DAY_TO ? addDays(today, 1) : today;
}

/** The days still ahead in the scope's own zone, at most horizon_days of them. */
export function upcomingDays(b: Bulletin, nowMs: number): BulletinDay[] {
  const first = firstDay(nowMs, b.time_zone);
  return b.days.filter((d) => d.date >= first).slice(0, b.horizon_days || 5);
}

export function bestDay(days: readonly BulletinDay[]): BulletinDay | null {
  let best: BulletinDay | null = null;
  for (const d of days) {
    if (!best || d.stars > best.stars || (d.stars === best.stars && d.face_ft > best.face_ft)) best = d;
  }
  return best;
}

/** The postal abbreviations of the roster's states and territories. A state not listed is
 *  written out in full rather than guessed. */
export const STATE_ABBR: Readonly<Record<string, string>> = {
  California: 'CA', Delaware: 'DE', Florida: 'FL', Georgia: 'GA', Hawaii: 'HI', Maine: 'ME',
  Maryland: 'MD', Massachusetts: 'MA', 'New Hampshire': 'NH', 'New Jersey': 'NJ', 'New York': 'NY',
  'North Carolina': 'NC', Oregon: 'OR', 'Puerto Rico': 'PR', 'Rhode Island': 'RI',
  'South Carolina': 'SC', Texas: 'TX', Virginia: 'VA', Washington: 'WA',
};

/** The spots, "A and B". When they are in different states each name carries its state's
 *  abbreviation ("Lincoln City Beach, OR and Point Arena, CA"), so a zone spanning states says
 *  where each one is. */
function spotSegs(spots: readonly BulletinSpot[]): Seg[] {
  const states = new Set(spots.map((s) => s.state ?? ''));
  const tagged = states.size > 1;
  const segs: Seg[] = [];
  spots.forEach((s, i) => {
    if (i > 0) segs.push(text(' and '));
    const name = displaySpotName(s.name, s.state);
    const tag = tagged && s.state ? `, ${STATE_ABBR[s.state] ?? s.state}` : '';
    segs.push({ t: 'spot', slug: s.slug, name: `${name}${tag}` });
  });
  return segs;
}

function isWindSwell(d: BulletinDay): boolean {
  return d.train === 'wind_sea' || (d.tp !== null && d.tp < WIND_SWELL_TP);
}

export type Kind = 'none' | 'flat' | 'small' | 'poor' | 'wind' | 'swell';

/** Which template a scope gets (the order in this file's header). */
export function bulletinKind(days: readonly BulletinDay[]): Kind {
  const best = bestDay(days);
  if (!best) return 'none';
  if (best.face_ft < FLAT_FT || best.stars <= 0) return 'flat';
  if (best.stars < SMALL_BELOW_STARS) return best.face_ft < SMALL_FT ? 'small' : 'poor';
  if (days.every(isWindSwell)) return 'wind';
  return 'swell';
}

/**
 * The scope's sentence, without its label ("NW swell builds, best ..."), first letter capitalised.
 * Null only when nothing is ahead at all (no days left in the payload).
 */
export function scopeSentence(b: Bulletin, nowMs: number): Seg[] {
  const days = upcomingDays(b, nowMs);
  const today = localDate(nowMs, b.time_zone);
  const best = bestDay(days);
  const kind = bulletinKind(days);
  if (kind === 'none' || !best) return [text('No rated forecast hours right now.')];
  if (kind === 'flat') {
    const last = days[days.length - 1].date;
    const through = last === today ? 'today' : last === addDays(today, 1) ? 'tomorrow' : weekday(last, 'long');
    return [text(`Flat or nearly flat through ${through}.`)];
  }
  const when = whenPhrase(best.date, best.part, today);
  const tail: Seg[] = [
    text(` ${when} at `), ...spotSegs(best.spots), text(' ('),
    { t: 'height', ft: best.face_ft, basis: best.basis }, text(`, ${ratingWords(best.stars)}).`),
  ];
  if (kind === 'small') {
    const lead = days.every(isWindSwell) ? 'Small, short-period wind swell all week; the best is' : 'Small all week; the best is';
    return [text(lead), ...tail];
  }
  if (kind === 'poor') {
    const lead = days.every(isWindSwell)
      ? 'Short-period wind swell all week, nothing rated fair or better; the best is'
      : 'Nothing rated fair or better this week; the best is';
    return [text(lead), ...tail];
  }
  if (kind === 'wind') return [text('Short-period wind swell only; best'), ...tail];
  const dir = best.dp === null ? '' : `${degToCardinal(best.dp)} `;
  const long = best.tp !== null && best.tp >= LONG_PERIOD_TP ? 'long-period ' : '';
  const builds = best.date !== days[0].date && best.mean_face_ft - days[0].mean_face_ft >= BUILDS_FT;
  const lead = `${long}${dir}swell${builds ? ' builds' : ''}, best`;
  return [text(lead.charAt(0).toUpperCase() + lead.slice(1)), ...tail];
}

/** The homepage lines: "<Zone>: <sentence>", best zones first (rating, then height). At least
 *  HOMEPAGE_MIN zones with data, up to HOMEPAGE_MAX while they are FAIR or better. When even the
 *  best zone is below FAIR, one "quiet week" line leads, naming where the best of it is; when the
 *  best zone is flat, one "flat everywhere" line is all. */
export function homepageLines(zones: readonly Bulletin[], nowMs: number): Seg[][] {
  const ranked = rankedZones(zones, nowMs);
  if (ranked.length === 0) return [[text('No rated forecast hours anywhere right now. Check back after the next forecast run.')]];
  const line = (z: { b: Bulletin }) => [text(`${z.b.label}: `), ...lowerFirst(scopeSentence(z.b, nowMs))];
  const top = ranked[0];
  if (bulletinKind(upcomingDays(top.b, nowMs)) === 'flat') {
    const days = upcomingDays(top.b, nowMs);
    const today = localDate(nowMs, top.b.time_zone);
    const last = days[days.length - 1].date;
    return [[text(`Flat or nearly flat everywhere through ${last === addDays(today, 1) ? 'tomorrow' : weekday(last, 'long')}.`)]];
  }
  if (top.best.stars < SMALL_BELOW_STARS) {
    const today = localDate(nowMs, top.b.time_zone);
    return [
      [text('A quiet week: nothing rated fair or better anywhere. The best of it is '),
        ...spotSegs(top.best.spots.slice(0, 1)), text(` (${top.b.label}) ${whenPhrase(top.best.date, top.best.part, today)} (`),
        { t: 'height', ft: top.best.face_ft, basis: top.best.basis }, text(`, ${ratingWords(top.best.stars)}).`)],
      ...ranked.slice(1, HOMEPAGE_MIN).map(line),
    ];
  }
  const n = Math.max(HOMEPAGE_MIN, Math.min(HOMEPAGE_MAX, ranked.filter((z) => z.best.stars >= SMALL_BELOW_STARS).length));
  return ranked.slice(0, n).map(line);
}

function lowerFirst(segs: Seg[]): Seg[] {
  const [first, ...rest] = segs;
  if (!first || first.t !== 'text') return segs;
  // Keep a direction ("NW swell", "SSE swell") capitalised; lower only an ordinary first word.
  const w = first.text.split(' ')[0];
  if (w === w.toUpperCase()) return segs;
  return [text(first.text.charAt(0).toLowerCase() + first.text.slice(1)), ...rest];
}

export type StripDay = { label: string; ft: number; basis: HeightBasis | null; rating: string; stars: number };

/** The region page's day-by-day strip: each upcoming day's best height and rating. */
export function dayStrip(b: Bulletin, nowMs: number): StripDay[] {
  const today = localDate(nowMs, b.time_zone);
  return upcomingDays(b, nowMs).map((d) => ({
    label: dayLabel(d.date, today), ft: d.face_ft, basis: d.basis, rating: ratingWords(d.stars), stars: d.stars,
  }));
}

/** The zones with a rated day ahead, best first: rating, then height, then name. */
export function rankedZones(zones: readonly Bulletin[], nowMs: number): { b: Bulletin; best: BulletinDay }[] {
  return zones
    .map((b) => ({ b, best: bestDay(upcomingDays(b, nowMs)) }))
    .filter((z): z is { b: Bulletin; best: BulletinDay } => z.best !== null)
    .sort((x, y) => y.best.stars - x.best.stars || y.best.face_ft - x.best.face_ft || x.b.label.localeCompare(y.b.label));
}

/**
 * The homepage's "The week ahead" row and its best-swell card: the same facts and the same
 * template choice as scopeSentence, in two short sentences, with the rating left to the row's
 * coloured chip (which always carries the rating's word):
 *   none    "No rated forecast hours right now."
 *   flat    "Flat or nearly flat through <day>."
 *   small   "Small all week. Best <when> at <spots>, <height>."
 *           ("Small, short-period wind swell all week. Best ...")
 *   poor    "Nothing rated fair or better this week. Best ..."
 *           ("Short-period wind swell all week. Best ...")
 *   wind    "Short-period wind swell only. Best ..."
 *   swell   "<Long-period ><DIR> swell< builds>. Best <when> at <spots>, <height>."
 */
export function compactSentence(b: Bulletin, nowMs: number): Seg[] {
  const days = upcomingDays(b, nowMs);
  const today = localDate(nowMs, b.time_zone);
  const best = bestDay(days);
  const kind = bulletinKind(days);
  if (kind === 'none' || !best) return [text('No rated forecast hours right now.')];
  if (kind === 'flat') {
    const last = days[days.length - 1].date;
    const through = last === today ? 'today' : last === addDays(today, 1) ? 'tomorrow' : weekday(last, 'long');
    return [text(`Flat or nearly flat through ${through}.`)];
  }
  const tail: Seg[] = [
    text(` Best ${whenPhrase(best.date, best.part, today)} at `), ...spotSegs(best.spots), text(', '),
    { t: 'height', ft: best.face_ft, basis: best.basis }, text('.'),
  ];
  const windAll = days.every(isWindSwell);
  if (kind === 'small') return [text(windAll ? 'Small, short-period wind swell all week.' : 'Small all week.'), ...tail];
  if (kind === 'poor') return [text(windAll ? 'Short-period wind swell all week.' : 'Nothing rated fair or better this week.'), ...tail];
  if (kind === 'wind') return [text('Short-period wind swell only.'), ...tail];
  const dir = best.dp === null ? '' : `${degToCardinal(best.dp)} `;
  const long = best.tp !== null && best.tp >= LONG_PERIOD_TP ? 'long-period ' : '';
  const builds = best.date !== days[0].date && best.mean_face_ft - days[0].mean_face_ft >= BUILDS_FT;
  const lead = `${long}${dir}swell${builds ? ' builds' : ''}.`;
  return [text(lead.charAt(0).toUpperCase() + lead.slice(1)), ...tail];
}

/** The best-swell card's strip: each upcoming day's best, labelled "Today" or "Thu". */
export function zoneStrip(b: Bulletin, nowMs: number): { date: string; label: string; stars: number; ft: number; basis: HeightBasis | null }[] {
  const today = localDate(nowMs, b.time_zone);
  return upcomingDays(b, nowMs).map((d) => ({
    date: d.date, label: d.date === today ? 'Today' : weekday(d.date, 'short'), stars: d.stars, ft: d.face_ft, basis: d.basis,
  }));
}
