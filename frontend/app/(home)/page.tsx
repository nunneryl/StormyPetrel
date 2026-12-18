import Link from 'next/link';
import type { Metadata } from 'next';
import { regionSlug } from '@/lib/regionSlug';
import { fetchSpotsWithLatest } from '@/lib/queries';
import { HeroSearch, type HeroRatings } from '@/components/HeroSearch';
import { fetchZoneBulletins } from '@/lib/bulletins';
import { fetchHazards } from '@/lib/hazards';
import { fetchNews } from '@/lib/news';
import { SurfNews } from '@/components/SurfNews';
import { HazardBar } from '@/components/home/HazardBar';
import { MyWeek } from '@/components/home/MyWeek';
import { SwellOutlook } from '@/components/home/SwellOutlook';
import { HomeHeading } from '@/components/home/HomeHeading';
import { HeightBasisMark } from '@/components/HeightBasisMark';
import { fmtHeightRange, fmtSec, msToMph } from '@/lib/formatting';
import { shownTrain } from '@/lib/shownPeriod';
import { heightBasis } from '@/lib/heightBasis';
import type { SpotWithLatest } from '@/lib/types';
import { fetchLatestReports } from '@/lib/reports';
import { NOAA_SOURCES, RATED_SPOT_COUNT } from '@/lib/siteDescription';
import { topRated } from '@/lib/ratings';
import { scaleFor } from '@/lib/design';
import { prePaintScript } from '@/lib/mySpots';
import { STATE_ABBR } from '@/lib/swellBulletin';
import { ldJson, siteJsonLd } from '@/lib/structuredData';
import { SHARE_IMAGES } from '@/lib/shareImage';

export const revalidate = 900;
// Static, and regenerated on the revalidate period where there is one: the root layout reads the
// spots past the Data Cache (lib/queries.ts fetchAllSpots), which would otherwise render this
// page on every request.
export const dynamic = 'force-static';

export const metadata: Metadata = {
  title: {
    absolute: `Stormy Petrel — Free Surf Forecasts for ${RATED_SPOT_COUNT} US Spots`,
  },
  description:
    `Free surf forecasts with wave height, swell direction, wind, and tide. No paywall. Built on NOAA ${NOAA_SOURCES} data.`,
  alternates: { canonical: '/' },
  openGraph: { images: SHARE_IMAGES,
    title: `Stormy Petrel — Free Surf Forecasts for ${RATED_SPOT_COUNT} US Spots`,
    description:
      `Free surf forecasts with wave height, swell direction, wind, and tide. No paywall. Built on NOAA ${NOAA_SOURCES} data.`,
    type: 'website',
  },
};

/** The first visit's region buttons under the search, in this order, then "All regions". */
const POPULAR_REGIONS = ['California', 'Hawaii', 'New Jersey', 'Florida', 'New York'];

/** "Good right now": how many spots, and the rating the first must reach to be called good. */
const RIGHT_NOW_MAX = 5;
const GOOD_STARS = 4;

/**
 * THE HOMEPAGE, in the 2026 design (lib/design.ts, the approved mockups), top to bottom:
 *   the header (components/SiteNav), the one-line NWS hazard bar while a warning is active, the
 *   top band on the light page background (a returning visitor's saved spots and their week across
 *   the band's full width; for a first visit the headline, search, region buttons and a prompt to
 *   save spots, compact), "Good right now" beside "Swell outlook" (five rows each, stacked on a
 *   phone), surf news, and the states with their spot counts, then the footer. The top band no
 *   longer carries a best-swell card: it repeated the first "Swell outlook" row.
 *
 * docs/ux_principles.md: serial position (what people come for first: their spots, then the best
 * now and the week), Doherty (static, and the band decides its side before it paints), Fitts
 * (every row and link is at least 44px), Von Restorff (amber is the warnings' alone).
 */
