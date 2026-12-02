/**
 * Pins for the surf news parser, filter and chooser (lib/newsCore.ts).
 *
 *     node --experimental-strip-types frontend/lib/newsCore.test.mts
 *
 * The fixtures are shaped like the real feeds checked on 2 Dec 2026: Surfer's RSS (media:thumbnail
 * on every item), WordPress feeds whose only picture is inside the item's content (Tracks, Carve) or
 * that have none at all (Freesurf), a Joomla feed (Surfer Today), a feed with a stray blank
 * line before its XML declaration and an unescaped `&` in a URL, and an Atom feed. Every expected
 * value is written out.
 */
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import {
  MAX_ITEMS, MAX_PER_SOURCE, OFF_TOPIC, OFF_TOPIC_CATEGORIES, chooseNews, contentImage, decodeEntities, itemImage,
  offTopicReason, parseFeed, type NewsItem,
} from './newsCore.ts';

let failed = 0;
function check(name: string, ok: boolean, detail = '') {
  if (ok) console.log(`  PASS  ${name}`);
  else { failed++; console.log(`  FAIL  ${name}${detail ? ` — ${detail}` : ''}`); }
}
function eq(name: string, got: unknown, want: unknown) {
  check(name, JSON.stringify(got) === JSON.stringify(want), `got ${JSON.stringify(got)}`);
}

const SURFER = `<?xml version="1.0" encoding="UTF-8"?>
<rss xmlns:media="http://search.yahoo.com/mrss/" version="2.0"><channel><title>Surfer</title>
<item><title><![CDATA[Yago Dora Unleashes on Endless Surf’s Largest Wave Pool Yet in Brazil (Video)]]></title>
<link>https://www.surfer.com/news/yago-dora-endless-surf</link><pubDate>Tue, 01 Dec 2026 18:02:11 GMT</pubDate>
<category><![CDATA[News]]></category><description><![CDATA[<p>Article text we never show.</p>]]></description>
<media:thumbnail url="https://www.surfer.com/.image/abc/endless.jpg?profile=rss" width="1200" height="675"/></item>
<item><title>The 9 Best Wetsuits of 2026, Reviewed</title><link>https://www.surfer.com/gear/best-wetsuits</link>
<pubDate>Mon, 30 Nov 2026 12:00:00 GMT</pubDate><category>Gear</category>
<media:thumbnail url="https://www.surfer.com/.image/def/wetsuits.jpg"/></item>
<item><title>Holiday Gift Guide for the Surfer Who Has Everything</title><link>https://www.surfer.com/gear/gift-guide</link>
<pubDate>Sun, 29 Nov 2026 12:00:00 GMT</pubDate><media:thumbnail url="https://www.surfer.com/.image/ghi/gifts.jpg"/></item>
<item><title>Swell of the Season Lights Up Mavericks</title><link>https://www.surfer.com/news/mavericks</link>
<pubDate>Sat, 28 Nov 2026 12:00:00 GMT</pubDate><category>News</category><category>Snowboarding</category>
<media:thumbnail url="https://www.surfer.com/.image/jkl/mavs.jpg"/></item>
<item><title>Old Story</title><link>https://www.surfer.com/news/old</link><pubDate>Mon, 02 Nov 2026 12:00:00 GMT</pubDate>
<media:thumbnail url="https://www.surfer.com/.image/old.jpg"/></item>
</channel></rss>`;

const NO_IMAGE = `

<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel>
<item><title>Kelly Slater &amp; Quiksilver: &lsquo;The Long Goodbye&rsquo;</title><link>https://stabmag.com/news/long-goodbye</link>
<pubDate>Tue, 01 Dec 2026 09:00:00 +0000</pubDate><description>&lt;img src="https://stabmag.com/inline.jpg"&gt;</description></item>
<item><title>No date here</title><link>https://stabmag.com/news/x</link></item>
<item><title></title><link>https://stabmag.com/news/y</link><pubDate>Tue, 01 Dec 2026 09:00:00 +0000</pubDate></item>
</channel></rss>`;

