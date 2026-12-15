import Link from 'next/link';
import type { Spot } from '@/lib/types';
import { optimalConditionsRows } from '@/lib/spotInfo';

// Static reference card. No comparison logic, no current-state hookup —
// surfers glance at this to learn what the spot wants, then judge the
// real-time data above for themselves.
//
// Rows come from lib/spotInfo so WHICH ROWS EXIST, and how a null renders, are
// testable — the same seam the Spot info panel beside it uses, and the reason
// both cards can be held to one rendering of tide_preference. There is no
// Period row: it was a hardcoded '10s+' on all 648 spots and nothing in the
// schema can source a per-spot period. See optimalConditionsRows.

export function OptimalConditions({ spot }: { spot: Spot }) {
  return (
    <div id="optimal-conditions" className="rounded-[4px] border border-rule bg-white p-4">
      <h3 className="font-cond font-bold text-[17px] leading-tight text-ink2 mb-2">
        Optimal conditions
      </h3>
      <div className="space-y-2 text-sm">
        {optimalConditionsRows(spot).map((r) => (
          <div key={r.label} className="flex items-center justify-between gap-3">
            <span className="text-ink2-muted">{r.label}</span>
            <span className="text-ink2 text-right truncate tabular-nums">
              {r.value}
            </span>
          </div>
        ))}
      </div>
      <Link
        href="/learn/glossary#best-swell-direction"
        className="tap-44 inline-block mt-2 text-[13px] text-link hover:underline"
      >
        What these mean
      </Link>
    </div>
  );
}
