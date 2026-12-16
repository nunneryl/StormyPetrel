import type { Metadata } from 'next';
import Link from 'next/link';
import { getLearnArticle } from '@/lib/learn';
import { BuoyToBreakDiagram } from '@/components/learn/BuoyToBreakDiagram';
import { BUOY_DISPLAY_LIMIT_KM, BUOY_STALE_HOURS } from '@/lib/buoyDisplay';
import { HEADLINE_HEIGHT_LABEL, HEIGHT_BASIS_LABEL } from '@/lib/heightBasis';
import EXAMPLES from '@/lib/surfHeightExamples.json';
import { siteUrl } from '@/lib/site-url';

export const revalidate = 86400;
// Static, and regenerated on the revalidate period where there is one: the root layout reads the
// spots past the Data Cache (lib/queries.ts fetchAllSpots), which would otherwise render this
// page on every request.
export const dynamic = 'force-static';

const TITLE = 'Surf Height vs Buoy Height';
const DESCRIPTION =
  'Why the surf height on a spot page and the nearest buoy’s wave height rarely match: one is the waves breaking at the spot, the other is every wave out at sea where the buoy floats.';

export const metadata: Metadata = {
  title: { absolute: `${TITLE} | Stormy Petrel` },
  description: DESCRIPTION,
  alternates: { canonical: '/learn/surf-height-vs-buoy-height' },
  openGraph: { title: `${TITLE} | Stormy Petrel`, description: DESCRIPTION, type: 'article' },
  twitter: { card: 'summary_large_image', title: `${TITLE} | Stormy Petrel`, description: DESCRIPTION },
};

// The worked examples are pipeline/forecast/surf_height.py's own output, held to it by
// pipeline/tests/test_surf_height_examples.py.
const M_TO_FT = 3.281;
const ft = (x: number) => `${x.toFixed(1)} ft`;
const ONE_M = EXAMPLES.examples.filter((e) => e.hs_m === 1);
const TWO_M = EXAMPLES.examples.find((e) => e.hs_m === 2);
const PCT = Math.round(EXAMPLES.scale * 100);

