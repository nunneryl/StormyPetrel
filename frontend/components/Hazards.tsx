import Link from 'next/link';
import { regionSlug } from '@/lib/regionSlug';
import { HOME_MAX, stillActive, untilText, type Hazard } from '@/lib/hazardsCore';

/**
 * NWS surf hazard warnings (lib/hazardsCore.ts): the homepage strip and a region page's list.
 *
 * docs/ux_principles.md:
 *   Von Restorff: the amber here is the warning colour, used for nothing else on the site, and
 *     the strip exists only while a warning is active.
 *   Cognitive load: the homepage shows at most HOME_MAX (3), most severe first, and points to the
 *     region pages for the rest.
 *   Fitts: every row is a link at least 44px tall.
 *   Proximity: each warning carries its area and end time beside its name.
 * NWS's own words only: its event name, headline and area, never reworded.
 */
const EVENT_SHORT: Record<Hazard['event'], string> = {
  'High Surf Warning': 'High surf warning',
  'High Surf Advisory': 'High surf advisory',
  'Rip Current Statement': 'Rip current statement',
};

function stateTz(state: string, tzByState: Record<string, string>): string {
  return tzByState[state] ?? 'UTC';
}

/** The homepage strip: nothing at all when no warning is active. */
export function HazardStrip({ hazards, nowMs, tzByState }: { hazards: Hazard[]; nowMs: number; tzByState: Record<string, string> }) {
  const active = stillActive(hazards, nowMs);
  if (active.length === 0) return null;
  const shown = active.slice(0, HOME_MAX);
  const more = active.length - shown.length;
  return (
    <section aria-label="Surf hazard warnings" className="mb-6" data-hazard-strip>
      <ul className="rounded-xl border border-amber-300 bg-amber-50 divide-y divide-amber-200 overflow-hidden">
        {shown.map((h) => {
          const state = h.states[0];
          return (
            <li key={h.id}>
              <Link
                href={`/region/${regionSlug(state)}#hazards`}
                className="flex items-start gap-2 min-h-[44px] px-4 py-2.5 text-sm text-amber-950 hover:bg-amber-100 transition"
              >
                <span aria-hidden="true" className="mt-0.5 font-bold">!</span>
                <span className="min-w-0">
                  <span className="font-semibold">{EVENT_SHORT[h.event]}</span>
                  <span className="text-amber-900">: {h.area} </span>
                  <span className="whitespace-nowrap text-amber-800">{untilText(h.until, stateTz(state, tzByState))}</span>
                </span>
              </Link>
            </li>
          );
        })}
        {more > 0 && (
          <li>
            <Link href="/regions" className="flex items-center min-h-[44px] px-4 py-2 text-sm font-medium text-amber-900 hover:bg-amber-100 transition">
              {more} more warning{more === 1 ? '' : 's'} on the region pages &rarr;
            </Link>
          </li>
        )}
      </ul>
    </section>
  );
}

/** A region page's full list, beside its swell outlook; nothing when none is active. */
export function RegionHazards({ hazards, nowMs, tz }: { hazards: Hazard[]; nowMs: number; tz: string }) {
  const active = stillActive(hazards, nowMs);
  if (active.length === 0) return null;
  return (
    <section id="hazards" aria-labelledby="hazards-h" className="space-y-2 scroll-mt-20" data-region-hazards>
      <h2 id="hazards-h" className="text-lg font-semibold text-text-primary">Surf hazard warnings</h2>
      <ul className="rounded-xl border border-amber-300 bg-amber-50 divide-y divide-amber-200 overflow-hidden">
        {active.map((h) => (
          <li key={h.id} className="px-4 py-3 text-sm text-amber-950">
            <div className="font-semibold">{h.headline}</div>
            <div className="mt-0.5 text-amber-900">{h.area}</div>
            <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1">
              <span className="text-amber-800">{EVENT_SHORT[h.event]}, {untilText(h.until, tz)}</span>
              <a
                href={h.link}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center min-h-[44px] font-medium text-amber-900 underline underline-offset-2 hover:text-amber-950"
              >
                Read the NWS statement &rarr;
              </a>
            </div>
          </li>
        ))}
      </ul>
      <p className="text-xs text-text-muted">From the National Weather Service.</p>
    </section>
  );
}
