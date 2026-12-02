import Image from 'next/image';
import { regionSlug } from '@/lib/regionSlug';
import Link from 'next/link';
import type { Metadata } from 'next';
import { fetchSpotsWithLatest } from '@/lib/queries';
import { HeroSearch, type HeroRatings } from '@/components/HeroSearch';
import { MySpots } from '@/components/MySpots';
import { HomeSwellBulletin } from '@/components/SwellBulletin';
import { fetchZoneBulletins } from '@/lib/bulletins';
import { HazardStrip } from '@/components/Hazards';
import { SurfNews } from '@/components/SurfNews';
import { fetchHazards } from '@/lib/hazards';
import { fetchNews } from '@/lib/news';
import { StarRating } from '@/components/StarRating';
import { ReportCard } from '@/components/ReportCard';
import { CamBadge } from '@/components/CamBadge';
import { CompassArrow } from '@/components/CompassArrow';
import { SectionHeader } from '@/components/SectionHeader';
import { HeightBasisMark } from '@/components/HeightBasisMark';
import { fmtHeightRange, fmtSec, msToMph } from '@/lib/formatting';
import { shownTrain } from '@/lib/shownPeriod';
import { HEADLINE_HEIGHT_COLUMN, heightBasis } from '@/lib/heightBasis';
import type { SpotWithLatest } from '@/lib/types';
import { fetchLatestReports } from '@/lib/reports';
import { fetchCamSlugSet } from '@/lib/cams';
import { NOAA_SOURCES, RATED_SPOT_COUNT } from '@/lib/siteDescription';
import { bestStars, topRated } from '@/lib/ratings';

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
  openGraph: {
    title: `Stormy Petrel — Free Surf Forecasts for ${RATED_SPOT_COUNT} US Spots`,
    description:
      `Free surf forecasts with wave height, swell direction, wind, and tide. No paywall. Built on NOAA ${NOAA_SOURCES} data.`,
    type: 'website',
  },
};

// Quick-access regions surfaced as pills under the hero search. Order
// matters: California / Hawaii first because they're the search bait.
const QUICK_REGIONS = ['California', 'Hawaii', 'New Jersey', 'New York'];

