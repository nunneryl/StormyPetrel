/**
 * SEARCH TITLES AND DESCRIPTIONS for spot and region pages.
 *
 * WHY (2026-12-18). Search Console shows spot pages such as Malibu Surfrider, Rockaway Beach and
 * Carlsbad State Beach at positions 7-13, where the snippet has to win the click. The titles
 * carried today's size ("<Spot> Surf Report Today: 2-5 ft · 5-Day Forecast"), which Google can
 * show for days after it stops being true, and the descriptions were a run of numbers. They now
 * say what the page is and what it costs, in plain words.
 *
 * THE RULES.
 *  - Title: the first of these that fits in TITLE_MAX characters; the last is used even if long,
 *    so a name is never cut:
 *      "<Name> Surf Report & <N>-Day Forecast | Stormy Petrel"
 *      "<Name> Surf Report & <N>-Day Forecast"
 *      "<Name> Surf Report & Forecast"
 *      "<Name> Surf Report"
 *    The same ladder for a spot and for a region (the state).
 *  - Spot description: "Free surf report and <N>-day forecast for <Spot>, <State>: surf height,
 *    wind, tide and a live cam. No ads, no paywall." The cam only when the spot has one; the state
 *    only when the name does not already hold it. No numbers, so it cannot go stale, and no
 *    cadence claim (lib/updateCadence).
 *  - The forecast length comes from CLAIMED_FORECAST_LABEL / CLAIMED_FORECAST_DAYS, never a literal.
 */
import { CLAIMED_FORECAST_DAYS, CLAIMED_FORECAST_LABEL } from './forecastClaim.ts';
import { STATE_ABBR } from './swellBulletin.ts';

export const TITLE_MAX = 60;
export const BRAND = 'Stormy Petrel';
const FORECAST = `${CLAIMED_FORECAST_DAYS}-Day Forecast`;

function firstFitting(candidates: string[]): string {
  return candidates.find((c) => c.length <= TITLE_MAX) ?? candidates[candidates.length - 1];
}

/** The title ladder (see the header) for a spot's or a state's name. */
function reportTitle(name: string): string {
  return firstFitting([
    `${name} Surf Report & ${FORECAST} | ${BRAND}`,
    `${name} Surf Report & ${FORECAST}`,
    `${name} Surf Report & Forecast`,
    `${name} Surf Report`,
  ]);
}

export function spotTitle(name: string): string {
  return reportTitle(name);
}

/** "Rockaway Beach, New York", or the name alone when it already holds the state, by name or by
 *  its two-letter code ("Surf City NC"), or there is none. */
function where(name: string, state: string | null | undefined): string {
  if (!state) return name;
  const esc = (x: string) => x.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const named = new RegExp(`(?<![\\w])${esc(state)}(?![\\w])`, 'i').test(name);
  const code = STATE_ABBR[state];
  const coded = code ? new RegExp(`(?<![\\w])${code}(?![\\w])`).test(name) : false;
  return named || coded ? name : `${name}, ${state}`;
}

export function spotDescription(name: string, state: string | null | undefined, opts: { hasCam: boolean }): string {
  const what = opts.hasCam ? 'surf height, wind, tide and a live cam' : 'surf height, wind and tide';
  return `Free surf report and ${CLAIMED_FORECAST_LABEL} forecast for ${where(name, state)}: ${what}. No ads, no paywall.`;
}

export function regionTitle(stateLabel: string): string {
  return reportTitle(stateLabel);
}

export function regionDescription(stateLabel: string, spotCount: number, camSpots = 0): string {
  const spots = spotCount > 0 ? `${spotCount} ${stateLabel} spots` : `every ${stateLabel} spot`;
  const what = camSpots > 0 ? 'surf height, wind, tide and live cams' : 'surf height, wind and tide';
  return `Free surf report and ${CLAIMED_FORECAST_LABEL} forecast for ${spots}: ${what}. No ads, no paywall.`;
}
