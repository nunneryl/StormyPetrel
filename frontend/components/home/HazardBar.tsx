import Link from 'next/link';
import { regionSlug } from '@/lib/regionSlug';
import { HAZARD_EVENTS, stillActive, untilText, type Hazard } from '@/lib/hazardsCore';

/**
 * The homepage's one-line NWS hazard bar, under the header: only while a High Surf Warning, High
 * Surf Advisory or Rip Current Statement is active for our spots' zones (lib/hazardsCore.ts).
 * It says how many and where (NWS's own area names, cut to the line), until when, and links
 * "Details" to the region page's full list.
 *
 * docs/ux_principles.md: Von Restorff (the warning colour is used for nothing else, and the bar
 * is absent when nothing is active); cognitive load (one line, the full list one tap away);
 * Fitts ("Details" is 44px).
 */
const PLURAL: Record<Hazard['event'], [string, string]> = {
  'High Surf Warning': ['high surf warning', 'high surf warnings'],
  'High Surf Advisory': ['high surf advisory', 'high surf advisories'],
  'Rip Current Statement': ['rip current statement', 'rip current statements'],
};

function andList(xs: readonly string[]): string {
  if (xs.length <= 1) return xs.join('');
  if (xs.length === 2) return `${xs[0]} and ${xs[1]}`;
  return `${xs.length} states`;
}

/** "4 high surf advisories in California", "1 high surf warning and 2 more in Hawaii and Oregon". */
export function hazardTitle(active: readonly Hazard[]): string {
  const top = active[0];
  const same = active.filter((h) => h.event === top.event).length;
  const [one, many] = PLURAL[top.event];
  const rest = active.length - same;
  const states = [...new Set(active.flatMap((h) => h.states))];
  const what = `${same} ${same === 1 ? one : many}${rest > 0 ? ` and ${rest} more` : ''}`;
  return `${what} in ${andList(states)}`;
}

export function HazardBar({ hazards, nowMs, tzByState }: { hazards: Hazard[]; nowMs: number; tzByState: Record<string, string> }) {
  const active = stillActive(hazards, nowMs).sort((a, b) => HAZARD_EVENTS.indexOf(a.event) - HAZARD_EVENTS.indexOf(b.event));
  if (active.length === 0) return null;
  const top = active[0];
  const state = top.states[0];
  const areas = active.filter((h) => h.event === top.event).map((h) => h.area).join('; ');
  const until = untilText(top.until, tzByState[state] ?? 'UTC');
  return (
    <section aria-label="Surf hazard warnings" className="bg-hazard-bg border-b border-hazard-line font-barlow" data-hazard-bar>
      <div className="mx-auto max-w-[1280px] px-4 sm:px-6 lg:px-10 py-1.5 lg:py-0 lg:h-11 flex flex-wrap lg:flex-nowrap items-center gap-x-3 text-[14px] lg:text-[15px] text-hazard-text">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinejoin="round" aria-hidden className="shrink-0 text-hazard-icon">
          <path d="M12 3 2 20h20L12 3z" />
          <path d="M12 10v4M12 17v.5" strokeLinecap="round" />
        </svg>
        <span className="font-semibold">{hazardTitle(active)}</span>
        <span className="hidden lg:block min-w-0 flex-1 truncate" title={areas}>{areas}, {until}</span>
        <span className="lg:hidden">{until}</span>
        <Link
          href={`/region/${regionSlug(state)}#hazards`}
          className="tap-44 ml-auto font-semibold underline underline-offset-2 hover:no-underline"
        >
          Details
        </Link>
      </div>
    </section>
  );
}
