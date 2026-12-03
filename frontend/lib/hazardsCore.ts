/**
 * SURF HAZARD WARNINGS from the National Weather Service: active High Surf Warnings, High Surf
 * Advisories and Rip Current Statements for the zones our spots sit in. Pure parsing, matching and
 * ordering; the fetching is lib/hazards.ts.
 *
 * WHERE A WARNING APPLIES. NWS addresses each alert to public forecast zones and counties (its
 * UGC codes, in geocode.UGC, and the zone URLs in affectedZones). frontend/data/nws_zones.json
 * (scripts/nws_spot_zones.py) maps every spot to its forecast zone and county; an alert applies to
 * a state when one of its codes is a zone of one of that state's spots.
 *
 * WHAT IS SHOWN. NWS's own headline, area and end time (ends, else expires), with a link to the
 * office's text product (forecast.weather.gov product.php, from the alert's AWIPS identifier).
 * Nothing is reworded. An alert whose end has passed is not shown, checked again at render time
 * (docs/ux_principles.md, Von Restorff: warnings are the one thing that stands out, so a stale one
 * must never).
 *
 * Import-free, so lib/hazardsCore.test.mts runs on bare Node.
 */

export const HAZARD_EVENTS = ['High Surf Warning', 'High Surf Advisory', 'Rip Current Statement'] as const;
export type HazardEvent = (typeof HAZARD_EVENTS)[number];

export type Hazard = {
  id: string;
  event: HazardEvent;
  headline: string;
  area: string;
  /** ISO 8601: when it ends (ends, else expires). */
  until: string;
  /** The NWS office's text product, or the alert itself when there is no AWIPS identifier. */
  link: string;
  /** The states it applies to, from our spots' zones. */
  states: string[];
  /** The zone codes it names that hold one of our spots. */
  zones: string[];
};

export type ZoneIndex = Record<string, { state: string | null; zones: string[] }>;

/** {zone code: states} from frontend/data/nws_zones.json's "spots". */
export function statesByZone(spots: ZoneIndex): Map<string, Set<string>> {
  const out = new Map<string, Set<string>>();
  for (const s of Object.values(spots)) {
    if (!s.state) continue;
    for (const z of s.zones) {
      const set = out.get(z) ?? new Set<string>();
      set.add(s.state);
      out.set(z, set);
    }
  }
  return out;
}

/** Severity: a warning first, then an advisory, then a rip current statement. */
export function rank(event: HazardEvent): number {
  return HAZARD_EVENTS.indexOf(event);
}

function str(v: unknown): string {
  return typeof v === 'string' ? v.trim() : '';
}

/** The text product link: AWIPS id "CFWSGX" is product CFW from office SGX. */
export function productLink(awips: unknown, fallback: string): string {
  const id = Array.isArray(awips) ? str(awips[0]) : str(awips);
  const m = /^([A-Z0-9]{3})([A-Z]{3})$/.exec(id);
  if (!m) return fallback;
  return `https://forecast.weather.gov/product.php?site=${m[2]}&issuedby=${m[2]}&product=${m[1]}`;
}

/**
 * The active hazards for our zones from an /alerts/active GeoJSON body, most severe first, then
 * soonest to end. Anything not in the expected shape is skipped, never thrown on.
 */
