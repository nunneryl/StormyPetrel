import type { Metadata } from 'next';
import Link from 'next/link';
import { getLearnArticle } from '@/lib/learn';
import { LearnJsonLd } from '@/components/StructuredData';
import { SIZE_WORDS } from '@/lib/glossary';
import { SIZE_POINTS, rate } from '@/lib/ratingRules';
import { msToMph } from '@/lib/formatting';
import EXAMPLES from '@/lib/surfHeightExamples.json';
import { SHARE_IMAGES, SHARE_TWITTER_IMAGES } from '@/lib/shareImage';

export const revalidate = 86400;
// Static, and regenerated on the revalidate period where there is one: the root layout reads the
// spots past the Data Cache (lib/queries.ts fetchAllSpots), which would otherwise render this
// page on every request.
export const dynamic = 'force-static';

// The size words are the surf report card's (lib/glossary.ts SIZE_WORDS, held to the card by its
// test), the size credit and the worked ratings are lib/ratingRules.ts (held to interpret.py), the
// Conditions thresholds are lib/ratings.ts classifySurface, and the period example is
// pipeline/forecast/surf_height.py's own output (lib/surfHeightExamples.json).
const TITLE = 'What Size Waves Are Good for Beginners?';
const DESCRIPTION =
  'Small, clean waves up to about waist high: how that looks on a Stormy Petrel forecast, why a low rating can still mean a good day to learn, and what to check.';

export const metadata: Metadata = {
  title: { absolute: `${TITLE} | Stormy Petrel` },
  description: DESCRIPTION,
  alternates: { canonical: '/learn/beginner-wave-size' },
  openGraph: { images: SHARE_IMAGES, title: `${TITLE} | Stormy Petrel`, description: DESCRIPTION, type: 'article' },
  twitter: { images: SHARE_TWITTER_IMAGES, card: 'summary_large_image', title: `${TITLE} | Stormy Petrel`, description: DESCRIPTION },
};

// Knee to waist: the size words a beginner's range covers.
const BEGINNER_WORDS = ['Knee', 'Thigh', 'Waist'];
const credit = (ft: number) => SIZE_POINTS.find(([h]) => h === ft)?.[1];
// Worked ratings, from the rating rules: a sand beach, no tide preference, a little chop.
const OFFSHORE = 270;
const day = (faceFt: number, periodS: number, windDir: number, windSpeedMs: number) =>
  rate({ faceFt, periodS, windDir, windSpeedMs, offshoreDeg: OFFSHORE, chopRatio: 0.1, tideNorm: null, tidePreference: null, sandBeach: true }).stars;
const CLEAN_2FT = day(2, 9, OFFSHORE, 2);
const ONSHORE_2FT = day(2, 9, (OFFSHORE + 180) % 360, 7);
const mph = (ms: number) => Math.round(msToMph(ms) as number);
const ONE_M = EXAMPLES.examples.filter((e) => e.hs_m === 1);
const SHORT = ONE_M[0];
const LONG = ONE_M[ONE_M.length - 1];
const stars = (n: number) => `${n % 1 ? n.toFixed(1) : n.toFixed(0)} star${n === 1 ? '' : 's'}`;

