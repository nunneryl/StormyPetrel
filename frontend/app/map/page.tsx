import type { Metadata } from 'next';
import { fetchSpotsWithLatest } from '@/lib/queries';
import { fetchCamSlugSet } from '@/lib/cams';
import { SpotMap } from '@/components/SpotMap';
import { toListSpot } from '@/lib/listSpot';
import { pinStyle } from '@/lib/ratings';
import { RATED_SPOT_COUNT } from '@/lib/siteDescription';
import { SHARE_IMAGES } from '@/lib/shareImage';

export const revalidate = 900;
// Static, and regenerated on the revalidate period where there is one: the root layout reads the
// spots past the Data Cache (lib/queries.ts fetchAllSpots), which would otherwise render this
// page on every request.
export const dynamic = 'force-static';

export const metadata: Metadata = {
  title: { absolute: `Surf Spot Map — ${RATED_SPOT_COUNT} US Spots | Stormy Petrel` },
  description:
    `Interactive map of ${RATED_SPOT_COUNT} US surf spots with live ratings, wave height, and conditions. Find the best surf near you.`,
  alternates: { canonical: '/map' },
  openGraph: { images: SHARE_IMAGES,
    title: `Surf Spot Map — ${RATED_SPOT_COUNT} US Spots | Stormy Petrel`,
    description:
      `Interactive map of ${RATED_SPOT_COUNT} US surf spots with live ratings, wave height, and conditions. Find the best surf near you.`,
    type: 'website',
  },
};

// Compact legend — five canonical tier labels (the in-between ones
// like "POOR TO FAIR" stay in the data but aren't repeated as legend
// pills since the visual scale is obvious from the surrounding hues).
const LEGEND = [
  { label: 'EPIC', stars: 5 },
  { label: 'GOOD', stars: 4 },
  { label: 'FAIR', stars: 3 },
  { label: 'POOR', stars: 1 },
  { label: 'FLAT', stars: 0 },
  // A spot with no rating: a hollow ring, as its pin is drawn (lib/ratings pinStyle).
  { label: 'NO DATA', stars: null },
];

export default async function MapPage() {
  const [spots, camSlugs] = await Promise.all([
    fetchSpotsWithLatest(),
    fetchCamSlugSet(),
  ]);
  const camSlugArr = Array.from(camSlugs);
  return (
    <div className="relative">
      {/* The page's heading, for screen readers and search engines: the map fills the screen and
          has no visible title, so it is visually hidden (sr-only) and moves nothing. */}
      <h1 className="sr-only">Surf spot map: {RATED_SPOT_COUNT} US spots</h1>
      {/* Top-left: spot count chip. z-[1100] keeps it above Leaflet's
          internal panes (which max out around z-index 1000). */}
      <div className="absolute z-[1100] top-3 left-3 rounded-md border border-ink-600 bg-white/90 backdrop-blur-sm px-2.5 py-1.5 shadow-card">
        <span className="text-[11px] uppercase tracking-widest2 text-text-secondary tabular-nums">
          {spots.length} spots
        </span>
      </div>

      {/* Permanent rating legend, six labels with their pin. On a phone it sits bottom-left and
          stops 4rem short of the right edge, so Leaflet's zoom buttons (bottom-right) stay clear,
          and wraps onto a second row; from sm up it sits bottom-right, left of the zoom buttons. */}
      <div className="absolute z-[1100] bottom-4 left-4 right-16 sm:left-auto flex justify-start sm:justify-end pointer-events-none">
      <div className="rounded-lg border border-ink-600 bg-white/95 backdrop-blur-sm px-3 py-2 shadow-card pointer-events-auto">
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1.5 sm:gap-x-4">
          {LEGEND.map((l) => {
            const pin = pinStyle(l.stars);
            return (
              <span
                key={l.label}
                className="inline-flex items-center gap-1.5 text-[10px] font-bold uppercase tracking-widest2 text-text-secondary whitespace-nowrap"
              >
                <span
                  className="w-2.5 h-2.5 rounded-full shrink-0 box-border"
                  style={
                    pin.hollow
                      ? { background: pin.fill, border: `2px solid ${pin.ring}` }
                      : { background: pin.fill, border: '1px solid #0F172A' }
                  }
                />
                {l.label}
              </span>
            );
          })}
        </div>
      </div>
      </div>

      {/* Slim items, not spot rows and forecast rows (lib/listSpot.ts). */}
      <SpotMap spots={spots.map(toListSpot)} camSlugs={camSlugArr} />
    </div>
  );
}