const MESSY = `<rss><channel><item><title>Waves &nbsp;&amp; Tides</title>
<link>https://example.org/a?x=1&y=2</link><pubDate>Wed, 02 Dec 2026 01:00:00 GMT</pubDate>
<enclosure url="https://example.org/i.jpg?a=1&b=2" type="image/jpeg" length="1"/></item>
<item><title>Plain http image</title><link>https://example.org/b</link><pubDate>Wed, 02 Dec 2026 00:00:00 GMT</pubDate>
<media:content url="http://example.org/insecure.jpg" medium="image"/></item></channel></rss>`;

const ATOM = `<feed xmlns="http://www.w3.org/2005/Atom"><entry><title type="html">Atom &amp; Swell</title>
<link rel="alternate" href="https://atom.example/post"/><updated>2026-12-01T10:00:00Z</updated>
<category term="Surf"/><media:content xmlns:media="http://search.yahoo.com/mrss/" url="https://atom.example/p.webp"/></entry></feed>`;

// --- 1. parsing -------------------------------------------------------------------------------
const surfer = parseFeed(SURFER, { id: 'surfer', name: 'Surfer' });
eq('Surfer: five items, newest first', surfer.map((i) => i.link.split('/').pop()),
  ['yago-dora-endless-surf', 'best-wetsuits', 'gift-guide', 'mavericks', 'old']);
eq('the CDATA title, unwrapped', surfer[0].title, 'Yago Dora Unleashes on Endless Surf’s Largest Wave Pool Yet in Brazil (Video)');
eq('the date, as ISO', surfer[0].date, '2026-12-01T18:02:11.000Z');
eq('the thumbnail', surfer[0].image, 'https://www.surfer.com/.image/abc/endless.jpg?profile=rss');
eq('categories', surfer[3].categories, ['News', 'Snowboarding']);
check('no article text is kept', !JSON.stringify(surfer).includes('Article text'));
const stab = parseFeed(NO_IMAGE, { id: 'stab', name: 'Stab' });
eq('a blank line before the declaration, entities decoded; no date or no title is dropped', stab.map((i) => i.title),
  ['Kelly Slater & Quiksilver: ‘The Long Goodbye’']);
eq('a picture only inside the description (escaped HTML) is used', stab[0].image, 'https://stabmag.com/inline.jpg');
const messy = parseFeed(MESSY, { id: 'm', name: 'M' });
eq('an unescaped & in a URL survives', messy.map((i) => i.link), ['https://example.org/a?x=1&y=2', 'https://example.org/b']);
eq('an image enclosure', messy[0].image, 'https://example.org/i.jpg?a=1&b=2');
eq('&nbsp; and &amp; decoded, spaces collapsed', messy[0].title, 'Waves & Tides');
eq('an http image is not used (the site is https)', messy[1].image, null);
const atom = parseFeed(ATOM, { id: 'a', name: 'A' });
eq('Atom: title, alternate link, updated, category term, media:content by extension',
  [atom[0].title, atom[0].link, atom[0].date, atom[0].categories, atom[0].image],
  ['Atom & Swell', 'https://atom.example/post', '2026-12-01T10:00:00.000Z', ['Surf'], 'https://atom.example/p.webp']);
eq('garbage is no items, not an error', parseFeed('<html>not a feed</html>', { id: 'x', name: 'X' }), []);
eq('numeric entities', decodeEntities('&#8217;&#x2014;'), '’—');
const TRACKS_ITEM = `<item><title>Southland</title><link>https://tracksmag.com.au/southland/</link>
<pubDate>Sun, 29 Nov 2026 22:00:00 +0000</pubDate><category><![CDATA[News]]></category>
<description><![CDATA[<p>Short summary.</p>]]></description>
<content:encoded><![CDATA[<p><img src="https://secure.gravatar.com/avatar/abc?s=96" width="96" height="96"/>
<img src="https://tracksmag.com.au/pixel.gif" width="1" height="1"/>
<img decoding="async" width="1024" height="683" src="https://tracksmag.com.au/wp-content/uploads/2026/11/southland-4-1024x683.jpg" class="wp-image"/>
<img src="https://tracksmag.com.au/wp-content/uploads/2026/11/second.jpg"/> Body text we never keep.</p>]]></content:encoded></item>`;
const tracks = parseFeed(`<rss><channel>${TRACKS_ITEM}</channel></rss>`, { id: 'tracks', name: 'Tracks' });
eq('no feed image: the first real picture in the item\'s own content (not the avatar or the pixel)', tracks[0].image,
  'https://tracksmag.com.au/wp-content/uploads/2026/11/southland-4-1024x683.jpg');
