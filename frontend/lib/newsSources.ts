import type { NewsSource } from './newsCore';

/**
 * THE NEWS SOURCES (lib/newsCore.ts). Public RSS / Atom feeds only, never Surfline. A source is
 * listed only if its feed carries an image for each item (media:thumbnail, media:content or an
 * image enclosure); `images: false` turns a source's pictures off without dropping it.
 *
 * Checked 2 Dec 2026 (the PR that added this lists every candidate and why it is or is not here):
 *   Surfer      https://www.surfer.com/feed  (redirects to its .rss feed): 50 items, every one with
 *               a media:thumbnail; mostly news.
 * Not listed: Stab, Tracks, Carve, Free Surf, Wavelength and Surfer Today publish feeds without a
 * feed image (only images inside the article HTML); The Inertia and Swellnet serve an empty body
 * to feed readers; the WSL publishes no public feed; BeachGrit has feed images but much of it is
 * not surf news (kept off pending a decision).
 */
export const NEWS_SOURCES: readonly NewsSource[] = [
  { id: 'surfer', name: 'Surfer', url: 'https://www.surfer.com/feed', images: true },
];
