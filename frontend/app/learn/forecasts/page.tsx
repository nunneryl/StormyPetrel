import type { Metadata } from 'next';
import Link from 'next/link';
import { getLearnArticle } from '@/lib/learn';
import { ForecastPipelineDiagram } from '@/components/learn/ForecastPipelineDiagram';
import { ForecastSkillCurve } from '@/components/learn/ForecastSkillCurve';
import { BUOY_DISPLAY_LIMIT_KM, BUOY_STALE_HOURS } from '@/lib/buoyDisplay';
import { CDIP_HOMEPAGE } from '@/lib/cdipCredit';
import { CLAIMED_FORECAST_DAYS } from '@/lib/forecastClaim';
import { BUOY_UPDATES, FORECAST_UPDATES } from '@/lib/updateCadence';
import { siteUrl } from '@/lib/site-url';

export const revalidate = 86400;
// Static, and regenerated on the revalidate period where there is one: the root layout reads the
// spots past the Data Cache (lib/queries.ts fetchAllSpots), which would otherwise render this
// page on every request.
export const dynamic = 'force-static';

// The URL stays /learn/forecasts; the article was "How a Surf Forecast Actually Works" until
// December 2026. Every source and rule here is the methodology post's "Where the data comes
// from", "Where the wave height comes from" and "Wind" sections, in plain words.
const TITLE = 'Where Our Numbers Come From';
const DESCRIPTION =
  'The NOAA models and measurements behind every wave height, wind, tide and buoy reading on Stormy Petrel, how often they update, how a rating is made from them, and how we check them.';

export const metadata: Metadata = {
  title: { absolute: `${TITLE} | Stormy Petrel` },
  description: DESCRIPTION,
  alternates: { canonical: '/learn/forecasts' },
  openGraph: { title: `${TITLE} | Stormy Petrel`, description: DESCRIPTION, type: 'article' },
  twitter: { card: 'summary_large_image', title: `${TITLE} | Stormy Petrel`, description: DESCRIPTION },
};

