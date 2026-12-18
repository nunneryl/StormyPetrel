import type { Metadata } from 'next';
import Link from 'next/link';
import { getLearnArticle } from '@/lib/learn';
import { LearnJsonLd } from '@/components/StructuredData';
import { CLAIMED_FORECAST_DAYS } from '@/lib/forecastClaim';
import { NOAA_SOURCES, RATED_SPOT_COUNT } from '@/lib/siteDescription';
import { SHARE_IMAGES, SHARE_TWITTER_IMAGES } from '@/lib/shareImage';

export const revalidate = 86400;
// Static, and regenerated on the revalidate period where there is one: the root layout reads the
// spots past the Data Cache (lib/queries.ts fetchAllSpots), which would otherwise render this
// page on every request.
export const dynamic = 'force-static';

// A FACTUAL COMPARISON, DATED. Every statement about Surfline quotes or follows a source listed at
// the foot of the page (Surfline's own App Store listing, Wikipedia, and the MSW Surf Forecast
// listing for Magicseaweed), read on AS_OF. No logos, no
// screenshots, no prices (the listings disagree by region), nothing that implies an affiliation.
// Every statement about Stormy Petrel follows the code: RATED_SPOT_COUNT, CLAIMED_FORECAST_DAYS,
// NOAA_SOURCES, /accuracy, /cams, lib/mySpots (saved in the browser, no account).
const TITLE = 'A Free Surfline Alternative';
const AS_OF = '18 December 2026';
const DESCRIPTION =
  'Stormy Petrel is a free US surf forecast with no ads and no paywall. How it compares with Surfline and Magicseaweed, and which suits you.';

export const metadata: Metadata = {
  title: { absolute: `${TITLE} | Stormy Petrel` },
  description: DESCRIPTION,
  alternates: { canonical: '/learn/surfline-alternative' },
  openGraph: { images: SHARE_IMAGES, title: `${TITLE} | Stormy Petrel`, description: DESCRIPTION, type: 'article' },
  twitter: { images: SHARE_TWITTER_IMAGES, card: 'summary_large_image', title: `${TITLE} | Stormy Petrel`, description: DESCRIPTION },
};

const SOURCES = [
  {
    label: 'Surfline: Wave & Surf Reports, Apple App Store listing (seller: Surfline/Wavetrak)',
    href: 'https://apps.apple.com/us/app/surfline-wave-surf-reports/id393782096',
  },
  { label: 'Surfline, Wikipedia', href: 'https://en.wikipedia.org/wiki/Surfline' },
  {
    label: 'MSW Surf Forecast, Apple App Store listing (seller: Surfline/Wavetrak)',
    href: 'https://apps.apple.com/us/app/-/id322103952',
  },
];

