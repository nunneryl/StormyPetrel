import Link from 'next/link';
import { regionSlug } from '@/lib/regionSlug';
import { bestDay, compactSentence, upcomingDays, zoneStrip, type Bulletin } from '@/lib/swellBulletin';
import { DayChip, StripLegend } from './DayChip';
import { SegText } from './SegText';

/**
 * "Best swell in the country this week": the zone whose best upcoming day rates highest (then the
 * biggest), from the swell bulletins (lib/swellBulletin.ts rankedZones), with its sentence and its
 * five days. It links to the region page of the state its best spot is in.
 */
export function BestSwellCard({ zone, nowMs }: { zone: Bulletin | null; nowMs: number }) {
  if (!zone) {
    return (
      <div className="rounded-[4px] border border-rule bg-white p-4 lg:p-5 text-ink2-muted" data-best-swell>
        <p className="text-[13px] lg:text-[14px]">Best swell in the country this week</p>
        <p className="mt-2 text-ink2 text-[15px]">No rated forecast hours right now. Check back after the next forecast run.</p>
      </div>
    );
  }
  const strip = zoneStrip(zone, nowMs);
  const best = bestDay(upcomingDays(zone, nowMs));
  const state = best?.spots[0]?.state ?? null;
  return (
    <div className="rounded-[4px] border border-rule bg-white px-4 py-3.5 lg:px-5 lg:py-4" data-best-swell>
      <p className="text-[13px] lg:text-[14px] text-ink2-muted">Best swell in the country this week</p>
      <h2 className="mt-0.5 font-cond font-bold text-[20px] lg:text-[22px] leading-tight text-ink2">{zone.label}</h2>
      <p className="mt-1 text-[14px] lg:text-[15px] leading-snug text-ink2 max-w-[34rem]">
        <SegText segs={compactSentence(zone, nowMs)} />
      </p>
      <div className="mt-3 grid grid-cols-5 gap-1.5 lg:gap-2">
        {strip.map((d) => (
          <div key={d.date} className="text-center">
            <div className="text-[12px] text-ink2-muted mb-1">{d.label}</div>
            <DayChip label={d.label} stars={d.stars} ft={d.ft} basis={d.basis} wide />
          </div>
        ))}
      </div>
      <div className="mt-2 min-h-[20px] flex flex-wrap items-center justify-between gap-x-4 gap-y-1">
        <StripLegend bases={strip.map((d) => d.basis)} className="" />
        {state && (
          <Link href={`/region/${regionSlug(state)}`} className="tap-44 text-[14px] leading-5 text-link underline underline-offset-4 decoration-link/40 hover:decoration-link">
            {state} forecast
          </Link>
        )}
      </div>
    </div>
  );
}
