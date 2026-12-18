import { ImageResponse } from 'next/og';
import { fetchSpotBySlug } from '@/lib/queries';
import { CLAIMED_FORECAST_LABEL } from '@/lib/forecastClaim';
import { shareNameSize } from '@/lib/shareImage';

// A spot's share image: the site's branded card (app/opengraph-image.tsx) with the spot's name and
// state. Next puts it ahead of the page's own openGraph images for every /spot/<slug> page, and
// twitter-image.tsx serves the same picture to X. No numbers on it: a forecast in a cached image
// would be out of date by the time it is shared. An unknown slug gets the card with the site's
// name only.
export const alt = 'Surf forecast on Stormy Petrel';
export const size = { width: 1200, height: 630 };
export const contentType = 'image/png';
export const revalidate = 86400;
export const dynamic = 'force-static';

export default async function SpotShareImage({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  const spot = await fetchSpotBySlug(slug).catch(() => null);
  const name = spot?.name ?? 'Stormy Petrel';
  const state = spot?.state ?? '';
  return new ImageResponse(
    (
      <div
        style={{
          width: '100%',
          height: '100%',
          display: 'flex',
          flexDirection: 'column',
          justifyContent: 'center',
          padding: 80,
          background: 'linear-gradient(135deg, #04080f 0%, #0f1a2c 60%, #1f3151 100%)',
          color: '#e5edf5',
          fontFamily: 'system-ui, sans-serif',
        }}
      >
        <div style={{ color: '#3da9d7', fontSize: 30, fontWeight: 700, letterSpacing: '0.3em', textTransform: 'uppercase', marginBottom: 28 }}>
          Stormy Petrel
        </div>
        <div style={{ fontSize: shareNameSize(name), fontWeight: 800, lineHeight: 1.05, letterSpacing: '-0.03em', color: '#ffffff' }}>
          {name}
        </div>
        {state ? (
          <div style={{ marginTop: 16, fontSize: 48, fontWeight: 700, color: '#3da9d7' }}>{state}</div>
        ) : null}
        <div style={{ marginTop: 40, fontSize: 30, color: '#8aa3c0' }}>
          {`Free ${CLAIMED_FORECAST_LABEL} surf forecast · stormypetrel.surf`}
        </div>
      </div>
    ),
    { ...size },
  );
}
