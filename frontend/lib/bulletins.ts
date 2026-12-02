import { supabaseUncached } from './supabase';
import type { Bulletin } from './swellBulletin';

/**
 * The swell bulletins pipeline/swell_bulletin.py writes after each full run (swell_bulletins,
 * migration 036). One small row per zone or state; the pages word them (lib/swellBulletin.ts).
 *
 * Read past the Data Cache: the URL never changes, so a cached copy would keep an old run's
 * bulletin through a deploy. The pages are static and regenerate on their revalidate period (and
 * when the full run revalidates them), so this runs only then.
 *
 * Until migration 036 is applied the table is missing: each read logs once and returns nothing,
 * and the pages simply show no bulletin.
 */
const SCHEMA = 1;

function valid(p: unknown): p is Bulletin {
  const b = p as Bulletin | null;
  return !!b && b.schema === SCHEMA && Array.isArray(b.days) && typeof b.time_zone === 'string' && typeof b.label === 'string';
}

export async function fetchZoneBulletins(): Promise<Bulletin[]> {
  const { data, error } = await supabaseUncached
    .from('swell_bulletins')
    .select('scope, payload')
    .like('scope', 'zone:%');
  if (error) {
    // eslint-disable-next-line no-console
    console.error('fetchZoneBulletins', error.message);
    return [];
  }
  return ((data ?? []) as { payload: unknown }[]).map((r) => r.payload).filter(valid);
}

export async function fetchStateBulletin(state: string): Promise<Bulletin | null> {
  const { data, error } = await supabaseUncached
    .from('swell_bulletins')
    .select('scope, payload')
    .eq('scope', `state:${state}`)
    .maybeSingle();
  if (error) {
    // eslint-disable-next-line no-console
    console.error('fetchStateBulletin', error.message);
    return null;
  }
  const p = (data as { payload: unknown } | null)?.payload;
  return valid(p) ? p : null;
}
