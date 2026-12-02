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
      <div className="rounded-[4px] border border-sea-line bg-sea-card p-6 lg:p-7 text-sea-soft" data-best-swell>
        <p className="text-[15px]">Best swell in the country this week</p>
        <p className="mt-3 text-white text-[17px]">No rated forecast hours right now. Check back after the next forecast run.</p>
      </div>
    );
  }
  const strip = zoneStrip(zone, nowMs);
  const best = bestDay(upcomingDays(zone, nowMs));
  const state = best?.spots[0]?.state ?? null;
  return (
    <div className="rounded-[4px] border border-sea-line bg-sea-card p-5 lg:p-7" data-best-swell>
      <p className="text-[14px] lg:text-[15px] text-sea-soft">Best swell in the country this week</p>
      <h2 className="mt-1.5 font-cond font-bold text-[28px] lg:text-[32px] leading-tight text-white">{zone.label}</h2>
      <p className="mt-1.5 text-[15px] lg:text-[16px] leading-snug text-white/95 max-w-[34rem]">
        <SegText segs={compactSentence(zone, nowMs)} inverse />
      </p>
      <div className="mt-5 grid grid-cols-5 gap-1.5 lg:gap-2">
        {strip.map((d) => (
          <div key={d.date} className="text-center">
            <div className="text-[12px] lg:text-[13px] text-sea-soft mb-1.5">{d.label}</div>
            <DayChip label={d.label} stars={d.stars} ft={d.ft} basis={d.basis} wide />
          </div>
        ))}
      </div>
      <StripLegend bases={strip.map((d) => d.basis)} inverse />
      {state && (
        <Link href={`/region/${regionSlug(state)}`} className="mt-2 inline-flex items-center min-h-[44px] text-[15px] text-white underline-offset-4 hover:underline">
          {state} forecast &rarr;
        </Link>
      )}
    </div>
  );
}
