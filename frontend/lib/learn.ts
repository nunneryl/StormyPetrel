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
};

export const LEARN_ARTICLES: LearnArticle[] = [
  {
    slug: 'how-to-read-a-spot-page',
    title: 'How to Read a Spot Page',
    description:
      'A walk down a spot page, top to bottom: the rating, the five tiles, the swell breakdown, the charts, the spot\'s own needs, the nearest buoy and the hour-by-hour forecast.',
    readTime: '4 min read',
  },
  {
    slug: 'what-the-stars-mean',
    title: 'What the Stars Mean',
    description:
      'How each hour gets its rating: wave size first, then wind, chop, period and tide, with the caps strong wind puts on it. Build a rating yourself with the same rules.',
    readTime: '4 min read',
  },
  {
    slug: 'swell-period',
    title: 'Understanding Swell Period',
    description:
      'Why the period of a swell, the Tp on a buoy report, matters more than its height — and how to read it like a local.',
    readTime: '6 min read',
  },
  {
    slug: 'swell-direction',
    title: 'Why Swell Direction Matters',
    description:
      'The reason two spots ten miles apart get completely different waves. Interactive maps show how a spot\'s best swell direction and swell window decide what your beach receives, with the same numbers our ratings use.',
    readTime: '6 min read',
  },
  {
    slug: 'wind',
    title: 'How Wind Makes or Breaks a Surf Session',
    description:
      'Why offshore wind makes good waves and onshore ruins them, how strong wind caps our star ratings, the daily sea breeze cycle, regional winds like Santa Anas and trades, and how to read a wind forecast.',
    readTime: '8 min read',
  },
  {
    slug: 'tides',
    title: 'Tides and Surfing: Why Depth Changes Everything',
    description:
      'How tide moves the depth at your break — and why a foot of swing reshapes the wave. Why reefs like mid tide, points are forgiving, beach breaks want incoming mid, and jetties often want low to mid.',
    readTime: '7 min read',
  },
  {
    slug: 'buoys',
    title: 'How to Read a Buoy Report',
    description:
      'What WVHT, DPD, APD, and MWD actually mean (and which ones our buoy box shows), why the gap between DPD and APD is the most useful single diagnostic, why you should read two buoys, and how to calculate lead time from a deep-water station.',
    readTime: '9 min read',
  },
  {
    slug: 'forecasts',
    title: 'How a Surf Forecast Actually Works',
    description:
      'A surf forecast is a stack of nested models: weather → global wave → nearshore wave model → wind, tide and the spot → star rating. How each layer works, what our stars mean, and why accuracy drops off after three days.',
    readTime: '8 min read',
  },
];

export function getLearnArticle(slug: string): LearnArticle | null {
  return LEARN_ARTICLES.find((a) => a.slug === slug) ?? null;
}
