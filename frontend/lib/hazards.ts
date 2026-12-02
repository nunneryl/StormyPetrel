import zoneData from '@/data/nws_zones.json';
import { HAZARD_EVENTS, parseAlerts, statesByZone, type Hazard, type ZoneIndex } from './hazardsCore';
import { reportServerError } from './siteErrorsServer';

/**
 * Active NWS surf hazards for our spots' zones (lib/hazardsCore.ts).
 *
 * HOURLY. One request for every active alert of the three kinds, nationwide
 * (/alerts/active?event=...), through Next's fetch cache with revalidate 3600; the pages that show
 * hazards regenerate within the hour and filter out any that ended since (stillActive).
 *
 * NEVER BREAKS THE PAGE. The request gives up after ALERTS_TIMEOUT_MS; a failure is logged to
 * site_errors under /feeds/nws and the pages show no hazards.
 *
 * NWS_API_BASE (tests only) points the request at the render test's stand-in.
 */
export const HAZARDS_REVALIDATE_S = 3_600;
export const ALERTS_TIMEOUT_MS = 6_000;
const UA = 'StormyPetrel/1.0 (+https://stormypetrel.surf)';
const BY_ZONE = statesByZone((zoneData as { spots: ZoneIndex }).spots);

export function alertsUrl(): string {
  const base = process.env.NWS_API_BASE || 'https://api.weather.gov';
  return `${base}/alerts/active?status=actual&event=${HAZARD_EVENTS.map(encodeURIComponent).join(',')}`;
}

export async function fetchHazards(nowMs: number): Promise<Hazard[]> {
  try {
    const res = await fetch(alertsUrl(), {
      headers: { 'user-agent': UA, accept: 'application/geo+json' },
      next: { revalidate: HAZARDS_REVALIDATE_S },
      signal: AbortSignal.timeout(ALERTS_TIMEOUT_MS),
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return parseAlerts(await res.json(), BY_ZONE, nowMs);
  } catch (err) {
    try {
      await reportServerError(new Error(`nws alerts: ${err instanceof Error ? err.message : String(err)}`), '/', '/feeds/nws', undefined);
    } catch {
      // logging must never break the page either
    }
    return [];
  }
}