export function parseAlerts(body: unknown, byZone: Map<string, Set<string>>, nowMs: number): Hazard[] {
  const features = (body as { features?: unknown })?.features;
  if (!Array.isArray(features)) return [];
  const out: Hazard[] = [];
  const sentAt = new Map<string, number>();
  const seen = new Set<string>();
  for (const f of features) {
    const p = (f as { properties?: Record<string, unknown> })?.properties;
    if (!p) continue;
    const event = str(p.event) as HazardEvent;
    if (!HAZARD_EVENTS.includes(event)) continue;
    if (str(p.status) && str(p.status) !== 'Actual') continue;
    if (str(p.messageType) === 'Cancel') continue;
    const until = str(p.ends) || str(p.expires);
    const untilMs = Date.parse(until);
    if (!Number.isFinite(untilMs) || untilMs <= nowMs) continue;
    const geocode = (p.geocode ?? {}) as { UGC?: unknown };
    const ugc = Array.isArray(geocode.UGC) ? geocode.UGC.map(str) : [];
    const affected = Array.isArray(p.affectedZones) ? p.affectedZones.map((u) => str(u).replace(/\/+$/, '').split('/').pop() ?? '') : [];
    const zones = [...new Set([...ugc, ...affected])].filter((z) => byZone.has(z)).sort();
    if (zones.length === 0) continue;
    const id = str(p.id);
    if (!id || seen.has(id)) continue;
    seen.add(id);
    const states = [...new Set(zones.flatMap((z) => [...(byZone.get(z) ?? [])]))].sort();
    const params = (p.parameters ?? {}) as { AWIPSidentifier?: unknown };
    const hazard: Hazard = {
      id, event, headline: str(p.headline) || event, area: str(p.areaDesc),
      until: new Date(untilMs).toISOString(),
      link: productLink(params.AWIPSidentifier, str(p['@id']) || 'https://www.weather.gov/'),
      states, zones,
    };
    // An update and the alert it replaces can both be listed for a while: one per event and set
    // of zones, the most recently sent.
    const key = `${event}|${zones.join(',')}`;
    const sent = Date.parse(str(p.sent)) || 0;
    const prev = out.findIndex((h) => `${h.event}|${h.zones.join(',')}` === key);
    if (prev === -1) { out.push(hazard); sentAt.set(key, sent); }
    else if (sent > (sentAt.get(key) ?? 0)) { out[prev] = hazard; sentAt.set(key, sent); }
  }
  return sortHazards(out);
}

export function sortHazards(list: readonly Hazard[]): Hazard[] {
  return [...list].sort((a, b) => rank(a.event) - rank(b.event) || a.until.localeCompare(b.until) || a.id.localeCompare(b.id));
}

/** Those still active at *nowMs* (an ISR page can be served after one ends). */
export function stillActive(list: readonly Hazard[], nowMs: number): Hazard[] {
  return list.filter((h) => Date.parse(h.until) > nowMs);
}

/** A state's hazards, most severe first. */
export function forState(list: readonly Hazard[], state: string): Hazard[] {
  return sortHazards(list.filter((h) => h.states.includes(state)));
}

/** "until 10 PM Wed" in the given time zone. */
export function untilText(iso: string, tz: string): string {
  const d = new Date(iso);
  const time = new Intl.DateTimeFormat('en-US', { timeZone: tz, hour: 'numeric', minute: '2-digit' }).format(d).replace(':00', '');
  const day = new Intl.DateTimeFormat('en-US', { timeZone: tz, weekday: 'short' }).format(d);
  return `until ${time} ${day}`;
}

const PLURAL: Record<HazardEvent, [string, string]> = {
  'High Surf Warning': ['high surf warning', 'high surf warnings'],
  'High Surf Advisory': ['high surf advisory', 'high surf advisories'],
  'Rip Current Statement': ['rip current statement', 'rip current statements'],
};

/** "California", "California and Hawaii", "California, Oregon and Hawaii". */
export function stateList(xs: readonly string[]): string {
  if (xs.length <= 2) return xs.join(' and ');
  return `${xs.slice(0, -1).join(', ')} and ${xs[xs.length - 1]}`;
}

/** The homepage hazard bar's words (components/home/HazardBar.tsx), from hazards sorted most
 *  severe first: how many of the most severe kind, how many more of the others, and the states,
 *  never the areas. The count apart, so the bar can set only it in bold: [4, "high surf
 *  advisories in California"], [1, "high surf warning and 2 more in Hawaii, Oregon and
 *  California"]. */
export function hazardTitleParts(active: readonly Hazard[]): [number, string] {
  const top = active[0];
  const same = active.filter((h) => h.event === top.event).length;
  const [one, many] = PLURAL[top.event];
  const rest = active.length - same;
  const states = [...new Set(active.flatMap((h) => h.states))];
  return [same, `${same === 1 ? one : many}${rest > 0 ? ` and ${rest} more` : ''} in ${stateList(states)}`];
}

/** The same words in one string: "4 high surf advisories in California". */
export function hazardTitle(active: readonly Hazard[]): string {
  const [n, words] = hazardTitleParts(active);
  return `${n} ${words}`;
}
