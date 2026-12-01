/**
 * REGION URLS ARE SLUGS: /region/new-jersey, not /region/new%20jersey.
 *
 * Until 2026-12 every link built the path with encodeURIComponent(state.toLowerCase()), so the two-
 * word states lived at /region/new%20jersey. Search Console showed those pages taking big
 * impressions at positions 33-55 with no clicks. The slug is the state lowercased with every run of
 * spaces as one hyphen; middleware.ts sends any other spelling (a space, %20, capitals) to it with a
 * 308, so links and search results already out there keep working.
 *
 * One function, used by every link, the sitemap, the canonical and the pipeline's revalidate list
 * (pipeline/revalidate.py restates it, and tests hold the two together).
 */
export function regionSlug(state: string): string {
  return state.trim().toLowerCase().replace(/\s+/g, '-');
}

export function regionHref(state: string): string {
  return `/region/${regionSlug(state)}`;
}

/** The slug for a path segment as it arrives (decoded or not), or null when it is not a region
 *  segment at all. "new%20jersey", "New Jersey" and "new-jersey" all give "new-jersey". */
export function slugFromSegment(segment: string): string | null {
  let decoded: string;
  try {
    decoded = decodeURIComponent(segment);
  } catch {
    return null;
  }
  const slug = regionSlug(decoded.replace(/[-_]+/g, ' '));
  return /^[a-z]+(?:-[a-z]+)*$/.test(slug) ? slug : null;
}
