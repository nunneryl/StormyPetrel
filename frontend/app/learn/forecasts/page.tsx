import type { Metadata } from 'next';
import Link from 'next/link';
import { getLearnArticle } from '@/lib/learn';
import { ForecastPipelineDiagram } from '@/components/learn/ForecastPipelineDiagram';
import { ForecastSkillCurve } from '@/components/learn/ForecastSkillCurve';
import { siteUrl } from '@/lib/site-url';
import { FORECAST_UPDATES } from '@/lib/updateCadence';

export const revalidate = 86400;
// Static, and regenerated on the revalidate period where there is one: the root layout reads the
// spots past the Data Cache (lib/queries.ts fetchAllSpots), which would otherwise render this
// page on every request.
export const dynamic = 'force-static';

const DESCRIPTION =
  'A surf forecast is a stack of nested models: weather model → global wave model → nearshore wave model → wind, tide and the spot → star rating. How each layer works, what our star ratings mean, and why forecast accuracy drops off after 3 days.';

export const metadata: Metadata = {
  title: { absolute: 'How a Surf Forecast Actually Works | Stormy Petrel' },
  description: DESCRIPTION,
  alternates: { canonical: '/learn/forecasts' },
  openGraph: {
    title: 'How a Surf Forecast Actually Works | Stormy Petrel',
    description: DESCRIPTION,
    type: 'article',
  },
  twitter: {
    card: 'summary_large_image',
    title: 'How a Surf Forecast Actually Works | Stormy Petrel',
    description: DESCRIPTION,
  },
};

