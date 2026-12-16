'use client';

import { useMemo, useState } from 'react';
import Link from 'next/link';
import type { ListSpot } from '@/lib/listSpot';
import { StarRating } from './StarRating';
import { CompassArrow } from './CompassArrow';
import { SwellCompass } from './SwellCompass';
import { CamBadge } from './CamBadge';
import { HeightBasisMark } from './HeightBasisMark';
import { Sparkline } from './Sparkline';
import { COLORS } from '@/lib/design';

/** One quiet colour for every row's 48-hour sparkline: the rating already has its stars, and the
 *  old tier colours (red for poor) read as a warning on the new light rows. */
const SPARK_COLOR = COLORS.link;
import { SaveSpotButton } from './SaveSpotButton';
import { degToCardinal, fmtHeightRange, fmtMph, fmtSec } from '@/lib/formatting';
import { ratingState } from '@/lib/ratings';

type Filter = 'all' | 'fair' | 'good';

// "All" lists every spot, a spot with no rating included (it sorts last: app/region/[state]).
// FAIR+ and GOOD+ need a rating at or above their floor, so a spot with no rating is in neither.
function passes(stars: number | null | undefined, f: { id: Filter; min: number }): boolean {
  if (f.id === 'all') return true;
  return ratingState(stars) !== 'none' && (stars as number) >= f.min;
}

const FILTERS: { id: Filter; label: string; min: number }[] = [
  { id: 'all',  label: 'All',    min: 0 },
  { id: 'fair', label: 'FAIR+',  min: 2.5 },
  { id: 'good', label: 'GOOD+',  min: 4.0 },
];

export function RegionList({
  spots,
  sparks,
  camSlugs = [],
}: {
  /** One slim item per spot, computed on the server (lib/listSpot.ts). */
  spots: ListSpot[];
  sparks: Record<number, number[]>;
  /** Slugs of spots that have an active cam — drives the cam glyph
   *  next to the spot name. Array because Sets don't cross the
   *  server/client boundary as plain props. */
  camSlugs?: string[];
}) {
  const camSet = useMemo(() => new Set(camSlugs), [camSlugs]);
  const [filter, setFilter] = useState<Filter>('all');

  const filtered = useMemo(() => {
    const f = FILTERS.find((x) => x.id === filter) ?? FILTERS[0];
    return spots.filter((s) => passes(s.stars, f));
  }, [spots, filter]);

  return (
    <>
      <div className="flex items-center gap-2">
        {FILTERS.map((f) => {
          const active = filter === f.id;
          const count = spots.filter((s) => passes(s.stars, f)).length;
          return (
            <button
              key={f.id}
              type="button"
              onClick={() => setFilter(f.id)}
              className={`tap-44 px-3 py-1.5 rounded-full text-xs font-medium transition ${
                active
                  ? 'bg-sea-navy text-white border border-sea-navy'
                  : 'bg-white border border-rule text-ink2-muted hover:text-ink2 hover:border-link'
              }`}
            >
              {f.label}{' '}
              <span className={`ml-1 tabular-nums ${active ? 'text-white/80' : 'text-ink2-muted'}`}>
                {count}
              </span>
            </button>
          );
        })}
      </div>

      {filtered.length === 0 ? (
        <div className="rounded-[4px] border border-rule bg-white p-8 text-center text-text-muted text-sm">
          Nothing rates that high right now in this region. Try a lower filter.
        </div>
      ) : (
        <div className="space-y-2">
          {filtered.map((s) => {
            const series = sparks[s.id] ?? [];
            return (
              // The heart sits beside the card's link, not in it (components/SaveSpotButton); the
              // link keeps room for it on the right.
              <div key={s.id} className="relative">
                <Link
                  href={`/spot/${s.slug}`}
                  className="grid grid-cols-[1fr_auto] gap-3 items-center rounded-[4px] border border-rule bg-white hover:border-link transition p-3 pr-14 group"
                >
                  <div className="min-w-0">
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="font-bold text-ink2 group-hover:text-link transition-colors inline-flex items-center gap-1.5">
                        {s.name}
                        <CamBadge hasCam={camSet.has(s.slug)} size={12} />
                      </span>
                      <StarRating score={s.stars} size="sm" compact />
                      {s.breakLabel && (
                        <span className="text-xs text-ink2-muted">
                          {s.breakLabel}
                        </span>
                      )}
                    </div>
                    <div className="mt-1 flex items-center gap-3 text-xs text-ink2-muted flex-wrap">
                      <span className="inline-flex items-baseline gap-1">
                        <span className="font-bold text-ink2 tabular-nums">
                          {fmtHeightRange(s.faceFt)}
                        </span>
                        <HeightBasisMark basis={s.basis} />
                      </span>
                      <span className="tabular-nums">
                        {fmtSec(s.tp)}
                      </span>
                      <span className="inline-flex items-center gap-1">
                        <SwellCompass
                          deg={s.dp}
                          size={16}
                        />
                        <span className="font-mono text-[11px] text-ink2-muted tabular-nums">
                          {degToCardinal(s.dp)}
                        </span>
                      </span>
                      <span className="flex items-center gap-1 text-ink2-muted">
                        <CompassArrow
                          deg={s.windDir}
                          size={12}
                          variant="wind"
                          showLabel={false}
                        />
                        {fmtMph(s.windSpeed)}
                      </span>
                    </div>
                  </div>
                  {series.length > 1 && (
                    <div className="hidden sm:block w-28">
                      <Sparkline values={series} color={SPARK_COLOR} height={32} />
                    </div>
                  )}
                </Link>
                <SaveSpotButton
                  slug={s.slug}
                  name={s.name}
                  className="absolute right-2 top-1/2 -translate-y-1/2"
                />
              </div>
            );
          })}
        </div>
      )}
    </>
  );
}