check('...and none of the content\'s text is kept', !JSON.stringify(tracks).includes('Body text') && !JSON.stringify(tracks).includes('Short summary'));
eq('a feed image wins over a content picture', itemImage('<media:thumbnail url="https://a/t.jpg"/><content:encoded><![CDATA[<img src="https://a/c.jpg">]]></content:encoded>'), 'https://a/t.jpg');
eq('content pictures: http, emoji, tiny and none are not used', [
  contentImage('<description><![CDATA[<img src="http://a/x.jpg">]]></description>'),
  contentImage('<description><![CDATA[<img src="https://s.w.org/images/core/emoji/15/72x72/1f30a.png">]]></description>'),
  contentImage('<description><![CDATA[<img src="https://a/small.jpg" width="40" height="40">]]></description>'),
  contentImage('<description><![CDATA[<p>The post appeared first on Freesurf.</p>]]></description>'),
], [null, null, null, null]);
eq('itemImage prefers the thumbnail', itemImage('<media:content url="https://a/c.jpg" medium="image"/><media:thumbnail url="https://a/t.jpg"/>'), 'https://a/t.jpg');

// --- 2. off-topic -----------------------------------------------------------------------------
eq('a gear round-up (the first listed phrase in the headline is the reason)', offTopicReason(surfer[1]), 'best wetsuits');
eq('a review', offTopicReason({ title: 'Firewire Seaside, Reviewed', categories: [] }), 'reviewed');
eq('a gift guide', offTopicReason(surfer[2]), 'gift guide');
eq('another board sport, by category', offTopicReason(surfer[3]), 'snowboarding');
eq('surf news is kept', offTopicReason(surfer[0]), null);
eq('whole words only: "skier" is not "ski", "dealt" is not "deal"', offTopicReason({ title: 'Big-wave skier dealt a heavy hand', categories: [] }), null);
eq('a source\'s own words', offTopicReason({ title: 'Podcast: episode 40', categories: [] }, ['podcast']), 'podcast');
eq('a shopping category, by whole name (Freesurf\'s gear posts)', offTopicReason({ title: 'Rip Curl Elasto Wetsuit', categories: ['Gear & Accessories', 'Stuff We Like'] }), 'category: gear & accessories');
eq('a guide category (Carve\'s gift list)', offTopicReason({ title: 'The Christmas Line-Up', categories: ['For my slider', 'Guide', 'News'] }), 'category: guide');
eq('"gear" or "guide" in a headline is not a category', offTopicReason({ title: 'A Guide to Surviving Pipeline', categories: ['News'] }), null);
eq('a source\'s category allow-list (Tracks: News or Film)', [
  offTopicReason({ title: 'Remora Velocity Cover', categories: ['Journal'] }, [], ['News', 'Film']),
  offTopicReason({ title: 'Maria Nilsson and the making of Atmosea', categories: ['General', 'Journal', 'news'] }, [], ['News', 'Film']),
], ['not filed under News or Film', null]);
check('the category list covers gear, apparel, guides and sponsored posts', ['gear', 'apparel', 'guide', 'sponsored', 'stuff we like'].every((w) => OFF_TOPIC_CATEGORIES.includes(w)));
check('the list covers gift guides, deals, reviews and the other board sports',
  ['gift guide', 'deals', 'review', 'skate', 'snowboard', 'kite', 'wing foil', 'windsurf'].every((w) => OFF_TOPIC.includes(w)));

// --- 3. choosing ------------------------------------------------------------------------------
const NOW = Date.parse('2026-12-02T13:00:00Z');
const surferSrc = { id: 'surfer', name: 'Surfer', url: '', images: true };
eq('on topic, from the last 14 days, with an image', chooseNews([{ source: surferSrc, items: surfer }], NOW).map((i) => i.link.split('/').pop()),
  ['yago-dora-endless-surf']);