export default function ForecastsArticle() {
  const base = siteUrl();
  const jsonLd = {
    '@context': 'https://schema.org',
    '@type': 'Article',
    headline: 'How a Surf Forecast Actually Works',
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
          How a Surf Forecast Actually Works
        </h1>
        <p className="mt-3 text-base sm:text-lg text-text-secondary leading-relaxed">
          A surf forecast is a stack of nested models — from a global weather
          simulation down to the star rating on a spot page.
        </p>
      </header>

      <div className="space-y-6 text-base sm:text-lg text-text-primary leading-relaxed">
        <p>
          When you check the forecast at 6 a.m. and see &ldquo;3&ndash;4 ft, 3
          stars&rdquo; for tomorrow, you&rsquo;re reading the output of a
          24-hour computational relay race. A real storm is brewing thousands
          of miles away. Overnight, a supercomputer simulated where its winds
          will go and how strong they&rsquo;ll be. Those predicted winds got
          fed into a separate model that grew waves on a global grid, then
          sent them traveling across the ocean. The energy was bent and
          shoaled by your local bathymetry. Last, the wind and tide at your
          spot were scored against its own geometry to give the rating.
        </p>

        <p>
          This is the final piece in our forecasting series. It ties together
          the{' '}
          <Link href="/learn/swell-period" className="text-cyan-600 hover:underline">
            period
          </Link>
          ,{' '}
          <Link href="/learn/swell-direction" className="text-cyan-600 hover:underline">
            direction
          </Link>
          ,{' '}
          <Link href="/learn/wind" className="text-cyan-600 hover:underline">
            wind
          </Link>
          ,{' '}
          <Link href="/learn/tides" className="text-cyan-600 hover:underline">
            tides
          </Link>
          , and{' '}
          <Link href="/learn/buoys" className="text-cyan-600 hover:underline">
            buoys
          </Link>{' '}
          articles into a single picture. The big idea: a forecast is a stack
          of nested models, with each layer feeding the next. Knowing how
          they fit together tells you which ones to trust and where errors
          come from.
        </p>

        <SectionHeading>The four layers</SectionHeading>

        <p>
          Every surf forecast on every app runs through roughly the same
          chain. Here&rsquo;s what each layer does.
        </p>

        <SubHeading>Layer 1: The weather model</SubHeading>

        <p>
          Everything starts with wind. Until you know what the wind has been
          doing across an entire ocean basin for the past several days, you
          can&rsquo;t predict any waves.
        </p>

        <p>
          The big two are <strong>GFS</strong> (run by NOAA) and{' '}
          <strong>ECMWF IFS</strong> (run by the European Centre for
          Medium-Range Weather Forecasts). Both run on supercomputers four
          times a day at horizontal resolutions of around 9 to 13 kilometers
          globally. They solve the same physical equations (how air moves on
          a rotating planet, how heat and moisture get carried around) but
          with different numerical schemes and different initial data. ECMWF
          has been consistently more accurate than GFS for most of the last
          two decades.
        </p>

        <p>
          For coastal wind detail in the US, there&rsquo;s also{' '}
          <strong>HRRR</strong> (High-Resolution Rapid Refresh), a 3-km model
          NOAA runs every hour. It captures sea breezes, marine layers, and
          Santa Ana outflows that the bigger global models smooth away. HRRR
          is what tells you whether your dawn-patrol offshore will hold until
          10 a.m. or get shredded by 8. We use it for the first 48 hours at
          mainland U.S. spots; after that, and in Hawaii and Puerto Rico, our
          wind comes from the winds that drive NOAA&rsquo;s nearshore wave
          model. The forecast is {FORECAST_UPDATES}.
        </p>

        <p>
          If the model gets the wind wrong by even a small amount, the wave
          forecast ends up significantly off. A wind error of just a couple
          miles per hour can translate to a 10 to 15 percent error in
          predicted wave height. Most forecast busts trace back to this
          layer first.
        </p>

        <SubHeading>Layer 2: The global wave model</SubHeading>

        <p>
          The wind forecast gets fed into a global wave model. The standard
          in the US is <strong>WAVEWATCH III</strong> (developed at NOAA).
          The European equivalent is <strong>WAM</strong>.
        </p>

        <p>
          These don&rsquo;t predict &ldquo;wave height.&rdquo; They predict
          the full wave <em>spectrum</em>, meaning how much energy exists at
          every wave period and every direction, at every point in the
          ocean. Significant wave height is just a summary of the spectrum.
        </p>

        <p>
          Wave models track four things: waves being generated by wind,
          waves traveling across the ocean, waves redistributing energy
          among themselves through nonlinear interactions, and waves losing
          energy to whitecaps and friction. Global wave models work on a
          grid where each cell is roughly 10 to 15 miles across, which is
          way too coarse to see your specific surf break. They give you the
          open-ocean signal.
        </p>

        <p>
          Buoys measure a spectrum too, and split it the same way (see the{' '}
          <Link href="/learn/buoys" className="text-cyan-600 hover:underline">
            buoy article
          </Link>
          ). When a buoy reports &ldquo;4 ft of 14-second NW swell + 2 ft of
          6-second wind sea,&rdquo; those are partitions of the spectrum it
          measured. The model&rsquo;s partitions are its forecast of the
          same thing.
        </p>

        <SubHeading>Layer 3: The nearshore wave model</SubHeading>

        <p>
          A global wave model knows what&rsquo;s happening offshore, but it
          doesn&rsquo;t know about your point break, your reef, or your
          sandbar. To get from &ldquo;open-ocean spectrum&rdquo; to
          &ldquo;wave height at your spot,&rdquo; you need a nearshore
          transformation.
        </p>

        <p>
          The standard tool is <strong>SWAN</strong>, developed at Delft
          University. SWAN takes the offshore spectrum and propagates it
          through high-resolution bathymetry, meaning the actual underwater
          geography of your coastline. It applies refraction (waves bending
          toward shallower water), shoaling (waves slowing and steepening
          as they hit the shelf), island shadowing, and depth-induced
          breaking.
        </p>

        <p>
          The result is spot-specific. Not &ldquo;this ocean basin has 6 ft
          of 14-second swell&rdquo; but &ldquo;your break should see 4
          ft.&rdquo; This is where two spots ten miles apart can get
          totally different forecasts. Same offshore signal, different
          bathymetry.
        </p>

        <p>
          NOAA runs SWAN along U.S. coasts as the{' '}
          <strong>Nearshore Wave Prediction System (NWPS)</strong>, and
          that&rsquo;s where most of our surf heights come from. Where it
          doesn&rsquo;t reach, we use the global model&rsquo;s swell.
        </p>

        <p>
          For California, the <strong>CDIP MOP</strong> system at Scripps
          does this at very high resolution (100m × 100m grid), using actual
          buoy measurements as the starting point rather than just modeled
          wind. We don&rsquo;t use it to set our heights. Every week we
          compare our height with it at 137 California spots: a spot that
          runs well away from it points us at a setup to check and fix.
        </p>

        <SubHeading>Layer 4: Wind, tide and the spot</SubHeading>

        <p>
          The wave forecast at this point is just the wave field. Real surf
          depends on wind quality and tide too, so the last step adds:
        </p>

        <ul className="list-disc pl-6 space-y-2 marker:text-text-muted">
          <li>
            The local wind forecast (HRRR for the first 48 hours at mainland
            U.S. spots; NOAA&rsquo;s nearshore model winds after that, and in
            Hawaii and Puerto Rico)
          </li>
          <li>
            NOAA tide predictions (deterministic, computed years in advance)
          </li>
          <li>
            Each spot&rsquo;s own geometry: which way is offshore, its best
            swell direction and its swell window
          </li>
        </ul>

        <p>
          That&rsquo;s where the star rating comes from, and where the Wind,
          Tide and Conditions tiles on a spot page get their readings. On
          Stormy Petrel there is no human step after this: every rating is
          computed by the same rules at every spot, and reports from surfers
          are used only to check the forecast, never to change it. You can
          see how the forecasts compare with what the buoys measured on our{' '}
          <Link href="/accuracy" className="text-cyan-600 hover:underline">
            accuracy page
          </Link>
          .
        </p>

        <ForecastPipelineDiagram />

        <SectionHeading>What our star ratings mean</SectionHeading>

        <p>
          A star rating is not a wave-height measurement. It&rsquo;s a
          composite score that combines several factors:
        </p>

        <ul className="list-disc pl-6 space-y-2 marker:text-text-muted">
          <li>
            <strong>Surf height</strong>, on the same scale at every spot
          </li>
          <li>
            <strong>Swell period</strong>, where longer is better, up to
            about 16 seconds
          </li>
          <li>
            <strong>Swell direction</strong>, meaning how far the swell comes
            from the spot&rsquo;s best direction
          </li>
          <li>
            <strong>Wind</strong>, where offshore is good, cross-shore is
            worse and onshore worst, and strong wind caps the rating
          </li>
          <li>
            <strong>Chop</strong>, how much of the sea is local wind waves
            rather than swell
          </li>
          <li>
            <strong>Tide</strong>, but only at spots whose tide preference
            comes from research; elsewhere the tide doesn&rsquo;t move the
            rating
          </li>
        </ul>

        <p>
          The scale doesn&rsquo;t stretch to fit each spot. The same size of
          swell earns the same size credit everywhere, and 5 stars takes a
          big, clean, well-aimed swell with good wind. So a 3-star hour at
          Lower Trestles and a 3-star hour at Mavericks are similar surf, not
          each spot&rsquo;s idea of a good day. Ratings come in half stars
          from 1 to 5; an hour with almost no surf is FLAT, and one we
          can&rsquo;t rate shows No data.
        </p>

        <p>
          The same offshore swell can still rate very differently at two
          spots, because each spot&rsquo;s direction, wind and tide are
          measured against its own geometry. Open any spot page, like{' '}
          <Link href="/spot/steamer-lane" className="text-cyan-600 hover:underline">
            Steamer Lane&rsquo;s
          </Link>
          , to see the hour-by-hour ratings.
        </p>

        <SectionHeading>Why forecasts get worse with lead time</SectionHeading>

        <p>
          Forecast skill is bounded by chaos. This is the same effect
          Edward Lorenz discovered in the 1960s, where tiny errors in the
          initial conditions grow exponentially over time. The skill
          ceiling for atmospheric forecasts in the medium range is roughly
          two weeks, but surf needs more than the big picture: it needs the
          wind at one beach and a swell&rsquo;s arrival within hours. That
          runs out much sooner, which is why our forecast stops at 5 days.
        </p>

        <p>For surf forecasts in practice:</p>

        <ul className="list-disc pl-6 space-y-2 marker:text-text-muted">
          <li>
            <strong>24 hours out:</strong> very reliable. Treat as fact.
          </li>
          <li>
            <strong>72 hours (3 days):</strong> solid. Treat as a strong
            working hypothesis.
          </li>
          <li>
            <strong>5 days:</strong> pattern recognition. The forecast
            captures the rough shape, like a swell coming from a certain
            direction. But timing might slip by 12 to 24 hours and size
            might be off by 20 to 30 percent.
          </li>
        </ul>

        <ForecastSkillCurve />

        <p className="text-sm text-text-secondary">
          The curve is illustrative: it shows the shape of how forecast skill
          falls with lead time, not a measurement of ours. Our measured
          errors, by lead day, are on the{' '}
          <Link href="/accuracy" className="text-cyan-600 hover:underline">
            accuracy page
          </Link>
          .
        </p>

        <SectionHeading>A note on AI</SectionHeading>

        <p>
          Since 2023, AI weather models (DeepMind&rsquo;s GraphCast,
          ECMWF&rsquo;s AIFS, Huawei&rsquo;s Pangu-Weather) have started
          matching or beating traditional numerical weather prediction at
          standard skill metrics, at a fraction of the compute cost.
          Wave-model AI analogues are coming.
        </p>

        <p>
          Nobody yet knows how much further AI will push the skill ceiling.
          What&rsquo;s certain is that the physics of swell propagation
          across an ocean, which is the most predictable part, will keep
          working the same way it always has. The wind forecasts driving
          those waves just keep getting better.
        </p>

        <SectionHeading>How to use this</SectionHeading>

        <ol className="list-decimal pl-6 space-y-2 marker:text-text-muted">
          <li>
            <strong>Trust the first three days most.</strong> Our{' '}
            <Link href="/accuracy" className="text-cyan-600 hover:underline">
              accuracy page
            </Link>{' '}
            shows how far off the forecasts have been, by lead time, against
            what the buoys measured.
          </li>
          <li>
            <strong>Check the buoys as a swell approaches.</strong> Once a
            swell is within 12 to 24 hours of arrival, the deep-water buoy
            will see it. That&rsquo;s a reality check on the model.
          </li>
          <li>
            <strong>Treat star ratings as a starting point.</strong> The
            model can tell you everything except whether the session will
            be worth it for you. That last call is still yours.
          </li>
        </ol>

        <p>
          The forecast is a stack of models. Outer shell: a global
          atmospheric model. Inside that, a global wave model. Inside that,
          a nearshore wave model. Inside that, the wind and tide at your
          spot. And at the very center, the rating: the same rules at every
          spot, with no hand adjustments.
        </p>

        <p>
          Knowing this lets you read a forecast critically, and spot errors
          when they happen.
        </p>
      </div>

      <footer className="mt-12 pt-6 border-t border-ink-600">
        <Link href="/learn" className="text-sm text-cyan-600 hover:underline">
          ← All guides
        </Link>
      </footer>

      <section className="mt-10 pt-6 border-t border-ink-600 text-xs text-text-muted leading-relaxed">
        <div className="text-[10px] uppercase tracking-widest2 mb-2">References</div>
        <p className="mb-2">
          Bauer, P., Thorpe, A. &amp; Brunet, G. (2015). The quiet
          revolution of numerical weather prediction. Nature 525,
          47&ndash;55.
        </p>
        <p className="mb-2">
          Booij, N., Ris, R.C. &amp; Holthuijsen, L.H. (1999). A
          third-generation wave model for coastal regions. Journal of
          Geophysical Research 104(C4), 7649&ndash;7666.
        </p>
        <p className="mb-2">
          Lorenz, E.N. (1963). Deterministic nonperiodic flow. Journal of
          the Atmospheric Sciences 20(2), 130&ndash;141.
        </p>
        <p className="mb-2">
          O&rsquo;Reilly, W.C. et al. (2016). The California coastal wave
          monitoring and prediction system. Coastal Engineering 116,
          118&ndash;132.
        </p>
        <p className="mb-2">
          Price, I. et al. (2024). Probabilistic weather forecasting with
          machine learning. Nature 637, 84&ndash;90.
        </p>
        <p className="mb-2">
          Tolman, H.L. (2014). User manual and system documentation of
          WAVEWATCH III version 4.18. NOAA / NWS / NCEP Technical Note 316.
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

function SubHeading({ children }: { children: React.ReactNode }) {
  return (
    <h3 className="pt-2 text-lg sm:text-xl font-bold tracking-tightish text-text-primary">
      {children}
    </h3>
  );
}
