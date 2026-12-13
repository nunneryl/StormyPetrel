/**
 * The accuracy page (/accuracy): the wave models against the buoys, by state and lead day, from
 * accuracy_daily (pipeline/migrations/031_accuracy_daily.sql, written nightly by
 * pipeline/accuracy_score.py).
 *
 * WHAT IS READ. The models at the buoys (kind 'buoy': NWPS and WAVEWATCH III read at each buoy's
 * own position), wave height only (measure 'hs'), PER BUOY (point = the buoy id), for the
 * WINDOW_DAYS days before today (UTC). The spots against their nearest buoy (kind 'spot') are not
 * read: a spot is nearer shore than its buoy, often sheltered, so that gap mixes shelter with
 * forecast error. It stays in the weekly report (pipeline/accuracy_report.py).
 *
 * WHICH STATE. accuracy_daily files each buoy under ONE region, the most common among the spots
 * that use it, so a state whose spots all read a neighbour's buoys (New York, Delaware, Georgia)
 * had no row. The page lists a buoy under EVERY state with a spot that uses it, as its nearest
 * buoy or a fallback (buoyStates, the pipeline's rule in accuracy_score.buoy_regions, without the
 * vote), and builds 'All regions' from each buoy once, so a buoy shared by two states is not
 * counted twice.
 *
 * THE FIGURES. Each row holds n and the sums of the error e (forecast minus buoy, metres), of |e|
 * and of the observed height o, so any run of days and buoys combines by adding:
 *     bias = sum_e / n      typical error (MAE) = sum_abs_e / n      typical height = sum_o / n
 * the same figures, from the same sums, as the weekly report (accuracy_report.py stats). The
 * share is MAE over the typical height: the size of the miss against the size of the waves.
 * A cell with fewer than MIN_PAIRS forecast hours shows no figures (accuracy_report.py MIN_N).
 *
 * FRESH. The reads go through supabaseUncached: a cached read of the same URL would keep serving
 * the rows of the day it was cached (lib/dataCache.test.mts). The page is force-static and
 * revalidates daily, after the nightly scoring.
 *
 * The numbers the page states (MIN_PAIRS, PAIR_WINDOW_MINUTES, WINDOW_DAYS) are held to the
 * pipeline's in lib/accuracy.test.mts.
 */
import { metersToFeet } from './formatting.ts';
import { keysetAfter, nextCursor, type KeyCol } from './keyset.ts';

/** Fewer pairs than this and a cell shows only its count (accuracy_report.py MIN_N). */
export const MIN_PAIRS = 50;
/** A forecast hour pairs with the buoy reading nearest it, within this (accuracy_score.py OBS_WINDOW). */
export const PAIR_WINDOW_MINUTES = 30;
/** The days read: the last four weeks of scored days. */
export const WINDOW_DAYS = 28;

export const LEADS = [0, 1, 2, 3] as const;
/** lead_day = floor((valid time - issue time) / 24 h) (migration 030). */
export const LEAD_LABELS: Record<number, string> = {
  0: 'Under 24 h ahead',
  1: '1 day ahead',
  2: '2 days ahead',
  3: '3 days ahead',
};

/** accuracy_daily's source for the models at the buoys (kind 'buoy'). The source alone picks a
 *  table. */
export type SourceKey = 'ww3' | 'nwps';

/** accuracy_daily's region is the spots' region_hint (a state, or Puerto Rico). North to south
 *  down the East Coast, round the Gulf, then up the West Coast and out. A region not listed
 *  sorts after these, by name. */
export const REGION_ORDER = [
  'Maine', 'New Hampshire', 'Massachusetts', 'Rhode Island', 'New York', 'New Jersey', 'Delaware',
  'Maryland', 'Virginia', 'North Carolina', 'South Carolina', 'Georgia', 'Florida', 'Texas',
  'California', 'Oregon', 'Washington', 'Hawaii', 'Puerto Rico',
];

export type AccuracyRow = {
  day: string;          // YYYY-MM-DD (UTC)
  source: string;
  point: string;        // the buoy id
  lead_day: number;
  n: number;
  sum_e: number;
  sum_abs_e: number;
  sum_o: number;
};

