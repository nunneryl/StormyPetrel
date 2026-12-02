'use client';

import Link from 'next/link';
import { fmtHeightRange } from '@/lib/formatting';
import { savedSpotsInOrder } from '@/lib/mySpots';
import type { MySpotRow } from '@/lib/mySpotRow';
import { windQualityClass, windQualityLabel } from '@/lib/ratings';
import { useMySpots } from '@/lib/useMySpots';
import { CompassArrow } from './CompassArrow';
import { HeightBasisMark } from './HeightBasisMark';
import { SaveSpotButton } from './SaveSpotButton';
import { useSpotSearchList } from './SpotSearchList';
import { StarRating } from './StarRating';

/**
 * The /my-spots list: the spots saved with the heart (lib/mySpots.ts), most recently saved first,
 * each with its current rating, height and wind and a link to its page. Until the browser's list
 * has been read (`ready`), it shows a placeholder, so a visitor with saved spots never sees the
 * empty state flash first.
 */
export function MySpotsList({ rows }: { rows: Record<string, MySpotRow> }) {
  const { saved, ready } = useMySpots();
  const spots = savedSpotsInOrder(saved, useSpotSearchList());

  if (!ready) {
    return <div className="h-24 rounded-xl border border-ink-600 bg-ink-900 animate-pulse" aria-hidden="true" />;
  }
  if (spots.length === 0) {
    return (
      <div className="rounded-xl border border-ink-600 bg-ink-900 px-5 py-8 text-center" data-my-spots-empty>
        <p className="font-bold text-text-primary">No saved spots yet</p>
        <p className="mt-2 text-sm text-text-secondary leading-relaxed">
          Tap the heart (&#9825;) next to a spot&rsquo;s name on its page, or on any spot in a region
          list, to save it. Your saved spots appear here and first on the{' '}
          <Link href="/" className="text-cyan-600 hover:underline">homepage</Link>.
        </p>
        <p className="mt-3 text-sm">
          <Link href="/regions" className="text-cyan-600 hover:underline">Browse spots by region &rarr;</Link>
        </p>
      </div>
    );
  }

  return (
    <div className="rounded-xl border border-ink-600 bg-white shadow-card overflow-hidden" data-my-spots-list>
      {spots.map((s) => {
        const [stars, faceFt, basis, windMph, windDir, windQ] = rows[s.slug] ?? [null, null, null, null, null, 'unknown'];
        return (
          <div key={s.slug} className="flex items-center border-b border-ink-600 last:border-b-0" data-my-spot={s.slug}>
            <Link
              href={`/spot/${s.slug}`}
              className="flex-1 min-w-0 pl-4 py-3 hover:bg-ink-800 transition group"
            >
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                  <div className="font-bold text-text-primary group-hover:text-cyan-600 truncate">{s.name}</div>
                  <div className="text-xs text-text-secondary truncate">{s.state ?? ''}</div>
                </div>
                <StarRating score={stars} size="sm" className="shrink-0" />
              </div>
              <div className="mt-1.5 flex items-center gap-3 text-sm text-text-secondary flex-wrap">
                <span className="inline-flex items-baseline gap-1">
                  <span className="font-bold tabular-nums text-text-primary">{fmtHeightRange(faceFt)}</span>
                  <HeightBasisMark basis={basis} />
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <CompassArrow deg={windDir} size={12} variant="wind" showLabel={false} />
                  <span className="tabular-nums">{windMph === null ? '—' : `${windMph} mph`}</span>
                  {windQ !== 'unknown' && (
                    <span className={`px-1.5 py-0.5 rounded text-[10px] font-bold uppercase tracking-widest2 ${windQualityClass(windQ)}`}>
                      {windQualityLabel(windQ)}
                    </span>
                  )}
                </span>
              </div>
            </Link>
            <SaveSpotButton slug={s.slug} name={s.name} className="mx-1.5 shrink-0" />
          </div>
        );
      })}
    </div>
  );
}
