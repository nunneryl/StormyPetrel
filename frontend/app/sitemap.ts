import type { MetadataRoute } from 'next';
import { regionSlug } from '@/lib/regionSlug';
import { fetchAllSpots } from '@/lib/queries';
import { fetchReportIndex, oldestIndexedReportDate } from '@/lib/reports';
import { siteUrl } from '@/lib/site-url';
import { listPosts } from '@/lib/blog';
import { LEARN_ARTICLES } from '@/lib/learn';
import { PAGE_UPDATED } from '@/lib/pageDates';

const SITE_URL = siteUrl();

// Regenerate every hour. Forecast pages themselves are force-dynamic, so
// the sitemap doesn't need to update faster than spot inventory changes.
export const revalidate = 3600;
// Static, and regenerated on the revalidate period where there is one: the root layout reads the
// spots past the Data Cache (lib/queries.ts fetchAllSpots), which would otherwise render this
// page on every request.
export const dynamic = 'force-static';

export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  const now = new Date();
  // Fixed pages carry the date their text last changed (lib/pageDates.ts, lib/learn.ts, the
  // posts' frontmatter); pages that move with the forecast carry the build time.
  const day = (iso: string) => new Date(`${iso}T00:00:00Z`);
  const posts = listPosts();
  const postUpdated = (p: { date: string; updated?: string }) => p.updated ?? p.date;
  const newest = (isos: string[]) => isos.reduce((a, b) => (b > a ? b : a));
  const learnUpdated = newest([...LEARN_ARTICLES.map((a) => a.updated), PAGE_UPDATED.glossary]);

  const staticEntries: MetadataRoute.Sitemap = [
    { url: SITE_URL, lastModified: now, changeFrequency: 'hourly', priority: 1.0 },
    { url: `${SITE_URL}/map`, lastModified: now, changeFrequency: 'hourly', priority: 0.9 },
    { url: `${SITE_URL}/regions`, lastModified: now, changeFrequency: 'daily', priority: 0.6 },
    { url: `${SITE_URL}/cams`, lastModified: now, changeFrequency: 'daily', priority: 0.6 },
    { url: `${SITE_URL}/accuracy`, lastModified: now, changeFrequency: 'daily', priority: 0.5 },
    { url: `${SITE_URL}/reports`, lastModified: now, changeFrequency: 'daily', priority: 0.7 },
    { url: `${SITE_URL}/blog`, lastModified: day(newest(posts.map(postUpdated))), changeFrequency: 'weekly', priority: 0.5 },
    { url: `${SITE_URL}/learn`, lastModified: day(learnUpdated), changeFrequency: 'monthly', priority: 0.7 },
    { url: `${SITE_URL}/learn/glossary`, lastModified: day(PAGE_UPDATED.glossary), changeFrequency: 'monthly', priority: 0.6 },
    { url: `${SITE_URL}/about`, lastModified: day(PAGE_UPDATED.about), changeFrequency: 'monthly', priority: 0.6 },
    { url: `${SITE_URL}/privacy`, lastModified: day(PAGE_UPDATED.privacy), changeFrequency: 'yearly', priority: 0.3 },
    { url: `${SITE_URL}/terms`, lastModified: day(PAGE_UPDATED.terms), changeFrequency: 'yearly', priority: 0.3 },
  ];

  const learnEntries: MetadataRoute.Sitemap = LEARN_ARTICLES.map((a) => ({
    url: `${SITE_URL}/learn/${a.slug}`,
    lastModified: day(a.updated),
    changeFrequency: 'monthly',
    priority: 0.7,
  }));

  const blogEntries: MetadataRoute.Sitemap = posts.map((p) => ({
    url: `${SITE_URL}/blog/${p.slug}`,
    lastModified: day(postUpdated(p)),
    changeFrequency: 'monthly',
    priority: 0.5,
  }));

  let spots: Awaited<ReturnType<typeof fetchAllSpots>> = [];
  try {
    spots = await fetchAllSpots();
  } catch (err) {
    // Build environments without DB access still get a valid sitemap stub —
    // empty spot list rather than a 500.
    console.error('sitemap: fetchAllSpots failed:', err);
  }

  const states = new Set<string>();
  for (const s of spots) {
    if (s.state) states.add(s.state);
  }
  const stateEntries: MetadataRoute.Sitemap = Array.from(states).map((state) => ({
    url: `${SITE_URL}/region/${regionSlug(state)}`,
    lastModified: now,
    changeFrequency: 'hourly',
    priority: 0.7,
  }));

  const spotEntries: MetadataRoute.Sitemap = spots.map((s) => ({
    url: `${SITE_URL}/spot/${encodeURIComponent(s.slug)}`,
    lastModified: now,
    changeFrequency: 'hourly',
    priority: 0.8,
  }));

  // One sitemap row per (date, region) report. lastModified uses the
  // row's generated_at so search engines can tell when an existing
  // report URL got refreshed by a same-day re-run.
  let reportIndex: Awaited<ReturnType<typeof fetchReportIndex>> = [];
  try {
    // Only the reports still indexed (lib/reports.ts REPORT_INDEX_DAYS); older ones are noindex.
    reportIndex = await fetchReportIndex(oldestIndexedReportDate());
  } catch (err) {
    console.error('sitemap: fetchReportIndex failed:', err);
  }
  const reportEntries: MetadataRoute.Sitemap = reportIndex.map((r) => ({
    url: `${SITE_URL}/reports/${r.report_date}/${r.region}`,
    lastModified: new Date(r.generated_at),
    changeFrequency: 'daily',
    priority: 0.6,
  }));

  return [
    ...staticEntries,
    ...blogEntries,
    ...learnEntries,
    ...stateEntries,
    ...spotEntries,
    ...reportEntries,
  ];
}
