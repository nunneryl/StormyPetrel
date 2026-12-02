/**
 * SURF NEWS: the homepage's row of links out to surf publications, from their own public RSS /
 * Atom feeds. Pure parsing, filtering and choosing; the fetching is lib/news.ts.
 *
 * WHAT A CARD CARRIES. The feed's headline, the source's name, the item's date, its link (opened
 * in a new tab) and the image the publisher put in the feed for that item (media:thumbnail,
 * media:content with an image, or an image enclosure). Never article text, the feed's summary, or
 * any text we write about it. An item with no feed image is skipped; a source can have its images
 * turned off (`images: false`), and then shows no picture.
 *
 * THE PARSER IS FORGIVING (docs/ux_principles.md, Postel): real feeds carry stray whitespace
 * before the XML declaration, HTML entities XML does not know, and unescaped `&` in URLs, which a
 * strict XML parser rejects. Items are found by their tags, values unwrapped from CDATA and their
 * entities decoded; anything without a title, an http(s) link and a date is dropped.
 *
 * OFF-TOPIC FILTER. A headline or category matching OFF_TOPIC is dropped: gift guides, deals and
 * sales, product reviews and buyer's guides, and other board sports (skate, snow, kite, wing,
 * windsurf). Each source may add its own words and category allow-list.
 *
 * Import-free, so lib/newsCore.test.mts runs on bare Node.
 */

export type NewsSource = {
  id: string;
  name: string;
  url: string;
  /** Show the feed's images for this source. */
  images: boolean;
  /** Extra off-topic words for this source (matched like OFF_TOPIC). */
  offTopic?: readonly string[];
};

export type NewsItem = {
  sourceId: string;
  source: string;
  title: string;
  link: string;
  /** ISO 8601. */
  date: string;
  image: string | null;
  categories: string[];
};

export const MAX_ITEMS = 6;
export const MAX_PER_SOURCE = 3;
export const MAX_AGE_DAYS = 14;

/** Gift guides, deals, reviews and buyer's guides, and the other board sports. Whole words, any
 *  case, in the headline or a category. */
export const OFF_TOPIC = [
  'gift guide', 'gift ideas', 'gifts for', 'deal', 'deals', 'sale', 'discount', 'coupon', 'promo code',
  'black friday', 'cyber monday', 'prime day', 'review', 'reviewed', 'buyer\'s guide', 'buyers guide',
  'best wetsuits', 'best surfboards', 'gear guide', 'sponsored', 'partner content',
  'skate', 'skateboard', 'skateboarding', 'snowboard', 'snowboarding', 'ski', 'skiing',
  'kite', 'kitesurf', 'kitesurfing', 'kiteboarding', 'wing foil', 'wingfoil', 'wingfoiling',
  'windsurf', 'windsurfing', 'mountain bike', 'mtb',
];

const ENTITIES: Record<string, string> = {
  amp: '&', lt: '<', gt: '>', quot: '"', apos: "'", nbsp: ' ', ndash: '–', mdash: '—',
  lsquo: '‘', rsquo: '’', ldquo: '“', rdquo: '”', hellip: '…', eacute: 'é', ntilde: 'ñ',
};

export function decodeEntities(s: string): string {
  return s.replace(/&(#x[0-9a-f]+|#\d+|[a-z]+);/gi, (m, e: string) => {
    if (e[0] === '#') {
      const n = e[1] === 'x' || e[1] === 'X' ? parseInt(e.slice(2), 16) : parseInt(e.slice(1), 10);
      return Number.isFinite(n) && n > 0 && n < 0x110000 ? String.fromCodePoint(n) : '';
    }
    return ENTITIES[e.toLowerCase()] ?? m;
  });
}

function unwrap(v: string): string {
  const cdata = /^\s*<!\[CDATA\[([\s\S]*?)\]\]>\s*$/.exec(v);
  return decodeEntities((cdata ? cdata[1] : v).replace(/<[^>]+>/g, '')).replace(/\s+/g, ' ').trim();
}

function tag(block: string, name: string): string {
  const m = new RegExp(`<${name}\\b[^>]*>([\\s\\S]*?)</${name}>`, 'i').exec(block);
  return m ? unwrap(m[1]) : '';
}

function attrUrl(re: RegExp, block: string): string | null {
  const m = re.exec(block);
  return m ? decodeEntities(m[1]).trim() : null;
}

/** The publisher's image for an item: media:thumbnail, an image media:content, or an image
 *  enclosure, in that order; https only (a page served over https cannot show http images). */
