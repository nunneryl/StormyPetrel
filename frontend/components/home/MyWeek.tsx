'use client';

import Link from 'next/link';
import { useEffect, useState } from 'react';
import { scaleFor } from '@/lib/design';
import { fmtHeightRange } from '@/lib/formatting';
import { MY_SPOTS_HOME_MAX, savedSpotsInOrder } from '@/lib/mySpots';
import { useMySpots } from '@/lib/useMySpots';
import { STRIP_LEN, spotsLabel, weekHeadline, weekStrip, type SpotDaysFile, type StripCell } from '@/lib/spotWeek';
import { localDate } from '@/lib/swellBulletin';
import { HeightBasisMark } from '../HeightBasisMark';
import type { HeroRatings } from '../HeroSearch';
import { useSpotSearchList } from '../SpotSearchList';
import { DayChip, StripLegend } from './DayChip';

/**
 * The top band for a returning visitor: their first three saved spots (lib/mySpots.ts, most
 * recently saved first), each with its height now and its next five days, and a headline that
 * sums up their week from those strips with fixed wording (lib/spotWeek.ts).
 *
 * NOTHING PERSONAL IN THE HTML, AND NOTHING JUMPS. The page is static, and the saved list is only
 * in this browser. Before the page paints, a small script in app/(home)/page.tsx reads that list,
 * marks <html data-my-spots="1|2|3">, and starts the one request for /spot-days.json; the CSS in
 * app/globals.css then shows this side of the band, with as many placeholder rows as there will be
 * spots, at the rows' own height. React fills them in place when the data arrives.
 */
type Win = Window & { __spotDays?: Promise<SpotDaysFile | null> };
const EMPTY_FILE: SpotDaysFile = { generated_at: null, tz: {}, days: {} };

function loadSpotDays(): Promise<SpotDaysFile | null> {
  const w = window as Win;
  w.__spotDays ??= fetch('/spot-days.json').then((r) => (r.ok ? r.json() : null)).catch(() => null);
  return w.__spotDays;
}

export function MyWeek({ ratings }: { ratings: HeroRatings }) {
  const { saved, ready } = useMySpots();
  const all = savedSpotsInOrder(saved, useSpotSearchList());
  const spots = all.slice(0, MY_SPOTS_HOME_MAX);
  const [file, setFile] = useState<SpotDaysFile | null>(null);

  // Keep the pre-paint mark in step with the list: a slug no longer on the site, or the last
  // spot unsaved, hands the band back to the first-visit side.
  useEffect(() => {
    if (!ready) return;
    const root = document.documentElement;
    if (spots.length === 0) delete root.dataset.mySpots;
    else root.dataset.mySpots = String(spots.length);
  }, [ready, spots.length]);

  useEffect(() => {
    if (!ready || spots.length === 0) return;
    let live = true;
    loadSpotDays().then((f) => { if (live) setFile(f ?? EMPTY_FILE); });
    return () => { live = false; };
  }, [ready, spots.length]);

  if (!ready || !file || spots.length === 0) return <MyWeekPlaceholder />;

  const nowMs = Date.now();
  const tzOf = (state: string | null | undefined) => (state && file.tz[state]) || 'UTC';
  const strips = spots.map((s) => weekStrip(file.days[s.slug], nowMs, tzOf(s.state)));
  const today = localDate(nowMs, tzOf(spots[0].state));
  const labels = strips[0].map((c) => c.label);

  return (
    <div data-my-week>
      <p className="text-[14px] lg:text-[15px] leading-5 text-sea-soft">{spotsLabel(spots.map((s) => s.state))}</p>
      <p className="mt-1 font-cond font-bold text-[22px] lg:text-[30px] leading-[1.02] text-white min-h-[2.04em]" data-week-headline>
        {weekHeadline(strips, today)}
      </p>
      <div className="mt-3 lg:mt-4" role="table" aria-label="Your spots, day by day">
        <div role="row" className="grid grid-cols-[minmax(0,1.6fr)_repeat(5,minmax(0,1fr))] lg:grid-cols-[150px_repeat(5,minmax(0,1fr))] gap-1.5 lg:gap-2 pb-1.5 text-[12px] lg:text-[13px] leading-4 text-sea-soft">
          {/* The spot column's header: in the grid (an sr-only cell would leave it, shifting the
              day labels left), read by screen readers, not shown. */}
          <span role="columnheader" className="text-transparent select-none">Spot</span>
          {labels.map((l, i) => <span key={i} role="columnheader" className="text-center">{l}</span>)}
        </div>
        {spots.map((s, i) => (
          <SpotRow key={s.slug} slug={s.slug} name={s.name} now={ratings[s.slug]} cells={strips[i]} />
        ))}
      </div>
      {/* The basis legend and the link to every saved spot share one line; the link's tap area is
          44px (.tap-44) though it reads as a line of text. */}
      <div className="mt-2.5 min-h-[20px] flex flex-wrap items-center justify-between gap-x-4 gap-y-1">
        <StripLegend bases={strips.flat().map((c) => c.basis)} inverse className="" />
        <Link href="/my-spots" className="tap-44 text-[14px] leading-5 text-white underline underline-offset-4 decoration-white/40 hover:decoration-white">
          {all.length > spots.length ? `All ${all.length} saved spots` : 'Your saved spots'}
        </Link>
      </div>
    </div>
  );
}

