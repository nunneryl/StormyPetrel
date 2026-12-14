import type { Metadata } from 'next';
import {
  ALL,
  LEADS,
  LEAD_LABELS,
  MIN_PAIRS,
  PAIR_WINDOW_MINUTES,
  WINDOW_DAYS,
  buildTable,
  buoyStates,
  fetchAccuracyRows,
  fetchSpotBuoys,
  fmtBias,
  fmtCount,
  fmtFt,
  fmtRange,
  fmtShare,
  type AccuracyRow,
  type SourceKey,
  type Table,
} from '@/lib/accuracy';
import { CDIP_HOMEPAGE } from '@/lib/cdipCredit';

// Listed: in the sitemap and the footer, indexed (lib/accuracy.test.mts).
// The scores are written nightly (accuracy-score, 04:47 UTC), so a daily rebuild is enough.
export const revalidate = 86400;
// Static, and regenerated on the revalidate period where there is one: the root layout reads the
// spots past the Data Cache (lib/queries.ts fetchAllSpots), which would otherwise render this
// page on every request.
export const dynamic = 'force-static';

const TITLE = 'How close are the wave models behind our forecast?';

export const metadata: Metadata = {
  title: { absolute: `${TITLE} | Stormy Petrel` },
  description:
    'Every night we check the wave models behind our forecast against what the buoys measured, ' +
    'by state and by how far ahead the forecast was made.',
  alternates: { canonical: '/accuracy' },
};

// NWPS first: it sets the wave height at most of our spots. Our spot forecasts against their
// nearest buoy are left out on purpose: a spot is closer to shore than its buoy, often sheltered,
// so the gap mixes shelter with forecast error. That comparison stays in the weekly report.
const TABLES: { key: SourceKey; title: string; blurb: string }[] = [
  {
    key: 'nwps',
    title: 'NWPS',
    blurb:
      "NOAA's nearshore wave model, run by each coastal forecast office. It sets the wave height " +
      'at most of our spots.',
  },
  {
    key: 'ww3',
    title: 'WAVEWATCH III',
    blurb:
      "NOAA's global wave model. It gives each swell's direction and period, and the wave height " +
      "wherever NWPS doesn't cover a spot or an hour.",
  },
];

function CellView({ table, region, lead }: { table: Table; region: string; lead: number }) {
  const c = table.cells[region]?.[lead];
  if (!c) return <td className="px-3 py-2 text-text-muted">&ndash;</td>;
  if (c.biasFt === null || c.maeFt === null) {
    return <td className="px-3 py-2 text-xs text-text-muted">Too few hours</td>;
  }
  return (
    <td className="px-3 py-2 whitespace-nowrap">
      <div className="text-text-primary">
        <span title="Bias: how far high (+) or low (−) on average">{fmtBias(c.biasFt)}</span>
        <span className="text-text-muted"> / </span>
        <span title="Typical miss, high or low">{fmtFt(c.maeFt)}</span>
      </div>
      {c.share !== null && (
        <div className="text-xs text-text-muted" title="The typical miss as a share of the typical measured wave height">
          {fmtShare(c.share)} of {fmtFt(c.heightFt!)}
        </div>
      )}
    </td>
  );
}

