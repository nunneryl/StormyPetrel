import Link from 'next/link';
import type { HeightBasis } from '@/lib/heightBasis';
import { DayChip, StripLegend } from './home/DayChip';

/**
 * Five days as slim chips (components/home/DayChip.tsx): each day's best rating as its colour and
 * word, and its height, with the strip's basis legend under it. The light version of the
 * homepage's strips, for the spot page (above its hour-by-hour grid) and the region page's swell
 * outlook. `label` is "Today", "Tomorrow" or the short weekday.
 */
export type WeekStripDay = { key: string; label: string; stars: number | null; ft: number | null; basis: HeightBasis | null };

export function WeekStrip({ days, ariaLabel, ratingsHref }: {
  days: readonly WeekStripDay[]; ariaLabel: string;
  /** The spot page's "What the ratings mean", on the legend line. */
  ratingsHref?: string;
}) {
  if (days.length === 0) return null;
  return (
    <div data-week-strip>
      <ol className="grid grid-cols-5 gap-1.5 sm:gap-2 max-w-[640px]" aria-label={ariaLabel}>
        {days.map((d) => (
          <li key={d.key} className="text-center min-w-0">
            <div className="text-[12px] text-ink2-muted mb-1 truncate">{d.label}</div>
            <DayChip label={d.label} stars={d.stars} ft={d.ft} basis={d.basis} wide />
          </li>
        ))}
      </ol>
      <StripLegend bases={days.map((d) => d.basis)}>
        {ratingsHref && (
          <Link href={ratingsHref} className="tap-44 text-link hover:underline">
            What the ratings mean
          </Link>
        )}
      </StripLegend>
    </div>
  );
}
