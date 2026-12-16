import type { Metadata } from 'next';
import Link from 'next/link';
import { getLearnArticle } from '@/lib/learn';
import { SpotPageMap, SPOT_PAGE_SECTIONS } from '@/components/learn/SpotPageMap';
import { BUOY_DISPLAY_LIMIT_KM, BUOY_STALE_HOURS } from '@/lib/buoyDisplay';
import { CLAIMED_FORECAST_LABEL } from '@/lib/forecastClaim';
import { siteUrl } from '@/lib/site-url';

export const revalidate = 86400;
// Static, and regenerated on the revalidate period where there is one: the root layout reads the
// spots past the Data Cache (lib/queries.ts fetchAllSpots), which would otherwise render this
// page on every request.
export const dynamic = 'force-static';

const TITLE = 'How to Read a Spot Page';
const DESCRIPTION =
  'A walk down a Stormy Petrel spot page, top to bottom: the rating, the five tiles, the swell breakdown, the charts, the spot\'s own needs, the nearest buoy and the hour-by-hour forecast.';

export const metadata: Metadata = {
  title: { absolute: `${TITLE} | Stormy Petrel` },
  description: DESCRIPTION,
  alternates: { canonical: '/learn/how-to-read-a-spot-page' },
  openGraph: { title: `${TITLE} | Stormy Petrel`, description: DESCRIPTION, type: 'article' },
  twitter: { card: 'summary_large_image', title: `${TITLE} | Stormy Petrel`, description: DESCRIPTION },
};

// The worked example: the spot the glossary's "See it on a spot page" links open.
const EX = '/spot/manasquan-inlet';
const heading = (n: number) => SPOT_PAGE_SECTIONS[n - 1];