export default function ForecastsArticle() {
  const base = siteUrl();
  const jsonLd = {
    '@context': 'https://schema.org',
    '@type': 'Article',
    headline: TITLE,
    description: DESCRIPTION,
    url: `${base}/learn/forecasts`,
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
          Learn · {getLearnArticle('forecasts')?.readTime}
        </div>
        <h1 className="mt-1 text-3xl sm:text-4xl font-bold tracking-tightish text-text-primary">
          {TITLE}
        </h1>
        <p className="mt-3 text-base sm:text-lg text-text-secondary leading-relaxed">
          Every number on a spot page comes from public data, most of it NOAA&rsquo;s.
          Here&rsquo;s where each one comes from, and what we do with it.
        </p>
      </header>

      <div className="space-y-6 text-base sm:text-lg text-text-primary leading-relaxed">
        <p>
          Nobody here watches the waves or edits the forecast. A program reads the models and
          measurements below, works out every spot&rsquo;s numbers by the same rules, and
          publishes them. The forecast is {FORECAST_UPDATES} and runs {CLAIMED_FORECAST_DAYS} days
          ahead. On any spot page, like{' '}
          <Link href="/spot/manasquan-inlet" className="text-link hover:underline">Manasquan Inlet&rsquo;s</Link>,
          the line under the rating says how old the model run behind it is.
        </p>

        <ForecastPipelineDiagram />

        <SectionHeading>Waves</SectionHeading>
        <p>
          <strong>WAVEWATCH III</strong> is NOAA&rsquo;s global wave model. It grows waves from
          the winds of NOAA&rsquo;s global weather model and carries them across the ocean. At
          each point it splits the sea into up to three swells plus the local wind sea, each with
          its own height, period and direction, in 3-hour steps. The swell breakdown on a spot
          page comes straight from it, and so do the swell direction and period.
        </p>
        <p>
          <strong>NWPS</strong>, NOAA&rsquo;s Nearshore Wave Prediction System, is run by each
          coastal forecast office on a much finer grid, over the real seafloor. It bends the swell
          around headlands, blocks it behind islands and slows it over the shelf. Most spots&rsquo;
          heights come from NWPS: we read a point just off the spot for each hour the latest run
          covers, after checking that point against a buoy. Other hours use WAVEWATCH III.
        </p>
        <p>
          That height isn&rsquo;t the surf height yet. We carry it in to where the waves break,
          the same way at every spot.{' '}
          <Link href="/learn/surf-height-vs-buoy-height" className="text-link hover:underline">
            Surf height vs buoy height
          </Link>{' '}
          explains how, and why it won&rsquo;t match the buoy.
        </p>

        <SectionHeading>Wind</SectionHeading>
        <p>
          Wind comes from <strong>HRRR</strong>, a 3-km model NOAA runs every hour. It catches
          sea breezes and offshore winds off the land that coarser models smooth away. We use it
          for the first 48 hours of each run and NWPS&rsquo;s wind after that. HRRR only covers
          the mainland US, so Hawaii and Puerto Rico use NWPS wind throughout. Each spot reads the
          nearest HRRR point over water on its seaward side, because wind over land is slowed by
          the land.{' '}
          <Link href="/learn/wind" className="text-link hover:underline">How wind makes or breaks a session</Link>.
        </p>

        <SectionHeading>Tides</SectionHeading>
        <p>
          Tides are NOAA&rsquo;s predictions for the nearest tide station: hourly where the
          station publishes them, otherwise built from its high and low times. They&rsquo;re
          shown in the spot&rsquo;s local time. A few Mendocino spots are too far from a station
          that predicts heights, so they show high and low times only.{' '}
          <Link href="/learn/tides" className="text-link hover:underline">Tides and surfing</Link>.
        </p>

        <SectionHeading>Buoys</SectionHeading>
        <p>
          Buoy readings are NOAA&rsquo;s, from the National Data Buoy Center, and come in{' '}
          {BUOY_UPDATES}. A spot page shows the latest reading from a buoy within{' '}
          {BUOY_DISPLAY_LIMIT_KM} km that has reported in the past {BUOY_STALE_HOURS} hours. Buoys
          also check NWPS before we use it at a spot, and at some spots and hours they fill in the
          swell&rsquo;s direction and period.{' '}
          <Link href="/learn/buoys" className="text-link hover:underline">How to read a buoy report</Link>.
        </p>

        <SectionHeading>From numbers to a rating</SectionHeading>
        <p>
          Each hour&rsquo;s rating is worked out from those numbers and the spot&rsquo;s own
          facts (which way it faces, its swell window, its break type and, where we&rsquo;ve
          verified it, the tide it likes), by the same rules at every spot.{' '}
          <Link href="/learn/what-the-stars-mean" className="text-link hover:underline">What the stars mean</Link>{' '}
          walks through them. Nobody adjusts a rating by hand, and the reports surfers send in
          are used only to check the forecast, never to change it.
        </p>

        <SectionHeading>How we check it</SectionHeading>
        <ul className="list-disc pl-6 space-y-2 marker:text-text-muted">
          <li>
            <strong>Against the buoys.</strong> The{' '}
            <Link href="/accuracy" className="text-link hover:underline">accuracy page</Link>{' '}
            compares the wave models with what the buoys measured, by region and by how far ahead
            the forecast was.
          </li>
          <li>
            <strong>Against CDIP MOP in California.</strong> CDIP&rsquo;s MOP model, at the
            Scripps Institution of Oceanography, works out the waves just outside the surf zone
            along the California coast. Every week we compare our height with it at 137
            California spots. We don&rsquo;t use it to set our heights: a spot that runs well
            away from it points us at a setup to check and fix. MOP data courtesy of{' '}
            <a href={CDIP_HOMEPAGE} target="_blank" rel="noreferrer" className="text-link hover:underline">
              CDIP, Scripps Institution of Oceanography
            </a>
            .
          </li>
          <li>
            <strong>Against the National Weather Service.</strong> We compare our surf height
            with the NWS Surf Zone Forecasts&rsquo; ranges. Those are forecasts too, so we change
            our height only on measurements.
          </li>
        </ul>
        <p>
          The{' '}
          <Link href="/blog/methodology" className="text-link hover:underline">full method</Link>{' '}
          has the numbers behind all of this.
        </p>

        <SectionHeading>Further out, less sure</SectionHeading>
        <p>
          Every forecast gets less sure the further ahead it looks, because small errors in the
          starting weather grow over time. Surf needs more than the big picture: it needs the wind
          at one beach and a swell&rsquo;s arrival to within hours, and that runs out sooner.
          That&rsquo;s why the forecast stops at {CLAIMED_FORECAST_DAYS} days.
        </p>

        <ForecastSkillCurve />

        <p className="text-sm text-text-secondary">
          The curve is illustrative: it shows the shape of how forecast skill falls with lead
          time, not a measurement of ours. Our measured errors, by lead day, are on the{' '}
          <Link href="/accuracy" className="text-link hover:underline">accuracy page</Link>.
        </p>

        <ul className="list-disc pl-6 space-y-2 marker:text-text-muted">
          <li>
            <strong>Lean on the next couple of days.</strong> Further out, read the forecast as
            the shape of what&rsquo;s coming: a swell, its direction, roughly when.
          </li>
          <li>
            <strong>Watch the buoys as a swell gets close.</strong> A buoy out to sea sees it
            before your beach does, and tells you whether it&rsquo;s arriving bigger or smaller
            than forecast.
          </li>
          <li>
            <strong>Treat the stars as a starting point.</strong> They can&rsquo;t tell you how
            crowded it is or whether the sandbars are working this week.
          </li>
        </ul>

        <SectionHeading>Keep reading</SectionHeading>
        <ul className="list-disc pl-6 space-y-1">
          <li><Link href="/learn/surf-height-vs-buoy-height" className="text-link hover:underline">Surf height vs buoy height</Link></li>
          <li><Link href="/learn/glossary" className="text-link hover:underline">Glossary</Link></li>
          <li><Link href="/blog/methodology" className="text-link hover:underline">The full method</Link></li>
        </ul>
      </div>

      <section className="mt-10 pt-6 border-t border-ink-600 text-xs text-text-muted leading-relaxed">
        <div className="text-[10px] uppercase tracking-widest2 mb-2">References</div>
        <p className="mb-2">
          Booij, N., Ris, R.C. &amp; Holthuijsen, L.H. (1999). A third-generation wave model for
          coastal regions. Journal of Geophysical Research 104(C4), 7649&ndash;7666.
        </p>
        <p className="mb-2">
          Lorenz, E.N. (1963). Deterministic nonperiodic flow. Journal of the Atmospheric Sciences
          20(2), 130&ndash;141.
        </p>
        <p className="mb-2">
          O&rsquo;Reilly, W.C. et al. (2016). The California coastal wave monitoring and
          prediction system. Coastal Engineering 116, 118&ndash;132.
        </p>
        <p className="mb-2">
          Tolman, H.L. (2014). User manual and system documentation of WAVEWATCH III version
          4.18. NOAA / NWS / NCEP Technical Note 316.
        </p>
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
