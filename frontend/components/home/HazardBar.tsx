import Link from 'next/link';
import { regionSlug } from '@/lib/regionSlug';
import { HAZARD_EVENTS, hazardTitleParts, stillActive, untilText, type Hazard } from '@/lib/hazardsCore';

/**
 * The homepage's one-line NWS hazard bar, under the header: only while a High Surf Warning, High
 * Surf Advisory or Rip Current Statement is active for our spots' zones (lib/hazardsCore.ts).
 * One short form on every screen: how many of the most severe kind, in which states, until when,
 * and "Details" to the region page's full list ("4 high surf advisories in California, until
 * 10 PM Wed. Details"). No area names: they were cut off on a wide screen, and the region page
 * lists them.
 *
 * docs/ux_principles.md: Von Restorff (the warning colour is used for nothing else, and the bar
 * is absent when nothing is active); cognitive load (one line, the full list one tap away);
 * Fitts ("Details" is 44px).
 */
export function HazardBar({ hazards, nowMs, tzByState }: { hazards: Hazard[]; nowMs: number; tzByState: Record<string, string> }) {
  const active = stillActive(hazards, nowMs).sort((a, b) => HAZARD_EVENTS.indexOf(a.event) - HAZARD_EVENTS.indexOf(b.event));
  if (active.length === 0) return null;
  const top = active[0];
  const state = top.states[0];
  const until = untilText(top.until, tzByState[state] ?? 'UTC');
  const [count, words] = hazardTitleParts(active);
  return (
    <section aria-label="Surf hazard warnings" className="bg-hazard-bg border-b border-hazard-line font-barlow" data-hazard-bar>
      <div className="mx-auto max-w-[1280px] px-4 sm:px-6 lg:px-10 py-2 lg:py-0 lg:min-h-[36px] flex items-start lg:items-center gap-2 text-[14px] leading-snug text-hazard-text">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinejoin="round" aria-hidden className="shrink-0 mt-px lg:mt-0 text-hazard-icon">
          <path d="M12 3 2 20h20L12 3z" />
          <path d="M12 10v4M12 17v.5" strokeLinecap="round" />
        </svg>
        <p className="min-w-0">
          <strong className="font-semibold">{count}</strong> {words}, {until}.{' '}
          <Link
            href={`/region/${regionSlug(state)}#hazards`}
            className="tap-44 underline underline-offset-2 hover:no-underline whitespace-nowrap"
          >
            Details
          </Link>
        </p>
      </div>
    </section>
  );
}