export default function HowToReadASpotPage() {
  const base = siteUrl();
  const jsonLd = {
    '@context': 'https://schema.org',
    '@type': 'Article',
    headline: TITLE,
    description: DESCRIPTION,
    url: `${base}/learn/how-to-read-a-spot-page`,
    isPartOf: { '@type': 'WebSite', name: 'Stormy Petrel', url: base },
    author: { '@type': 'Organization', name: 'Stormy Petrel' },
    publisher: { '@type': 'Organization', name: 'Stormy Petrel', url: base },
  };

  return (
    <article className="mx-auto max-w-[720px] px-4 sm:px-6 py-10 sm:py-14">
      <script
        type="application/ld+json"
        // eslint-disable-next-line react/no-danger
        dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd) }}
      />

      <nav className="mb-4 text-xs text-text-muted">
        <Link href="/learn" className="hover:text-cyan-600">
          ← All guides
        </Link>
      </nav>

      <header className="mb-8">
        <div className="text-[11px] uppercase tracking-widest2 text-text-secondary">
          Learn · {getLearnArticle('how-to-read-a-spot-page')?.readTime}
        </div>
        <h1 className="mt-1 text-3xl sm:text-4xl font-bold tracking-tightish text-text-primary">
          {TITLE}
        </h1>
        <p className="mt-3 text-base sm:text-lg text-text-secondary leading-relaxed">
          Every spot has a page like{' '}
          <Link href="/spot/manasquan-inlet" className="text-link hover:underline">Manasquan Inlet</Link>&rsquo;s.
          Here&rsquo;s what each part tells you, top to bottom.
        </p>
      </header>

      <div className="space-y-6 text-base sm:text-lg text-text-primary leading-relaxed">
        <p>
          The short answer is at the top: how good it is right now and how big. Everything below
          explains why, and what&rsquo;s coming. Open the example spot in another tab and follow along.
        </p>

        <SpotPageMap />

        <Section n={1}>
          <p>
            The spot&rsquo;s name, its state, and a <strong>Save</strong> button that adds it to My
            spots in this browser (no account). Under the name, what it breaks over (beach, reef,
            point, jetty or rivermouth) and, where we can vouch for it, the tide it likes. A break
            type we haven&rsquo;t checked yet says &ldquo;(unverified)&rdquo;.
          </p>
          <p>
            Beside them is the <strong>rating</strong> for the hour you&rsquo;re in: a word, stars
            and a number. Under it, &ldquo;Model run 10 h ago&rdquo; says how old the wave model run
            behind the forecast is. <Link href="/learn/what-the-stars-mean" className="text-link hover:underline">What the stars mean</Link>.
          </p>
        </Section>

        <Section n={2}>
          <p>
            A few lines on what kind of break it is, which way it faces, the swell and wind it wants
            and the tide it likes, written from the spot&rsquo;s facts. It ends with the nearest
            spots, each a link. On a phone you see the first paragraph; tap <strong>More</strong> for
            the rest.
          </p>
        </Section>

        <Section n={3}>
          <p>The conditions now, for this hour:</p>
          <ul className="list-disc pl-6 space-y-2">
            <li>
              <strong>Surf height</strong>: how big the breaking waves are, as a range in feet
              (&ldquo;3-4ft&rdquo;), with the swell&rsquo;s period under it. It&rsquo;s labelled{' '}
              <Link href="/learn/glossary#model-estimate" className="text-link hover:underline">Model estimate</Link>:
              it comes from wave models, not from anyone at the beach.{' '}
              <Link href="/learn/surf-height-vs-buoy-height" className="text-link hover:underline">Why it isn&rsquo;t the buoy&rsquo;s number</Link>.
            </li>
            <li>
              <strong>Swell</strong>: where the main swell comes from, as a compass point and in
              degrees.
            </li>
            <li>
              <strong>Wind</strong>: speed in mph, the direction it blows from, and how it lines up
              with the spot, from offshore (good) through cross-shore to onshore (bad).
            </li>
            <li>
              <strong>Tide</strong>: the tide&rsquo;s height in feet and whether it&rsquo;s rising,
              falling or slack. A few spots far from a tide station show times only.
            </li>
            <li>
              <strong>Conditions</strong>: Clean, Mixed, Choppy or Blown out, from the wind, with how
              much of the water is wind chop rather than swell.
            </li>
          </ul>
        </Section>

        <Section n={4}>
          <p>
            If you surfed today, tap how big most of the waves were, from ankle to triple overhead.
            Your answer is how we check the forecast. It never changes a rating.
          </p>
        </Section>

        <Section n={5}>
          <p>
            Every swell in the water this hour, biggest first, with its height, period and direction,
            plus the wind sea. The compass shows where each comes from against the spot&rsquo;s{' '}
            <Link href="/learn/glossary#swell-window" className="text-link hover:underline">swell window</Link>{' '}
            (the directions open ocean reaches it from) and its best swell direction. The heights here
            are out at sea, so they&rsquo;re bigger than the surf height.{' '}
            <Link href="/learn/swell-direction" className="text-link hover:underline">Why direction matters</Link>.
          </p>
        </Section>

        <Section n={6}>
          <p>
            Where a spot has a cam, a link to it on the owner&rsquo;s site, credited to them. If it
            has failed our daily check twice running, it says &ldquo;Offline right now&rdquo; and when
            it last worked; if it&rsquo;s the spot&rsquo;s main cam, it also names the nearest spots
            with a working one.
          </p>
        </Section>

        <Section n={7}>
          <p>
            Surf height, wind and tide for the next 48 hours. Touch or hover over any of them to see
            that hour on all three, and the same row lights up in the forecast table.
          </p>
        </Section>

        <Section n={8}>
          <ul className="list-disc pl-6 space-y-2">
            <li>
              <strong>Spot info</strong>: the break type, the tide it likes (or &ldquo;—&rdquo; where we
              can&rsquo;t vouch for one) and, where we have it, how crowded it gets.
            </li>
            <li>
              <strong>Optimal conditions</strong>: the swell direction, wind, tide and break that make
              it work. Compare these with the tiles to see how close today is.
            </li>
            <li>
              <strong>Nearest buoy</strong>: a NOAA buoy within {BUOY_DISPLAY_LIMIT_KM} km and its last
              wave reading from the past {BUOY_STALE_HOURS} hours, or a backup buoy&rsquo;s. It measures
              the waves out at sea, before they reach the spot.{' '}
              <Link href="/learn/buoys" className="text-link hover:underline">How to read a buoy report</Link>.
            </li>
          </ul>
        </Section>

        <Section n={9}>
          <p>
            The {CLAIMED_FORECAST_LABEL} forecast. The day chips show each day&rsquo;s best daylight
            hour: its height and rating word, in the rating&rsquo;s colour. The chart under them goes
            in three-hour steps; tap <strong>Show table</strong> for the hour-by-hour grid, with rating,
            surf height, period, swell, wind, tide and the high and low tide times.
          </p>
        </Section>

        <Section n={10}>
          <p>
            Back to the map, more spots in the same state, this guide, the{' '}
            <Link href="/learn/glossary" className="text-link hover:underline">glossary</Link>, and
            &ldquo;Report incorrect data&rdquo;, which opens an email to us about this spot.
          </p>
        </Section>

        <h2 className="pt-4 text-xl sm:text-2xl font-bold tracking-tightish text-text-primary">Keep reading</h2>
        <ul className="list-disc pl-6 space-y-1">
          <li><Link href="/learn/what-the-stars-mean" className="text-link hover:underline">What the stars mean</Link></li>
          <li><Link href="/learn/glossary" className="text-link hover:underline">Glossary: every term on the page</Link></li>
          <li><Link href={EX} className="text-link hover:underline">The example spot, Manasquan Inlet</Link></li>
        </ul>
      </div>
    </article>
  );
}

function Section({ n, children }: { n: number; children: React.ReactNode }) {
  const s = heading(n);
  return (
    <section id={s.id} className="space-y-4">
      <h2 className="pt-4 text-xl sm:text-2xl font-bold tracking-tightish text-text-primary">
        <span className="mr-2 text-cyan-600">{s.n}.</span>
        {s.name}
      </h2>
      {children}
    </section>
  );
}
