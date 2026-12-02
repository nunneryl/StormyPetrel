import { chooseNews, parseFeed, type NewsItem, type NewsSource } from './newsCore';
import { NEWS_SOURCES } from './newsSources';
import { reportServerError } from './siteErrorsServer';

/**
 * The homepage's surf news (lib/newsCore.ts), fetched from each source's feed.
 *
 * ONCE A DAY. Each feed goes through Next's fetch cache with revalidate 86400, so the homepage,
 * which regenerates every 15 minutes, reads the cached copy and a feed is fetched at most once a
 * day.
 *
 * A FEED NEVER BREAKS THE PAGE. Each request gives up after FEED_TIMEOUT_MS; a failure (network,
 * status, a body that is not a feed) is logged to site_errors under the route /feeds/news and that
 * source is skipped. With every source failing, the homepage shows no news section.
 *
 * NEWS_FEEDS_JSON (tests only) replaces the source list, so the render test points it at its
 * stand-in.
 */
export const NEWS_REVALIDATE_S = 86_400;
export const FEED_TIMEOUT_MS = 5_000;
const UA = 'StormyPetrel/1.0 (+https://stormypetrel.surf)';

function sources(): readonly NewsSource[] {
  const override = process.env.NEWS_FEEDS_JSON;
  if (!override) return NEWS_SOURCES;
  try {
    return JSON.parse(override) as NewsSource[];
  } catch {
    return NEWS_SOURCES;
  }
}

async function logFeedError(source: NewsSource, message: string): Promise<void> {
  try {
    await reportServerError(new Error(`news feed ${source.id}: ${message}`), '/', '/feeds/news', undefined);
  } catch {
    // logging must never break the page either
  }
}

async function fetchSource(source: NewsSource): Promise<NewsItem[]> {
  try {
    const res = await fetch(source.url, {
      headers: { 'user-agent': UA, accept: 'application/rss+xml, application/atom+xml, application/xml;q=0.9, */*;q=0.5' },
      next: { revalidate: NEWS_REVALIDATE_S },
      signal: AbortSignal.timeout(FEED_TIMEOUT_MS),
    });
    if (!res.ok) {
      await logFeedError(source, `HTTP ${res.status}`);
      return [];
    }
    const items = parseFeed(await res.text(), source);
    if (items.length === 0) await logFeedError(source, 'no items parsed');
    return items;
  } catch (err) {
    await logFeedError(source, err instanceof Error ? err.message : String(err));
    return [];
  }
}

export async function fetchNews(nowMs: number): Promise<NewsItem[]> {
  const list = sources().filter((s) => s.enabled !== false);
  const results = await Promise.all(list.map(async (source) => ({ source, items: await fetchSource(source) })));
  return chooseNews(results, nowMs);
}
