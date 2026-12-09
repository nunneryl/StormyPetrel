// Server-only cam queries. The Supabase client this imports throws
// if its env vars aren't set, so this file must never be pulled into
// a client bundle. Pure types + UI helpers live in lib/cam-utils.ts
// (which doesn't touch Supabase) and are re-exported below for
// convenience to callers that already import from '@/lib/cams'.
//
// NB: client components must import types/helpers from
// '@/lib/cam-utils' directly — re-exports here STILL trigger the
// supabase module-init when bundled.

import { supabaseUncached } from './supabase';
import { readCams, type Cam, type WorkingCamSpot } from './cam-utils';
import { withDisplayName } from './spotName';

export type {
  Cam,
  CamProvider,
  CamStatus,
  CamDisplayMode,
  CamCheckState,
  WorkingCamSpot,
} from './cam-utils';
export { providerLabel, camWatchUrl, solarTimesUTC, camDarkness } from './cam-utils';

/** Active cams for one spot, oldest first. For /spot/[slug] only, so read past the Data Cache
 *  like the page's other reads (lib/supabase.ts supabaseUncached). */
export async function fetchCamsForSpot(spotSlug: string): Promise<Cam[]> {
  const { data, error } = await readCams<Cam>((cols) => supabaseUncached
    .from('cams')
    .select(cols)
    .eq('spot_slug', spotSlug)
    .eq('status', 'active')
    .order('id') as unknown as PromiseLike<{ data: Cam[] | null; error: { code?: string; message?: string } | null }>);
  if (error) {
    // eslint-disable-next-line no-console
    console.error('fetchCamsForSpot', error);
    return [];
  }
  return (data ?? []) as Cam[];
}

/** All active cams across the site, used for /cams and the cam-badge
 *  join on listings. Read past the Data Cache: migration 025 re-pointed cams.spot_slug when it
 *  renamed two spots, and a cached copy would keep the old slugs. */
export async function fetchAllActiveCams(): Promise<Cam[]> {
  const { data, error } = await readCams<Cam>((cols) => supabaseUncached
    .from('cams')
    .select(cols)
    .eq('status', 'active')
    .order('spot_slug') as unknown as PromiseLike<{ data: Cam[] | null; error: { code?: string; message?: string } | null }>);
  if (error) {
    // eslint-disable-next-line no-console
    console.error('fetchAllActiveCams', error);
    return [];
  }
  return (data ?? []) as Cam[];
}

/** Lightweight (spot_slug, status) set used to badge spot listings —
 *  saves dragging the whole iframe/embed payload across the boundary
 *  just to know "does this spot have a cam?". */
export async function fetchCamSlugSet(): Promise<Set<string>> {
  // Past the Data Cache, as fetchAllActiveCams.
  const { data, error } = await supabaseUncached
    .from('cams')
    .select('spot_slug')
    .eq('status', 'active')
    .not('spot_slug', 'is', null);
  if (error) {
    // eslint-disable-next-line no-console
    console.error('fetchCamSlugSet', error);
    return new Set();
  }
  const out = new Set<string>();
  for (const row of (data ?? []) as { spot_slug: string | null }[]) {
    if (row.spot_slug) out.add(row.spot_slug);
  }
  return out;
}

/** Every spot with a working cam (an active cam whose last daily check was a clean ok,
 *  migration 037), with its coordinates: for "the nearest spots with a working cam" under a
 *  cam that is offline. Read only when a spot page has one. */
export async function fetchWorkingCamSpots(): Promise<WorkingCamSpot[]> {
  const { data: cams, error } = await supabaseUncached
    .from('cams')
    .select('spot_slug')
    .eq('status', 'active')
    .eq('check_state', 'ok')
    .not('spot_slug', 'is', null);
  if (error) {
    // eslint-disable-next-line no-console
    console.error('fetchWorkingCamSpots cams', error);
    return [];
  }
  const slugs = [...new Set(((cams ?? []) as { spot_slug: string }[]).map((c) => c.spot_slug))];
  if (slugs.length === 0) return [];
  const { data: spots, error: spotsError } = await supabaseUncached
    .from('spots')
    .select('slug, name, state, lat, lng')
    .in('slug', slugs);
  if (spotsError) {
    // eslint-disable-next-line no-console
    console.error('fetchWorkingCamSpots spots', spotsError);
    return [];
  }
  return ((spots ?? []) as { slug: string; name: string; state: string | null; lat: number | null; lng: number | null }[])
    .filter((s) => s.lat !== null && s.lng !== null)
    .map(withDisplayName)
    .map((s) => ({ slug: s.slug, name: s.name, lat: s.lat as number, lng: s.lng as number }));
}
