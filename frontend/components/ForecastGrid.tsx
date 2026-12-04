'use client';

import { useEffect, useRef, useState } from 'react';
import type { Forecast, Spot } from '@/lib/types';
import { rowHolds, useScrubTime } from './ChartScrub';
import { CLAIMED_FORECAST_DAYS, CLAIMED_FORECAST_LABEL } from '@/lib/forecastClaim';
import { tierFromStars, classifyWind, windQualityClass, windQualityLabel } from '@/lib/ratings';
import { degToCardinal, fmtSec, msToMph } from '@/lib/formatting';
import { dayKey, fmtDay, fmtShortTime, isThreeHourMark, zoneAbbrs } from '@/lib/spotTime';
import { shownTrain } from '@/lib/shownPeriod';
import { HEADLINE_HEIGHT_COLUMN } from '@/lib/heightBasis';
import { CompassArrow } from './CompassArrow';
import { StarRating } from './StarRating';
import { scaleFor } from '@/lib/design';
import { SwellCompass } from './SwellCompass';
import { MoreToTheRight, SWIPE_HINT, useMoreToTheRight } from './WideScroll';

// 3-hour buckets matching MSW's row density. interpret writes hourly
// rows; sample every 3rd LOCAL hour (midnight, 3am, 6am, ... at the spot) so the grid is
// scannable, not overwhelming. Sampling on UTC hours gave 1am, 4am, 7am in Central time.
function bucket3hr(rows: Forecast[], timeZone: string): Forecast[] {
  return rows.filter((r) => isThreeHourMark(r.valid_time, timeZone));
}

function groupByDay(rows: Forecast[], timeZone: string): Array<{ day: string; rows: Forecast[] }> {
  const groups = new Map<string, Forecast[]>();
  for (const r of rows) {
    const k = dayKey(r.valid_time, timeZone);
    if (!groups.has(k)) groups.set(k, []);
    groups.get(k)!.push(r);
  }
  return Array.from(groups.entries()).map(([day, rs]) => ({ day, rows: rs }));
}

/**
 * "Best window" detector — flags any 3-hour block whose rating is
 * 2+ stars higher than the average of the surrounding two blocks
 * (one before, one after). Used to draw a subtle left-border accent
 * on the row so the eye lands on the best surf time of each day.
 */
function isBestWindow(rows: Forecast[], idx: number): boolean {
  const cur = rows[idx]?.stars ?? 0;
  if (cur < 2) return false;
  const prev = rows[idx - 1]?.stars;
  const next = rows[idx + 1]?.stars;
  const neighbors: number[] = [];
  if (typeof prev === 'number') neighbors.push(prev);
  if (typeof next === 'number') neighbors.push(next);
  if (neighbors.length === 0) return false;
  const avg = neighbors.reduce((a, b) => a + b, 0) / neighbors.length;
  return cur - avg >= 2;
}

// Default forecast window when collapsed — about 48h of 3-hour blocks.
// Show-full reveals the rest of whatever the feed holds.
const COLLAPSED_HOURS = 48;

