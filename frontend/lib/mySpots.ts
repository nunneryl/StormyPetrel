/**
 * MY SPOTS: the spots a visitor saves with the heart on a spot page or a region list card. They
 * are listed first on the homepage.
 *
 * WHERE THEY LIVE. Only in this browser's localStorage, under MY_SPOTS_KEY, as a JSON array of
 * spot slugs, the most recently saved first. There is no account and no server copy: nothing
 * here is sent anywhere, so a list saved on a phone is not on a laptop (the privacy page says
 * so). Clearing site data, or a private window, empties it.
 *
 * WHAT IS TRUSTED. Nothing read back: localStorage can hold anything (an old format, a hand
 * edit, another tab mid-write). parseMySpots keeps only strings shaped like a spot slug, drops
 * repeats and caps the list, and reads anything else as an empty list rather than throwing. A
 * saved slug whose spot has since left the roster is kept, but the homepage simply has nothing
 * to show for it.
 *
 * WHY A CAP. The homepage lists every saved spot; MY_SPOTS_MAX keeps that section a list rather
 * than a second roster. Saving past the cap drops the OLDEST save, never the new one.
 *
 * Import-free (no React, no DOM types needed at run time), so lib/mySpots.test.mts runs on
 * bare Node. The React hook is in lib/useMySpots.ts.
 */

export const MY_SPOTS_KEY = 'stormypetrel.mySpots.v1';
export const MY_SPOTS_MAX = 50;
/** How many saved spots the homepage lists (the most recently saved); /my-spots lists them all. */
export const MY_SPOTS_HOME_MAX = 3;

/** The same shape db_import's _slugify produces: lowercase words joined by single hyphens. */
const SLUG_RE = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;
const SLUG_MAX_LEN = 80;

export function isSpotSlug(value: unknown): value is string {
  return typeof value === 'string' && value.length <= SLUG_MAX_LEN && SLUG_RE.test(value);
}

/** The saved list from the stored text: valid slugs only, first occurrence kept, capped. */
export function parseMySpots(raw: string | null | undefined): string[] {
  if (!raw) return [];
  let data: unknown;
  try {
    data = JSON.parse(raw);
  } catch {
    return [];
  }
  if (!Array.isArray(data)) return [];
  const out: string[] = [];
  const seen = new Set<string>();
  for (const v of data) {
    if (!isSpotSlug(v) || seen.has(v)) continue;
    seen.add(v);
    out.push(v);
    if (out.length === MY_SPOTS_MAX) break;
  }
  return out;
}

export function serializeMySpots(list: readonly string[]): string {
  return JSON.stringify(list);
}

/** Saved, or not. */
export function isSaved(list: readonly string[], slug: string): boolean {
  return list.includes(slug);
}

/**
 * The list after the heart is pressed on *slug*: removed if it was saved, otherwise put first
 * (dropping the oldest save if the list is full). An invalid slug leaves the list as it was.
 */
export function toggleMySpot(list: readonly string[], slug: string): string[] {
  if (!isSpotSlug(slug)) return [...list];
  if (list.includes(slug)) return list.filter((s) => s !== slug);
  return [slug, ...list].slice(0, MY_SPOTS_MAX);
}

/** The bits of window.localStorage this needs; injected so the tests can pass a fake. */
export type StorageLike = {
  getItem(key: string): string | null;
  setItem(key: string, value: string): void;
};

/** The saved list, or [] when storage is missing or refuses (private mode, blocked site data). */
export function readMySpots(storage: StorageLike | null | undefined): string[] {
  try {
    return parseMySpots(storage?.getItem(MY_SPOTS_KEY));
  } catch {
    return [];
  }
}

/** Writes the list; false when storage is missing or refuses (full, blocked), true otherwise. */
export function writeMySpots(storage: StorageLike | null | undefined, list: readonly string[]): boolean {
  if (!storage) return false;
  try {
    storage.setItem(MY_SPOTS_KEY, serializeMySpots(list));
    return true;
  } catch {
    return false;
  }
}

/**
 * The saved spots the homepage can show, in saved order: each slug matched to its spot in
 * *spots* (the site's one search list), slugs with no spot left out.
 */
export function savedSpotsInOrder<T extends { slug: string }>(list: readonly string[], spots: readonly T[]): T[] {
  const bySlug = new Map(spots.map((s) => [s.slug, s] as const));
  const out: T[] = [];
  for (const slug of list) {
    const s = bySlug.get(slug);
    if (s) out.push(s);
  }
  return out;
}

/**
 * The homepage's pre-paint script (app/(home)/page.tsx, components/home/MyWeek.tsx): run inline
 * before the band paints, it counts this browser's saved spots exactly as parseMySpots does (valid
 * slugs, first occurrence), up to MY_SPOTS_HOME_MAX, marks <html data-my-spots="n"> so the CSS
 * shows the returning side with n placeholder rows, and starts the one request for the strips. No
 * saved spots, blocked storage or anything unreadable: it does nothing, and the first-visit side
 * shows. Plain ES5, as old browsers parse it before anything else loads.
 */
export function prePaintScript(): string {
  return `(function(){try{var a=JSON.parse(localStorage.getItem(${JSON.stringify(MY_SPOTS_KEY)})||'[]');`
    + `if(!Array.isArray(a))return;var re=${SLUG_RE.toString()},seen={},n=0;`
    + `for(var i=0;i<a.length&&n<${MY_SPOTS_HOME_MAX};i++){var v=a[i];`
    + `if(typeof v==='string'&&v.length<=${SLUG_MAX_LEN}&&re.test(v)&&!seen[v]){seen[v]=1;n++;}}`
    + `if(n>0){document.documentElement.setAttribute('data-my-spots',String(n));`
    + `window.__spotDays=fetch('/spot-days.json').then(function(r){return r.ok?r.json():null;}).catch(function(){return null;});}`
    + `}catch(e){}})();`;
}