const many = (id: string, n: number, hour0: number): NewsItem[] => Array.from({ length: n }, (_, k) => ({
  sourceId: id, source: id, title: `${id} ${k}`, link: `https://${id}.example/${k}`,
  date: new Date(Date.parse('2026-12-02T00:00:00Z') - (hour0 + k) * 3_600_000).toISOString(),
  image: `https://${id}.example/${k}.jpg`, categories: [],
}));
const src = (id: string) => ({ id, name: id, url: '', images: true });
const bare = many('f', 3, 0).map((i) => ({ ...i, image: null }));
eq('a source with no pictures at all shows nothing (Freesurf today)', chooseNews([{ source: src('f'), items: bare }], NOW), []);
eq('...unless its images are turned off: then it shows, with no picture',
  chooseNews([{ source: { ...src('f'), images: false }, items: bare }], NOW).map((i) => [i.title, i.image]), [['f 0', null], ['f 1', null]]);
eq('one source: two cards, never more', chooseNews([{ source: src('a'), items: many('a', 9, 0) }], NOW).map((i) => i.title), ['a 0', 'a 1']);
eq('four sources: two each at most, newest first, six in all', chooseNews([
  { source: src('a'), items: many('a', 9, 0) }, { source: src('b'), items: many('b', 9, 0.5) },
  { source: src('c'), items: many('c', 9, 10) }, { source: src('d'), items: many('d', 9, 30) },
], NOW).map((i) => i.title), ['a 0', 'b 0', 'a 1', 'b 1', 'c 0', 'c 1']);
eq('a source switched off shows nothing', chooseNews([{ source: { ...src('a'), enabled: false }, items: many('a', 3, 0) }, { source: src('b'), items: many('b', 1, 5) }], NOW).map((i) => i.title), ['b 0']);
eq('two per source', MAX_PER_SOURCE, 2);
eq('at most six', MAX_ITEMS, 6);
const dupe = [{ source: src('a'), items: many('a', 1, 0) }, { source: src('b'), items: many('a', 1, 0).map((i) => ({ ...i, sourceId: 'b', source: 'b', link: 'https://b.example/x' })) }];
eq('the same headline twice is shown once', chooseNews(dupe, NOW).length, 1);

// --- 4. wiring --------------------------------------------------------------------------------
const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const read = (p: string) => readFileSync(join(root, p), 'utf8');
const news = read('lib/news.ts');
check('feeds refresh once a day', news.includes('NEWS_REVALIDATE_S = 86_400') && news.includes('next: { revalidate: NEWS_REVALIDATE_S }'));
check('a feed has a timeout, and a failure is logged and skipped', news.includes('AbortSignal.timeout(FEED_TIMEOUT_MS)') && news.includes("'/feeds/news'") && news.includes('return [];'));
const sources = read('lib/newsSources.ts');
check('no Surfline', !/surfline/i.test(sources.replace(/\/\*[\s\S]*?\*\//g, '')));
check('a switched-off source is not fetched', news.includes('.filter((s) => s.enabled !== false)'));
const { NEWS_SOURCES } = await import('./newsSources.ts');
eq('the sources', NEWS_SOURCES.map((s) => s.id), ['surfer', 'surfertoday', 'tracks', 'carve', 'freesurf']);
check('every source is an https feed with the switches set', NEWS_SOURCES.every((s) => s.url.startsWith('https://') && typeof s.images === 'boolean'));
const card = read('components/SurfNews.tsx');
check('cards open in a new tab', card.includes('target="_blank"') && card.includes('rel="noopener noreferrer"'));
check('images are lazy, fixed size, no referrer', card.includes('loading="lazy"') && card.includes('width={320}') && card.includes('height={180}') && card.includes('referrerPolicy="no-referrer"'));
check('no summary or description is shown', !/description|summary/.test(card.replace(/\/\*[\s\S]*?\*\//g, '')));

if (failed) { console.log(`${failed} failed`); process.exit(1); }
console.log('newsCore: all passed');