export function itemImage(block: string): string | null {
  const url = attrUrl(/<media:thumbnail\b[^>]*\burl="([^"]+)"/i, block)
    ?? attrUrl(/<media:content\b(?=[^>]*\bmedium="image")[^>]*\burl="([^"]+)"/i, block)
    ?? attrUrl(/<media:content\b[^>]*\burl="([^"]+\.(?:jpe?g|png|webp)(?:\?[^"]*)?)"/i, block)
    ?? attrUrl(/<enclosure\b(?=[^>]*\btype="image\/)[^>]*\burl="([^"]+)"/i, block);
  return url && /^https:\/\//i.test(url) ? url : null;
}

function itemLink(block: string): string | null {
  const rss = tag(block, 'link');
  if (/^https?:\/\//i.test(rss)) return rss;
  const atom = /<link\b(?=[^>]*\brel="alternate"|(?![^>]*\brel=))[^>]*\bhref="([^"]+)"/i.exec(block);
  return atom && /^https?:\/\//i.test(atom[1]) ? decodeEntities(atom[1]) : null;
}

/** The feed's items, newest first, each with a title, an http(s) link and a valid date. */
export function parseFeed(xml: string, source: Pick<NewsSource, 'id' | 'name'>): NewsItem[] {
  const blocks = xml.match(/<item\b[\s\S]*?<\/item>/gi) ?? xml.match(/<entry\b[\s\S]*?<\/entry>/gi) ?? [];
  const out: NewsItem[] = [];
  for (const b of blocks) {
    const title = tag(b, 'title');
    const link = itemLink(b);
    const raw = tag(b, 'pubDate') || tag(b, 'published') || tag(b, 'updated') || tag(b, 'dc:date');
    const ms = Date.parse(raw);
    if (!title || !link || !Number.isFinite(ms)) continue;
    const categories = [...b.matchAll(/<category\b[^>]*?(?:\bterm="([^"]*)"[^>]*\/>|>([\s\S]*?)<\/category>)/gi)]
      .map((m) => unwrap(m[1] ?? m[2] ?? '')).filter(Boolean);
    out.push({ sourceId: source.id, source: source.name, title, link, date: new Date(ms).toISOString(),
      image: itemImage(b), categories });
  }
  return out.sort((a, b) => b.date.localeCompare(a.date));
}

function words(list: readonly string[]): RegExp {
  const esc = list.map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, '\\$&').replace(/\s+/g, '\\s+'));
  return new RegExp(`\\b(?:${esc.join('|')})\\b`, 'i');
}

const OFF_TOPIC_RE = words(OFF_TOPIC);

/** Why an item is dropped, or null when it is kept. */
export function offTopicReason(item: Pick<NewsItem, 'title' | 'categories'>, extra: readonly string[] = []): string | null {
  const re = extra.length ? words([...OFF_TOPIC, ...extra]) : OFF_TOPIC_RE;
  for (const text of [item.title, ...item.categories]) {
    const m = re.exec(text);
    if (m) return m[0].toLowerCase();
  }
  return null;
}

/**
 * The cards: on-topic items from the last MAX_AGE_DAYS with a feed image (or from a source whose
 * images are off), MAX_ITEMS in all, newest first. Variety first: up to MAX_PER_SOURCE from each
 * source, then any slots left are filled from whichever sources have more, newest first.
 */
export function chooseNews(bySource: ReadonlyArray<{ source: NewsSource; items: readonly NewsItem[] }>, nowMs: number): NewsItem[] {
  const oldest = nowMs - MAX_AGE_DAYS * 86_400_000;
  const seen = new Set<string>();
  const eligible = bySource.map(({ source, items }) => items
    .filter((i) => Date.parse(i.date) >= oldest && Date.parse(i.date) <= nowMs + 3_600_000)
    .filter((i) => offTopicReason(i, source.offTopic) === null)
    .filter((i) => !source.images || i.image !== null)
    .map((i) => (source.images ? i : { ...i, image: null }))
    .sort((a, b) => b.date.localeCompare(a.date))
    .filter((i) => {
      const key = i.title.toLowerCase();
      if (seen.has(key)) return false;
      seen.add(key);
      return true;
    }));
  const first = eligible.flatMap((list) => list.slice(0, MAX_PER_SOURCE));
  const rest = eligible.flatMap((list) => list.slice(MAX_PER_SOURCE)).sort((a, b) => b.date.localeCompare(a.date));
  const byDate = (a: NewsItem, b: NewsItem) => b.date.localeCompare(a.date);
  const chosen = [...first].sort(byDate).slice(0, MAX_ITEMS);
  for (const i of rest) {
    if (chosen.length >= MAX_ITEMS) break;
    chosen.push(i);
  }
  return chosen.sort(byDate);
}
