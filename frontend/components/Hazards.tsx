import { stillActive, untilText, type Hazard } from '@/lib/hazardsCore';

/**
 * A region page's NWS surf hazard warnings (lib/hazardsCore.ts), beside its swell outlook. (The
 * homepage's one-line bar is components/home/HazardBar.tsx.)
 *
 * EACH WARNING: its kind and end in bold ("High surf advisory until 10 PM Wed"), NWS's own area
 * names on the next line, and a link to the NWS statement. Not NWS's long headline ("... issued
 * December 1 at 7:48PM PST until December 2 at 10:00PM PST by NWS ..."): it repeats the same
 * facts.
 *
 * AT MOST TWO, then "Show all N": a native <details>, so it opens without any script. On a phone
 * the two warnings and the button stay short enough that the forecast still starts on the first
 * screen.
 *
 * docs/ux_principles.md: Von Restorff (the amber is the warnings' alone, and the list exists only
 * while one is active); cognitive load (two, the rest one tap away); Fitts (the link and the
 * button are 44px); proximity (each warning's area and end time beside its kind).
 */
export const REGION_HAZARDS_SHOWN = 2;

const EVENT_SHORT: Record<Hazard['event'], string> = {
  'High Surf Warning': 'High surf warning',
  'High Surf Advisory': 'High surf advisory',
  'Rip Current Statement': 'Rip current statement',
};

function Warning({ h, tz }: { h: Hazard; tz: string }) {
  return (
    <li className="px-4 py-2.5 text-sm text-amber-950" data-region-hazard>
      <div className="font-semibold">{EVENT_SHORT[h.event]} {untilText(h.until, tz)}</div>
      <div className="mt-0.5 text-amber-900">{h.area}</div>
      <a
        href={h.link}
        target="_blank"
        rel="noopener noreferrer"
        className="tap-44 inline-block mt-1 font-medium text-amber-900 underline underline-offset-2 hover:text-amber-950"
      >
        Read the NWS statement
      </a>
    </li>
  );
}

/** A region page's list; nothing when none is active. */
export function RegionHazards({ hazards, nowMs, tz }: { hazards: Hazard[]; nowMs: number; tz: string }) {
  const active = stillActive(hazards, nowMs);
  if (active.length === 0) return null;
  const shown = active.slice(0, REGION_HAZARDS_SHOWN);
  const rest = active.slice(REGION_HAZARDS_SHOWN);
  return (
    <section id="hazards" aria-labelledby="hazards-h" className="space-y-2 scroll-mt-20" data-region-hazards>
      <h2 id="hazards-h" className="text-lg font-semibold text-text-primary">Surf hazard warnings</h2>
      <div className="rounded-xl border border-amber-300 bg-amber-50 overflow-hidden">
        <ul className="divide-y divide-amber-200">
          {shown.map((h) => <Warning key={h.id} h={h} tz={tz} />)}
        </ul>
        {rest.length > 0 && (
          <details className="group border-t border-amber-200" data-region-hazards-more>
            <summary className="list-none [&::-webkit-details-marker]:hidden cursor-pointer flex items-center min-h-[44px] px-4 text-sm font-semibold text-amber-900 hover:bg-amber-100">
              <span className="group-open:hidden">Show all {active.length}</span>
              <span className="hidden group-open:inline">Show fewer</span>
            </summary>
            <ul className="divide-y divide-amber-200 border-t border-amber-200">
              {rest.map((h) => <Warning key={h.id} h={h} tz={tz} />)}
            </ul>
          </details>
        )}
      </div>
      <p className="text-xs text-text-muted">From the National Weather Service.</p>
    </section>
  );
}
