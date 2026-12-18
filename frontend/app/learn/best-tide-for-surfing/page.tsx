import type { Metadata } from 'next';
import Link from 'next/link';
import { getLearnArticle } from '@/lib/learn';
import { LearnJsonLd } from '@/components/StructuredData';
import { QUALITY_WEIGHTS, tideMultiplier } from '@/lib/ratingRules';
import { SHARE_IMAGES, SHARE_TWITTER_IMAGES } from '@/lib/shareImage';

export const revalidate = 86400;
// Static, and regenerated on the revalidate period where there is one: the root layout reads the
// spots past the Data Cache (lib/queries.ts fetchAllSpots), which would otherwise render this
// page on every request.
export const dynamic = 'force-static';

// Every rule here is read from lib/ratingRules.ts (tideMultiplier, QUALITY_WEIGHTS), the copy of
// the pipeline's rating rules held to interpret.py by ratingRules.cases.json. The counts of
// verified tide preferences are the roster's on AS_OF (spots_enriched.json, sources reviewed,
// researched or scraped); lib/learnArticles.test.mts recounts them.
const TITLE = "What's the Best Tide for Surfing?";
const AS_OF = '18 December 2026';
const DESCRIPTION =
  'There is no single best tide: it depends on the spot. How tide changes a break, what our verified spots prefer, and how the tide moves a rating.';

export const metadata: Metadata = {
  title: { absolute: `${TITLE} | Stormy Petrel` },
  description: DESCRIPTION,
  alternates: { canonical: '/learn/best-tide-for-surfing' },
  openGraph: { images: SHARE_IMAGES, title: `${TITLE} | Stormy Petrel`, description: DESCRIPTION, type: 'article' },
  twitter: { images: SHARE_TWITTER_IMAGES, card: 'summary_large_image', title: `${TITLE} | Stormy Petrel`, description: DESCRIPTION },
};

/** Verified tide preferences on the roster, AS_OF: [label, spots]. */
const VERIFIED_TIDES: [string, number][] = [
  ['All tides', 57], ['Low to mid', 23], ['Mid', 15], ['Mid to high', 13], ['Low', 12], ['High', 6],
];
const VERIFIED_TOTAL = VERIFIED_TIDES.reduce((n, [, c]) => n + c, 0);

// How much the tide can move a rating: its score (0.6 to 1) is weighted, so the rating moves by
// the score to the power of the tide's weight.
const pct = (score: number) => Math.round((1 - score ** QUALITY_WEIGHTS.tide) * 100);
const WRONG = tideMultiplier(0.9, 'mid');      // a mid-tide spot at high tide
const OPPOSITE = tideMultiplier(0.9, 'low');   // a low-tide spot at high tide
const BETWEEN = tideMultiplier(0.5, 'low');    // a low-tide spot at mid tide

