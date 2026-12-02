/**
 * SURF NEWS: the homepage's row of links out to surf publications, from their own public RSS /
 * Atom feeds. Pure parsing, filtering and choosing; the fetching is lib/news.ts.
 *
 * WHAT A CARD CARRIES. The feed's headline, the source's name, the item's date, its link (opened
 * in a new tab) and the publisher's picture for that item, hotlinked: the feed's own image
 * (media:thumbnail, media:content with an image, or an image enclosure), else the first picture
 * inside the item's own feed content. Never article text, the feed's summary, or any text we write
 * about it. An item with no picture is skipped; a source can have its pictures turned off
 * (`images: false`, its stories then show without one) or be switched off (`enabled: false`).
 *
 * THE PARSER IS FORGIVING (docs/ux_principles.md, Postel): real feeds carry stray whitespace
 * before the XML declaration, HTML entities XML does not know, and unescaped `&` in URLs, which a
 * strict XML parser rejects. Items are found by their tags, values unwrapped from CDATA and their
 * entities decoded; anything without a title, an http(s) link and a date is dropped.
 *
 * OFF-TOPIC FILTER. An item is dropped when its headline or a category matches OFF_TOPIC (gift
 * guides, deals and sales, product reviews and buyer's guides, and the other board sports: skate,
 * snow, kite, wing, windsurf), when a category is one of OFF_TOPIC_CATEGORIES (gear, apparel,
 * guides, sponsored), or, for a source with a category allow-list, when it is filed under none of
 * them. Each source may add its own words.
 *
 * Import-free, so lib/newsCore.test.mts runs on bare Node.
 */

export type NewsSource = {
  id: string;
  name: string;
  url: string;
  /** Show this source at all (false: skipped, its feed not fetched). */
  enabled?: boolean;
  /** Show this source's pictures (false: its stories show with no picture). */
  images: boolean;
  /** Extra off-topic words for this source (matched like OFF_TOPIC). */
  offTopic?: readonly string[];
  /** Keep only items filed under one of these feed categories (any case), for a source that
   *  mixes its news with brand features under its own labels. */
  categories?: readonly string[];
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
export const MAX_PER_SOURCE = 2;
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

/** The publisher's feed image for an item: media:thumbnail, an image media:content, or an image
 *  enclosure, in that order; https only (a page served over https cannot show http images). */
export function feedImage(block: string): string | null {
  const url = attrUrl(/<media:thumbnail\b[^>]*\burl="([^"]+)"/i, block)
    ?? attrUrl(/<media:content\b(?=[^>]*\bmedium="image")[^>]*\burl="([^"]+)"/i, block)
    ?? attrUrl(/<media:content\b[^>]*\burl="([^"]+\.(?:jpe?g|png|webp)(?:\?[^"]*)?)"/i, block)
    ?? attrUrl(/<enclosure\b(?=[^>]*\btype="image\/)[^>]*\burl="([^"]+)"/i, block);
  return url && /^https:\/\//i.test(url) ? url : null;
}

/** Not a story picture: tracking pixels, emoji, avatars, share buttons, feed badges. */
const NOT_A_PICTURE = /(?:gravatar\.com|\/smilies\/|\/emoji\/|s\.w\.org|feedburner|pixel|spacer|blank\.gif|\/avatars?\/|\/icons?\/|share|logo)/i;

/** The first picture inside the item's own feed content (content:encoded, else description): an
 *  https <img> that is not a pixel, emoji, avatar or badge. The text around it is never kept. */
export function contentImage(block: string): string | null {
  for (const name of ['content:encoded', 'description', 'content', 'summary']) {
    const m = new RegExp(`<${name}\\b[^>]*>([\\s\\S]*?)</${name}>`, 'i').exec(block);
    if (!m) continue;
    const cdata = /^\s*<!\[CDATA\[([\s\S]*?)\]\]>\s*$/.exec(m[1]);
    const html = cdata ? cdata[1] : decodeEntities(m[1]);
    for (const img of html.matchAll(/<img\b[^>]*>/gi)) {
      const src = /\bsrc\s*=\s*["']([^"']+)["']/i.exec(img[0]);
      if (!src) continue;
      const url = decodeEntities(src[1]).trim();
      const w = /\bwidth\s*=\s*["']?(\d+)/i.exec(img[0]);
      const h = /\bheight\s*=\s*["']?(\d+)/i.exec(img[0]);
      if (!/^https:\/\//i.test(url) || NOT_A_PICTURE.test(url)) continue;
      if ((w && Number(w[1]) < 100) || (h && Number(h[1]) < 60)) continue;
      return url;
    }
  }
  return null;
}

/** The item's picture: the feed image, else the first picture in its own feed content. */
export function itemImage(block: string): string | null {
  return feedImage(block) ?? contentImage(block);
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

/** Feed categories that mark shopping and brand content: matched against a whole category name,
 *  any case (a headline saying "gear" or "guide" is not dropped for it). */
export const OFF_TOPIC_CATEGORIES = [
  'gear', 'gear & accessories', 'accessories', 'apparel', 'stuff we like', 'shop', 'shopping',
  'product', 'products', 'guide', 'gift guide', 'sponsored', 'partner', 'partner content', 'advertorial',
];

const OFF_TOPIC_RE = words(OFF_TOPIC);
const OFF_TOPIC_CATS = new Set(OFF_TOPIC_CATEGORIES);

/** Why an item is dropped, or null when it is kept. */
export function offTopicReason(item: Pick<NewsItem, 'title' | 'categories'>, extra: readonly string[] = [],
  allowCategories: readonly string[] = []): string | null {
  const re = extra.length ? words([...OFF_TOPIC, ...extra]) : OFF_TOPIC_RE;
  for (const text of [item.title, ...item.categories]) {
    const m = re.exec(text);
    if (m) return m[0].toLowerCase();
  }
  const cats = item.categories.map((c) => c.toLowerCase().trim());
  const cat = cats.find((c) => OFF_TOPIC_CATS.has(c));
  if (cat) return `category: ${cat}`;
  if (allowCategories.length && !cats.some((c) => allowCategories.some((a) => a.toLowerCase() === c))) {
    return `not filed under ${allowCategories.join(' or ')}`;
  }
  return null;
}

/**
 * The cards: on-topic items from the last MAX_AGE_DAYS with a picture (or from a source whose
 * pictures are off), at most MAX_PER_SOURCE from any one publisher so none dominates, MAX_ITEMS
 * in all, newest first.
 */
export function chooseNews(bySource: ReadonlyArray<{ source: NewsSource; items: readonly NewsItem[] }>, nowMs: number): NewsItem[] {
  const oldest = nowMs - MAX_AGE_DAYS * 86_400_000;
  const seen = new Set<string>();
  const byDate = (a: NewsItem, b: NewsItem) => b.date.localeCompare(a.date);
  return bySource
    .filter(({ source }) => source.enabled !== false)
    .flatMap(({ source, items }) => items
      .filter((i) => Date.parse(i.date) >= oldest && Date.parse(i.date) <= nowMs + 3_600_000)
      .filter((i) => offTopicReason(i, source.offTopic, source.categories) === null)
      .filter((i) => !source.images || i.image !== null)
      .map((i) => (source.images ? i : { ...i, image: null }))
      .sort(byDate)
      .filter((i) => {
        const key = i.title.toLowerCase();
        if (seen.has(key)) return false;
        seen.add(key);
        return true;
      })
      .slice(0, MAX_PER_SOURCE))
    .sort(byDate)
    .slice(0, MAX_ITEMS);
}