export default async function HomePage() {
  const nowMs = Date.now();
  const [spots, reports, camSlugs, bulletins, hazards, news] = await Promise.all([
    fetchSpotsWithLatest(),
    fetchLatestReports(),
    fetchCamSlugSet(),
    fetchZoneBulletins(),
    fetchHazards(nowMs),
    fetchNews(nowMs),
  ]);
  // Each state's time zone, its spots' most common one, for the hazard strip's end times.
  const tzCount = new Map<string, Map<string, number>>();
  for (const s of spots) {
    if (!s.state || !s.time_zone) continue;
    const m = tzCount.get(s.state) ?? new Map<string, number>();
    m.set(s.time_zone, (m.get(s.time_zone) ?? 0) + 1);
    tzCount.set(s.state, m);
  }
  const tzByState: Record<string, string> = {};
  for (const [state, m] of tzCount) tzByState[state] = [...m].sort((a, b) => b[1] - a[1])[0][0];

  // The 10 best RATED spots — even if they're all FAIR / POOR, we show them. A spot with no
  // rating cannot be among the best, so it is left out (lib/ratings topRated), and when nothing is
  // rated the table says so instead of listing spots it has no verdict on.
  const top10: SpotWithLatest[] = topRated(spots, (s) => s.latest?.stars, 10);

  // Per-state aggregation for "Browse by region": count + the best current rating among the
  // state's RATED spots, null when none is rated (the badge then reads "No data", not FLAT).
  const starsByState = new Map<string, (number | null | undefined)[]>();
  for (const s of spots) {
    if (!s.state) continue;
    const list = starsByState.get(s.state) ?? [];
    list.push(s.latest?.stars);
    starsByState.set(s.state, list);
  }
  const byState = new Map<string, { count: number; best: number | null }>(
    Array.from(starsByState, ([state, list]) => [state, { count: list.length, best: bestStars(list) }]),
  );
  const states = Array.from(byState.entries()).sort(
    (a, b) => b[1].count - a[1].count || a[0].localeCompare(b[0]),
  );

  // The search's result rows show each spot's rating and height. The names it searches come from
  // the one shared list (components/SpotSearchList); only these values go with this page, for the
  // spots that have them, the height to the hundredth.
  const ratings: HeroRatings = {};
  for (const s of spots) {
    if (!s.latest) continue;
    const face = s.latest.face_ft;
    ratings[s.slug] = [s.latest.stars ?? null, face === null || face === undefined ? null : Math.round(face * 100) / 100, heightBasis(s.latest)];
  }

  return (
    <div className="mx-auto max-w-5xl px-4 sm:px-6">
      {/* HERO — search-first. Logo overhead, big input below. The whole
          above-the-fold is this section: a surfer lands, types a name,
          and is on the forecast page in two seconds. */}
      <section className="pt-5 sm:pt-14 pb-4 sm:pb-10 flex flex-col items-center text-center gap-2.5 sm:gap-5">
        {/* 279x240 source, 2x the 139x120 it is shown at on desktop (public/brand/logo-home.png,
            cut from logo.png), served through the image optimizer. width/height carry the
            artwork's aspect, so the box is held before it loads at either height. */}
        <Image
          src="/brand/logo-home.png"
          alt="Stormy Petrel"
          width={139}
          height={120}
          priority
          className="h-[60px] sm:h-[120px] w-auto"
        />
        <h1
          className="font-bold tracking-tightish text-2xl sm:text-4xl"
          style={{ color: '#0F172A' }}
        >
          Stormy Petrel
        </h1>

        <div className="w-full max-w-2xl">
          <HeroSearch ratings={ratings} />
        </div>

        {/* Pills keep their size; .tap-44 gives each a 44px tap area, and the 10px between rows
            keeps those areas from overlapping (docs/ux_principles.md, Fitts). */}
        <div className="flex items-center gap-x-2 gap-y-2.5 flex-wrap justify-center">
          {QUICK_REGIONS.filter((r) => byState.has(r)).map((region) => (
            <Link
              key={region}
              href={`/region/${regionSlug(region)}`}
              className="tap-44 inline-flex items-center px-3.5 py-1.5 rounded-full bg-ink-900 border border-ink-600 text-sm text-text-secondary hover:text-text-primary hover:border-cyan-500 transition"
            >
              {region}
            </Link>
          ))}
          <Link
            href="/regions"
            className="tap-44 inline-flex items-center px-3.5 py-1.5 rounded-full text-sm text-cyan-600 hover:underline"
          >
            All regions →
          </Link>
        </div>
      </section>

      {/* "My spots": the spots this visitor saved with the heart, first. Client-only (it reads
          localStorage), so it is absent from the static HTML and appears only when something is
          saved (components/MySpots). */}
      {/* PAGE ORDER (docs/ux_principles.md, serial position): search, then an active NWS hazard
          strip (only while one is active), the visitor's own spots, the week's swell, the best
          right now, surf news, today's reports, and the region grid as the next step. */}
      <HazardStrip hazards={hazards} nowMs={nowMs} tzByState={tzByState} />

      <MySpots ratings={ratings} />

      {/* "This week's swell": the next five days' best, zone by zone, worded with fixed templates
          from the facts the full run stores (lib/swellBulletin.ts, pipeline/swell_bulletin.py). */}
      <HomeSwellBulletin zones={bulletins} nowMs={nowMs} />

      {/* FUTURE: Featured content / cam of the day goes here.
          When that ships, this also flips to a two-column desktop
          layout (left = featured + leaderboard, right = sidebar
          for daily reports / cam highlights). */}

      {/* "Best now" — flat leaderboard table, not cards. Compact +
          scannable; mobile collapses to a tighter row. */}
      <section className="mb-10">
        <SectionHeader
          title="Best conditions right now"
          right={
            <Link href="/map" className="text-xs text-text-secondary hover:text-cyan-600">
              See on map →
            </Link>
          }
        />
        <div className="rounded-xl border border-ink-600 bg-white shadow-card overflow-hidden">
          <div className="hidden md:grid grid-cols-[minmax(0,2fr)_minmax(0,1fr)_120px_72px_72px_120px] gap-3 px-4 py-2 text-[10px] uppercase tracking-widest2 text-text-secondary border-b border-ink-600 bg-ink-900">
            <div>Spot</div>
            <div>State</div>
            <div>Rating</div>
            <div className="text-right">{HEADLINE_HEIGHT_COLUMN}</div>
            <div className="text-right">Period</div>
            <div>Wind</div>
          </div>
          {top10.length === 0 && (
            <div className="px-4 py-6 text-sm text-text-muted text-center" data-best-now-empty>
              No spot has a current rating right now. Check back shortly.
            </div>
          )}
          {top10.map((s) => {
            const f = s.latest;
            const basis = heightBasis(f);
            const { tp } = shownTrain(f, s.swell_window_arcs, s.orientation_deg);
            const wMph = msToMph(f?.wind_speed ?? null);
            return (
              <Link
                key={s.id}
                href={`/spot/${s.slug}`}
                className="grid grid-cols-[minmax(0,1fr)_auto] md:grid-cols-[minmax(0,2fr)_minmax(0,1fr)_120px_72px_72px_120px] gap-3 px-4 py-2.5 border-b border-ink-600 last:border-b-0 hover:bg-ink-800 transition group"
              >
                {/* Centred on desktop: the Surf cell is two lines now (height, then its
                    basis), and every other cell already centres itself in the row. */}
                <div className="min-w-0 md:self-center">
                  <div className="font-bold text-text-primary group-hover:text-cyan-600 truncate flex items-center gap-1.5">
                    <span className="truncate">{s.name}</span>
                    <CamBadge hasCam={camSlugs.has(s.slug)} size={12} />
                  </div>
                  {/* On mobile, state goes under the name */}
                  <div className="md:hidden text-xs text-text-secondary truncate">
                    {s.state ?? ''}
                  </div>
                </div>
                <div className="hidden md:block text-text-secondary truncate text-sm self-center">
                  {s.state ?? ''}
                </div>
                <div className="hidden md:flex items-center">
                  <StarRating score={f?.stars} size="sm" />
                </div>
                <div className="hidden md:flex flex-col items-end justify-center gap-0.5">
                  <span className="font-bold tabular-nums text-text-primary">
                    {fmtHeightRange(f?.face_ft ?? null)}
                  </span>
                  <HeightBasisMark basis={basis} />
                </div>
                <div className="hidden md:flex items-center justify-end text-text-secondary tabular-nums text-sm">
                  {fmtSec(tp)}
                </div>
                <div className="hidden md:flex items-center gap-1.5 text-sm text-text-secondary">
                  <CompassArrow deg={f?.wind_dir ?? null} size={12} variant="wind" showLabel={false} />
                  <span className="tabular-nums">
                    {wMph !== null ? `${wMph.toFixed(0)} mph` : '—'}
                  </span>
                </div>
                {/* Mobile-only summary on the right side */}
                <div className="md:hidden flex items-center gap-2 shrink-0 self-start">
                  <span className="flex flex-col items-end gap-0.5">
                    <span className="font-bold tabular-nums text-text-primary">
                      {fmtHeightRange(f?.face_ft ?? null)}
                    </span>
                    <HeightBasisMark basis={basis} />
                  </span>
                  <StarRating score={f?.stars} size="sm" />
                </div>
              </Link>
            );
          })}
        </div>
      </section>

      {/* Surf news: links out to surf publications, from their feeds (lib/newsCore.ts). */}
      <SurfNews items={news} />

      {/* Today's surf reports — horizontal-scroll rail on mobile,
          fixed grid on desktop. Each card links to the full report
          page. Hidden when the morning batch hasn't landed yet. */}
      {reports.length > 0 && (
        <section className="mb-10">
          <SectionHeader
            title="Today's surf reports"
            right={
              <Link href="/reports" className="text-xs text-text-secondary hover:text-cyan-600">
                All reports →
              </Link>
            }
          />
          <div className="-mx-4 sm:mx-0 px-4 sm:px-0">
            <div className="flex gap-3 overflow-x-auto pb-2 sm:overflow-visible sm:grid sm:grid-cols-2 lg:grid-cols-3 sm:gap-3 scrollbar-hidden">
              {reports.map((r) => (
                <ReportCard key={r.region} report={r} variant="rail" />
              ))}
            </div>
          </div>
        </section>
      )}

      {/* Browse by region — simple grid, no per-card hex dots / face
          height. Just state name + count + best-rating badge. */}
      <section className="mb-12">
        <SectionHeader
          title="Browse by region"
          right={
            <Link href="/regions" className="text-xs text-text-secondary hover:text-cyan-600">
              All →
            </Link>
          }
        />
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-2.5">
          {states.map(([state, info]) => (
            <Link
              key={state}
              href={`/region/${regionSlug(state)}`}
              className="block rounded-xl border border-ink-600 bg-white shadow-card px-3.5 py-3 hover:bg-ink-800 transition group"
              data-region-card
            >
              {/* The name has the card's whole width: beside the stars it was cut to "Calif…" and
                  "Was…" on a 390 px phone. Count and stars share the line under it. */}
              <div className="font-bold text-text-primary group-hover:text-cyan-600 break-words leading-snug">
                {state}
              </div>
              <div className="mt-1 flex items-center justify-between gap-2">
                <span className="text-[11px] text-text-muted tabular-nums">
                  {info.count} spot{info.count === 1 ? '' : 's'}
                </span>
                <StarRating score={info.best} size="sm" className="shrink-0" />
              </div>
            </Link>
          ))}
        </div>
      </section>
    </div>
  );
}