export default async function HomePage() {
  const nowMs = Date.now();
  const [spots, reports, bulletins, hazards, news] = await Promise.all([
    fetchSpotsWithLatest(),
    fetchLatestReports(),
    fetchZoneBulletins(),
    fetchHazards(nowMs),
    fetchNews(nowMs),
  ]);
  // Each state's time zone, its spots' most common one, for the hazard bar's end time.
  const tzCount = new Map<string, Map<string, number>>();
  for (const s of spots) {
    if (!s.state || !s.time_zone) continue;
    const m = tzCount.get(s.state) ?? new Map<string, number>();
    m.set(s.time_zone, (m.get(s.time_zone) ?? 0) + 1);
    tzCount.set(s.state, m);
  }
  const tzByState: Record<string, string> = {};
  for (const [state, m] of tzCount) tzByState[state] = [...m].sort((a, b) => b[1] - a[1])[0][0];

  // The best RATED spots right now (lib/ratings topRated): a spot with no rating cannot be one of
  // them, and when nothing is rated the list says so.
  const rightNow: SpotWithLatest[] = topRated(spots, (s) => s.latest?.stars, RIGHT_NOW_MAX);
  const allGood = rightNow.length > 0 && (rightNow[0].latest?.stars ?? 0) >= GOOD_STARS;

  // "Browse by region": every state with its spot count, most spots first.
  const counts = new Map<string, number>();
  for (const s of spots) if (s.state) counts.set(s.state, (counts.get(s.state) ?? 0) + 1);
  const states = [...counts].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));

  // The search's result rows and the saved spots' "Now" show each spot's rating and height. The
  // names come from the one shared list (components/SpotSearchList); only these values go with
  // this page, for the spots that have them, the height to the hundredth.
  const ratings: HeroRatings = {};
  for (const s of spots) {
    if (!s.latest) continue;
    const face = s.latest.face_ft;
    ratings[s.slug] = [s.latest.stars ?? null, face === null || face === undefined ? null : Math.round(face * 100) / 100, heightBasis(s.latest)];
  }

  return (
    <div className="font-barlow bg-ground text-ink2">
      <HazardBar hazards={hazards} nowMs={nowMs} tzByState={tzByState} />

      {/* WebSite + Organization: the site name and logo Google shows (lib/structuredData.ts). */}
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: ldJson(siteJsonLd()) }} />

      {/* Decides the band's side before it paints (lib/mySpots.ts prePaintScript). */}
      <script dangerouslySetInnerHTML={{ __html: prePaintScript() }} />

      {/* THE TOP BAND: a returning visitor's spots and week across the band's full width
          (components/home/MyWeek), or for a first visit the headline, search, region buttons and
          how to save spots; app/globals.css shows one side, decided before paint. */}
      <section className="bg-ground text-ink2" data-top-band>
        <div className="mx-auto max-w-[1280px] px-4 sm:px-6 lg:px-10 pt-4 pb-5 lg:pt-5 lg:pb-6">
          <div className="band-first" data-first-visit>
            {/* Desktop: the headline and search on the left, the regions and the save prompt on
                the right, both on one baseline, so the band stays short. Phone: one column. */}
            <div className="lg:grid lg:grid-cols-2 lg:gap-12 lg:items-end">
              <div className="min-w-0">
                <p className="text-[14px] lg:text-[15px] leading-5 text-ink2-muted">Free forecasts for {RATED_SPOT_COUNT} US surf spots</p>
                <h1 className="mt-1 font-cond font-bold text-[24px] lg:text-[32px] leading-[1.05]">Where&rsquo;s the surf this week?</h1>
                <div className="mt-3 lg:mt-4 max-w-[560px]">
                  <HeroSearch ratings={ratings} />
                </div>
              </div>
              <div className="min-w-0">
                {/* The popular regions, one tap from the first screen; each 44px tall. */}
                <ul className="mt-3 lg:mt-0 flex flex-wrap gap-2" aria-label="Popular regions" data-popular-regions>
                  {POPULAR_REGIONS.filter((r) => counts.has(r)).map((r) => (
                    <li key={r}>
                      <Link href={`/region/${regionSlug(r)}`} className="inline-flex items-center h-11 px-3.5 rounded-[4px] border border-rule bg-white text-[14px] font-medium text-ink2 hover:border-link hover:text-link transition">
                        {r}
                      </Link>
                    </li>
                  ))}
                  <li>
                    <Link href="/regions" className="inline-flex items-center h-11 px-3.5 rounded-[4px] border border-rule bg-white text-[14px] font-medium text-ink2 underline-offset-4 hover:underline hover:border-link hover:text-link transition">
                      All regions
                    </Link>
                  </li>
                </ul>
                <SavePrompt className="flex mt-3" />
              </div>
            </div>
          </div>
          <div className="band-mine">
            {/* Its placeholder is in the static HTML; the browser fills it (MyWeek). */}
            <MyWeek ratings={ratings} />
          </div>
        </div>
      </section>

      <div className="mx-auto max-w-[1280px] px-4 sm:px-6 lg:px-10 pt-9 lg:pt-12 pb-12 lg:pb-16 space-y-11 lg:space-y-14">
        <div className="grid gap-11 lg:gap-12 lg:grid-cols-2 lg:items-start">
          {/* "Good right now": the best rated spots this hour, each with its rating's colour and
              word, its height and basis, period and wind. */}
          <section data-right-now aria-labelledby="right-now-h">
            <HomeHeading id="right-now-h" title={allGood ? 'Good right now' : 'Best right now'} href="/map" link="See them on the map" shortLink="Map" />
            <div className="rounded-[4px] border border-rule bg-white overflow-hidden">
              {rightNow.length === 0 && (
                <div className="px-4 py-6 text-[15px] text-ink2-muted text-center" data-best-now-empty>
                  No spot has a current rating right now. Check back shortly.
                </div>
              )}
              {rightNow.map((s) => {
                const f = s.latest;
                const basis = heightBasis(f);
                const { tp } = shownTrain(f, s.swell_window_arcs, s.orientation_deg);
                const wMph = msToMph(f?.wind_speed ?? null);
                const step = scaleFor(f?.stars);
                const wind = wMph !== null ? `${wMph.toFixed(0)} mph` : '—';
                const abbr = s.state ? STATE_ABBR[s.state] ?? s.state : '';
                return (
                  <Link
                    key={s.id}
                    href={`/spot/${s.slug}`}
                    className="grid grid-cols-[minmax(0,1fr)_auto_64px] lg:grid-cols-[minmax(0,1fr)_118px_84px_44px_64px] gap-3 items-center px-4 lg:px-5 min-h-[64px] lg:min-h-[69px] py-2 border-b border-rule last:border-b-0 hover:bg-ground transition group"
                    data-right-now-spot={s.slug}
                  >
                    <div className="min-w-0">
                      <div className="font-semibold text-[16px] text-ink2 group-hover:text-link truncate">{s.name}</div>
                      <div className="text-[13px] text-ink2-muted truncate">
                        <span className="lg:hidden">{[abbr, fmtSec(tp), `wind ${wind}`].filter(Boolean).join(', ')}</span>
                        <span className="hidden lg:inline">{s.state ?? ''}</span>
                      </div>
                    </div>
                    <span className={`justify-self-start inline-flex items-center px-2 h-[26px] rounded-[3px] text-[13px] font-semibold whitespace-nowrap ${step.className}`}>
                      {step.word}
                    </span>
                    <span className="flex flex-col items-end gap-0.5 font-cond">
                      <span className="font-bold text-[20px] lg:text-[22px] leading-none tabular-nums text-ink2">{fmtHeightRange(f?.face_ft ?? null)}</span>
                      <HeightBasisMark basis={basis} />
                    </span>
                    <span className="hidden lg:block text-right text-[15px] tabular-nums text-ink2-muted">{fmtSec(tp)}</span>
                    <span className="hidden lg:block text-right text-[15px] tabular-nums text-ink2-muted">{wind}</span>
                  </Link>
                );
              })}
            </div>
          </section>

          <SwellOutlook zones={bulletins} reports={reports} nowMs={nowMs} />
        </div>

        {/* Surf news: links out to surf publications, from their feeds (lib/newsCore.ts). */}
        <SurfNews items={news} />

        {/* Browse by region: every state with its spot count, a plain list. */}
        <section data-browse-regions aria-labelledby="browse-h">
          <HomeHeading id="browse-h" title="Browse by region" />
          <ul className="grid grid-cols-2 lg:grid-cols-5 gap-x-5 lg:gap-x-8">
            {states.map(([state, n]) => (
              <li key={state} className="border-b border-rule">
                <Link
                  href={`/region/${regionSlug(state)}`}
                  className="flex items-center justify-between gap-2 min-h-[44px] group"
                  data-region-card
                >
                  <span className="min-w-0 break-words font-semibold text-[15px] lg:text-[16px] leading-tight text-ink2 group-hover:text-link">{state}</span>
                  <span className="shrink-0 text-[14px] tabular-nums text-ink2-muted">
                    {n}
                    <span className="hidden lg:inline"> spot{n === 1 ? '' : 's'}</span>
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        </section>
      </div>
    </div>
  );
}

/** The first-visit prompt: tap the heart on a spot to see its week here. */
function SavePrompt({ className = '' }: { className?: string }) {
  return (
    <p className={`items-start gap-2 text-[14px] leading-snug text-ink2-muted ${className}`}>
      <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden className="shrink-0 mt-0.5 text-link" fill="none" stroke="currentColor" strokeWidth="2" strokeLinejoin="round">
        <path d="M12 20.5s-7.5-4.6-9.3-9.2C1.4 8 3.4 4.5 6.9 4.5c2.1 0 3.6 1.2 5.1 3 1.5-1.8 3-3 5.1-3 3.5 0 5.5 3.5 4.2 6.8-1.8 4.6-9.3 9.2-9.3 9.2z" />
      </svg>
      <span>
        Tap the heart on any spot to save it. Your spots and the days ahead will show here.
      </span>
    </p>
  );
}
