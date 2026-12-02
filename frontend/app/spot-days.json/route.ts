import { NextResponse } from 'next/server';
import { fetchSpotDays } from '@/lib/bulletins';

/**
 * /spot-days.json: every spot's next six days for the homepage strips (lib/spotWeek.ts), from the
 * swell_bulletins state rows the full run writes (pipeline/swell_bulletin.py). Static like every
 * page, regenerated on the homepage's period and by the full run's revalidate (which lists this
 * path), so a returning visitor's one request for it is served from the cache, never from the
 * database. Only a browser with saved spots asks for it (app/(home)/page.tsx).
 */
export const revalidate = 900;
export const dynamic = 'force-static';

export async function GET() {
  return NextResponse.json(await fetchSpotDays());
}
