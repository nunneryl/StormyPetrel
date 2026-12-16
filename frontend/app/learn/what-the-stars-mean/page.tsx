import type { Metadata } from 'next';
import Link from 'next/link';
import { getLearnArticle } from '@/lib/learn';
import { RatingBuilder } from '@/components/learn/RatingBuilder';
import {
  BEACH_SIZE_POINTS, CLOSEOUT_START_FT, QUALITY_WEIGHTS, SIZE_POINTS, WIND_CAP_BLOWN_OUT,
  WIND_CAP_BLOWN_OUT_MS, WIND_CAP_CROSS, WIND_CAP_NO_ALLOWANCE_ABOVE_KT, WIND_CAP_OFFSHORE_SIDE_DEG,
  WIND_CAP_OFFSHORE_STRONG, WIND_CAP_OFFSHORE_STRONG_KT, WIND_CAP_ONSHORE, WIND_CAP_PERIOD_BASE_S,
  WIND_CAP_UNSURFABLE, WIND_CAP_UNSURFABLE_KT, WIND_CAP_UNSURFABLE_OFFSHORE, ktToMph,
} from '@/lib/ratingRules';
import { msToMph } from '@/lib/formatting';
import { siteUrl } from '@/lib/site-url';

export const revalidate = 86400;
// Static, and regenerated on the revalidate period where there is one: the root layout reads the
// spots past the Data Cache (lib/queries.ts fetchAllSpots), which would otherwise render this
// page on every request.
export const dynamic = 'force-static';

const TITLE = 'What the Stars Mean';
const DESCRIPTION =
  'How each hour on a Stormy Petrel forecast gets its star rating: wave size first, then wind, chop, period and tide, with the caps strong wind puts on it. Build a rating yourself with the same rules.';

export const metadata: Metadata = {
  title: { absolute: `${TITLE} | Stormy Petrel` },
  description: DESCRIPTION,
  alternates: { canonical: '/learn/what-the-stars-mean' },
  openGraph: { title: `${TITLE} | Stormy Petrel`, description: DESCRIPTION, type: 'article' },
  twitter: { card: 'summary_large_image', title: `${TITLE} | Stormy Petrel`, description: DESCRIPTION },
};

// Every number below is read from lib/ratingRules.ts, the copy of the pipeline's rating rules
// that ratingRules.cases.json holds to interpret.py.
const stars = (n: number) => `${n % 1 ? n.toFixed(1) : n.toFixed(0)} star${n === 1 ? '' : 's'}`;
const mph = (kt: number) => `${ktToMph(kt)} mph`;
const sizeRows = SIZE_POINTS.filter(([ft]) => ft >= 1 && ft <= 10);
const beachRows = BEACH_SIZE_POINTS.filter(([ft]) => ft >= CLOSEOUT_START_FT && ft <= 20);