export type Cell = {
  n: number;
  buoys: number;
  biasFt: number | null;    // null when n < MIN_PAIRS
  maeFt: number | null;
  heightFt: number | null;  // the typical (mean) measured wave height
  share: number | null;     // maeFt / heightFt
};

/** {region: {lead day: Cell}}, 'All regions' from each buoy once, and what the whole table
 *  covers: its buoys, the fewest and most forecast hours behind a shown figure, its first and
 *  last day. */
export type Table = {
  regions: string[];
  cells: Record<string, Record<number, Cell>>;
  buoys: number;
  minN: number | null;
  maxN: number | null;
  first: string | null;
  last: string | null;
};

export const ALL = 'All regions';

/** The spots' fields buoyStates reads. */
export type SpotBuoys = {
  state: string | null;
  nearest_buoy_id: string | null;
  fallback_buoy_ids?: string[] | null;
};

/** {buoy id: the states whose spots use it}, nearest buoy or a fallback. */
export function buoyStates(spots: SpotBuoys[]): Map<string, string[]> {
  const out = new Map<string, Set<string>>();
  for (const s of spots) {
    if (!s.state) continue;
    for (const id of [s.nearest_buoy_id, ...(s.fallback_buoy_ids ?? [])]) {
      if (!id) continue;
      const set = out.get(String(id)) ?? new Set<string>();
      set.add(s.state);
      out.set(String(id), set);
    }
  }
  return new Map([...out].map(([id, set]) => [id, [...set].sort()]));
}

type Acc = { n: number; e: number; abs: number; o: number; buoys: Set<string> };

function addTo(acc: Map<string, Acc>, key: string, r: AccuracyRow): void {
  const s = acc.get(key) ?? { n: 0, e: 0, abs: 0, o: 0, buoys: new Set<string>() };
  s.n += Number(r.n);
  s.e += Number(r.sum_e);
  s.abs += Number(r.sum_abs_e);
  s.o += Number(r.sum_o);
  s.buoys.add(r.point);
  acc.set(key, s);
}

function regionRank(r: string): number {
  const i = REGION_ORDER.indexOf(r);
  return i < 0 ? REGION_ORDER.length : i;
}

/** The table for one source from per-buoy accuracy_daily rows. Each buoy counts under every
 *  state in *states* and once in 'All regions'; a buoy no spot uses counts only in 'All
 *  regions'. Rows of other sources are ignored. */
export function buildTable(rows: AccuracyRow[], source: SourceKey,
  states: Map<string, string[]>): Table {
  const acc = new Map<string, Acc>();
  const buoys = new Set<string>();
  let first: string | null = null;
  let last: string | null = null;
  for (const r of rows) {
    if (r.source !== source || !(Number(r.n) > 0)) continue;
    buoys.add(r.point);
    if (first === null || r.day < first) first = r.day;
    if (last === null || r.day > last) last = r.day;
    for (const st of states.get(r.point) ?? []) addTo(acc, `${st}\u0000${r.lead_day}`, r);
    addTo(acc, `${ALL}\u0000${r.lead_day}`, r);
  }
  const cells: Table['cells'] = {};
  let minN: number | null = null;
  let maxN: number | null = null;
  for (const [key, s] of acc) {
    const [region, lead] = key.split('\u0000');
    const shown = s.n >= MIN_PAIRS;
    const heightFt = shown ? metersToFeet(s.o / s.n) : null;
    const maeFt = shown ? metersToFeet(s.abs / s.n) : null;
    (cells[region] ??= {})[Number(lead)] = {
      n: s.n,
      buoys: s.buoys.size,
      biasFt: shown ? metersToFeet(s.e / s.n) : null,
      maeFt,
      heightFt,
      share: shown && heightFt ? maeFt! / heightFt : null,
    };
    if (shown && region !== ALL) {
      minN = minN === null ? s.n : Math.min(minN, s.n);
      maxN = maxN === null ? s.n : Math.max(maxN, s.n);
    }
  }
  const regions = Object.keys(cells)
    .filter((r) => r !== ALL)
    .sort((a, b) => regionRank(a) - regionRank(b) || a.localeCompare(b));
  if (cells[ALL]) regions.push(ALL);
  return { regions, cells, buoys: buoys.size, minN, maxN, first, last };
}

