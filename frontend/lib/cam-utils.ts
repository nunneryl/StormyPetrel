import { fmtClock } from './spotTime.ts';
import { kmBetween } from './buoyDisplay.ts';

// Pure types + helpers shared between server queries and client UI.
// Deliberately does NOT import the Supabase client — keeping this
// file Supabase-free is what lets <CamsBrowser> and other client
// components depend on it without dragging the server SDK (and its
// missing-env throw) into the browser bundle.

export type CamProvider =
  | 'youtube'
  | 'surfchex'
  | 'explore'
  | 'hdontap'
  | 'nysea'
  | 'webcam';
export type CamStatus = 'active' | 'offline' | 'pending';
export type CamDisplayMode = 'embed' | 'link';
/** The daily cam check's last result (migration 037, pipeline/check_cam_links.py). */
export type CamCheckState = 'ok' | 'unknown' | 'failed';

export type Cam = {
  id: number;
  spot_slug: string | null;
  cam_name: string;
  provider: CamProvider;
  channel_id: string | null;
  iframe_url: string | null;
  resolved_video_id: string | null;
  embed_url: string | null;
  attribution: string | null;
  attribution_url: string | null;
  display_mode: CamDisplayMode;
  status: CamStatus;
  last_resolved_at: string | null;
  last_checked_at: string | null;
  /** The daily check's last result; null until the cam is first checked. */
  check_state: CamCheckState | null;
  check_detail: string | null;
  /** Hard failures since the last ok check ("unknown" checks neither add nor reset). */
  fail_streak: number;
  failing_since: string | null;
  last_ok_at: string | null;
  /** fail_streak >= 2, computed by the database: the cam is offline right now. */
  is_down: boolean | null;
};

/** What /cams sends to the browser for each cam: only the fields its cards and search read (the
 *  name, the provider badge, the owner credit and link, the offline flag). The full row carried the
 *  daily check's columns and the embed fields too, about a third of the page. */
export type CamCardFields = Pick<Cam, 'id' | 'cam_name' | 'provider' | 'iframe_url' | 'attribution' | 'attribution_url' | 'is_down'>;

/** A cam row cut down to CamCardFields. */
export function camCardFields(c: Cam): CamCardFields {
  return {
    id: c.id,
    cam_name: c.cam_name,
    provider: c.provider,
    iframe_url: c.iframe_url,
    attribution: c.attribution,
    attribution_url: c.attribution_url,
    is_down: c.is_down,
  };
}

export const CAM_SELECT =
  'id, spot_slug, cam_name, provider, channel_id, iframe_url, resolved_video_id, embed_url, attribution, attribution_url, display_mode, status, last_resolved_at, last_checked_at, check_state, check_detail, fail_streak, failing_since, last_ok_at, is_down';

/** The columns as they were before migration 037 added the daily check's. */
export const CAM_SELECT_BEFORE_037 = CAM_SELECT.replace(
  ', check_state, check_detail, fail_streak, failing_since, last_ok_at, is_down', '');

type Read<T> = { data: T[] | null; error: { code?: string; message?: string } | null };

/** Run a cams read with CAM_SELECT, and if the database has no such column yet (migration 037 not
 *  run: PostgreSQL 42703), again with the columns from before it. The cams then show as they did,
 *  none offline, instead of vanishing from every page. */
export async function readCams<T>(run: (columns: string) => PromiseLike<Read<T>>): Promise<Read<T>> {
  const first = await run(CAM_SELECT);
  const e = first.error;
  if (e && (e.code === '42703' || /column .* does not exist/i.test(e.message ?? ''))) {
    return run(CAM_SELECT_BEFORE_037);
  }
  return first;
}

const PROVIDER_LABEL: Record<CamProvider, string> = {
  youtube:  'YouTube',
  surfchex: 'SurfChex',
  explore:  'Explore.org',
  hdontap:  'HDOnTap',
  nysea:    'Skudin Surf',
  webcam:   'Live Cam',
};
export function providerLabel(p: CamProvider): string {
  return PROVIDER_LABEL[p] ?? p;
}

/** External URL to point a "Watch live on X" link at. For surfchex
 *  the iframe_url IS the cam's first-party page (better target than
 *  the generic surfchex.com root in attribution_url); everyone else
 *  uses attribution_url directly. */
