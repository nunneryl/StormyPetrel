/**
 * DATED REPORTS ARE INDEXED FOR A WEEK. About 1,000 of the 1,683 sitemap URLs were dated
 * /reports/YYYY-MM-DD/region pages, each with a handful of impressions, near-duplicates of each
 * other and of the region pages, which are the pages meant to rank for "<region> surf report".
 * A report more than REPORT_INDEX_DAYS old stays up for visitors and passes its links on
 * (robots noindex, follow) and leaves the sitemap. Decided 2026-12-01.
 */
export const REPORT_INDEX_DAYS = 7;

/** The oldest report date ("YYYY-MM-DD", UTC) still indexed on *now*. */
export function oldestIndexedReportDate(now: Date = new Date()): string {
  const d = new Date(`${now.toISOString().slice(0, 10)}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() - REPORT_INDEX_DAYS);
  return d.toISOString().slice(0, 10);
}

/** Is a report dated *iso* still indexed on *now*? */
export function reportIsIndexed(iso: string, now: Date = new Date()): boolean {
  return iso >= oldestIndexedReportDate(now);
}

/** Robots metadata for a dated report page: nothing for a recent one, noindex,follow after. */
export function reportRobots(iso: string, now: Date = new Date()) {
  return reportIsIndexed(iso, now)
    ? undefined
    : { index: false, follow: true, googleBot: { index: false, follow: true } };
}
