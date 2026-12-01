import { supabase, supabaseUncached } from './supabase';
import type { LatestForecast, Spot, SpotWithLatest } from './types';
import { KEYSET_PAGE, keysetAfter, nextCursor, type KeyCol } from './keyset';
import { withDisplayName } from './spotName';

/**
 * Single-spot lookup by slug. Used by /spot/[slug] for both the page
 * body and generateMetadata — calling it twice per render is fine
 * because both call sites land inside the same RSC and Next dedupes.
 *
 * Read past the Data Cache (lib/supabase.ts supabaseUncached), so every render of the page,
 * a deploy's included, has the row as the database holds it now; /spot/[slug] is force-static.
 */
export async function fetchSpotBySlug(slug: string): Promise<Spot | null> {
  const { data, error } = await supabaseUncached
    .from('spots')
    .select('*')
    .eq('slug', slug)
    .maybeSingle();
  if (error) {
    // eslint-disable-next-line no-console
    console.error('fetchSpotBySlug', error);
    return null;
  }
  // Every spot read gives the shown name (lib/spotName.ts): "Mavericks", not "Mavericks, California".
  return data ? withDisplayName(data as Spot) : null;
}

/**
 * Targeted lookup for a handful of spots by slug. Used by content
 * pages (e.g. /learn/swell-direction) that want real spot geometry —
 * orientation, optimal swell dir, swell-window arcs — for a curated
 * set of examples without dragging the entire 500-row spots table
 * into the page payload.
 *
 * Returns spots in the requested order; missing slugs are dropped.
 */
export async function fetchSpotsBySlug(slugs: string[]): Promise<Spot[]> {
  if (slugs.length === 0) return [];
  const { data, error } = await supabaseUncached
    .from('spots')
    .select('*')
    .in('slug', slugs);
  if (error) {
    // eslint-disable-next-line no-console
    console.error('fetchSpotsBySlug', error);
    return [];
  }
  const bySlug = new Map((data ?? []).map((s) => [(s as Spot).slug, withDisplayName(s as Spot)]));
  return slugs.map((s) => bySlug.get(s)).filter((s): s is Spot => Boolean(s));
}

/**
 * Fetch every spot, paginated past Supabase's default 1000-row REST cap.
 *
 * Read past the Data Cache (supabaseUncached): `select('*')` keeps the same URL across a
 * migration, so a cached copy would keep pre-migration rows (a renamed spot's old name and slug,
 * migration 025; no time_zone, 026; old provenance, 020-022) through a redeploy. Every page that
 * reaches this (the root layout's nav search, so every page) sets dynamic = 'force-static', so the
 * uncached read keeps them static and regenerated on their revalidate period
 * (lib/dataCache.test.mts holds both).
 */
export async function fetchAllSpots(): Promise<Spot[]> {
  const all: Spot[] = [];
  // Keyset paging on the primary key (lib/keyset.ts): each page starts after the last id seen.
  let afterId: number | null = null;
  while (true) {
    let q = supabaseUncached
      .from('spots')
      .select('*')
      .order('id', { ascending: true })
      .limit(KEYSET_PAGE);
    if (afterId !== null) q = q.gt('id', afterId);
    const { data, error } = await q;
    if (error) throw error;
    const rows = (data ?? []) as Spot[];
    all.push(...rows.map(withDisplayName));
    if (rows.length < KEYSET_PAGE) break;
    afterId = rows[rows.length - 1].id;
  }
  return all;
}

/**
 * Every spot's slug, name and state, for the nav search the root layout renders on EVERY page.
 *
 * The layout used fetchAllSpots(), whose `select('*')` carries every column of every spot (swell
 * windows, descriptions, provenance), once per page: about 695 full reads of the table per build,
 * for three columns. Read past the Data Cache like fetchAllSpots, for the same reason (a renamed
 * spot's new name and slug must reach the next render).
 */
export async function fetchSpotSearchList(): Promise<{ id: number; slug: string; name: string; state: string | null }[]> {
  type Row = { id: number; slug: string; name: string; state: string | null };
  const all: Row[] = [];
  let afterId: number | null = null;
  while (true) {
    let q = supabaseUncached
      .from('spots')
      .select('id, slug, name, state')
      .order('id', { ascending: true })
      .limit(KEYSET_PAGE);
    if (afterId !== null) q = q.gt('id', afterId);
    const { data, error } = await q;
    if (error) throw error;
    const rows = (data ?? []) as Row[];
    all.push(...rows.map(withDisplayName));
    if (rows.length < KEYSET_PAGE) break;
    afterId = rows[rows.length - 1].id;
  }
  return all;
}

/**
 * For each spot, the soonest forecast row with valid_time >= now() AND
 * the next subsequent row (used to derive tide trend).
 *
 * One query (sorted ascending) — we keep up to 2 rows per spot in JS;
 * Supabase REST has no DISTINCT ON. With ~650 spots and a 6h window
 * the result set is small.
 *
 * NWPS ROWS ONLY — see loadForecasts in app/spot/[slug]/page.tsx for the full
 * reasoning. The failure here is sharper than a duplicated grid row: "first row
 * per spot wins" means an unrated source='ecmwf' row that ties the soonest nwps
 * row becomes that spot's `latest`, and every card on the index, map and region
 * pages then reads its stars/face_ft/wind off a row that carries only hs/tp/dp.
 */