export default function BestTideForSurfing() {
  return (
    <article className="mx-auto max-w-[720px] px-4 sm:px-6 py-10 sm:py-14">
      <LearnJsonLd slug="best-tide-for-surfing" description={DESCRIPTION} />
      <nav className="mb-4 text-xs text-text-muted">
        <Link href="/learn" className="hover:text-cyan-600">
          ← All guides
        </Link>
      </nav>

      <header className="mb-8">
        <div className="text-[11px] uppercase tracking-widest2 text-text-secondary">
          Learn · {getLearnArticle('best-tide-for-surfing')?.readTime}
        </div>
        <h1 className="mt-1 text-3xl sm:text-4xl font-bold tracking-tightish text-text-primary">
          {TITLE}
        </h1>
        <p className="mt-3 text-base sm:text-lg text-text-secondary leading-relaxed">
          The short answer: it depends on the spot. Here&rsquo;s why, and how to find out for yours.
        </p>
      </header>

      <div className="space-y-6 text-base sm:text-lg text-text-primary leading-relaxed">
        <SectionHeading>Why tide matters</SectionHeading>
        <p>
          The tide changes how deep the water is over the bottom where the waves break. Too deep
          and a wave can roll through without breaking properly; too shallow and it can close out
          or break hard onto the bottom. Each spot&rsquo;s bottom is shaped differently, so each
          has its own sweet spot. The{' '}
          <Link href="/learn/tides" className="text-link hover:underline">tides guide</Link> goes
          deeper on the why.
        </p>

        <SectionHeading>What the spots we&rsquo;ve checked prefer</SectionHeading>
        <p>
          We only use a spot&rsquo;s tide preference once we&rsquo;ve found it stated on a page about
          that spot. As of {AS_OF}, {VERIFIED_TOTAL} spots have one:
        </p>
        <table className="w-full max-w-sm text-base border-collapse">
          <thead>
            <tr className="border-b border-ink-600 text-left text-text-secondary text-sm">
              <th className="py-1.5 pr-4 font-semibold">Best tide</th>
              <th className="py-1.5 font-semibold">Spots</th>
            </tr>
          </thead>
          <tbody>
            {VERIFIED_TIDES.map(([label, n]) => (
              <tr key={label} className="border-b border-ink-600/50">
                <td className="py-1.5 pr-4">{label}</td>
                <td className="py-1.5 tabular-nums">{n}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <p>
          So the most common answer is &ldquo;any tide&rdquo;, and after that something between low
          and mid. A few spots really do want one end of the tide. For example,{' '}
          <Link href="/spot/malibu-surfrider-beach" className="text-link hover:underline">Malibu Surfrider Beach</Link>{' '}
          likes mid to high,{' '}
          <Link href="/spot/manasquan-inlet" className="text-link hover:underline">Manasquan Inlet</Link>{' '}
          likes mid, and{' '}
          <Link href="/spot/sebastian-inlet" className="text-link hover:underline">Sebastian Inlet</Link>{' '}
          works at all tides.
        </p>

        <SectionHeading>How to find the right tide for your spot</SectionHeading>
        <ul className="list-disc pl-6 space-y-2 marker:text-text-muted">
          <li>
            <strong>Spot info</strong> on the spot page shows the tide preference. A dash
            (&ldquo;—&rdquo;) means we haven&rsquo;t verified one yet, not that the tide
            doesn&rsquo;t matter.
          </li>
          <li>
            <strong>The Tide tile</strong> shows the tide&rsquo;s height now and whether it&rsquo;s
            rising or falling, and the tide chart shows the next 48 hours with the highs and lows.
            Times are the spot&rsquo;s local time.
          </li>
          <li>
            <strong>Ask locally.</strong> For a spot with no verified preference, people who surf
            it every day will know.
          </li>
        </ul>

        <SectionHeading>How the tide moves a rating</SectionHeading>
        <p>
          We place each hour&rsquo;s tide between the lowest and highest tides in the forecast: the
          bottom 30% of that range counts as low, the top 30% as high and the middle 40% as mid. When the tide is where a verified spot likes it, the
          rating gets full marks for tide. When it isn&rsquo;t, the rating drops a little: a mid-tide
          spot at high tide loses about {pct(WRONG)}%, and a low-tide spot at high tide about{' '}
          {pct(OPPOSITE)}% ({pct(BETWEEN)}% at mid). That can be enough to drop it half a star.
        </p>
        <p>
          Tide is the lightest of the four things that adjust a rating, after wind, chop and
          period. A spot with no verified preference, or one that works at all tides, never
          loses anything to the tide.{' '}
          <Link href="/learn/what-the-stars-mean" className="text-link hover:underline">What the stars mean</Link>{' '}
          has the whole rule.
        </p>

        <SectionHeading>Keep reading</SectionHeading>
        <ul className="list-disc pl-6 space-y-1">
          <li><Link href="/learn/tides" className="text-link hover:underline">Tides and surfing: why depth changes everything</Link></li>
          <li><Link href="/learn/how-to-read-a-spot-page" className="text-link hover:underline">How to read a surf forecast</Link></li>
          <li><Link href="/learn/beginner-wave-size" className="text-link hover:underline">What size waves are good for beginners?</Link></li>
        </ul>
      </div>
    </article>
  );
}

function SectionHeading({ children }: { children: React.ReactNode }) {
  return (
    <h2 className="pt-4 text-xl sm:text-2xl font-bold tracking-tightish text-text-primary">
      {children}
    </h2>
  );
}
