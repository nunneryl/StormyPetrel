/**
 * Pins for "My spots" (lib/mySpots.ts): what is read back from localStorage, what the heart
 * does to the list, and that a browser refusing storage never throws.
 *
 *     node --experimental-strip-types frontend/lib/mySpots.test.mts
 *
 * Every expected list is written out literally. The source-level checks at the end hold the
 * wiring: the heart is on the spot page and the region cards, outside each card's link, and
 * the homepage lists saved spots above "Best conditions right now".
 */
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import {
  MY_SPOTS_HOME_MAX, MY_SPOTS_KEY, MY_SPOTS_MAX, isSaved, isSpotSlug, parseMySpots, prePaintScript, readMySpots, savedSpotsInOrder,
  serializeMySpots, toggleMySpot, writeMySpots, type StorageLike,
} from './mySpots.ts';

let failed = 0;
function check(name: string, ok: boolean, detail = '') {
  if (ok) console.log(`  PASS  ${name}`);
  else { failed++; console.log(`  FAIL  ${name}${detail ? ` — ${detail}` : ''}`); }
}
const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b);

// --- 1. slugs -------------------------------------------------------------------------------
for (const ok of ['pipeline', 'banzai-pipeline', '15th-street-del-mar', 'popham-beach']) {
  check(`a spot slug: ${ok}`, isSpotSlug(ok));
}
for (const bad of ['', 'Banzai-Pipeline', 'banzai pipeline', '-pipeline', 'pipeline-', 'a--b',
  '../admin', 'pipe/line', '<script>', 'a'.repeat(81)]) {
  check(`not a spot slug: ${JSON.stringify(bad).slice(0, 30)}`, !isSpotSlug(bad));
}
check('a non-string is not a slug', !isSpotSlug(42) && !isSpotSlug(null) && !isSpotSlug(['a']));

// --- 2. reading back --------------------------------------------------------------------------
check('nothing stored reads as empty', same(parseMySpots(null), []) && same(parseMySpots(''), []));
check('broken JSON reads as empty', same(parseMySpots('["a",'), []));
check('a non-array reads as empty', same(parseMySpots('{"a":1}'), []) && same(parseMySpots('"a"'), []));
check('order is kept', same(parseMySpots('["b","a","c"]'), ['b', 'a', 'c']));
check('bad entries are dropped, the rest kept',
  same(parseMySpots('["a", 7, null, "Bad Slug", "b", {"x":1}]'), ['a', 'b']));
check('repeats keep the first', same(parseMySpots('["a","b","a"]'), ['a', 'b']));
const sixty = Array.from({ length: 60 }, (_, i) => `s${i}`);
const capped = parseMySpots(JSON.stringify(sixty));
check('the cap is 50', MY_SPOTS_MAX === 50);
check('a stored list over the cap keeps its first 50', capped.length === 50 && capped[0] === 's0' && capped[49] === 's49');
check('round trip', same(parseMySpots(serializeMySpots(['x', 'y'])), ['x', 'y']));
check('the storage key is versioned', MY_SPOTS_KEY === 'stormypetrel.mySpots.v1');

// --- 3. the heart -----------------------------------------------------------------------------
check('saving puts the spot first', same(toggleMySpot(['a', 'b'], 'c'), ['c', 'a', 'b']));
check('pressing again removes it', same(toggleMySpot(['c', 'a', 'b'], 'c'), ['a', 'b']));
check('removing from the middle keeps the order', same(toggleMySpot(['a', 'b', 'c'], 'b'), ['a', 'c']));
check('an invalid slug changes nothing', same(toggleMySpot(['a'], 'Not A Slug'), ['a']));
const full = Array.from({ length: 50 }, (_, i) => `s${i}`);
const after = toggleMySpot(full, 'new');
check('saving past the cap drops the oldest, not the new one',
  after.length === 50 && after[0] === 'new' && after[49] === 's48' && !after.includes('s49'));
const input = ['a'];
toggleMySpot(input, 'b');
check('the input list is not changed', same(input, ['a']));
check('isSaved', isSaved(['a', 'b'], 'b') && !isSaved(['a'], 'b'));

// --- 4. storage that refuses ------------------------------------------------------------------
class Fake implements StorageLike {
  data = new Map<string, string>();
  getItem(k: string) { return this.data.get(k) ?? null; }
  setItem(k: string, v: string) { this.data.set(k, v); }
}
const fake = new Fake();
check('write then read', writeMySpots(fake, ['a', 'b']) && same(readMySpots(fake), ['a', 'b']));
check('written under the key, as JSON', fake.data.get('stormypetrel.mySpots.v1') === '["a","b"]');
const throwing: StorageLike = {
  getItem() { throw new Error('SecurityError'); },
  setItem() { throw new Error('QuotaExceededError'); },
};
check('a storage that throws on read reads as empty', same(readMySpots(throwing), []));
check('a storage that throws on write reports false', writeMySpots(throwing, ['a']) === false);
check('no storage at all', same(readMySpots(null), []) && writeMySpots(null, ['a']) === false);

// --- 5. the homepage's rows -------------------------------------------------------------------
const list = [
  { slug: 'a', name: 'A' }, { slug: 'b', name: 'B' }, { slug: 'c', name: 'C' },
];
check('rows follow the saved order', same(savedSpotsInOrder(['c', 'a'], list).map((s) => s.name), ['C', 'A']));
check('a saved spot no longer on the site is skipped', same(savedSpotsInOrder(['gone', 'b'], list).map((s) => s.name), ['B']));

