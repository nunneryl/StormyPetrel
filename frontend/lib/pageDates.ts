/**
 * WHEN THE SITE'S FIXED PAGES LAST CHANGED, for the sitemap's lastmod (app/sitemap.ts).
 *
 * Every sitemap entry used to carry the build time, so About, Privacy and the Learn guides
 * claimed to change on every deploy, and Google learns to ignore a lastmod that is always
 * "now". Pages whose content moves with the forecast (spots, regions, /cams, /accuracy, the
 * homepage, the map) still use the build time; these pages carry the date their text last
 * changed. Change a date here when that page's wording changes, not for a code-only edit. The
 * Learn articles' dates live on their entries in lib/learn.ts, and a blog post's in its
 * frontmatter (date, or updated).
 */
export const PAGE_UPDATED = {
  about: '2026-11-24',
  privacy: '2026-12-08',
  terms: '2026-11-24',
  glossary: '2026-12-16',
} as const;