export default function WhatTheStarsMean() {
  const base = siteUrl();
  const jsonLd = {
    '@context': 'https://schema.org',
    '@type': 'Article',
    headline: TITLE,
    description: DESCRIPTION,
    url: `${base}/learn/what-the-stars-mean`,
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
          Learn · {getLearnArticle('what-the-stars-mean')?.readTime}
        </div>
        <h1 className="mt-1 text-3xl sm:text-4xl font-bold tracking-tightish text-text-primary">
          {TITLE}
        </h1>
        <p className="mt-3 text-base sm:text-lg text-text-secondary leading-relaxed">
          Each hour on a forecast here gets a rating out of five. Here&rsquo;s what goes into it,
          and what it can&rsquo;t tell you.
        </p>
      </header>

      <div className="space-y-6 text-base sm:text-lg text-text-primary leading-relaxed">
        <SectionHeading>The short version</SectionHeading>
        <p>
          A rating starts with how big the waves are. Then it goes up or down for the wind, how
          much chop is in the water, the swell&rsquo;s period and, where we know what the spot
          likes, the tide. Strong wind can cap it. It comes out in half stars from 1 to 5, or
          FLAT when there&rsquo;s nothing to ride.
        </p>
        <p>
          The scale is the same at every spot. Three stars at a mellow beach break and three
          stars at a heavy reef mean the same size and quality of surf, so you can compare{' '}
          <Link href="/spot/manasquan-inlet" className="text-link hover:underline">Manasquan Inlet</Link>{' '}
          with{' '}
          <Link href="/spot/trestles" className="text-link hover:underline">Trestles</Link>{' '}
          straight across.
        </p>

        <SectionHeading>The words and colours</SectionHeading>
        <ul className="list-disc pl-6 space-y-1">
          <li><strong>FLAT</strong>: the waves we rate are under half a foot.</li>
          <li><strong>Poor</strong>: 1 to 1.5 stars.</li>
          <li><strong>Poor to fair</strong>: 2.</li>
          <li><strong>Fair</strong>: 2.5 to 3.</li>
          <li><strong>Fair to good</strong>: 3.5.</li>
          <li><strong>Good</strong>: 4.</li>
          <li><strong>Good to epic</strong>: 4.5.</li>
          <li><strong>Epic</strong>: 5.</li>
          <li><strong>No data</strong>: we have no rating for that hour. That isn&rsquo;t flat; it&rsquo;s a gap.</li>
        </ul>
        <p>
          The rating at the top of a spot page is for the hour you&rsquo;re in. Each day chip in
          the forecast is that day&rsquo;s best daylight hour.
        </p>

        <SectionHeading>Size comes first</SectionHeading>
        <p>
          The waves&rsquo; size sets the starting point, the size score. It is the same scale
          everywhere:
        </p>
        <Table head={['Waves', 'Size score']} rows={sizeRows.map(([ft, s]) => [
          `${ft} ft${ft === 10 ? ' or more' : ''}`, s.toFixed(1)])} />
        <p>
          Between the rows it moves in a straight line. So five stars needs waves of about 8 ft
          with everything going for them, or 10 ft on an ordinary day, and a head-high day, around
          6 ft, tops out at 4.5 however good the rest is.
        </p>
        <p>
          The height the stars use is the wave model&rsquo;s, after the swell&rsquo;s{' '}
          <Link href="/learn/glossary#best-swell-direction" className="text-link hover:underline">direction score</Link>.
          It isn&rsquo;t always the same number as the{' '}
          <Link href="/learn/glossary#surf-height" className="text-link hover:underline">surf height</Link>{' '}
          at the top of the page, which is our estimate of the breaking waves you&rsquo;ll see.
        </p>

        <SectionHeading>Big beach breaks close out</SectionHeading>
        <p>
          Sandbars can only hold so much. At a beach or jetty break over sand, the size score
          stops climbing at {CLOSEOUT_START_FT} ft and drops once it gets bigger:
        </p>
        <Table head={['Waves', 'Size score at a sand beach or jetty break']} rows={beachRows.map(([ft, s]) => [
          `${ft} ft`, s.toFixed(1)])} />

        <SectionHeading>Then the quality</SectionHeading>
        <p>
          Four scores adjust the size score. Each sits near 1 when that part of the conditions is
          good and drops when it isn&rsquo;t. They&rsquo;re blended with weights that add up to 1,
          so a few middling scores don&rsquo;t pile up:
        </p>
        <ul className="list-disc pl-6 space-y-2">
          <li>
            <strong>Wind (weight {QUALITY_WEIGHTS.wind})</strong>: 1.2 for a solid offshore, down to
            about 0.44 for strong onshore. Light wind barely counts either way.{' '}
            <Link href="/learn/wind" className="text-link hover:underline">More on wind</Link>.
          </li>
          <li>
            <strong>Chop (weight {QUALITY_WEIGHTS.chop})</strong>: 1 while wind sea is a fifth of the
            wave height or less, falling to 0.3 when it&rsquo;s all wind sea.
          </li>
          <li>
            <strong>Period (weight {QUALITY_WEIGHTS.period})</strong>: 0.5 at 6 seconds or less, 1 at
            13 seconds, 1.05 from 16.{' '}
            <Link href="/learn/swell-period" className="text-link hover:underline">More on period</Link>.
          </li>
          <li>
            <strong>Tide (weight {QUALITY_WEIGHTS.tide})</strong>: only at spots whose{' '}
            <Link href="/learn/glossary#tide-preference" className="text-link hover:underline">tide preference</Link>{' '}
            we can point to a source for. There, the wrong tide costs it, down to 0.6. Everywhere
            else the tide doesn&rsquo;t move the stars.
          </li>
        </ul>
        <p>
          Say the waves are 4 ft, a size score of 3. The wind is offshore (1.2), there&rsquo;s some
          chop (0.85), the period is 10 seconds (0.85) and the tide is wrong for the spot (0.7).
          Weighted, those come to 0.93, so the rating is 3 × 0.93 = 2.8, which rounds to 3 stars.
        </p>

        <SectionHeading>Strong wind caps it</SectionHeading>
        <p>
          A big swell in a gale isn&rsquo;t a five-star session, however big it is. So wind can put
          a ceiling on the stars, whatever the size:
        </p>
        <ul className="list-disc pl-6 space-y-2">
          <li>
            <strong>Onshore</strong>: above {mph(WIND_CAP_ONSHORE[0][0])}, at most{' '}
            {stars(WIND_CAP_ONSHORE[0][1])}; above {mph(WIND_CAP_ONSHORE[1][0])},{' '}
            {stars(WIND_CAP_ONSHORE[1][1])}; above {mph(WIND_CAP_ONSHORE[2][0])},{' '}
            {stars(WIND_CAP_ONSHORE[2][1])}. Onshore at {Math.round(msToMph(WIND_CAP_BLOWN_OUT_MS) as number)} mph
            or more is blown out: at most {stars(WIND_CAP_BLOWN_OUT)}.
          </li>
          <li>
            <strong>Cross-shore</strong>: above {mph(WIND_CAP_CROSS[0][0])}, at most{' '}
            {stars(WIND_CAP_CROSS[0][1])}; above {mph(WIND_CAP_CROSS[1][0])},{' '}
            {stars(WIND_CAP_CROSS[1][1])}; above {mph(WIND_CAP_CROSS[2][0])},{' '}
            {stars(WIND_CAP_CROSS[2][1])}.
          </li>
          <li>
            <strong>Offshore</strong> (here, anything within {WIND_CAP_OFFSHORE_SIDE_DEG}° of straight
            offshore): above {mph(WIND_CAP_OFFSHORE_STRONG_KT)}, at most {stars(WIND_CAP_OFFSHORE_STRONG)}.
          </li>
          <li>
            <strong>Any wind above {mph(WIND_CAP_UNSURFABLE_KT)}</strong>: at most{' '}
            {stars(WIND_CAP_UNSURFABLE_OFFSHORE)} offshore, {stars(WIND_CAP_UNSURFABLE)} otherwise.
          </li>
        </ul>
        <p>
          Longer-period swell stands up to wind better. Up to {mph(WIND_CAP_NO_ALLOWANCE_ABOVE_KT)},
          each second of period over {WIND_CAP_PERIOD_BASE_S} lets the cross-shore and onshore
          lines above sit about a mile an hour higher.
        </p>

        <SectionHeading>Rounding</SectionHeading>
        <p>
          The result is rounded to the nearest half star. It never goes below 1 unless the waves
          are FLAT, and never above 5.
        </p>

        <SectionHeading>Build a rating</SectionHeading>
        <p>
          Set the waves, wind, chop, tide and break, and see what the site would give it. It uses
          the same rules as the forecast, line for line.
        </p>
        <RatingBuilder />

        <SectionHeading>What a rating can&rsquo;t tell you</SectionHeading>
        <ul className="list-disc pl-6 space-y-2">
          <li>How crowded it is, or how the locals feel about visitors.</li>
          <li>
            Whether it suits you. A 4-star day at a shallow reef can be too much for a beginner,
            and a 2-star day at a soft beach break can be perfect for one.
          </li>
          <li>
            Hazards. Rips, rocks and closeouts aren&rsquo;t in the stars; the National Weather
            Service&rsquo;s surf warnings show on a region&rsquo;s page while they&rsquo;re active.
          </li>
          <li>
            Whether the forecast is right. It&rsquo;s a forecast, and it misses sometimes.{' '}
            <Link href="/accuracy" className="text-link hover:underline">How close the models get</Link>.
          </li>
        </ul>
        <p>
          When you&rsquo;ve surfed, the card under the tiles asks how big the waves were. Your
          answer is how we check the forecast. It never changes a rating.
        </p>

        <SectionHeading>Keep reading</SectionHeading>
        <ul className="list-disc pl-6 space-y-1">
          <li><Link href="/learn/how-to-read-a-spot-page" className="text-link hover:underline">How to read a spot page</Link></li>
          <li><Link href="/learn/glossary" className="text-link hover:underline">Glossary</Link></li>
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

function Table({ head, rows }: { head: [string, string]; rows: string[][] }) {
  return (
    <table className="w-full max-w-md text-base border-collapse">
      <thead>
        <tr className="border-b border-ink-600 text-left text-text-secondary text-sm">
          <th className="py-1.5 pr-4 font-semibold">{head[0]}</th>
          <th className="py-1.5 font-semibold">{head[1]}</th>
        </tr>
      </thead>
      <tbody>
        {rows.map((r) => (
          <tr key={r[0]} className="border-b border-ink-600/50">
            <td className="py-1.5 pr-4 tabular-nums">{r[0]}</td>
            <td className="py-1.5 tabular-nums">{r[1]}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