export function ForecastGrid({
  forecasts,
  offshoreDeg,
  windowArcs,
  facingDeg,
  timeZone,
}: {
  forecasts: Forecast[];
  offshoreDeg: number | null | undefined;
  /** The spot's swell window, which the shown train reads (lib/shownPeriod.ts). */
  windowArcs: Spot['swell_window_arcs'];
  facingDeg: Spot['orientation_deg'];
  /** The spot's IANA time zone (lib/spotTime.ts): every time in the grid is local to it. */
  timeZone: string;
}) {
  const [expanded, setExpanded] = useState(false);
  // The hour picked on the 48-hour charts (components/ChartScrub): its 3-hour row is highlighted.
  const scrubT = useScrubTime();
  const scrollRef = useRef<HTMLDivElement | null>(null);
  const moreToTheRight = useMoreToTheRight(scrollRef);
  // The column header's real height, so each day header sticks right under it: on a phone a
  // header label can wrap ("SURF (FT)" in a 60 px column), and a fixed guess let the day header
  // slide beneath it. Re-measured on resize. 32 px until measured.
  const headRef = useRef<HTMLDivElement | null>(null);
  const [headH, setHeadH] = useState(32);
  useEffect(() => {
    const el = headRef.current;
    if (!el) return;
    const update = () => setHeadH(Math.round(el.getBoundingClientRect().height));
    update();
    const ro = typeof ResizeObserver !== 'undefined' ? new ResizeObserver(update) : null;
    ro?.observe(el);
    return () => ro?.disconnect();
  }, []);

  const sampled = bucket3hr(forecasts, timeZone);
  const fullDays = groupByDay(sampled, timeZone).slice(0, 7);
  const visibleSampled = expanded
    ? sampled
    : sampled.filter((r) => {
        const dt = new Date(r.valid_time).getTime() - Date.now();
        return dt <= COLLAPSED_HOURS * 3600_000;
      });
  const days = expanded ? fullDays : groupByDay(visibleSampled, timeZone);

  if (days.length === 0) {
    return (
      <div className="rounded-xl border border-ink-600 bg-ink-900 p-6 text-text-muted">
        No forecast data in the next {CLAIMED_FORECAST_DAYS} days.
      </div>
    );
  }

  return (
    // overflow-clip, not overflow-hidden: hidden would make this box the sticky headers' scroll
    // container and they would never stick to the page on a wide screen.
    <div className="rounded-[4px] border border-rule bg-white overflow-clip">
      {/* PHONES: the table is wider than the screen, so it is a box that scrolls both ways (at
          most 70% of the screen tall), the column header and each day's header sticking at its
          top, with a hint while there is more to the right. WIDE SCREENS: it fits, nothing
          scrolls inside it, and the headers stick to the page under the 56 px site header. */}
      {/* PHONES: the table is wider than the screen; say so in a line of its own above it, so the
          words never sit over a header (they used to float over "Surf (ft)"). It is always there
          below lg, where the table is always wider than the screen, so nothing moves. */}
      <div className="lg:hidden px-3 py-1.5 text-right text-[12px] font-medium text-ink2-muted border-b border-rule" data-swipe-hint>
        {SWIPE_HINT}
      </div>
      <div className="relative" style={{ '--grid-head': `${headH}px` } as React.CSSProperties}>
      <div ref={scrollRef} className="overflow-auto max-h-[70vh] lg:max-h-none lg:overflow-visible scrollbar-hidden" data-forecast-scroll>
        <div className="min-w-[760px] w-full">
          {/* Header row */}
          <div ref={headRef} className="sticky top-0 lg:top-[70px] z-20 grid grid-cols-[80px_120px_minmax(56px,1fr)_minmax(56px,1fr)_minmax(140px,2.2fr)_minmax(160px,2.8fr)_minmax(80px,1.2fr)] gap-2 px-3 py-2 text-[13px] font-semibold text-ink2-muted border-b border-ink-600 bg-ink-900">
            <div className="sticky left-0 z-10 bg-ink-900 -ml-3 pl-3">Time</div>
            <div className="sticky left-[80px] z-10 bg-ink-900">Rating</div>
            <div className="text-right">{HEADLINE_HEIGHT_COLUMN}</div>
            <div className="text-right">Period</div>
            <div>Swell</div>
            <div>Wind</div>
            <div className="text-right">Tide</div>
          </div>

          {days.map(({ day, rows }) => (
            <div key={day}>
              <div className="px-3 py-1.5 text-[13px] font-semibold text-ink2-muted bg-ground border-b border-ink-600 sticky top-[var(--grid-head)] lg:top-[calc(70px+var(--grid-head))] z-[15]" data-day-header>
                {/* Pinned left too, so the day stays in view when the table is scrolled sideways. */}
                <span className="sticky left-3">
                {fmtDay(rows[0].valid_time, timeZone)}
                {', '}
                {zoneAbbrs(rows.map((r) => r.valid_time), timeZone).join(' / ')}
                </span>
              </div>
              {rows.map((r, idx) => {
                const tier = tierFromStars(r.stars);
                const { tp, dp } = shownTrain(r, windowArcs, facingDeg);
                const wMph = msToMph(r.wind_speed);
                const wQ = classifyWind(r.wind_dir, offshoreDeg ?? null);
                const tideUp = idx + 1 < rows.length
                  ? (rows[idx + 1].tide_level_ft ?? null)
                  : null;
                const tideTrend =
                  r.tide_level_ft !== null && r.tide_level_ft !== undefined &&
                  tideUp !== null && tideUp !== undefined
                    ? tideUp > r.tide_level_ft + 0.05
                      ? 'up'
                      : tideUp < r.tide_level_ft - 0.05
                        ? 'down'
                        : 'flat'
                    : null;

                const best = isBestWindow(rows, idx);

                // Row stripe — alternating zebra, MSW-style. White rows
                // and #F8FAFC (ink-900 in the new palette) every other row.
                const picked = rowHolds(new Date(r.valid_time).getTime(), null, scrubT);
                const rowBg = picked ? 'bg-[#E1EEF3]' : idx % 2 === 0 ? 'bg-white' : 'bg-ink-900';

                return (
                  <div
                    key={r.valid_time}
                    data-scrub-row={picked ? '' : undefined}
                    className={`relative grid grid-cols-[80px_120px_minmax(56px,1fr)_minmax(56px,1fr)_minmax(140px,2.2fr)_minmax(160px,2.8fr)_minmax(80px,1.2fr)] gap-2 px-3 py-1 border-b border-ink-600 text-xs leading-tight ${rowBg} hover:bg-ink-800 transition-colors`}
                    style={
                      best
                        ? {
                            boxShadow: `inset 3px 0 0 ${tier.hex}`,
                          }
                        : undefined
                    }
                  >
                    <div className={`sticky left-0 z-10 ${rowBg} -ml-3 pl-3 text-text-secondary font-mono flex items-center`}>
                      {fmtShortTime(r.valid_time, timeZone)}
                    </div>
                    <div className={`sticky left-[80px] z-10 ${rowBg} flex items-center`}>
                      {/* The site's rating scale (lib/design.ts scaleFor), with ink stars, or
                          white on the dark "good" step, so they read on every colour. */}
                      <span className={`flex items-center justify-center w-full h-5 rounded-[3px] ${scaleFor(r.stars).className}`} data-rating-cell={scaleFor(r.stars).key}>
                        <StarRating score={r.stars} size="sm" tone={scaleFor(r.stars).key === 'good' ? 'white' : 'ink'} />
                      </span>
                    </div>
                    <div className="text-right font-bold tabular-nums text-text-primary flex items-center justify-end">
                      {r.face_ft !== null && r.face_ft !== undefined
                        ? `${r.face_ft.toFixed(1)}`
                        : '—'}
                    </div>
                    <div className="text-right text-text-secondary tabular-nums flex items-center justify-end">
                      {fmtSec(tp)}
                    </div>
                    <div className="flex items-center gap-1.5">
                      <SwellCompass deg={dp} size={20} />
                      <span className="text-text-primary tabular-nums">
                        {degToCardinal(dp)}
                      </span>
                      <span className="text-[11px] text-text-muted tabular-nums">
                        {dp !== null && dp !== undefined
                          ? `${dp.toFixed(0)}°`
                          : ''}
                      </span>
                    </div>
                    <div className="flex items-center gap-1.5">
                      <CompassArrow deg={r.wind_dir} size={12} variant="wind" showLabel={false} />
                      <span className="font-bold tabular-nums text-text-primary">
                        {wMph !== null ? `${wMph.toFixed(0)}` : '—'}
                      </span>
                      <span className="text-text-muted">mph</span>
                      {wQ !== 'unknown' && (
                        <span className={`px-1 rounded-[3px] text-[11px] font-medium ${windQualityClass(wQ)}`}>
                          {windQualityLabel(wQ)}
                        </span>
                      )}
                    </div>
                    <div className="text-right text-text-secondary tabular-nums flex items-center justify-end gap-1">
                      {r.tide_level_ft !== null && r.tide_level_ft !== undefined
                        ? `${r.tide_level_ft.toFixed(1)}ft`
                        : '—'}
                      {tideTrend === 'up' && <span className="text-cyan-500">↑</span>}
                      {tideTrend === 'down' && <span className="text-cyan-500">↓</span>}
                    </div>
                  </div>
                );
              })}
            </div>
          ))}
        </div>
      </div>
      <MoreToTheRight state={moreToTheRight} at="none" />
      </div>

      {/* Show-full toggle. Hidden when there's no extra data beyond the
          collapsed window (e.g. data feed shorter than 48h). */}
      {fullDays.length > days.length && !expanded && (
        <button
          type="button"
          onClick={() => setExpanded(true)}
          className="w-full px-4 py-3 text-sm font-bold text-link min-h-[44px] hover:bg-ground border-t border-rule transition"
        >
          Show full {CLAIMED_FORECAST_LABEL} forecast
        </button>
      )}
      {expanded && (
        <button
          type="button"
          onClick={() => setExpanded(false)}
          className="w-full px-4 py-3 text-sm font-bold text-text-secondary hover:bg-ink-800 hover:text-link border-t border-ink-600 transition"
        >
          Show only next 48 hours
        </button>
      )}
    </div>
  );
}