export default function BeginnerWaveSize() {
  return (
    <article className="mx-auto max-w-[720px] px-4 sm:px-6 py-10 sm:py-14">
      <LearnJsonLd slug="beginner-wave-size" description={DESCRIPTION} />
      <nav className="mb-4 text-xs text-text-muted">
        <Link href="/learn" className="hover:text-cyan-600">
          ← All guides
        </Link>
      </nav>

      <header className="mb-8">
        <div className="text-[11px] uppercase tracking-widest2 text-text-secondary">
          Learn · {getLearnArticle('beginner-wave-size')?.readTime}
        </div>
        <h1 className="mt-1 text-3xl sm:text-4xl font-bold tracking-tightish text-text-primary">
          {TITLE}
        </h1>
        <p className="mt-3 text-base sm:text-lg text-text-secondary leading-relaxed">
          Small and clean. Here&rsquo;s what that looks like on a forecast, and what else to check
          before you paddle out.
        </p>
      </header>

      <div className="space-y-6 text-base sm:text-lg text-text-primary leading-relaxed">
        <SectionHeading>The short answer</SectionHeading>
        <p>
          While you&rsquo;re learning, look for waves from about knee to waist high. On a Stormy
          Petrel spot page that&rsquo;s a surf height in the 1&ndash;2 ft or 2&ndash;3 ft step.
          Smaller waves are slower and break with less force, so you have time to stand up, and a
          wipeout is less of a beating.
        </p>

        <SectionHeading>Feet, in body terms</SectionHeading>
        <p>
          When surfers tell us how big the waves were, they pick one of these. The beginner
          range is in bold.
        </p>
        <table className="w-full max-w-sm text-base border-collapse">
          <thead>
            <tr className="border-b border-ink-600 text-left text-text-secondary text-sm">
              <th className="py-1.5 pr-4 font-semibold">Size</th>
              <th className="py-1.5 font-semibold">Wave height</th>
            </tr>
          </thead>
          <tbody>
            {SIZE_WORDS.slice(0, 7).map(([word, ft]) => {
              const b = BEGINNER_WORDS.includes(word);
              return (
                <tr key={word} className="border-b border-ink-600/50">
                  <td className={`py-1.5 pr-4 ${b ? 'font-bold' : ''}`}>{word}</td>
                  <td className={`py-1.5 ${b ? 'font-bold' : ''}`}>{ft}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
        <p>The list carries on above head high: overhead, well overhead and bigger.</p>

        <SectionHeading>A low rating can be a good learning day</SectionHeading>
        <p>
          Our star rating starts with size: 1 ft earns {credit(1)} of the 5 stars, 2 ft earns{' '}
          {credit(2)} and 3 ft {credit(3)}, before wind, chop, period and tide adjust it. So a clean
          2 ft day with a light offshore wind rates about {stars(CLEAN_2FT)}. That&rsquo;s a quiet
          day for experienced surfers and can be a great one to learn on. Don&rsquo;t skip a day
          just because the stars are low;{' '}
          <Link href="/learn/what-the-stars-mean" className="text-link hover:underline">What the stars mean</Link>{' '}
          explains the scale.
        </p>

        <SectionHeading>What else to check</SectionHeading>
        <ul className="list-disc pl-6 space-y-2 marker:text-text-muted">
          <li>
            <strong>Wind.</strong> The Conditions tile says <em>Clean</em> when the wind is under
            about {mph(2.5)} mph or blowing roughly offshore, and <em>Choppy</em> or{' '}
            <em>Blown out</em> when it&rsquo;s onshore. Choppy water is harder to paddle and read.
            The same 2 ft with a {mph(7)} mph onshore wind rates {stars(ONSHORE_2FT)}.
          </li>
          <li>
            <strong>Period.</strong> At the same height just off the spot, a longer-period swell
            breaks bigger and with more push. On our formula, {SHORT.hs_m} m of {SHORT.period_s}-second
            swell breaks at about {SHORT.surf_ft.toFixed(1)} ft, and the same height at{' '}
            {LONG.period_s} seconds at about {LONG.surf_ft.toFixed(1)} ft.{' '}
            <Link href="/learn/swell-period" className="text-link hover:underline">Understanding swell period</Link>{' '}
            explains why.
          </li>
          <li>
            <strong>The break.</strong> Spot info shows the break type. Beach breaks over sand are
            the usual place to learn; reef and point breaks often break over rock, and
            jetties have rocks right next to the waves.
          </li>
          <li>
            <strong>Tide.</strong> Some spots get steeper or close out at one end of the tide.{' '}
            <Link href="/learn/best-tide-for-surfing" className="text-link hover:underline">What&rsquo;s the best tide for surfing?</Link>{' '}
            shows how to check.
          </li>
        </ul>
        <p>
          Open a spot near you, like{' '}
          <Link href="/spot/rockaway-beach" className="text-link hover:underline">Rockaway Beach</Link>, and the
          day chips and chart show which days and hours fall in your range. After you surf, tap{' '}
          <strong>How big were most waves?</strong> on the spot page: your answer helps us check
          the forecast.
        </p>

        <SectionHeading>Keep reading</SectionHeading>
        <ul className="list-disc pl-6 space-y-1">
          <li><Link href="/learn/how-to-read-a-spot-page" className="text-link hover:underline">How to read a surf forecast</Link></li>
          <li><Link href="/learn/surf-height-vs-buoy-height" className="text-link hover:underline">Surf height vs buoy height</Link></li>
          <li><Link href="/learn/wind" className="text-link hover:underline">How wind makes or breaks a surf session</Link></li>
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