export default function SurflineAlternative() {
  return (
    <article className="mx-auto max-w-[720px] px-4 sm:px-6 py-10 sm:py-14">
      <LearnJsonLd slug="surfline-alternative" description={DESCRIPTION} />
      <nav className="mb-4 text-xs text-text-muted">
        <Link href="/learn" className="hover:text-cyan-600">
          ← All guides
        </Link>
      </nav>

      <header className="mb-8">
        <div className="text-[11px] uppercase tracking-widest2 text-text-secondary">
          Learn · {getLearnArticle('surfline-alternative')?.readTime}
        </div>
        <h1 className="mt-1 text-3xl sm:text-4xl font-bold tracking-tightish text-text-primary">
          {TITLE}
        </h1>
        <p className="mt-3 text-base sm:text-lg text-text-secondary leading-relaxed">
          What Stormy Petrel gives you for free, what Surfline offers that we don&rsquo;t, and how to
          pick. As of {AS_OF}.
        </p>
      </header>

      <div className="space-y-6 text-base sm:text-lg text-text-primary leading-relaxed">
        <p>
          Surfline has been forecasting surf since 1985. Stormy Petrel is a different kind of site:
          newer, smaller, free and built on public data. We&rsquo;re independent and not
          affiliated with Surfline in any way. Here&rsquo;s a straight comparison, so you can use
          whichever fits, or both.
        </p>

        <SectionHeading>What Stormy Petrel offers</SectionHeading>
        <ul className="list-disc pl-6 space-y-2 marker:text-text-muted">
          <li>
            <strong>Free, with no ads and no paywall.</strong> Every page and every spot.
            There&rsquo;s no account: the spots you save stay in your browser.
          </li>
          <li>
            <strong>{RATED_SPOT_COUNT} US spots</strong>, from New England to Hawaii and Puerto
            Rico, each with an hour-by-hour {CLAIMED_FORECAST_DAYS}-day forecast, a star rating,
            wind, tide and the nearest buoy. See{' '}
            <Link href="/spot/rockaway-beach" className="text-link hover:underline">Rockaway Beach</Link>{' '}
            for an example.
          </li>
          <li>
            <strong>NOAA data, said plainly.</strong> The forecast is built from {NOAA_SOURCES},
            and{' '}
            <Link href="/learn/forecasts" className="text-link hover:underline">Where our numbers come from</Link>{' '}
            explains each one.
          </li>
          <li>
            <strong>Published accuracy.</strong> The{' '}
            <Link href="/accuracy" className="text-link hover:underline">accuracy page</Link> shows
            how close the wave models behind our forecast come to what the buoys measured, by
            region.
          </li>
          <li>
            <strong>The same rules at every spot.</strong> Ratings are worked out by one set of
            rules, written down in{' '}
            <Link href="/learn/what-the-stars-mean" className="text-link hover:underline">What the stars mean</Link>.
            Nobody adjusts them by hand.
          </li>
          <li>
            <strong>Links to live cams.</strong> Where a spot has a cam run by someone else, we
            link to it and credit its owner. The{' '}
            <Link href="/cams" className="text-link hover:underline">cams page</Link> lists them by
            state.
          </li>
        </ul>

        <SectionHeading>What Surfline offers that we don&rsquo;t</SectionHeading>
        <ul className="list-disc pl-6 space-y-2 marker:text-text-muted">
          <li>
            <strong>Human forecasters.</strong> Surfline describes &ldquo;an expert in-house
            forecast team&rdquo; and region-specific outlooks. Our forecast has no forecaster: it
            comes straight from the models.
          </li>
          <li>
            <strong>Its own cams.</strong> Surfline describes &ldquo;an exclusive global network of
            advanced live surf cams&rdquo;, with &ldquo;1,000+ ad-free cams&rdquo; and cam rewind
            for Premium members. We don&rsquo;t run any cams; we link to other people&rsquo;s.
          </li>
          <li>
            <strong>Longer forecasts.</strong> Premium includes extended forecasts out to 16 days. Ours stops at {CLAIMED_FORECAST_DAYS} days.
          </li>
          <li>
            <strong>A long history and the whole world.</strong> Surfline started in 1985 as a
            pay-per-call telephone surf report, and in 2017 it bought Magicseaweed, a UK-based
            surf forecasting company. Magicseaweed has since shut down as a separate service: its
            app listing says it &ldquo;has joined Surfline and is no longer being supported&rdquo;.
            Surfline&rsquo;s cams cover surf around the world; we cover the US only.
          </li>
        </ul>

        <SectionHeading>How the two are paid for</SectionHeading>
        <p>
          Surfline&rsquo;s app is free to download, with paid Premium plans; its listing says the
          app contains advertising, and offers a cheaper Premium option where you watch a short ad
          each time you open a cam. Prices vary by country, so check the listing for yours.
          Stormy Petrel has no paid plan and no ads.
        </p>

        <SectionHeading>Which suits you</SectionHeading>
        <ul className="list-disc pl-6 space-y-2 marker:text-text-muted">
          <li>
            <strong>Surfline</strong>, if you want a forecaster&rsquo;s read on the swell, cams you
            can rewind, forecasts further ahead than ours, or spots outside the US.
          </li>
          <li>
            <strong>Stormy Petrel</strong>, if you want a free US forecast with no ads, whose
            sources and accuracy you can check for yourself.
          </li>
        </ul>
        <p>
          Nothing stops you using both. If you&rsquo;re new to reading a forecast,{' '}
          <Link href="/learn/how-to-read-a-spot-page" className="text-link hover:underline">How to read a surf forecast</Link>{' '}
          is a good place to start.
        </p>

        <p className="text-sm text-text-secondary">
          Surfline and Magicseaweed are names of their owner, Surfline/Wavetrak. Stormy Petrel is
          independent and has no connection with either. Facts about Surfline are from the sources
          below, read on {AS_OF}; if something here is out of date, tell us and we&rsquo;ll fix it.
        </p>
      </div>

      <section className="mt-10 pt-6 border-t border-ink-600 text-xs text-text-muted leading-relaxed">
        <div className="text-[10px] uppercase tracking-widest2 mb-2">Sources (read {AS_OF})</div>
        {SOURCES.map((s) => (
          <p key={s.href} className="mb-2">
            <a href={s.href} className="text-link hover:underline" rel="noopener noreferrer" target="_blank">
              {s.label}
            </a>
          </p>
        ))}
      </section>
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
