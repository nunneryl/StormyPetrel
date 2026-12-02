import type { NewsSource } from './newsCore';

/**
 * THE NEWS SOURCES (lib/newsCore.ts). Public RSS / Atom feeds only, never Surfline. Each card's
 * picture is the publisher's own, hotlinked: the feed's image, else the first picture inside the
 * item's own feed content.
 *
 * THE SWITCHES. `enabled: false` drops a source (its feed is not fetched); `images: false` keeps it
 * and shows its stories without pictures. `categories` keeps only items filed under those feed
 * categories; `offTopic` adds words to the shared off-topic list.
 *
 * Checked 2 Dec 2026 (the PR that added this lists every candidate and what the filter did):
 *   Surfer        feed thumbnails on every item; news.
 *   Surfer Today  its surfing feed; a picture in every item's content.
 *   Tracks        a picture in every item's content; its "Journal"-only posts are brand features,
 *                 so only News and Film are kept.
 *   Carve         a picture in most items' content; its "Guide" posts (gift lists) and the plug for
 *                 its own new issue are dropped.
 *   Free Surf     on, but its feed carries no pictures at all (no thumbnail, no image in the
 *                 content), so none of its stories can show until it adds them or its images are
 *                 turned off here.
 * Not listed: BeachGrit (much of it is not surf news); Wavelength (its feed answers with an error);
 * Stab (no pictures); The Inertia and Swellnet (empty to feed readers); the WSL (no public feed).
 */
export const NEWS_SOURCES: readonly NewsSource[] = [
  { id: 'surfer', name: 'Surfer', url: 'https://www.surfer.com/feed', images: true },
  { id: 'surfertoday', name: 'Surfer Today', url: 'https://www.surfertoday.com/surfing?format=feed&type=rss', images: true },
  { id: 'tracks', name: 'Tracks', url: 'https://tracksmag.com.au/feed/', images: true, categories: ['News', 'Film'] },
  { id: 'carve', name: 'Carve', url: 'https://www.carvemag.com/feed/', images: true, offTopic: ['magazine issue'] },
  { id: 'freesurf', name: 'Freesurf', url: 'https://freesurfmagazine.com/feed/', images: true },
];
