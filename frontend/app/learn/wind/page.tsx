import type { Metadata } from 'next';
import Link from 'next/link';
import { getLearnArticle } from '@/lib/learn';
import { WindDirectionMap } from '@/components/learn/WindDirectionMap';
import { SeaBreezeCycle } from '@/components/learn/SeaBreezeCycle';
import { siteUrl } from '@/lib/site-url';
import { FORECAST_UPDATES } from '@/lib/updateCadence';
import {
  ktToMph, WIND_CAP_BLOWN_OUT, WIND_CAP_BLOWN_OUT_MS, WIND_CAP_CROSS, WIND_CAP_NO_ALLOWANCE_ABOVE_KT,
  WIND_CAP_OFFSHORE_STRONG, WIND_CAP_OFFSHORE_STRONG_KT, WIND_CAP_ONSHORE, WIND_CAP_PERIOD_BASE_S,
  WIND_CAP_UNSURFABLE, WIND_CAP_UNSURFABLE_KT, WIND_CAP_UNSURFABLE_OFFSHORE,
} from '@/lib/ratingRules';

// Wind on this site is shown in mph (lib/formatting fmtMph); the ladder's sources speak in knots,
// so each speed is given as mph with the knots beside it.
const mph = (kt: number) => `${ktToMph(kt)} mph (${kt} kt)`;
const stars = (n: number) => `${n % 1 ? n.toFixed(1) : n.toFixed(0)} star${n === 1 ? '' : 's'}`;
// The cap's rungs, read from the constants the ratings use (lib/ratingRules.ts, held to
// pipeline/interpret.py by lib/ratingRules.test.mts), so this list cannot drift from them.
const BLOWN_OUT_MPH = Math.round(WIND_CAP_BLOWN_OUT_MS * 2.23694);

export const revalidate = 86400;
// Static, and regenerated on the revalidate period where there is one: the root layout reads the
// spots past the Data Cache (lib/queries.ts fetchAllSpots), which would otherwise render this
// page on every request.
export const dynamic = 'force-static';

const DESCRIPTION =
  'Why offshore wind makes good waves and onshore ruins them, the daily sea breeze cycle, regional winds like Santa Anas and trades, and how to read a wind forecast.';

export const metadata: Metadata = {
  title: { absolute: 'How Wind Makes or Breaks a Surf Session | Stormy Petrel' },
  description: DESCRIPTION,
  alternates: { canonical: '/learn/wind' },
  openGraph: {
    title: 'How Wind Makes or Breaks a Surf Session | Stormy Petrel',
    description: DESCRIPTION,
    type: 'article',
  },
  twitter: {
    card: 'summary_large_image',
    title: 'How Wind Makes or Breaks a Surf Session | Stormy Petrel',
    description: DESCRIPTION,
  },
};