export function camWatchUrl(cam: Pick<Cam, 'provider' | 'iframe_url' | 'attribution_url'>): string | null {
  if (cam.provider === 'surfchex' && cam.iframe_url) return cam.iframe_url;
  return cam.attribution_url ?? cam.iframe_url ?? null;
}

/**
 * Is this cam down? Two or more hard failures (404/410, DNS, a refused connection, an ended YouTube
 * stream) since its last ok check: cams.is_down, which the database computes. A bot block, a
 * rate limit or a reset connection is "unknown" and never makes a cam down. A down cam is never hidden: the spot page
 * shows it as "Offline right now".
 */
export function isCamDown(cam: Pick<Cam, 'is_down'>): boolean {
  return cam.is_down === true;
}

/** Live now: the cam's last check was a clean ok. /cams counts these ("Y live now"). */
export function isCamLiveNow(cam: Cam): boolean {
  return cam.check_state === 'ok' && !isCamDown(cam);
}

/** "X cams, Y live now" for /cams. */
export function camCounts(cams: Cam[]): { total: number; liveNow: number } {
  return { total: cams.length, liveNow: cams.filter(isCamLiveNow).length };
}

/** "Dec 7": the day at *iso* in *tz*. */
function monthDay(iso: string, tz: string): string {
  return new Intl.DateTimeFormat('en-US', { month: 'short', day: 'numeric', timeZone: tz }).format(new Date(iso));
}

/** The line under "Offline right now": "Last seen working Dec 7", or, for a cam no check has
 *  found working, "Not seen working since Dec 9" (its first failure). Dates on the spot's clock. */
export function lastSeenLabel(cam: Cam, tz: string): string {
  if (cam.last_ok_at) return `Last seen working ${monthDay(cam.last_ok_at, tz)}`;
  if (cam.failing_since) return `Not seen working since ${monthDay(cam.failing_since, tz)}`;
  return 'Not seen working yet';
}

export type WorkingCamSpot = { slug: string; name: string; lat: number; lng: number };

/** The *n* spots nearest *here* that have a working cam (their last check was a clean ok), with
 *  their distance in km. *here* itself is never one of them. */
export function nearestWorkingCamSpots(
  here: { slug: string; lat: number | null; lng: number | null },
  spots: WorkingCamSpot[],
  n = 2,
): (WorkingCamSpot & { km: number })[] {
  if (here.lat === null || here.lng === null) return [];
  const { lat, lng } = here;
  return spots
    .filter((s) => s.slug !== here.slug)
    .map((s) => ({ ...s, km: kmBetween(lat, lng, s.lat, s.lng) }))
    .sort((a, b) => a.km - b.km || a.name.localeCompare(b.name))
    .slice(0, n);
}

/** Who runs the cam, for the credit line: the seed's attribution, else the provider label. */
export function camOwner(cam: Pick<Cam, 'attribution' | 'provider'>): string {
  return cam.attribution?.trim() || providerLabel(cam.provider);
}

/** The credit every cam carries, e.g. "Live cam from Playa Bowls". */
export function camCredit(cam: Pick<Cam, 'attribution' | 'provider'>): string {
  return `Live cam from ${camOwner(cam)}`;
}

export const REGION_OTHER = 'Other';

/** /cams's sections: rows grouped by region (the state, as /region/<slug>), regions A–Z with
 *  the spots A–Z inside each; rows with no state last, under "Other". */
export function groupByRegion<T>(
  rows: T[],
  stateOf: (r: T) => string | null,
  nameOf: (r: T) => string,
): { state: string; rows: T[] }[] {
  const groups = new Map<string, T[]>();
  for (const r of rows) {
    const st = stateOf(r) ?? REGION_OTHER;
    groups.set(st, [...(groups.get(st) ?? []), r]);
  }
  return [...groups.entries()]
    .sort((a, b) => (a[0] === REGION_OTHER ? 1 : b[0] === REGION_OTHER ? -1 : a[0].localeCompare(b[0])))
    .map(([state, rs]) => ({ state, rows: [...rs].sort((x, y) => nameOf(x).localeCompare(nameOf(y))) }));
}

/** A spot's cams as the page shows them: the first (lowest id) is the main cam, the rest follow
 *  as "More cams here" in their order, backups last (pipeline/apply_cam_decisions.py seeds them
 *  in that order, and lib/cams.ts reads them by id). */
