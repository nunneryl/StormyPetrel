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
      <div className="rounded-[4px] border border-sea-line p-4 lg:p-5 text-sea-soft" data-best-swell>
        <p className="text-[13px] lg:text-[14px]">Best swell in the country this week</p>
        <p className="mt-2 text-white text-[15px]">No rated forecast hours right now. Check back after the next forecast run.</p>
      </div>
    );
  }
  const strip = zoneStrip(zone, nowMs);
  const best = bestDay(upcomingDays(zone, nowMs));
  const state = best?.spots[0]?.state ?? null;
  return (
    <div className="rounded-[4px] border border-sea-line px-4 py-3.5 lg:px-5 lg:py-4" data-best-swell>
      <p className="text-[13px] lg:text-[14px] text-sea-soft">Best swell in the country this week</p>
      <h2 className="mt-0.5 font-cond font-bold text-[20px] lg:text-[22px] leading-tight text-white">{zone.label}</h2>
      <p className="mt-1 text-[14px] lg:text-[15px] leading-snug text-white/90 max-w-[34rem]">
        <SegText segs={compactSentence(zone, nowMs)} inverse />
      </p>
      <div className="mt-3 grid grid-cols-5 gap-1.5 lg:gap-2">
        {strip.map((d) => (
          <div key={d.date} className="text-center">
            <div className="text-[12px] text-sea-soft mb-1">{d.label}</div>
            <DayChip label={d.label} stars={d.stars} ft={d.ft} basis={d.basis} wide />
          </div>
        ))}
      </div>
      <div className="mt-2 min-h-[20px] flex flex-wrap items-center justify-between gap-x-4 gap-y-1">
        <StripLegend bases={strip.map((d) => d.basis)} inverse className="" />
        {state && (
          <Link href={`/region/${regionSlug(state)}`} className="tap-44 text-[14px] leading-5 text-white underline underline-offset-4 decoration-white/40 hover:decoration-white">
            {state} forecast
          </Link>
        )}
      </div>
    </div>
  );
}
