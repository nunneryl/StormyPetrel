'use client';

import Link from 'next/link';
import { fmtHeightRange } from '@/lib/formatting';
import { MY_SPOTS_HOME_MAX, savedSpotsInOrder } from '@/lib/mySpots';
import { useMySpots } from '@/lib/useMySpots';
import { HeightBasisMark } from './HeightBasisMark';
import type { HeroRatings } from './HeroSearch';
import { SaveSpotButton } from './SaveSpotButton';
import { SectionHeader } from './SectionHeader';
import { useSpotSearchList } from './SpotSearchList';
import { StarRating } from './StarRating';

/**
 * "My spots" on the homepage: the three most recently saved spots (lib/mySpots.ts
 * MY_SPOTS_HOME_MAX), above "Best conditions right now", with a link to all of them on /my-spots.
 * Each row shows the spot's current rating and height, linked to its page, with the heart to
 * unsave it.
 *
 * NO EXTRA DATA. Names and states come from the one search list the layout already sends
 * (components/SpotSearchList), and ratings and heights from the `ratings` the homepage already
 * sends its search box. The homepage is static, so nothing personal is in its HTML: the section
 * renders nothing on the server and appears after hydration, only when something is saved.
 */
export function MySpots({ ratings }: { ratings: HeroRatings }) {
  const { saved } = useMySpots();
  // The three most recently saved; "All my spots" links to the rest (/my-spots).
  const spots = savedSpotsInOrder(saved, useSpotSearchList()).slice(0, MY_SPOTS_HOME_MAX);
  if (spots.length === 0) return null;

  return (
    <section className="mb-10" data-my-spots>
      <SectionHeader
        title="My spots"
        right={
          <Link href="/my-spots" className="text-xs text-text-secondary hover:text-cyan-600">
            All my spots &rarr;
          </Link>
        }
      />
      <div className="rounded-xl border border-ink-600 bg-white shadow-card overflow-hidden">
        {spots.map((s) => {
          const [stars, faceFt, basis] = ratings[s.slug] ?? [null, null, null];
          return (
            <div
              key={s.slug}
              className="flex items-center border-b border-ink-600 last:border-b-0"
              data-my-spot={s.slug}
            >
              <Link
                href={`/spot/${s.slug}`}
                className="flex-1 min-w-0 grid grid-cols-[minmax(0,1fr)_auto] md:grid-cols-[minmax(0,2fr)_minmax(0,1fr)_120px_96px] gap-3 items-center pl-4 py-2.5 hover:bg-ink-800 transition group"
              >
                <div className="min-w-0">
                  <div className="font-bold text-text-primary group-hover:text-cyan-600 truncate">{s.name}</div>
                  <div className="md:hidden text-xs text-text-secondary truncate">{s.state ?? ''}</div>
                </div>
                <div className="hidden md:block text-text-secondary truncate text-sm">{s.state ?? ''}</div>
                <div className="hidden md:flex items-center">
                  <StarRating score={stars} size="sm" />
                </div>
                <div className="flex items-center gap-2 justify-end">
                  <span className="flex flex-col items-end gap-0.5">
                    <span className="font-bold tabular-nums text-text-primary">{fmtHeightRange(faceFt)}</span>
                    <HeightBasisMark basis={basis} />
                  </span>
                  <span className="md:hidden">
                    <StarRating score={stars} size="sm" />
                  </span>
                </div>
              </Link>
              <SaveSpotButton slug={s.slug} name={s.name} className="mx-1.5 shrink-0" />
            </div>
          );
        })}
      </div>
    </section>
  );
}