export default function SurfHeightVsBuoyHeight() {
  const base = siteUrl();
  const jsonLd = {
    '@context': 'https://schema.org',
    '@type': 'Article',
    headline: TITLE,
    description: DESCRIPTION,
    url: `${base}/learn/surf-height-vs-buoy-height`,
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
          Learn · {getLearnArticle('surf-height-vs-buoy-height')?.readTime}
        </div>
        <h1 className="mt-1 text-3xl sm:text-4xl font-bold tracking-tightish text-text-primary">
          {TITLE}
        </h1>
        <p className="mt-3 text-base sm:text-lg text-text-secondary leading-relaxed">
          A spot page shows two wave heights, and they rarely agree. Here&rsquo;s why, and
          what each one is good for.
        </p>
      </header>

      <div className="space-y-6 text-base sm:text-lg text-text-primary leading-relaxed">
        <SectionHeading>The short version</SectionHeading>
        <p>
          The <strong>{HEADLINE_HEIGHT_LABEL}</strong> tile is our estimate of the waves as they
          break at the spot. The <strong>Nearest buoy</strong> box is what a buoy measured where it
          floats, out at sea, before the waves reach the coast. Same ocean, different place,
          different question. Open{' '}
          <Link href="/spot/manasquan-inlet" className="text-link hover:underline">Manasquan Inlet</Link>{' '}
          and you&rsquo;ll see both.
        </p>

        <BuoyToBreakDiagram />

        <SectionHeading>What the buoy measures</SectionHeading>
        <p>
          The box shows a NOAA buoy within {BUOY_DISPLAY_LIMIT_KM} km of the spot, and its last
          reading from the past {BUOY_STALE_HOURS} hours. Its wave height is <strong>Hs</strong>,
          the significant height: roughly the average of the biggest third of the waves it felt.
          It counts everything in the water where it sits: every swell, from every direction,
          plus the chop the local wind is kicking up. Many buoys sit in deep water well offshore,
          where nothing has bent or blocked the swell yet.{' '}
          <Link href="/learn/buoys" className="text-link hover:underline">How to read a buoy report</Link>.
        </p>

        <SectionHeading>What surf height is</SectionHeading>
        <p>It&rsquo;s built in three steps, numbered as in the drawing:</p>
        <ol className="list-decimal pl-6 space-y-2 marker:text-text-muted">
          <li>
            <strong>Out at sea.</strong> NOAA&rsquo;s global wave model, WAVEWATCH III, carries the
            swell across the ocean. A buoy reading is a check on this part.
          </li>
          <li>
            <strong>Just off the spot.</strong> NOAA&rsquo;s nearshore model, NWPS, bends the swell
            around headlands, blocks it behind islands and spreads it over the shelf, using the
            real seafloor. We read its height at a point just off the spot, and treat it as the
            height in {EXAMPLES.depth_m} m of water.
          </li>
          <li>
            <strong>At the break.</strong> As a wave runs into shallower water it slows down and
            grows, and it breaks once it&rsquo;s about {EXAMPLES.gamma} times as high as the water
            is deep. We work out that breaking height from the height and the period, then show{' '}
            {PCT}% of it, so the number describes most of the bigger waves, not the biggest sets.
          </li>
        </ol>
        <p>
          Where NWPS doesn&rsquo;t cover an hour, we use WAVEWATCH III&rsquo;s swells instead,
          counting only what the spot&rsquo;s swell window lets in, with a boost for longer-period
          swell. Either way it&rsquo;s labelled <strong>{HEIGHT_BASIS_LABEL.model}</strong>: it
          comes from models, not from anyone measuring the waves at the spot.
        </p>

        <SectionHeading>Period changes the answer</SectionHeading>
        <p>
          The same height just off the spot breaks bigger when the period is longer, because a
          long-period wave grows more on the way in. Here&rsquo;s the formula&rsquo;s answer for{' '}
          {ONE_M[0].hs_m} m ({ft(ONE_M[0].hs_m * M_TO_FT)}) at the {EXAMPLES.depth_m} m point:
        </p>
        <table className="w-full max-w-md text-base border-collapse">
          <thead>
            <tr className="border-b border-ink-600 text-left text-text-secondary text-sm">
              <th className="py-1.5 pr-4 font-semibold">Period</th>
              <th className="py-1.5 pr-4 font-semibold">Breaking height</th>
              <th className="py-1.5 font-semibold">{HEADLINE_HEIGHT_LABEL}</th>
            </tr>
          </thead>
          <tbody>
            {ONE_M.map((e) => (
              <tr key={e.period_s} className="border-b border-ink-600/50">
                <td className="py-1.5 pr-4">{e.period_s} s</td>
                <td className="py-1.5 pr-4">{ft(e.breaking_ft)}</td>
                <td className="py-1.5 font-semibold">{ft(e.surf_ft)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {TWO_M && (
          <p>
            Twice the height doesn&rsquo;t quite double it: {TWO_M.hs_m} m at {TWO_M.period_s}{' '}
            seconds comes out at {ft(TWO_M.surf_ft)}, because a bigger wave breaks in deeper water
            and has less room to grow.
          </p>
        )}

        <SectionHeading>Why the two numbers differ</SectionHeading>
        <ul className="list-disc pl-6 space-y-2 marker:text-text-muted">
          <li>
            <strong>Different places.</strong> The buoy can be up to {BUOY_DISPLAY_LIMIT_KM} km
            away, out in open water. Your spot may be tucked behind a point or facing away from
            the swell.
          </li>
          <li>
            <strong>Direction.</strong> The buoy feels swell from every direction. The spot only
            gets what its{' '}
            <Link href="/learn/glossary#swell-window" className="text-link hover:underline">swell window</Link>{' '}
            lets in. A big swell from the wrong side reads big at the buoy and small at the spot.
          </li>
          <li>
            <strong>Wind chop.</strong> The buoy&rsquo;s Hs includes the local wind chop. Surf
            height is built from the swell, so a windy day can read bigger at the buoy.
          </li>
          <li>
            <strong>Period.</strong> As the table shows, the same height breaks bigger at a longer
            period. The buoy&rsquo;s Hs doesn&rsquo;t change with period; surf height does.
          </li>
          <li>
            <strong>Timing.</strong> The buoy box shows its last reading. Surf height is the
            forecast for the hour you&rsquo;re in, and a swell can take hours to get from the
            buoy to the beach.
          </li>
        </ul>

        <SectionHeading>Which one to use</SectionHeading>
        <p>
          Use the surf height to decide whether to go. Use the buoy to check the forecast: if the
          buoy is reading bigger or longer-period swell than the swell breakdown expected,
          the surf may run bigger too. The swell breakdown&rsquo;s rows are heights out at sea, so
          they&rsquo;re the closer match to a buoy, not the surf height. And if you surf, tap{' '}
          <strong>How big were most waves?</strong> on the spot page: your answer is how we check
          the forecast.
        </p>
        <p>
          We publish how close the wave models come to the buoys on the{' '}
          <Link href="/accuracy" className="text-link hover:underline">accuracy page</Link>.
        </p>

        <SectionHeading>Keep reading</SectionHeading>
        <ul className="list-disc pl-6 space-y-1">
          <li><Link href="/learn/forecasts" className="text-link hover:underline">Where our numbers come from</Link></li>
          <li><Link href="/learn/buoys" className="text-link hover:underline">How to read a buoy report</Link></li>
          <li><Link href="/blog/methodology" className="text-link hover:underline">The full method, with the numbers behind it</Link></li>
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