function SourceTable({ table }: { table: Table }) {
  if (table.regions.length === 0) {
    return <p className="text-sm text-text-muted">No forecast hours checked yet.</p>;
  }
  return (
    <div>
      <p className="mb-2 text-xs text-text-muted sm:hidden" aria-hidden="true">
        Swipe the table sideways for 1 to 3 days ahead &rarr;
      </p>
      <div className="overflow-x-auto rounded-xl border border-ink-600 bg-white">
        <table className="min-w-full text-sm">
          <thead>
            <tr className="border-b border-ink-600 text-left text-[11px] uppercase tracking-widest2 text-text-secondary">
              <th className="sticky left-0 z-10 bg-white px-3 py-2">State</th>
              {LEADS.map((ld) => (
                <th key={ld} className="px-3 py-2 whitespace-nowrap">
                  {LEAD_LABELS[ld]}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {table.regions.map((region) => (
              <tr
                key={region}
                className={`border-b border-ink-600 last:border-0 align-top ${
                  region === ALL ? 'font-bold' : ''
                }`}
              >
                <th className="sticky left-0 z-10 bg-white px-3 py-2 text-left font-normal whitespace-nowrap text-text-primary">
                  {region === ALL ? <strong>{region}</strong> : region}
                </th>
                {LEADS.map((ld) => (
                  <CellView key={ld} table={table} region={region} lead={ld} />
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {table.minN !== null && table.first && table.last && (
        <p className="mt-2 text-xs text-text-muted">
          {fmtCount(table.buoys)} {table.buoys === 1 ? 'buoy' : 'buoys'}. Each figure comes from{' '}
          {table.minN === table.maxN
            ? fmtCount(table.minN)
            : `${fmtCount(table.minN)} to ${fmtCount(table.maxN!)}`}{' '}
          forecast hours, {fmtRange(table.first, table.last)}.
        </p>
      )}
    </div>
  );
}

/** The one-line answer: NWPS's typical miss a day ahead and three days ahead, across all buoys. */
function Summary({ table }: { table: Table }) {
  const one = table.cells[ALL]?.[1];
  const three = table.cells[ALL]?.[3];
  if (!one?.share || !three?.share) return null;
  return (
    <p className="text-lg sm:text-xl text-text-primary leading-snug">
      Across {fmtCount(table.buoys)} buoys over the last {WINDOW_DAYS} days, NWPS, the model behind
      most of our wave heights, was on average within <strong>{fmtShare(one.share)}</strong> of the
      wave height the buoys measured a day ahead, and within{' '}
      <strong>{fmtShare(three.share)}</strong> three days ahead.
    </p>
  );
}

export default async function AccuracyPage() {
  let rows: AccuracyRow[] = [];
  let states = new Map<string, string[]>();
  let failed = false;
  try {
    const [r, spots] = await Promise.all([fetchAccuracyRows(), fetchSpotBuoys()]);
    rows = r;
    states = buoyStates(spots);
  } catch (err) {
    console.error('accuracy page: read failed', err);
    failed = true;
  }
  const tables = TABLES.map((t) => ({ ...t, table: buildTable(rows, t.key, states) }));

  return (
    <article className="mx-auto max-w-5xl px-4 sm:px-6 py-8 sm:py-14 space-y-8">
      <header className="space-y-4">
        <div>
          <div className="text-[11px] uppercase tracking-widest2 text-text-secondary">
            Forecast accuracy
          </div>
          <h1 className="mt-1 text-3xl sm:text-4xl font-bold tracking-tightish text-text-primary">
            {TITLE}
          </h1>
        </div>
        {!failed && <Summary table={tables[0].table} />}
        <p className="max-w-[700px] text-base text-text-secondary leading-relaxed">
          Every night we check each forecast hour against what the buoys measured when that hour
          arrived. This scores the wave models at the buoys, offshore: not the surf heights or
          star ratings on our spot pages. How to read the tables is below them.
        </p>
      </header>

      {failed ? (
        <div className="rounded-xl border border-ink-600 bg-white p-8 text-center text-text-muted text-sm">
          The scores could not be read just now. Try again later.
        </div>
      ) : (
        tables.map((t) => (
          <section key={t.key} className="space-y-3">
            <h2 className="text-xl sm:text-2xl font-bold tracking-tightish text-text-primary">
              {t.title}
            </h2>
            <p className="max-w-[700px] text-sm text-text-secondary">{t.blurb}</p>
            <SourceTable table={t.table} />
          </section>
        ))
      )}

      <section className="max-w-[700px] space-y-4 text-base text-text-primary leading-relaxed">
        <h2 className="text-xl sm:text-2xl font-bold tracking-tightish text-text-primary">
          How to read the tables
        </h2>
        <p>
          In each cell, the first number is the <strong>bias</strong>: on average, how far the
          forecast was above (+) or below (&minus;) what the buoy measured, in feet.{' '}
          <strong>+0.3 ft</strong> means the forecast ran 0.3 ft high on average. The second
          number is the <strong>typical miss</strong>: the average size of the miss, high or low,
          in feet. A forecast can have no bias and still miss by a lot if it misses high as often
          as low. Underneath, the typical miss as a share of the typical wave height the buoys
          measured: <strong>18% of 4.0 ft</strong> means the forecast was typically 0.7 ft off on
          waves that averaged 4.0 ft.
        </p>
        <p>
          &ldquo;Under 24 h ahead&rdquo; is a forecast made less than a day before the hour it is
          for; &ldquo;1 day ahead&rdquo; was made 24 to 48 hours before, and so on. A cell with
          fewer than {MIN_PAIRS} forecast hours checked shows no figures: too few to say much.
        </p>
        <p>
          Each buoy is listed under every state with a spot that uses it, so a buoy shared by two
          states appears in both; &ldquo;All regions&rdquo; counts each buoy once.
        </p>

        <h2 className="pt-2 text-xl sm:text-2xl font-bold tracking-tightish text-text-primary">
          What is measured
        </h2>
        <p>
          Each model is read at the buoy&rsquo;s own position, so the forecast and the measurement
          are for the same place. A forecast hour is checked against the buoy reading nearest to
          it, within {PAIR_WINDOW_MINUTES} minutes. The tables cover the last {WINDOW_DAYS} days.
        </p>
        <p>
          <strong>Buoys measure waves offshore, not surf at the beach.</strong> These figures
          compare wave height (the average height of the biggest third of the waves) out at the
          buoy. They are not the surf heights on our spot pages, which estimate the size of the
          waves once the swell reaches the beach.
        </p>
        <p>
          At 48 California spots, the hours already past come from CDIP&rsquo;s MOP model instead
          of NWPS. MOP has no forecast hours on our pages, so it isn&rsquo;t scored here. We also
          check our heights at 137 California spots against MOP every week, to find spots whose
          setup needs fixing.
        </p>
        <p className="text-sm text-text-secondary">
          CDIP MOP data courtesy of{' '}
          <a href={CDIP_HOMEPAGE} target="_blank" rel="noreferrer" className="text-link hover:underline">
            CDIP, Scripps Institution of Oceanography
          </a>
          .
        </p>
        <p>
          When NOAA upgrades one of these models, as it did NWPS on 9 November 2026, the{' '}
          {WINDOW_DAYS}-day window mixes forecasts from the old and new versions for a few weeks.
        </p>
      </section>
    </article>
  );
}
