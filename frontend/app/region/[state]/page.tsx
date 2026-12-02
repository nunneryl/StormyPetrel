import { RegionOutlook } from '@/components/SwellBulletin';
import { RegionHazards } from '@/components/Hazards';
import { fetchHazards } from '@/lib/hazards';
import { forState } from '@/lib/hazardsCore';
import { spotTimeZone } from '@/lib/spotTime';
import { fetchStateBulletin } from '@/lib/bulletins';
import type { Metadata } from 'next';
import { notFound } from 'next/navigation';
import { fetchAllSpots, fetchSpotsWithLatest, fetchSparklineData } from '@/lib/queries';
import { fetchCamSlugSet } from '@/lib/cams';
import { RegionList } from '@/components/RegionList';
import { toListSpot } from '@/lib/listSpot';
import { regionDescription, regionTitle } from '@/lib/seoMeta';
import { regionSlug } from '@/lib/regionSlug';
import { fmtHeightRange } from '@/lib/formatting';
import { heightBasis } from '@/lib/heightBasis';
import { HeightBasisMark } from '@/components/HeightBasisMark';
import { tierFromStars } from '@/lib/ratings';
import { CLAIMED_FORECAST_LABEL } from '@/lib/forecastClaim';
import Link from 'next/link';

export const revalidate = 3600;
// Static, and regenerated on the revalidate period where there is one: the root layout reads the
// spots past the Data Cache (lib/queries.ts fetchAllSpots), which would otherwise render this
// page on every request.
export const dynamic = 'force-static';

type Params = { state: string };

// Pre-build a /region/<slug> page for every distinct state that has at least one spot
// (lib/regionSlug.ts: /region/new-jersey). The /regions index derives its list the same way, so
// this stays in sync with that page automatically. Any other spelling of the segment is sent to
// the slug by middleware.ts before it gets here.
export async function generateStaticParams() {
  const spots = await fetchAllSpots();
  const slugs = new Set<string>();
  for (const s of spots) {
    if (s.state) slugs.add(regionSlug(s.state));
  }
  return Array.from(slugs).map((state) => ({ state }));
}

/** The state's own spelling for a slug, from the spots that carry it; null when none does. */
function stateFor(slug: string, spots: { state?: string | null }[]): string | null {
  for (const s of spots) if (s.state && regionSlug(s.state) === slug) return s.state;
  return null;
}

export async function generateMetadata({ params }: { params: Promise<Params> }): Promise<Metadata> {
  const { state: slug } = await params;
  // The state's own spelling and spot count; a failed read falls back to a title made from the
  // slug and a count-less description, so the page still ships valid metadata.
  let pretty = slug.split('-').map((w) => (w ? w[0].toUpperCase() + w.slice(1) : '')).join(' ');
  let count = 0;
  try {
    const spots = await fetchAllSpots();
    pretty = stateFor(slug, spots) ?? pretty;
    count = spots.filter((s) => s.state && regionSlug(s.state) === slug).length;
  } catch {
    // ignore: the fallbacks above stand
  }

  const title = regionTitle(pretty);
  const description = regionDescription(pretty, count);
  return {
    title: { absolute: title },
    description,
    alternates: { canonical: `/region/${slug}` },
    openGraph: { title, description, type: 'website' },
    twitter: { card: 'summary_large_image', title, description },
  };
}

export default async function RegionPage({ params }: { params: Promise<Params> }) {
  const { state: slug } = await params;
  const [spots, sparksMap, camSlugs] = await Promise.all([
    fetchSpotsWithLatest(),
    fetchSparklineData(),
    fetchCamSlugSet(),
  ]);
  const inState = spots.filter((s) => s.state && regionSlug(s.state) === slug);
  if (inState.length === 0) notFound();

  // Best first; FLAT (0) above a spot with no rating (-1 here), which sorts last and shows "No data".
  inState.sort((a, b) => (b.latest?.stars ?? -1) - (a.latest?.stars ?? -1));
  const stateLabel = inState[0].state ?? slug;
  // The state's swell outlook for the next five days (lib/swellBulletin.ts), from the facts the
  // full run stores; none until migration 036 is applied and a full run has written it.
  const nowMs = Date.now();
  const [bulletin, hazards] = await Promise.all([
    inState[0].state ? fetchStateBulletin(inState[0].state) : Promise.resolve(null),
    fetchHazards(nowMs),
  ]);
  // Active NWS surf hazards for this state's spots' zones (lib/hazardsCore.ts), above the outlook.
  const stateHazards = inState[0].state ? forState(hazards, inState[0].state) : [];
  // The best three rated above flat at the current hour, for "Best right now".
  const best = inState.filter((s) => (s.latest?.stars ?? 0) > 0).slice(0, 3);

  // RegionList is a client component — convert collections to plain
  // structures so they cross the server / client boundary.
  // Only this region's spots, each value to a tenth of a foot: the sparkline is 32 px tall. It
  // used to carry every spot in the country at full precision.
  const sparks: Record<number, number[]> = {};
  for (const sp of inState) {
    const v = sparksMap.get(sp.id);
    if (v) sparks[sp.id] = v.map((x) => Math.round(x * 10) / 10);
  }
  const camSlugArr = Array.from(camSlugs);

  return (
    <div className="mx-auto max-w-7xl px-4 sm:px-6 py-7 space-y-6">
      <header>
        <div className="text-[11px] uppercase tracking-widest2 text-text-secondary">Region</div>
        <h1 className="text-3xl sm:text-4xl font-bold tracking-tightish text-text-primary">
          {stateLabel} Surf Report &amp; Forecast
        </h1>
        <p className="mt-2 max-w-3xl text-text-secondary text-sm leading-relaxed">
          An hour-by-hour {CLAIMED_FORECAST_LABEL} surf forecast for {inState.length} spots in{' '}
          {stateLabel}: wave height, swell period and direction, wind and tide, each hour rated from
          one to five stars. Pick a spot for its full forecast, buoy readings and tide chart.
        </p>
      </header>

      <RegionHazards hazards={stateHazards} nowMs={nowMs} tz={spotTimeZone(inState[0])} />

      <RegionOutlook bulletin={bulletin} nowMs={nowMs} />

      <section aria-labelledby="best-now" className="space-y-2">
        <h2 id="best-now" className="text-lg font-semibold text-text-primary">Best right now</h2>
        {best.length === 0 ? (
          <p className="text-sm text-text-secondary">Nothing in {stateLabel} is rated above flat this hour.</p>
        ) : (
          <ol className="grid gap-2 sm:grid-cols-3">
            {best.map((s) => (
              <li key={s.id} className="rounded-lg border border-ink-700 px-3 py-2">
                <Link href={`/spot/${s.slug}`} className="font-medium text-text-primary hover:underline">
                  {s.name}
                </Link>
                <div className="text-sm text-text-secondary">
                  {fmtHeightRange(s.latest?.face_ft)}
                  <HeightBasisMark basis={heightBasis(s.latest)} /> · {tierFromStars(s.latest?.stars).label.toLowerCase()}{' '}
                  ({s.latest?.stars}/5)
                </div>
              </li>
            ))}
          </ol>
        )}
      </section>

      <h2 className="text-lg font-semibold text-text-primary">
        All {inState.length} spots in {stateLabel}, best first
      </h2>

      {/* Slim items, not spot rows and forecast rows (lib/listSpot.ts). */}
      <RegionList spots={inState.map(toListSpot)} sparks={sparks} camSlugs={camSlugArr} />
    </div>
  );
}
