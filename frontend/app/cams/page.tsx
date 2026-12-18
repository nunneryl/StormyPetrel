import type { Metadata } from 'next';
import { fetchAllActiveCams } from '@/lib/cams';
import { camCardFields, camCounts } from '@/lib/cam-utils';
import { fetchSpotsWithLatest } from '@/lib/queries';
import { heightBasis } from '@/lib/heightBasis';
import { CamsBrowser, type CamRow } from '@/components/CamsBrowser';
import { SHARE_IMAGES } from '@/lib/shareImage';

export const revalidate = 900;
// Static, and regenerated on the revalidate period where there is one: the root layout reads the
// spots past the Data Cache (lib/queries.ts fetchAllSpots), which would otherwise render this
// page on every request.
export const dynamic = 'force-static';

export const metadata: Metadata = {
  title: {
    absolute: 'Live Surf Cams Across the US | Stormy Petrel',
  },
  description:
    'Live surf cams across the US, by state: the Atlantic, Gulf, Pacific, Hawaii and Puerto Rico. Each cam links to its owner, beside the spot\'s free surf forecast.',
  alternates: { canonical: '/cams' },
  openGraph: { images: SHARE_IMAGES,
    title: 'Live Surf Cams Across the US | Stormy Petrel',
    description:
      'Live surf cams across the US, by state, each beside its spot\'s free surf forecast.',
    type: 'website',
  },
};

export default async function CamsPage() {
  const [cams, spots] = await Promise.all([
    fetchAllActiveCams(),
    fetchSpotsWithLatest(),
  ]);
  const spotBySlug = new Map(spots.map((s) => [s.slug, s]));
  // "X cams, Y live now": live now is a clean ok on the last daily check (lib/cam-utils).
  const { total, liveNow } = camCounts(cams);

  // One row per spot, its cams in id order (main first; lib/cams.ts reads them by spot_slug, so
  // order each spot's by id here). Snapshot only the spot fields the client component reads.
  const bySpot = new Map<string, typeof cams>();
  for (const cam of cams) {
    if (!cam.spot_slug) continue;
    bySpot.set(cam.spot_slug, [...(bySpot.get(cam.spot_slug) ?? []), cam]);
  }
  const rows: CamRow[] = [...bySpot.entries()].map(([slug, list]) => {
    const s = spotBySlug.get(slug);
    return {
      slug,
      cams: [...list].sort((a, b) => a.id - b.id).map(camCardFields),
      spot: s
        ? {
            slug: s.slug,
            name: s.name,
            state: s.state,
            stars: s.latest?.stars ?? null,
            face_ft: s.latest?.face_ft ?? null,
            height_basis: heightBasis(s.latest),
          }
        : null,
    };
  });

  return (
    <div className="mx-auto max-w-6xl px-4 sm:px-6 py-7 space-y-4">
      <header>
        <div className="text-[11px] uppercase tracking-widest2 text-text-secondary">
          Live cams
        </div>
        <h1 className="text-3xl sm:text-4xl font-bold tracking-tightish text-text-primary">
          Live surf cams across the US
        </h1>
        <p className="mt-1 text-text-primary text-sm font-bold tabular-nums" data-cam-counts>
          {total} cams, {liveNow} live now
        </p>
        <p className="mt-1 text-text-secondary text-sm">
          By state, spots A–Z. Each cam opens on its owner&rsquo;s site; tap a spot for its
          forecast.
        </p>
      </header>

      <CamsBrowser rows={rows} />
    </div>
  );
}