export async function fetchLatestForecastPerSpot(): Promise<{
  latest: Map<number, LatestForecast>;
  next: Map<number, LatestForecast>;
}> {
  const nowIso = new Date().toISOString();
  const sixHoursLater = new Date(Date.now() + 6 * 3600_000).toISOString();
  const latest = new Map<number, LatestForecast>();
  const next = new Map<number, LatestForecast>();
  // Keyset paging (lib/keyset.ts) on (valid_time, id), the order it reads in: each page starts
  // after the last row seen, so no page re-walks the rows before it as OFFSET did. The columns
  // are those LatestForecast names (lib/types.ts): what the home, region, map and cams pages read
  // off `latest` and `next`, plus id for the cursor.
  let after: KeyCol[] | null = null;
  while (true) {
    let q = supabase
      .from('forecasts')
      .select(
        'id, spot_id, valid_time, tp, dp, swell_tp, swell_dp, swell_1_hs, swell_1_tp, swell_1_dp, swell_2_hs, swell_2_tp, swell_2_dp, swell_3_hs, swell_3_tp, swell_3_dp, wind_wave_hs, wind_wave_tp, wind_wave_dp, swell_source, wind_speed, wind_dir, face_ft, face_ft_raw, face_correction_version, stars, tide_level_ft',
      )
      .eq('source', 'nwps')
      .gte('valid_time', nowIso)
      .lte('valid_time', sixHoursLater)
      .order('valid_time', { ascending: true })
      .order('id', { ascending: true })
      .limit(KEYSET_PAGE);
    if (after) q = q.or(keysetAfter(after));
    const { data, error } = await q;
    if (error) throw error;
    const rows = (data ?? []) as (LatestForecast & { id: number })[];
    for (const row of rows) {
      if (!latest.has(row.spot_id)) {
        latest.set(row.spot_id, row);
      } else if (!next.has(row.spot_id)) {
        next.set(row.spot_id, row);
      }
    }
    after = nextCursor(rows, [{ col: 'valid_time' }, { col: 'id' }]);
    if (!after) break;
  }
  return { latest, next };
}

function tideTrend(
  latest: LatestForecast | null,
  next: LatestForecast | null,
): 'rising' | 'falling' | null {
  const a = latest?.tide_level_ft;
  const b = next?.tide_level_ft;
  if (a === null || a === undefined || b === null || b === undefined) return null;
  const delta = b - a;
  if (Math.abs(delta) < 0.05) return null; // ~slack tide; no clear direction
  return delta > 0 ? 'rising' : 'falling';
}

export async function fetchSpotsWithLatest(): Promise<SpotWithLatest[]> {
  const [spots, byTime] = await Promise.all([
    fetchAllSpots(),
    fetchLatestForecastPerSpot(),
  ]);
  return spots.map((s) => {
    const latest = byTime.latest.get(s.id) ?? null;
    const next = byTime.next.get(s.id) ?? null;
    return { ...s, latest, tide_trend: tideTrend(latest, next) };
  });
}

/**
 * Next-N-hours of face_ft for sparkline rendering.
 *
 * NWPS ROWS ONLY. This one query is the least visibly broken of the three — the
 * `row.face_ft === null` skip below already drops every source='ecmwf' row, because
 * ecmwf_wam writes no face_ft. That is an ACCIDENT of the other writer's column set,
 * not a filter, and it would stop protecting this query the moment ecmwf_wam gained a
 * face_ft or a second unrated writer appeared. The `.eq('source', 'nwps')` states the
 * intent; the null skip stays because it is also a genuine guard against a rated nwps
 * hour whose face_ft could not be computed.
 *
 * The `id` secondary sort makes (valid_time, id) a total order: ORDER BY valid_time alone is
 * not one across ~650 spots sharing one timestamp, and the keyset cursor needs a unique key to
 * resume after.
 */
export async function fetchSparklineData(): Promise<Map<number, number[]>> {
  const nowIso = new Date().toISOString();
  const cap = new Date(Date.now() + 24 * 3600_000).toISOString();
  const out = new Map<number, number[]>();
  // Keyset paging on (valid_time, id) (lib/keyset.ts), as fetchLatestForecastPerSpot.
  let after: KeyCol[] | null = null;
  while (true) {
    let q = supabase
      .from('forecasts')
      .select('id, spot_id, valid_time, face_ft')
      .eq('source', 'nwps')
      .gte('valid_time', nowIso)
      .lte('valid_time', cap)
      .order('valid_time', { ascending: true })
      .order('id', { ascending: true })
      .limit(KEYSET_PAGE);
    if (after) q = q.or(keysetAfter(after));
    const { data, error } = await q;
    if (error) throw error;
    const rows = (data ?? []) as { id: number; spot_id: number; valid_time: string; face_ft: number | null }[];
    for (const row of rows) {
      if (row.face_ft === null) continue;
      const arr = out.get(row.spot_id) ?? [];
      arr.push(row.face_ft);
      out.set(row.spot_id, arr);
    }
    after = nextCursor(rows, [{ col: 'valid_time' }, { col: 'id' }]);
    if (!after) break;
  }
  return out;
}