function SpotRow({ slug, name, now, cells }: {
  slug: string;
  name: string;
  now: HeroRatings[string] | undefined;
  cells: StripCell[];
}) {
  const [stars, ft, basis] = now ?? [null, null, null];
  return (
    <div role="row" className="mine-row grid grid-cols-[minmax(0,1.6fr)_repeat(5,minmax(0,1fr))] lg:grid-cols-[150px_repeat(5,minmax(0,1fr))] gap-1.5 lg:gap-2 items-center h-[46px] border-t border-sea-line" data-my-week-spot={slug}>
      <Link role="rowheader" href={`/spot/${slug}`} className="min-w-0 py-1 hover:underline underline-offset-2">
        {/* Two lines for a long name on a phone ("Manasquan Inlet"), one on a wide screen. */}
        <span className="block font-semibold text-[14px] lg:text-[16px] leading-[16px] lg:leading-tight text-white line-clamp-2 lg:line-clamp-1">{name}</span>
        <span className="block text-[12px] leading-tight text-sea-soft truncate">
          Now {fmtHeightRange(ft)} <HeightBasisMark basis={basis} inverse />, {scaleFor(stars).word.toLowerCase()}
        </span>
      </Link>
      {cells.map((c) => (
        <div key={c.date} role="cell">
          <DayChip label={c.label} stars={c.stars} ft={c.ft} basis={c.basis} />
        </div>
      ))}
    </div>
  );
}

/** The band's returning side before the data is here: the same boxes, empty. The CSS shows as
 *  many rows as the pre-paint script counted (app/globals.css). */
export function MyWeekPlaceholder() {
  return (
    <div aria-hidden data-my-week-placeholder>
      <div className="h-5 w-40 rounded bg-white/10" />
      <div className="mt-1 text-[22px] lg:text-[30px] h-[2.04em] w-[85%] rounded bg-white/10" />
      <div className="mt-3 lg:mt-4 h-[22px]" />
      <div className="mine-rows">
        {Array.from({ length: MY_SPOTS_HOME_MAX }, (_, i) => (
          <div key={i} className="mine-row grid grid-cols-[minmax(0,1.6fr)_repeat(5,minmax(0,1fr))] lg:grid-cols-[150px_repeat(5,minmax(0,1fr))] gap-1.5 lg:gap-2 items-center h-[46px] border-t border-sea-line">
            <span className="h-4 w-24 rounded bg-white/10" />
            {Array.from({ length: STRIP_LEN }, (_, j) => <span key={j} className="h-10 rounded-[3px] bg-white/10" />)}
          </div>
        ))}
      </div>
      <div className="mt-2.5 h-5" />
    </div>
  );
}
