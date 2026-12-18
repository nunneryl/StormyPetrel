// Learn-section article index. Each route under /learn/[slug] is hand-built (not MDX) so it can
// embed its own interactive components; this list powers the index card grid and each article's
// header. A read time is the article's prose at 230 words a minute plus half a minute for each
// diagram, rounded; lib/learnArticles.test.mts recounts them and fails when one drifts.

export type LearnArticle = {
  slug: string;
  title: string;
  description: string;
  /** Plain "8 min read" string; displayed on the index card. */
  readTime: string;
  /** First published and last changed in substance ("YYYY-MM-DD", from git history): the Article
   *  JSON-LD's datePublished / dateModified and the sitemap's lastmod. Change *updated* when the
   *  article's text changes, not for code-only edits. lib/structuredData.test.mts checks them. */
  published: string;
  updated: string;
};

export const LEARN_ARTICLES: LearnArticle[] = [
  {
    slug: 'how-to-read-a-spot-page',
    title: 'How to Read a Surf Forecast',
    description:
      'A walk down a spot page, top to bottom: the rating, the five tiles, the swell breakdown, the charts, the spot\'s own needs, the nearest buoy and the hour-by-hour forecast.',
    readTime: '4 min read',
    published: '2026-12-16',
    updated: '2026-12-18',
  },
  {
    slug: 'what-the-stars-mean',
    title: 'What the Stars Mean',
    description:
      'How each hour gets its rating: wave size first, then wind, chop, period and tide, with the caps strong wind puts on it. Build a rating yourself with the same rules.',
    readTime: '4 min read',
    published: '2026-12-16',
    updated: '2026-12-16',
  },
  {
    slug: 'best-tide-for-surfing',
    title: "What's the Best Tide for Surfing?",
    description:
      'It depends on the spot. How tide changes a break, what the spots with a verified tide preference like, and how much the tide moves a rating.',
    readTime: '2 min read',
    published: '2026-12-18',
    updated: '2026-12-18',
  },
  {
    slug: 'beginner-wave-size',
    title: 'What Size Waves Are Good for Beginners?',
    description:
      'Knee to waist high, clean, and over sand. How that looks on a spot page, and why a low star rating can still be a good day to learn.',
    readTime: '2 min read',
    published: '2026-12-18',
    updated: '2026-12-18',
  },
  {
    slug: 'surf-height-vs-buoy-height',
    title: 'Surf Height vs Buoy Height',
    description:
      'Why the surf height on a spot page and the nearest buoy rarely match: one is the waves breaking at the spot, the other is every wave out at sea where the buoy floats.',
    readTime: '4 min read',
    published: '2026-12-16',
    updated: '2026-12-16',
  },
  {
    slug: 'forecasts',
    title: 'Where Our Numbers Come From',
    description:
      'The NOAA models and measurements behind every wave height, wind, tide and buoy reading on the site, how often they update, how a rating is made from them, and how we check them.',
    readTime: '5 min read',
    published: '2026-05-26',
    updated: '2026-12-16',
  },
  {
    slug: 'swell-period',
    title: 'Understanding Swell Period',
    description:
      'Why the period of a swell, the Tp on a buoy report, matters more than its height — and how to read it like a local.',
    readTime: '6 min read',
    published: '2026-05-19',
    updated: '2026-11-29',
  },
  {
    slug: 'swell-direction',
    title: 'Why Swell Direction Matters',
    description:
      'The reason two spots ten miles apart get completely different waves. Interactive maps show how a spot\'s best swell direction and swell window decide what your beach receives, with the same numbers our ratings use.',
    readTime: '6 min read',
    published: '2026-05-19',
    updated: '2026-11-29',
  },
  {
    slug: 'wind',
    title: 'How Wind Makes or Breaks a Surf Session',
    description:
      'Why offshore wind makes good waves and onshore ruins them, how strong wind caps our star ratings, the daily sea breeze cycle, regional winds like Santa Anas and trades, and how to read a wind forecast.',
    readTime: '8 min read',
    published: '2026-05-21',
    updated: '2026-12-13',
  },
  {
    slug: 'tides',
    title: 'Tides and Surfing: Why Depth Changes Everything',
    description:
      'How tide moves the depth at your break — and why a foot of swing reshapes the wave. Why reefs like mid tide, points are forgiving, beach breaks want incoming mid, and jetties often want low to mid.',
    readTime: '7 min read',
    published: '2026-05-24',
    updated: '2026-11-29',
  },
  {
    slug: 'buoys',
    title: 'How to Read a Buoy Report',
    description:
      'What WVHT, DPD, APD, and MWD actually mean (and which ones our buoy box shows), why the gap between DPD and APD is the most useful single diagnostic, why you should read two buoys, and how to calculate lead time from a deep-water station.',
    readTime: '9 min read',
    published: '2026-05-25',
    updated: '2026-11-29',
  },
  {
    slug: 'surfline-alternative',
    title: 'A Free Surfline Alternative',
    description:
      'What Stormy Petrel offers for free, with no ads and no paywall, what Surfline offers that it does not, and which suits you. Dated and sourced.',
    readTime: '2 min read',
    published: '2026-12-18',
    updated: '2026-12-18',
  },
];

export function getLearnArticle(slug: string): LearnArticle | null {
  return LEARN_ARTICLES.find((a) => a.slug === slug) ?? null;
}
