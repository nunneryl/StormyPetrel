import { supabase } from './supabase';
import { KEYSET_PAGE, keysetAfter, nextCursor, type KeyCol } from './keyset';

export type ReportTrend = 'building' | 'steady' | 'fading';

export type ReportTopSpot = {
  name: string;
  slug: string;
  state: string | null;
  stars: number | null;
  face_ft: number | null;
  /** What face_ft is — 'calibrated' | 'cdip' | 'model', or null when there was no height —
   *  written by daily_report.py from the row face_ft came from. ABSENT on every report stored
   *  before the field existed. Read it only through heightBasis.storedHeightBasis, which turns
   *  absent or unknown into null: no tag, never a guess. */
  height_basis?: string | null;
};

export type DailyReport = {
  region: string;
  region_label: string;
  report_date: string;       // YYYY-MM-DD
  summary: string;
  top_spots: ReportTopSpot[];
  trend: ReportTrend;
  generated_at: string;      // ISO timestamp
};

// Canonical region order used for both the homepage rail and the
// /reports list. East coast first, then south, then west, then
// outlying — matches the order surfers usually scan.
export const REGION_ORDER: string[] = [
  'northeast',
  'mid_atlantic',
  'southeast',
  'florida',
  'gulf',
  'socal',
  'norcal',
  'pacific_northwest',
  'hawaii',
  'puerto_rico',
];

/** The time zone a region's report time is shown in: the zone most of the region's spots are
 *  in (pipeline/daily_report.py REGIONS, spots.time_zone). Florida's panhandle spots are
 *  Central but most of Florida's are Eastern. pipeline/tests/test_time_zone.py holds this
 *  table to the roster. A region not listed shows FALLBACK_TIME_ZONE. */
export const REGION_TIME_ZONE: Record<string, string> = {
  northeast: 'America/New_York',
  mid_atlantic: 'America/New_York',
  southeast: 'America/New_York',
  florida: 'America/New_York',
  gulf: 'America/Chicago',
  socal: 'America/Los_Angeles',
  norcal: 'America/Los_Angeles',
  pacific_northwest: 'America/Los_Angeles',
  hawaii: 'Pacific/Honolulu',
  puerto_rico: 'America/Puerto_Rico',
};

function sortByRegion(rows: DailyReport[]): DailyReport[] {
  const idx = new Map(REGION_ORDER.map((k, i) => [k, i]));
  return [...rows].sort(
    (a, b) =>
      (idx.get(a.region) ?? 99) - (idx.get(b.region) ?? 99),
  );
}

/**
 * The latest daily_report per region. Pulls a small window (the last
 * 3 days) and dedupes client-side, keeping the newest per region —
 * Supabase REST doesn't support DISTINCT ON. If today's batch hasn't
 * landed yet for some region we surface yesterday's automatically.
 */
export async function fetchLatestReports(): Promise<DailyReport[]> {
  const { data, error } = await supabase
    .from('daily_reports')
    .select('region, region_label, report_date, summary, top_spots, trend, generated_at')
    .gte('report_date', isoDateOffset(-3))
    .order('report_date', { ascending: false });
  if (error) {
    // eslint-disable-next-line no-console
    console.error('fetchLatestReports', error);
    return [];
  }
  const seen = new Set<string>();
  const out: DailyReport[] = [];
  for (const row of (data ?? []) as DailyReport[]) {
    if (seen.has(row.region)) continue;
    seen.add(row.region);
    out.push(row);
  }
  return sortByRegion(out);
}

export async function fetchReportsForDate(date: string): Promise<DailyReport[]> {
  const { data, error } = await supabase
    .from('daily_reports')
    .select('region, region_label, report_date, summary, top_spots, trend, generated_at')
    .eq('report_date', date)
    .order('region');
  if (error) {
    // eslint-disable-next-line no-console
    console.error('fetchReportsForDate', error);
    return [];
  }
  return sortByRegion((data ?? []) as DailyReport[]);
}

/** Lightweight index of every published report — for sitemap building.
 *  Only returns (region, report_date) so the sitemap doesn't pull
 *  summary text it isn't going to render. */
/**
 * Every (date, region) report, newest first, PAGED. PostgREST serves at most 1,000 rows a request
 * whatever .limit() asks for, so the single .limit(5000) read stopped at exactly 1,000 rows and the
 * sitemap at 1,000 report URLs (Search Console, 2026-11). It now reads 1,000 at a time until a short
 * page. *sinceIso* ("YYYY-MM-DD") keeps only reports on or after that date.
 */
export async function fetchReportIndex(sinceIso?: string): Promise<
  Array<{ region: string; report_date: string; generated_at: string }>
