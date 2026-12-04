import Link from 'next/link';
import { scaleFor } from '@/lib/design';
import { regionSlug } from '@/lib/regionSlug';
import type { DailyReport } from '@/lib/reports';
import { compactSentence, localDate, rankedZones, weekday, type Bulletin } from '@/lib/swellBulletin';
import { HomeHeading } from './HomeHeading';
import { SegText } from './SegText';

/**
 * "Swell outlook": the swell bulletins and the daily reports in one list. One row per zone with a
 * rated day ahead, best first (lib/swellBulletin.ts rankedZones), at most SWELL_OUTLOOK_MAX: a chip
 * with the zone's best day and that day's rating (its colour and its word), the zone's name, its
 * bulletin sentence (compactSentence: the rating is on the chip), and the whole row links to the
 * zone's latest daily report (or, before the first report, to its main state's region page).
 *
 * docs/ux_principles.md: cognitive load (five rows), Fitts (each row is one big link), proximity
 * (the chip, the name and the sentence in one row).
 */
export const SWELL_OUTLOOK_MAX = 5;

export function SwellOutlook({ zones, reports, nowMs }: { zones: Bulletin[]; reports: DailyReport[]; nowMs: number }) {
  const rows = rankedZones(zones, nowMs).slice(0, SWELL_OUTLOOK_MAX);
  const reportOf = new Map(reports.map((r) => [r.region, r] as const));
  return (
    <section data-swell-outlook aria-labelledby="swell-outlook-h">
      <HomeHeading id="swell-outlook-h" title="Swell outlook" href="/reports" link="Today's reports" shortLink="Reports" />
      {rows.length === 0 ? (
        <p className="py-6 text-[15px] text-ink2-muted">No rated forecast hours anywhere right now. Check back after the next forecast run.</p>
      ) : (
        <ul className="border-t border-rule">
          {rows.map(({ b, best }) => {
            const step = scaleFor(best.stars);
            const today = localDate(nowMs, b.time_zone);
            const day = best.date === today ? 'Today' : weekday(best.date, 'short');
            const report = reportOf.get(b.key);
            const state = best.spots[0]?.state;
            const href = report ? `/reports/${report.report_date}/${report.region}` : state ? `/region/${regionSlug(state)}` : '/reports';
            return (
              <li key={b.key} className="border-b border-rule">
                <Link href={href} className="flex gap-4 py-3.5 group" data-week-zone={b.key}>
                  <span
                    className={`shrink-0 w-[62px] lg:w-[74px] h-[46px] rounded-[3px] flex flex-col items-center justify-center font-cond leading-none ${step.className}`}
                    aria-label={`Best ${day === 'Today' ? 'today' : weekday(best.date, 'long')}: ${step.word.toLowerCase()}`}
                    role="img"
                  >
                    <span className="font-bold text-[16px]">{day}</span>
                    <span className="mt-1 font-semibold text-[11px]">
                      <span className="lg:hidden">{step.short}</span>
                      <span className="hidden lg:inline">{step.word.length > 6 ? step.short : step.word}</span>
                    </span>
                  </span>
                  <span className="min-w-0">
                    <span className="block font-semibold text-[16px] text-ink2 group-hover:text-link">{b.label}</span>
                    <span className="block mt-0.5 text-[15px] leading-snug text-ink2-muted">
                      <SegText segs={compactSentence(b, nowMs)} />
                    </span>
                  </span>
                </Link>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
