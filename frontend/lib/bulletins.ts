import { supabaseUncached } from './supabase';
import type { Bulletin } from './swellBulletin';
import type { SpotDayTuple, SpotDaysFile } from './spotWeek';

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

/**
 * Every spot's next six days for the homepage strips (lib/spotWeek.ts), from the state rows'
 * spot_days, with each state's time zone: one small read of the state rows' two fields, not of
 * the forecasts. Served as app/spot-days.json. Rows from before the strips were added have no
 * spot_days and add nothing.
 */
export async function fetchSpotDays(): Promise<SpotDaysFile> {
  const { data, error } = await supabaseUncached
    .from('swell_bulletins')
    .select('scope, generated_at, time_zone:payload->>time_zone, spot_days:payload->spot_days')
    .like('scope', 'state:%');
  const out: SpotDaysFile = { generated_at: null, tz: {}, days: {} };
  if (error) {
    // eslint-disable-next-line no-console
    console.error('fetchSpotDays', error.message);
    return out;
  }
  for (const r of (data ?? []) as { scope: string; generated_at: string; time_zone: unknown; spot_days: unknown }[]) {
    const state = r.scope.slice('state:'.length);
    if (typeof r.time_zone === 'string') out.tz[state] = r.time_zone;
    if (!out.generated_at || r.generated_at > out.generated_at) out.generated_at = r.generated_at;
    if (!r.spot_days || typeof r.spot_days !== 'object') continue;
    for (const [slug, days] of Object.entries(r.spot_days as Record<string, unknown>)) {
      if (!Array.isArray(days)) continue;
      out.days[slug] = days.filter((d): d is SpotDayTuple => Array.isArray(d) && typeof d[0] === 'string'
        && typeof d[1] === 'number' && typeof d[2] === 'number');
    }
  }
  return out;
}