export default function WindArticle() {
  const base = siteUrl();
  const jsonLd = {
    '@context': 'https://schema.org',
    '@type': 'Article',
    headline: 'How Wind Makes or Breaks a Surf Session',
    description: DESCRIPTION,
    url: `${base}/learn/wind`,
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
          Learn · {getLearnArticle('wind')?.readTime}
        </div>
        <h1 className="mt-1 text-3xl sm:text-4xl font-bold tracking-tightish text-text-primary">
          How Wind Makes or Breaks a Surf Session
        </h1>
        <p className="mt-3 text-base sm:text-lg text-text-secondary leading-relaxed">
          Why offshore wind makes good waves, onshore wind ruins them, and how
          to read the daily forecast.
        </p>
      </header>

      <div className="space-y-6 text-base sm:text-lg text-text-primary leading-relaxed">
        <p>
          You can have head-high swell at the perfect period from the perfect
          direction and the wind can still wreck the session. That&rsquo;s how
          decisive wind is for surf quality. This is the third piece in our
          forecasting series. The{' '}
          <Link href="/learn/swell-period" className="text-cyan-600 hover:underline">
            period article
          </Link>{' '}
          told you whether the wave packs energy. The{' '}
          <Link href="/learn/swell-direction" className="text-cyan-600 hover:underline">
            direction article
          </Link>{' '}
          told you whether that energy reaches your sandbar. This one is about
          whether what arrives is a glossy, surfable face or a foamy mess that
          closes out before you can stand up.
        </p>

        <p>
          Two physical things are happening at once whenever wind blows over
          the ocean near you, and surfers tend to confuse them.{' '}
          <strong>Wind shapes the wave that&rsquo;s already there</strong> —
          it tilts the lip forward or holds it back.{' '}
          <strong>Wind also makes new waves locally</strong>, which is the
          short-period chop sitting on top of your groundswell. Both matter,
          but they&rsquo;re different problems with different solutions.
        </p>

        <SectionHeading>What offshore wind does to a breaking wave</SectionHeading>

        <p>
          In the deep ocean, a 4 ft, 12-second swell travels at about 40 mph
          (35 knots). By the time that wave is feeling the bottom in the surf
          zone, it&rsquo;s slowed to about 9 mph. A 14 mph offshore wind is
          now comparable in magnitude to the
          wave&rsquo;s own phase speed at the breakpoint. That&rsquo;s why
          offshore wind has such an outsized effect on what the wave actually
          does.
        </p>

        <p>
          The mechanism: offshore wind flows up and over the crest of the
          wave, pressing down on the lip just as it&rsquo;s trying to throw
          forward. The wave is allowed to climb to a higher steepness before
          it finally breaks. The lip is <em>held up</em>. Spray gets blown
          backward off the top of the crest — that visible feathering plume
          you see in good surf photos. When the wave finally goes, it pitches
          cleanly into a hollow plunging breaker. Controlled wave-tank
          experiments confirm what surfers have known for a century: wind
          shear measurably changes how steep a wave can get before it breaks.
        </p>

        <p>
          Onshore wind reverses everything. Aligned with the wave&rsquo;s
          direction of travel, it tips the lip forward before the wave has
          time to organize into a clean curl. The crest crumbles. Beach
          breaks under more than about 12 mph (10 knots) onshore stop producing
          peelers and start producing closeouts.
        </p>

        <SectionHeading>Wind sea: the second problem</SectionHeading>

        <p>
          Onshore wind has a separate, additional cost: it makes its own
          waves locally. The same physics that builds a swell thousands of
          miles away runs locally on the patch of ocean a few tens of
          kilometers off your beach. A 23 mph onshore wind across 30 km of
          fetch builds about a 3-foot, 4-second wind sea in well under an
          hour. That short-period chop sits <em>on top of</em> whatever clean
          groundswell you have, and that&rsquo;s the lumpiness you see when
          you squint at the wave faces.
        </p>

        <p>
          This is why a buoy reading 4-foot waves arriving every 5 seconds
          from the same direction as the local wind is almost certainly
          reporting chop, not surf. The period (how often the waves arrive)
          is too short to be a remote groundswell, and the direction matches
          the local wind. (Our{' '}
          <Link href="/learn/buoys" className="text-cyan-600 hover:underline">
            buoy guide
          </Link>{' '}
          covers reading one.) Modern NOAA buoys split the signal: they report
          the swell component (height, period, direction) separately from
          the wind-sea component. The swell side is what&rsquo;s worth
          driving for. The wind-sea side tells you what&rsquo;s going to be
          sitting on top of it.
        </p>

        <SectionHeading>The wind speed ladder</SectionHeading>

        <ul className="list-disc pl-6 space-y-2 marker:text-text-muted">
          <li>
            <strong>Under {mph(5)}:</strong> Glassy. Faces are perfect.
          </li>
          <li>
            <strong>{ktToMph(5)}&ndash;{mph(10)}:</strong> Light. Clean groomed offshore;
            mushy but rideable onshore.
          </li>
          <li>
            <strong>{ktToMph(10)}&ndash;{mph(15)}:</strong> Moderate. Classic offshore with
            visible spray feathering off the lips; junky on most beach breaks
            under onshore.
          </li>
          <li>
            <strong>{ktToMph(15)}&ndash;{mph(25)}:</strong> Stiff. Offshore this strong holds
            the lip up so long that drops go vertical and late, and paddling
            against it is hard. Onshore: blown out at almost every exposed
            spot.
          </li>
          <li>
            <strong>Above {mph(25)}:</strong> Generally unsurfable, even when
            offshore.
          </li>
        </ul>

        <p>
          Our star ratings use this ladder as a ceiling. However big and
          clean the swell, an hour can&rsquo;t rate higher than its wind
          allows:
        </p>

        <ul className="list-disc pl-6 space-y-2 marker:text-text-muted">
          <li>
            <strong>Onshore at about {BLOWN_OUT_MPH} mph ({WIND_CAP_BLOWN_OUT_MS} m/s) or more:</strong> at most{' '}
            {stars(WIND_CAP_BLOWN_OUT)}. That&rsquo;s when a spot page&rsquo;s
            Conditions tile says &ldquo;Blown out&rdquo;.
          </li>
          <li>
            <strong>Cross-shore or onshore over {mph(WIND_CAP_CROSS[0][0])}:</strong> at
            most {stars(WIND_CAP_CROSS[0][1])}; over {mph(WIND_CAP_CROSS[1][0])},{' '}
            {stars(WIND_CAP_CROSS[1][1])} cross-shore and {stars(WIND_CAP_ONSHORE[1][1])}{' '}
            onshore; over {mph(WIND_CAP_CROSS[2][0])}, {stars(WIND_CAP_CROSS[2][1])}.
          </li>
          <li>
            <strong>Offshore over {mph(WIND_CAP_OFFSHORE_STRONG_KT)}:</strong> at most{' '}
            {stars(WIND_CAP_OFFSHORE_STRONG)}. Lighter offshore wind is never capped.
          </li>
          <li>
            <strong>Over {mph(WIND_CAP_UNSURFABLE_KT)}:</strong> {stars(WIND_CAP_UNSURFABLE)},
            or {stars(WIND_CAP_UNSURFABLE_OFFSHORE)} offshore.
          </li>
        </ul>

        <p>
          Up to {mph(WIND_CAP_NO_ALLOWANCE_ABOVE_KT)}, a longer swell earns some slack: the
          cap reads the wind one knot lighter for every second of period above{' '}
          {WIND_CAP_PERIOD_BASE_S}, so a {mph(14)} cross-shore wind on a 12-second
          swell is read as 10 knots and isn&rsquo;t capped at all. (The
          blown-out line has no slack.) The map below shows what the
          Conditions tile would say and the cap our ratings would apply.
        </p>

        <p>
          Cross-shore wind is the trickiest case. The lip itself isn&rsquo;t
          being pushed forward or held back, but the wind is still making
          chop and that chop crosses the wave faces at an angle. Surfers
          consistently find cross-shore harder to read than mild onshore.
        </p>

        <p>
          Long-period swells handle more onshore wind than short-period
          swells. Long-period waves carry more of their energy beneath the
          surface, so what&rsquo;s happening up at the surface matters less
          to the overall shape. A 14-second groundswell can still produce
          surfable waves under 12 mph (10 knots) of onshore wind. A 6-second
          windswell falls apart at 5 mph.
        </p>

        <WindDirectionMap />

        <SectionHeading>Why dawn patrol works</SectionHeading>

        <p>
          Water holds heat much better than land — about three to four times
          better. The practical consequence: under the same sunshine, land
          warms up and cools down much faster than the ocean.
        </p>

        <p>
          On a clear summer day, this plays out as a daily wind cycle.
          Overnight, land cools below the ocean&rsquo;s temperature. By
          sunrise, a weak offshore land breeze is blowing — the residual of
          all that nighttime cooling. By mid-morning, the land has heated up
          again, the wind flips, and a sea breeze starts pushing onshore. By
          2&ndash;4 p.m., especially spring through fall, the onshore wind is
          peaking and most exposed beach breaks are textured or blown out.
        </p>

        <p>
          The actionable window: roughly an hour before sunrise to about 9
          a.m. on most U.S. coasts (assuming no big weather system is forcing
          a different pattern), the morning runs offshore-to-light. By 11
          a.m. to noon, the sea breeze is filling in onshore. Plan around
          that and you&rsquo;ll surf clean conditions far more often than
          you&rsquo;ll luck into them.
        </p>

        <SeaBreezeCycle />

        <SectionHeading>Regional winds that override the default</SectionHeading>

        <p>
          Some coasts have specific regional winds that beat the
          synoptic-to-diurnal default and deliver clean conditions when
          neighboring spots are blown out.
        </p>

        <p>
          <strong>Santa Anas</strong> are dry, warm, gusty offshore winds
          driven by high pressure over the Great Basin pushing air through
          gaps in the Transverse Range to the Southern California coast.
          They peak in December. At 12&ndash;23 mph at the coast, Santa Anas
          groom{' '}
          <Link href="/spot/rincon" className="text-cyan-600 hover:underline">
            Rincon
          </Link>
          , Trestles, and the entire SoCal lineup; at 35 mph and more
          they overwhelm even a powerful swell.
        </p>

        <p>
          <strong>Diablos</strong> are the Bay Area analog, giving Ocean
          Beach, Mavericks, and Marin offshore from the northeast.
        </p>

        <p>
          <strong>Sundowners</strong> are the Santa Barbara&ndash;specific
          downslope wind on the south side of the Santa Ynez Mountains. A
          recent NOAA field campaign measured peak winds reaching about 56 mph
          sustained with 78 mph gusts in extreme events. Milder Sundowners
          groom Rincon and the SB points hours after the rest of SoCal has
          gone onshore.
        </p>

        <p>
          <strong>Trade winds</strong> blow 80&ndash;95% of summer days and
          50&ndash;80% of winter days in Hawaii. An ENE trade is
          approximately cross-shore at{' '}
          <Link href="/spot/banzai-pipeline" className="text-cyan-600 hover:underline">
            Pipeline
          </Link>{' '}
          (which faces about 315°) and
          lightly offshore at NW-facing reefs — that&rsquo;s why winter
          trades shape rather than ruin North Shore waves. South-facing
          shores (Waikiki, Ala Moana) are offshore from the trade, which is
          why summer south swells at Town break clean. Kona events flip
          everything: South Shore goes onshore, North Shore offshore.
        </p>

        <SectionHeading>How to use this</SectionHeading>

        <ol className="list-decimal pl-6 space-y-2 marker:text-text-muted">
          <li>
            <strong>Check the hourly wind forecast, not the daily.</strong> A
            morning offshore that turns onshore by 1 p.m. is the most common
            spring/summer pattern on most U.S. coasts.
          </li>
          <li>
            <strong>Read the swell component, not just the combined wave
            height.</strong> A buoy reading 4 ft at 5 seconds onshore is
            chop, not surf.
          </li>
          <li>
            <strong>Calibrate your wind tolerance to the period.</strong>{' '}
            Longer-period swells handle more onshore wind. Rough rule: one
            extra knot of tolerance per second of period above 8, up to about
            {' '}{mph(20)}. Our star cap uses exactly this rule.
          </li>
          <li>
            <strong>Drive to the spot whose orientation matches the
            wind.</strong> Most coasts have at least one beach, point, or
            reef whose offshore quadrant aligns with today&rsquo;s wind
            direction. Build that map for your area.
          </li>
        </ol>

        <p>
          Our wind forecast comes from NOAA&rsquo;s High-Resolution Rapid
          Refresh (HRRR) model, about 3 km grid spacing, for the first 48
          hours at mainland U.S. spots: fine enough to catch the daily
          sea-breeze cycle and the major wind regimes. After 48 hours, and in
          Hawaii and Puerto Rico throughout, it comes from the winds that
          drive NOAA&rsquo;s nearshore wave model. The forecast is{' '}
          {FORECAST_UPDATES}. Any model is less reliable at the spot level in
          complex terrain: trust it for the <em>timing and direction</em> of
          wind changes, and check the <em>strength</em> against the nearest
          buoy or wind station before you commit to the drive. We don&rsquo;t
          score wind forecasts yet; our{' '}
          <Link href="/accuracy" className="text-cyan-600 hover:underline">
            accuracy page
          </Link>{' '}
          scores the wave models against what the buoys measured.
        </p>
      </div>

      <footer className="mt-12 pt-6 border-t border-ink-600">
        <Link href="/learn" className="text-sm text-cyan-600 hover:underline">
          ← All guides
        </Link>
      </footer>

      <section className="mt-10 pt-6 border-t border-ink-600 text-xs text-text-muted leading-relaxed">
        <div className="text-[10px] uppercase tracking-widest2 mb-2">
          References
        </div>
        <p className="mb-2">
          Bowers, R.J. (2018). The Diablo winds of Northern California:
          climatology and numerical simulations. M.S. Thesis, San Jose State
          University.
        </p>
        <p className="mb-2">
          Carvalho, L.M.V., et al. (2024). The Sundowner Winds Experiment
          (SWEX) field campaign overview. Bulletin of the American
          Meteorological Society.
        </p>
        <p className="mb-2">
          Gilhousen, D.B. &amp; Hervey, R. (2001). Improved estimates of
          swell from moored buoys. Proceedings of WAVES 2001, 387&ndash;393.
        </p>
        <p className="mb-2">
          Guzman-Morales, J., et al. (2016). Santa Ana winds of Southern
          California: their climatology, extremes, and behavior. Geophysical
          Research Letters, 43(7), 2827&ndash;2834.
        </p>
        <p className="mb-2">
          Hughes, M. &amp; Hall, A. (2010). Local and synoptic mechanisms
          causing Southern California&rsquo;s Santa Ana winds. Climate
          Dynamics, 34, 847&ndash;857.
        </p>
        <p className="mb-2">
          Miller, S.T.K., et al. (2003). Sea breeze: structure, forecasting,
          and impacts. Reviews of Geophysics, 41(3).
        </p>
        <p className="mb-2">
          Perlin, M., Choi, W., &amp; Tian, Z. (2013). Breaking waves in deep
          and intermediate waters. Annual Review of Fluid Mechanics, 45,
          115&ndash;145.
        </p>
        <p className="mb-2">
          Reul, N., Branger, H., &amp; Giovanangeli, J.-P. (1999). Air flow
          separation over unsteady breaking waves. Physics of Fluids, 11.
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