export function splitCams(cams: Cam[]): { main: Cam | null; more: Cam[] } {
  return { main: cams[0] ?? null, more: cams.slice(1) };
}

/**
 * Sunrise and sunset (UTC) on *date*'s UTC day, from NOAA's general solar position formulas:
 * the declination and the equation of time from the fractional year, and the sun's centre
 * 0.833 degrees below the horizon (refraction and the sun's radius). Good to a few minutes at
 * these latitudes. The approximation this replaced (2026-10-29) left out the equation of time
 * and refraction and put late-October sunrises about 20 minutes late. Returns hours past UTC
 * midnight; null at the polar circles where the sun doesn't rise/set.
 */
export function solarTimesUTC(
  date: Date,
  lat: number,
  lng: number,
): { sunriseUtcH: number | null; sunsetUtcH: number | null } {
  const start = Date.UTC(date.getUTCFullYear(), 0, 1);
  const dayOfYear = Math.floor((date.getTime() - start) / 86_400_000) + 1;
  const g = ((2 * Math.PI) / 365) * (dayOfYear - 1);          // the fractional year at noon
  const eqTimeMin =
    229.18 *
    (0.000075 + 0.001868 * Math.cos(g) - 0.032077 * Math.sin(g) -
      0.014615 * Math.cos(2 * g) - 0.040849 * Math.sin(2 * g));
  const decl =
    0.006918 - 0.399912 * Math.cos(g) + 0.070257 * Math.sin(g) -
    0.006758 * Math.cos(2 * g) + 0.000907 * Math.sin(2 * g) -
    0.002697 * Math.cos(3 * g) + 0.00148 * Math.sin(3 * g);
  const latRad = (lat * Math.PI) / 180;
  const cosH =
    Math.cos((90.833 * Math.PI) / 180) / (Math.cos(latRad) * Math.cos(decl)) -
    Math.tan(latRad) * Math.tan(decl);
  if (cosH > 1 || cosH < -1) {
    return { sunriseUtcH: null, sunsetUtcH: null };
  }
  const haDeg = (Math.acos(cosH) * 180) / Math.PI;
  return {
    sunriseUtcH: (720 - 4 * (lng + haDeg) - eqTimeMin) / 60,
    sunsetUtcH: (720 - 4 * (lng - haDeg) - eqTimeMin) / 60,
  };
}

const DAY_MS = 86_400_000;

/** Decide whether to show the "cam may be dark — sunrise at X" hint,
 *  and produce the matching label. Computed server-side so the page
 *  doesn't need a hydration shim.
 *
 *  DARK means outside every daylight span from yesterday's, today's and tomorrow's sunrise
 *  to the same day's sunset (UTC days). Comparing the UTC hour with one UTC day's sunrise and
 *  sunset, as this did until 2026-10-29, called a Hawaii or West Coast cam dark through the
 *  late afternoon: there the sunset falls on the next UTC day. The sunrise is shown on the
 *  spot's own clock (*timeZone*, lib/spotTime.ts), not a longitude estimate, which was over
 *  an hour off at Jacksonville and ignored daylight saving. */
export function camDarkness(
  lat: number | null,
  lng: number | null,
  timeZone: string,
  now: Date = new Date(),
): { isDark: boolean; sunriseLabel: string | null } {
  if (lat === null || lng === null) {
    return { isDark: false, sunriseLabel: null };
  }
  const base = Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate());
  const t = now.getTime();
  const spans: { rise: number; set: number }[] = [];
  for (const k of [-1, 0, 1, 2]) {
    const day = base + k * DAY_MS;
    const { sunriseUtcH, sunsetUtcH } = solarTimesUTC(new Date(day), lat, lng);
    if (sunriseUtcH === null || sunsetUtcH === null) {
      return { isDark: false, sunriseLabel: null };
    }
    spans.push({ rise: day + sunriseUtcH * 3_600_000, set: day + sunsetUtcH * 3_600_000 });
  }
  if (spans.some((s) => s.rise <= t && t <= s.set)) {
    return { isDark: false, sunriseLabel: null };
  }
  const next = Math.min(...spans.map((s) => s.rise).filter((r) => r > t));
  return {
    isDark: true,
    sunriseLabel: fmtClock(new Date(next).toISOString(), timeZone),
  };
}