// --- 6. the wiring ----------------------------------------------------------------------------
const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const read = (p: string) => readFileSync(join(root, p), 'utf8');
const spotPage = read('app/spot/[slug]/page.tsx');
check('the spot page has the labelled heart',
  spotPage.includes('<SaveSpotButton slug={spot.slug} name={spot.name} variant="labelled" />'));
const region = read('components/RegionList.tsx');
const linkClose = region.indexOf('</Link>');
const heart = region.indexOf('<SaveSpotButton');
check('the region cards have a heart, after (outside) the card link', linkClose > 0 && heart > linkClose);
const home = read('app/(home)/page.tsx');
check('the homepage shows the saved spots first, in the top band (components/home/MyWeek)',
  home.indexOf('<MyWeek ratings={ratings} />') > 0 && home.indexOf('<MyWeek ratings={ratings} />') < home.indexOf('data-right-now'));
const button = read('components/SaveSpotButton.tsx');
check('the heart is a button with aria-pressed', button.includes('type="button"') && button.includes('aria-pressed={on}'));
check('nothing but the hook touches localStorage',
  !/localStorage/.test(read('components/SaveSpotButton.tsx') + read('components/home/MyWeek.tsx')));
// ...apart from the homepage's pre-paint script, which only reads it (lib/mySpots.ts).
const lib = read('lib/mySpots.ts').replace(/\/\*[\s\S]*?\*\//g, '');
check('...the pre-paint script only reads it', (lib.match(/localStorage/g) ?? []).length === 1
  && /localStorage\.getItem\(/.test(prePaintScript()) && !/setItem|removeItem|clear\(/.test(prePaintScript()));

// --- 6b. the homepage lists three -----------------------------------------------------------------
check('the homepage lists at most 3 saved spots', MY_SPOTS_HOME_MAX === 3);
const homeSection = read('components/home/MyWeek.tsx');
check('...the most recently saved (the front of the list), linking to the rest',
  homeSection.includes('const all = savedSpotsInOrder(saved, useSpotSearchList());')
  && homeSection.includes('const spots = all.slice(0, MY_SPOTS_HOME_MAX);')
  && homeSection.includes('href="/my-spots"'));
check('/my-spots lists them all', !read('components/MySpotsList.tsx').includes('MY_SPOTS_HOME_MAX'));
const five = toggleMySpot(toggleMySpot(toggleMySpot(toggleMySpot(toggleMySpot([], 'a'), 'b'), 'c'), 'd'), 'e');
check('five saves, newest first: the homepage shows the last three saved',
  same(savedSpotsInOrder(five, ['a', 'b', 'c', 'd', 'e'].map((slug) => ({ slug }))).slice(0, MY_SPOTS_HOME_MAX).map((s) => s.slug), ['e', 'd', 'c']));

// --- 6c. the pre-paint script counts as parseMySpots does ------------------------------------------
{
  const vm = await import('node:vm');
  const run = (stored: string | null, throws = false) => {
    const attrs: Record<string, string> = {};
    let fetched = 0;
    const ctx = {
      localStorage: { getItem: (k: string) => { if (throws) throw new Error('blocked'); return k === MY_SPOTS_KEY ? stored : null; } },
      document: { documentElement: { setAttribute: (k: string, v: string) => { attrs[k] = v; } } },
      window: {} as Record<string, unknown>,
      fetch: () => { fetched++; return { then: () => ({ catch: () => null }) }; },
      JSON, Array, String,
    };
    vm.runInNewContext(prePaintScript(), ctx);
    return { n: attrs['data-my-spots'] ?? null, fetched };
  };
  const cases: (string | null)[] = [null, '', 'not json', '{}', '[]', '["a"]', '["a","b","c","d","e"]',
    '["a","a","b"]', '["Bad Slug","a",5,null,"b--c","b"]', JSON.stringify(['x'.repeat(81), 'ok'])];
  const wrong = cases.filter((c) => {
    const want = Math.min(MY_SPOTS_HOME_MAX, parseMySpots(c).length);
    const got = run(c);
    return got.n !== (want ? String(want) : null) || got.fetched !== (want ? 1 : 0);
  });
  check('the pre-paint script marks as many as parseMySpots finds, at most three, and fetches only then',
    wrong.length === 0, JSON.stringify(wrong));
  check('...and does nothing when storage is blocked', run('["a"]', true).n === null);
  check('the homepage runs it before the band', home.indexOf('prePaintScript()') > 0
    && home.indexOf('prePaintScript()') < home.indexOf('data-top-band'));
}

// --- 7. /my-spots ----------------------------------------------------------------------------
const myPage = read('app/my-spots/page.tsx');
check('/my-spots is noindex, follow (its HTML holds no saved spots: they live in the browser)',
  myPage.includes('robots: { index: false, follow: true }'));
check('/my-spots is not in the sitemap', !read('app/sitemap.ts').includes('my-spots'));
check('the menu links /my-spots', read('components/SiteNav.tsx').includes("{ href: '/my-spots', label: 'My spots' }"));
const myList = read('components/MySpotsList.tsx');
check('the list waits for the browser\'s list before showing the empty state',
  myList.indexOf('if (!ready)') > 0 && myList.indexOf('if (!ready)') < myList.indexOf('data-my-spots-empty'));
check('the empty state says how to save a spot (the heart)', /Tap the heart/.test(myList));
check('the list links each spot page', myList.includes('href={`/spot/${s.slug}`}'));
check('/my-spots sends no request of its own from the browser', !/fetch\(|supabase/.test(myList));

if (failed) { console.log(`${failed} failed`); process.exit(1); }
console.log('mySpots: all passed');