/** '18%'. */
export function fmtShare(share: number): string {
  return `${Math.round(share * 100)}%`;
}

/** '+0.3 ft', '−0.4 ft', '0.0 ft' (a bias that rounds to zero carries no sign). */
export function fmtBias(ft: number): string {
  const r = Math.round(ft * 10) / 10;
  if (r === 0) return '0.0 ft';
  return `${r > 0 ? '+' : '−'}${Math.abs(r).toFixed(1)} ft`;
}

/** 1234 -> '1,234'. */
export function fmtCount(n: number): string {
  return String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ',');
}

export function fmtFt(ft: number): string {
  return `${(Math.round(ft * 10) / 10).toFixed(1)} ft`;
}

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

function dayMonth(iso: string): [number, string] {
  const [, m, d] = iso.split('-').map(Number);
  return [d, MONTHS[m - 1]];
}

/** '16 Nov', '13–16 Nov', '28 Nov – 3 Dec'. */
export function fmtRange(first: string, last: string): string {
  const [d1, m1] = dayMonth(first);
  const [d2, m2] = dayMonth(last);
  if (first === last) return `${d1} ${m1}`;
  if (m1 === m2 && first.slice(0, 4) === last.slice(0, 4)) return `${d1}–${d2} ${m1}`;
  return `${d1} ${m1} – ${d2} ${m2}`;
}

/** The first day read: WINDOW_DAYS days before *today* (YYYY-MM-DD, UTC). */
export function windowStart(today: string, days = WINDOW_DAYS): string {
  const t = new Date(`${today}T00:00:00Z`);
  t.setUTCDate(t.getUTCDate() - days);
  return t.toISOString().slice(0, 10);
}

const PAGE = 1000;

/** The per-buoy wave-height rows for the WINDOW_DAYS days before today, every page of them
 *  (PostgREST returns at most 1,000 rows a request). Read past the Data Cache. */
export async function fetchAccuracyRows(): Promise<AccuracyRow[]> {
  // Imported here, not at the top, so lib/accuracy.test.mts can load this file without the
  // Supabase environment (lib/supabase.ts throws at import when it is missing).
  const { supabaseUncached } = await import('./supabase');
  const start = windowStart(new Date().toISOString().slice(0, 10));
  const out: AccuracyRow[] = [];
  // Keyset paging (lib/keyset.ts). kind and measure are fixed by the filters, so the rest of the
  // table's key, (day, source, point, lead_day) with region following point, is unique and is
  // the read order.
  let after: KeyCol[] | null = null;
  for (;;) {
    let q = supabaseUncached
      .from('accuracy_daily')
      .select('day,source,point,lead_day,n,sum_e,sum_abs_e,sum_o')
      .eq('kind', 'buoy')
      .neq('point', '')
      .eq('measure', 'hs')
      .gte('day', start)
      .order('day').order('source').order('point').order('lead_day')
      .limit(PAGE);
    if (after) q = q.or(keysetAfter(after));
    const { data, error } = await q;
    if (error) throw new Error(`accuracy_daily: ${error.message}`);
    const rows = (data ?? []) as AccuracyRow[];
    out.push(...rows);
    after = nextCursor(rows, [{ col: 'day' }, { col: 'source' }, { col: 'point' }, { col: 'lead_day' }], PAGE);
    if (!after) break;
  }
  return out;
}

/** Every spot's state and buoys, for buoyStates. Read past the Data Cache, keyset-paged on id. */
export async function fetchSpotBuoys(): Promise<SpotBuoys[]> {
  const { supabaseUncached } = await import('./supabase');
  const out: SpotBuoys[] = [];
  let afterId: number | null = null;
  for (;;) {
    let q = supabaseUncached
      .from('spots')
      .select('id,state,nearest_buoy_id,fallback_buoy_ids')
      .order('id', { ascending: true })
      .limit(PAGE);
    if (afterId !== null) q = q.gt('id', afterId);
    const { data, error } = await q;
    if (error) throw new Error(`spots: ${error.message}`);
    const rows = (data ?? []) as (SpotBuoys & { id: number })[];
    out.push(...rows);
    if (rows.length < PAGE) break;
    afterId = rows[rows.length - 1].id;
  }
  return out;
}