> {
  type Row = { region: string; report_date: string; generated_at: string };
  const out: Row[] = [];
  // Keyset paging (lib/keyset.ts) on (report_date DESC, region), the table's key in read order.
  let after: KeyCol[] | null = null;
  for (;;) {
    let q = supabase
      .from('daily_reports')
      .select('region, report_date, generated_at')
      .order('report_date', { ascending: false })
      .order('region', { ascending: true })
      .limit(KEYSET_PAGE);
    if (sinceIso) q = q.gte('report_date', sinceIso);
    if (after) q = q.or(keysetAfter(after));
    const { data, error } = await q;
    if (error) {
      // eslint-disable-next-line no-console
      console.error('fetchReportIndex', error);
      return out;
    }
    const rows = (data ?? []) as Row[];
    out.push(...rows);
    after = nextCursor(rows, [{ col: 'report_date', desc: true }, { col: 'region' }]);
    if (!after) return out;
  }
}

export { REPORT_INDEX_DAYS, oldestIndexedReportDate, reportIsIndexed, reportRobots } from './reportIndexing';

/** Region-aware title prefix tuned for SEO targeting. Drives both the
 *  per-report page title and the share-sheet title. */
export const REGION_TITLE_PREFIX: Record<string, string> = {
  northeast:         'ME, NH, MA, RI Surf Report',
  mid_atlantic:      'NY, NJ, DE, MD, VA Surf Report',
  southeast:         'NC, SC Surf Report',
  florida:           'Florida Surf Report',
  gulf:              'Texas Gulf Surf Report',
  socal:             'Southern California Surf Report',
  norcal:            'Northern California & Oregon Surf Report',
  pacific_northwest: 'Washington Surf Report',
  hawaii:            'Hawaii Surf Report',
  puerto_rico:       'Puerto Rico Surf Report',
};

/** Trim a long string to roughly `max` chars, breaking on the nearest
 *  word boundary so meta descriptions don't end mid-word. */
export function truncateAt(text: string, max = 150): string {
  const collapsed = text.replace(/\s+/g, ' ').trim();
  if (collapsed.length <= max) return collapsed;
  const slice = collapsed.slice(0, max);
  const lastSpace = slice.lastIndexOf(' ');
  const cut = lastSpace > max - 30 ? slice.slice(0, lastSpace) : slice;
  return cut.replace(/[,;:.\-–—]+$/, '') + '…';
}

export async function fetchReport(
  date: string,
  region: string,
): Promise<DailyReport | null> {
  const { data, error } = await supabase
    .from('daily_reports')
    .select('region, region_label, report_date, summary, top_spots, trend, generated_at')
    .eq('report_date', date)
    .eq('region', region)
    .maybeSingle();
  if (error) {
    // eslint-disable-next-line no-console
    console.error('fetchReport', error);
    return null;
  }
  return (data as DailyReport | null) ?? null;
}

/**
 * The region's nearest published report dates either side of *date*, or null where there is
 * none. Reports skip days now and then (none was written on 2026-12-01 or 2026-12-09), so the
 * report page's "Previous day" and "Next day" links follow these instead of date ± 1, which
 * pointed at a 404 at every gap.
 */
export async function fetchAdjacentReportDates(
  date: string,
  region: string,
): Promise<{ prev: string | null; next: string | null }> {
  const side = async (before: boolean): Promise<string | null> => {
    const q = supabase.from('daily_reports').select('report_date').eq('region', region);
    const { data, error } = await (before ? q.lt('report_date', date) : q.gt('report_date', date))
      .order('report_date', { ascending: !before })
      .limit(1);
    if (error) {
      // eslint-disable-next-line no-console
      console.error('fetchAdjacentReportDates', error);
      return null;
    }
    const row = (data ?? [])[0] as { report_date?: string } | undefined;
    return row?.report_date ?? null;
  };
  const [prev, next] = await Promise.all([side(true), side(false)]);
  return { prev, next };
}

/** Short date label like "Dec 16, 2026", for page titles that have to fit a search result. */
export function shortDate(iso: string): string {
  return new Intl.DateTimeFormat('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
    timeZone: 'UTC',
  }).format(new Date(`${iso}T00:00:00Z`));
}

/** Returns ISO YYYY-MM-DD `dayOffset` days from today (UTC). */
function isoDateOffset(dayOffset: number): string {
  const d = new Date();
  d.setUTCDate(d.getUTCDate() + dayOffset);
  return d.toISOString().slice(0, 10);
}

export function todayIso(): string {
  return isoDateOffset(0);
}

/** Add `n` days (positive or negative) to a YYYY-MM-DD string. */
export function addDays(iso: string, n: number): string {
  const d = new Date(`${iso}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + n);
  return d.toISOString().slice(0, 10);
}

export function isAfterToday(iso: string): boolean {
  return iso > todayIso();
}

/** Long date label like "Wednesday, May 12, 2026" for headings. */
export function prettyDate(iso: string): string {
  const d = new Date(`${iso}T00:00:00Z`);
  return new Intl.DateTimeFormat('en-US', {
    weekday: 'long',
    month: 'long',
    day: 'numeric',
    year: 'numeric',
    timeZone: 'UTC',
  }).format(d);
}
