/**
 * THE SHARE IMAGE every page names in its Open Graph and Twitter tags.
 *
 * WHY EVERY PAGE LISTS IT. The site's branded image is app/opengraph-image.tsx, which Next adds to
 * the root layout's openGraph. But a page that sets its own openGraph replaces that object
 * whole, images and all, so about twenty page types (the spot, region, Learn and report pages,
 * the homepage) went out with no og:image and shared as a bare link. Each of those pages now
 * spreads SHARE_IMAGES into its openGraph and SHARE_TWITTER_IMAGES into its twitter. The spot
 * pages also have their own image (app/spot/[slug]/opengraph-image.tsx: the spot's name and
 * state), which Next puts ahead of these for that route. lib/shareImage.test.mts checks every
 * page that sets openGraph.
 */
export const SHARE_IMAGE_PATH = '/opengraph-image';
export const SHARE_IMAGE_SIZE = { width: 1200, height: 630 } as const;
export const SHARE_IMAGE_ALT = 'Stormy Petrel: free US surf forecasts';

/** For a page's openGraph.images. Relative: the root layout's metadataBase makes it absolute. */
export const SHARE_IMAGES = [{ url: SHARE_IMAGE_PATH, ...SHARE_IMAGE_SIZE, alt: SHARE_IMAGE_ALT }];
/** For a page's twitter.images. */
export const SHARE_TWITTER_IMAGES = [SHARE_IMAGE_PATH];

/** Font size (px) for a spot's name on its share image, so long names stay on two lines. */
export function shareNameSize(name: string): number {
  return name.length <= 14 ? 104 : name.length <= 22 ? 88 : name.length <= 32 ? 72 : 60;
}
