import type { Metadata } from 'next';
import { regionSlug } from '@/lib/regionSlug';
import { BreadcrumbLd } from '@/components/StructuredData';
import { notFound } from 'next/navigation';
import Link from 'next/link';
import { supabaseUncached } from '@/lib/supabase';
import { fetchAllSpots, fetchSpotBySlug } from '@/lib/queries';
import type { Forecast, BuoyObservation } from '@/lib/types';
import { ForecastGrid } from '@/components/ForecastGrid';
import { ForecastChart } from '@/components/ForecastChart';
import { ForecastTableToggle } from '@/components/ForecastTableToggle';
import { buildForecastChart } from '@/lib/forecastChart';
import { SwellChart } from '@/components/SwellChart';
import { WindChart } from '@/components/WindChart';
import { TideChart } from '@/components/TideChart';
import { SwellPartitions } from '@/components/SwellPartitions';
import { coastlinePath } from '@/lib/coastline';
import { CurrentConditions } from '@/components/CurrentConditions';
import { CurrentHourProvider } from '@/components/CurrentHour';
import { SaveSpotButton } from '@/components/SaveSpotButton';
import { CurrentHero } from '@/components/CurrentHero';
import { ModelRunAge } from '@/components/ModelRunAge';
import { OptimalConditions } from '@/components/OptimalConditions';
import { CamSection } from '@/components/CamEmbed';
import { WeekStrip } from '@/components/WeekStrip';
import { DescriptionMore } from '@/components/DescriptionMore';
import { daysFromRows, weekStrip } from '@/lib/spotWeek';
import { SurfReportProvider, SurfReportPanel } from '@/components/SurfReport';
import { degToCardinal, fmtSec, msToMph } from '@/lib/formatting';
import { ChartScrubProvider, type ScrubPoint } from '@/components/ChartScrub';
import { fmtStamp, spotTimeZone } from '@/lib/spotTime';
import { buoyBox, kmBetween, recentSince, type BackupBuoy, type BuoyReading } from '@/lib/buoyDisplay';
import { HEADLINE_HEIGHT_LABEL } from '@/lib/heightBasis';
import { chartWindow, selectCurrentHour } from '@/lib/currentHour';
import { breakTypeShown, spotInfoRows, tidePreferenceShown } from '@/lib/spotInfo';
import { HOUR_PICKER_SPAN } from '@/lib/surfReport';
import { fetchCamsForSpot, fetchWorkingCamSpots } from '@/lib/cams';
import { isCamDown, nearestWorkingCamSpots } from '@/lib/cam-utils';
import { CLAIMED_FORECAST_LABEL } from '@/lib/forecastClaim';
import { FORECAST_UPDATES } from '@/lib/updateCadence';
import { siteUrl } from '@/lib/site-url';
import { spotReportHref } from '@/lib/contact';
import { CDIP_HOMEPAGE, showsCdipCredit } from '@/lib/cdipCredit';
import { tideTimingOnly, timingOnlyCaption } from '@/lib/tideTiming';
import { descriptionParagraphs, nearbyBox, NEARBY_LEAD } from '@/lib/spotDescription';
import { withDisplayName } from '@/lib/spotName';
import { spotDescription, spotTitle, todaySummary } from '@/lib/seoMeta';

export const revalidate = 3600;

// ONE CACHE: THIS PAGE'S. Every Supabase read below goes past Next's fetch cache (the Vercel Data
// Cache; lib/supabase.ts supabaseUncached), so a render, a deploy's build included, reads the
// database as it is now; the copy of the page this renders is what is kept for `revalidate`.
// Before, a deploy was handed whatever the Data Cache held for the spot row, however old: after
// migration 026 a redeploy without build cache still showed Los Angeles times, from a row cached
// before the column existed. force-static is what lets a 'no-store' read keep the page static
// (prerendered, regenerated hourly) instead of turning it into a per-request render. The page
// reads no cookies, headers or search params, which force-static would empty.
export const dynamic = 'force-static';

type Params = { slug: string };

// Pre-build all known spot pages at deploy time. Stale routes still
// regenerate on demand after ISR expiry, and any new spot added to
// the DB between deploys is built on first request. 648 spots ⇒
// 648 prerendered HTML files per deploy.
export async function generateStaticParams() {
  const spots = await fetchAllSpots();
  return spots.map((s) => ({ slug: s.slug }));
}

export async function generateMetadata({ params }: { params: Promise<Params> }): Promise<Metadata> {
  const { slug } = await params;
  const spot = await fetchSpotBySlug(slug);
  if (!spot) return { title: 'Spot not found' };
  // Built from the same rows the page renders (lib/seoMeta.ts): today's daylight range and best
  // rating, in the spot's own time zone. No rated daylight hour today: the title and description
  // fall back to the forecast wording with no numbers.
  const today = todaySummary(await loadForecasts(spot.id), spotTimeZone(spot), Date.now());
  const title = spotTitle(spot.name, today);
  const description = spotDescription(spot.name, spot.state, today);
  return {
    title: { absolute: title },
    description,
    alternates: { canonical: `/spot/${spot.slug}` },
    openGraph: { title, description, type: 'website' },
    twitter: { card: 'summary_large_image', title, description },
  };
}

// NWPS ROWS ONLY. `forecasts` is keyed UNIQUE(spot_id, valid_time, source) and has
// two writers: db_import writes the rated source='nwps' rows this page renders, and
// ecmwf_wam writes raw source='ecmwf' rows carrying hs/tp/dp and nothing else.
// Unfiltered, both came back. ForecastGrid keeps the rows whose UTC hour is divisible
// by 3, and every ecmwf valid_time is such an hour — the cycles are 00Z/12Z and every
// entry in ecmwf_wam.WAVE_STEPS is a multiple of 3, including the 6-hourly tail — so
// NO ecmwf row was ever dropped by that sampling and the forecast grid rendered each
// displayed slot twice, once rated and once blank.
//
// Filter on `source`, not on "stars is not null". ecmwf rows having a null `stars` is
// a side effect of which columns that writer happens to populate; it is not a contract,
// and interpret writes 0.0 rather than null when it cannot rate an hour, so a null test
// discriminates the two writers only by accident.
//
// The secondary sort on `id` is belt-and-braces, not a need: with the source filter the
// unique key already makes valid_time unique within one spot. It is there so that if the
// filter is ever dropped, or a third writer appears, the row order stays a TOTAL order
// (`id` is the primary key) instead of whatever Postgres hands back for a tie.
//
// THE WINDOW REACHES BACKWARDS. It used to start at `now`, which meant a past hour was not
// on the page at all — and the surf-report control asks people about hours that have already
// happened (a dawn session reported at 4pm). It now starts HOUR_PICKER_SPAN hours back, and
// the tiles rely on that too: selectCurrentHour needs the hour containing "now", which on a
// prerendered copy can be an hour behind the render. The report's forecast SNAPSHOT is taken
// server-side by the report route, against the database — the client is never trusted for it —
// and the card no longer reads these rows at all.
//
// Everything downstream that means "from now on" now reads `upcoming`, not this array.
async function loadForecasts(spotId: number): Promise<Forecast[]> {
  const nowIso = new Date(Date.now() - HOUR_PICKER_SPAN * 3600_000).toISOString();
  const { data, error } = await supabaseUncached
    .from('forecasts')
    .select(
      'spot_id, valid_time, source, hs, swell_hs, tp, dp, swell_tp, swell_dp, swell_1_hs, swell_1_tp, swell_1_dp, swell_2_hs, swell_2_tp, swell_2_dp, swell_3_hs, swell_3_tp, swell_3_dp, wind_wave_hs, wind_wave_tp, wind_wave_dp, swell_source, wind_speed, wind_dir, face_ft, face_ft_raw, face_correction_version, dir_gain, wind_mult, tide_mult, chop_ratio, chop_mult, period_quality, effective_size_ft, stars, tide_level_ft, tide_norm, nwps_cycle',
    )
    .eq('spot_id', spotId)
    .eq('source', 'nwps')
    .gte('valid_time', nowIso)
    .order('valid_time', { ascending: true })
    .order('id', { ascending: true })
    // Raised by exactly the widening (200 -> 212) so the FUTURE end keeps the same headroom
    // it had before. A 7-day horizon is 168 hourly rows; the 12 backward hours take it to
    // 180, and truncating at 200 would have started eating the far end of the forecast if
    // the horizon ever ran long.
    .limit(212);
  if (error) {
    console.error('loadForecasts', error);
    return [];
  }
  return (data ?? []) as Forecast[];
}

async function loadLatestBuoy(buoyId: string | null): Promise<BuoyObservation | null> {
  if (!buoyId) return null;
  const { data, error } = await supabaseUncached
    .from('buoy_observations')
    .select('*')
    .eq('buoy_id', buoyId)
    .order('observed_at', { ascending: false })
    .limit(1)
    .maybeSingle();
  if (error) {
    console.error('loadLatestBuoy', error);
    return null;
  }
  return data as BuoyObservation | null;
}

// A buoy's latest reading that has a wave height: however old with no `since` (the main buoy's
// "Last wave reading", or the date in "No recent wave reading (last: ...)"), else no older than
// `since` (a fallback buoy's). Uncached like every read on this page.
async function loadLatestWave(buoyId: string, since?: string): Promise<BuoyObservation | null> {
  let q = supabaseUncached
    .from('buoy_observations')
    .select('*')
    .eq('buoy_id', buoyId)
    .not('hs', 'is', null);
  if (since) q = q.gte('observed_at', since);
  const { data, error } = await q.order('observed_at', { ascending: false }).limit(1).maybeSingle();
  if (error) {
    console.error('loadLatestWave', error);
    return null;
  }
  return data as BuoyObservation | null;
}

// The spot's fallback buoys, in the roster's order: each one's distance from the spot (from the
// buoys table's position; null when the buoy is not in it) and its latest recent wave reading.
async function loadBackups(
  spot: { lat: number; lng: number; fallback_buoy_ids?: string[] | null },
  nowMs: number,
): Promise<BackupBuoy[]> {
  const ids = (spot.fallback_buoy_ids ?? []).filter((id): id is string => Boolean(id));
  if (ids.length === 0) return [];
  const since = recentSince(nowMs);
  const [positions, waves] = await Promise.all([
    supabaseUncached.from('buoys').select('id, lat, lng').in('id', ids),
    Promise.all(ids.map((id) => loadLatestWave(id, since))),
  ]);
  if (positions.error) console.error('loadBackups', positions.error);
  const at = new Map((positions.data ?? []).map((b) => [String(b.id), b as { lat: number; lng: number }]));
  return ids.map((id, i) => {
    const pos = at.get(id);
    return {
      id,
      km: pos ? kmBetween(spot.lat, spot.lng, pos.lat, pos.lng) : null,
      wave: waves[i] as BuoyReading | null,
    };
  });
}

// The spots around this one, under their shown names: the candidates for the links in the
// description's "Nearby spots" sentence (lib/spotDescription). Read only when the description has
// that sentence; on an error the names stay plain text.
async function loadNearbySpots(spot: { lat: number; lng: number }): Promise<{ slug: string; name: string }[]> {
  const b = nearbyBox(spot.lat, spot.lng);
  const { data, error } = await supabaseUncached
    .from('spots')
    .select('slug, name, state')
    .gte('lat', b.latMin)
    .lte('lat', b.latMax)
    .gte('lng', b.lngMin)
    .lte('lng', b.lngMax)
    .limit(200);
  if (error) {
    console.error('loadNearbySpots', error);
    return [];
  }
  return ((data ?? []) as { slug: string; name: string; state: string | null }[])
    .map(withDisplayName)
    .map((s) => ({ slug: s.slug, name: s.name }));
}

// freshnessLabel MOVED to components/CurrentHero. It measured `Date.now() - valid_time` at
// RENDER time, so a statically-served page an hour old still announced "Updated 0 min ago".
// It now measures against the same clock that selects the row, on the client.

export default async function SpotPage({ params }: { params: Promise<Params> }) {
  const { slug } = await params;
  const spot = await fetchSpotBySlug(slug);
  if (!spot) notFound();
  // Every time on the page is the spot's local time (lib/spotTime.ts).
  const timeZone = spotTimeZone(spot);
  // The tide's timing but not its height (spots.tide_height_suppressed, lib/tideTiming.ts).
  const timingOnly = tideTimingOnly(spot);

  const [forecasts, buoy, lastWave, cams, nearbySpots] = await Promise.all([
    loadForecasts(spot.id),
    loadLatestBuoy(spot.nearest_buoy_id),
    spot.nearest_buoy_id ? loadLatestWave(spot.nearest_buoy_id) : Promise.resolve(null),
    fetchCamsForSpot(spot.slug),
    spot.description?.includes(NEARBY_LEAD) ? loadNearbySpots(spot) : Promise.resolve([]),
  ]);

  // A main cam that is offline (lib/cam-utils isCamDown) points to the two nearest spots with a
  // working cam; the extra read happens only then.
  const camNearby = cams[0] && isCamDown(cams[0])
    ? nearestWorkingCamSpots(spot, await fetchWorkingCamSpots(), 2)
    : [];

  // loadForecasts now reaches HOUR_PICKER_SPAN hours BACKWARDS (see its comment), so
  // forecasts[0] is no longer "now" — it is up to 12 hours ago. Split once, here, and let
  // every existing consumer keep its old meaning by reading `upcoming`.
  const nowMs = Date.now();
  // The box (lib/buoyDisplay): the fallback buoys are read only when the main buoy has no recent
  // wave reading, the one case that can show one.
  const buoyInput = {
    buoyId: spot.nearest_buoy_id, distKm: spot.nearest_buoy_dist_km, latest: buoy, lastWave,
    backups: [] as BackupBuoy[], nowMs, timeZone,
  };
  let buoyShown = buoyBox(buoyInput);
  if (buoyShown.kind === 'stale') {
    buoyShown = buoyBox({ ...buoyInput, backups: await loadBackups(spot, nowMs) });
  }
  const upcoming = forecasts.filter((r) => new Date(r.valid_time).getTime() >= nowMs);
  // The compact 5-day chart's columns, bars, tide curve and readouts, from the same rows.
  // Every row, with now: the columns start from now as before, and every high and low from now
  // on is drawn, including one before today's first three-hour column.
  const forecastChart = buildForecastChart(forecasts, {
    timeZone, offshoreDeg: spot.offshore_wind_deg ?? null, windowArcs: spot.swell_window_arcs,
    facingDeg: spot.orientation_deg, timingOnly, nowMs,
  });
  // The strip above the hour-by-hour grid: the best of each of the next five days, by the
  // homepage strips' own rule (lib/spotWeek.ts).
  const weekDays = weekStrip(daysFromRows(forecasts, nowMs, timeZone), nowMs, timeZone)
    .map((c) => ({ key: c.date, label: c.label, stars: c.stars, ft: c.ft, basis: c.basis }));
  // THE TILES NO LONGER USE `upcoming[0]`. That is the next hour BOUNDARY at server-render
  // time, and these routes are statically generated with `revalidate = 3600` below, so it
  // could be up to an hour old before anyone read it. CurrentConditions and CurrentHero
  // now take the raw rows (which reach HOUR_PICKER_SPAN hours backwards, so the bucket
  // containing "now" is always present) plus this clock, and re-pick on the viewer's clock
  // once mounted — see lib/currentHour.selectCurrentHour.
  //
  // `upcoming` is UNCHANGED and still means "now onward": the 48h charts and the forecast grid
  // both want that window and neither is touched by this.
  const current = selectCurrentHour(forecasts, nowMs).row;

  // TWO HIDDEN STAMPS, for measuring how old a SERVED copy of this page is. The route is
  // prerendered with `revalidate = 3600`, so a request can get back a copy built hours earlier,
  // and Vercel's `age` header reads 0 on a PRERENDER response, so it can't say how old.
  //   sp-rendered-at    `nowMs`, this render's own clock. A cached copy carries the moment it
  //                     was built, never the moment it was requested.
  //   sp-headline-hour  the valid_time of `current`: the same rows, selector and clock that
  //                     CurrentConditions renders the Surf height tile's first paint from, so
  //                     it names the row this HTML's headline height came from. The viewer's
  //                     clock re-picks after mount; this records the copy, not the re-pick.
  // With no current row the tiles say so, and sp-headline-hour is left out rather than filled
  // with a neighbouring hour. Both are <meta> elements returned from this component, and React
  // hoists them into the prerendered copy's <head>, so nothing on the page changes.
  // tests/spotPageStamps.test.mts reads them off a served page.
  const renderedAt = new Date(nowMs).toISOString();
  const headlineHour = current ? new Date(current.valid_time).toISOString() : null;

  // Charts get a 48h slice — the full forecast window made the curves
  // too compressed to read. The grid below still shows everything.
  // UNCHANGED semantics, extracted so a test can pin them: >= now, <= now + 48h. The
  // current-hour fix moves only the hero tiles; the charts and the grid keep the forward
  // window they had.
  const chartForecasts = chartWindow(forecasts, nowMs);
  // The charts' rows, slimmed for the picked-hour readout (components/ChartScrub).
  const scrubPoints: ScrubPoint[] = chartForecasts.map((r) => ({
    t: Date.parse(r.valid_time),
    face: r.face_ft ?? null,
    mph: msToMph(r.wind_speed),
    dir: r.wind_dir ?? null,
    tide: timingOnly ? null : (r.tide_level_ft ?? null),
    tideNorm: r.tide_norm ?? null,
  }));

  // Structured data for rich search results. Kept inline so the JSON-LD
  // ships in the initial HTML payload that crawlers parse — Next.js'
  // <Script> wrapper would defer it past Googlebot's render budget.
  const base = siteUrl();
  const jsonLd = {
    '@context': 'https://schema.org',
    '@type': 'WebPage',
    name: `${spot.name} Surf Forecast`,
    description: `Free ${CLAIMED_FORECAST_LABEL} surf forecast for ${spot.name}${
      spot.state ? `, ${spot.state}` : ''
    }. Wave height, swell direction, period, wind, and tide — ${FORECAST_UPDATES}.`,
    url: `${base}/spot/${spot.slug}`,
    isPartOf: {
      '@type': 'WebSite',
      name: 'Stormy Petrel',
      url: base,
    },
  };

  return (
    // The 2026 design (lib/design.ts): the ground colour, Barlow, white cards with thin rules.
    <div className="bg-ground font-barlow text-ink2">
    <div className="mx-auto max-w-[1280px] px-4 sm:px-6 lg:px-10 py-5 sm:py-7 space-y-6">
      <meta name="sp-rendered-at" content={renderedAt} />
      {headlineHour && <meta name="sp-headline-hour" content={headlineHour} />}
      <script
        type="application/ld+json"
        // eslint-disable-next-line react/no-danger
        dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd) }}
      />
      <BreadcrumbLd
        crumbs={[
          { name: 'Regions', path: '/regions' },
          ...(spot.state ? [{ name: spot.state, path: `/region/${regionSlug(spot.state)}` }] : []),
          { name: spot.name, path: `/spot/${spot.slug}` },
        ]}
      />
      {/* Header */}
      <header id="rating" className="flex items-start justify-between gap-4 flex-wrap">
        <div className="min-w-0">
          <div className="text-[14px] text-ink2-muted">
            {(() => {
              const s = (spot.state ?? '').trim();
              const r = (spot.region ?? '').trim();
              if (!s && !r) return '';
              if (!r || r.toLowerCase() === s.toLowerCase()) return s;
              return `${s} · ${r}`;
            })()}
          </div>
          {/* The heart saves the spot to "My spots" on this device (components/SaveSpotButton). */}
          <div className="flex items-center gap-3 flex-wrap">
            <h1 className="font-cond font-bold text-[32px] sm:text-[40px] leading-tight text-ink2">
              {spot.name}
            </h1>
            <SaveSpotButton slug={spot.slug} name={spot.name} variant="labelled" />
          </div>
          <div className="mt-1 text-[14px] text-ink2-muted flex items-center gap-2 flex-wrap">
            {/* Marked "(unverified)" unless break_type_source is trusted (lib/provenance). */}
            {spot.break_type && (
              <span className="inline-flex items-center px-2 py-0.5 rounded-[3px] bg-white border border-rule text-ink2 text-[13px]">
                {breakTypeShown(spot)}
              </span>
            )}
            {/* Through the same helper as both cards: formatted (no raw "low_mid"), and '—'
                unless tide_preference_source is trusted (lib/provenance), so an unverified
                preference drops the chip exactly as null and "unknown" do — a chip reading
                "tide: —" says nothing and costs a line of header. */}
            {tidePreferenceShown(spot) !== '—' && (
              <span>tide: {tidePreferenceShown(spot)}</span>
            )}
          </div>
        </div>
        <CurrentHero rows={forecasts} serverNowMs={nowMs} />
      </header>

      {/* "Wave model run is N h old", only when the newest NWPS cycle behind these rows is 24 h
          old or more (lib/modelRunAge). Display only: no rating reads it. */}
      <ModelRunAge rows={forecasts} serverNowMs={nowMs} timeZone={timeZone} />

      {/* The spot's description, written once from its facts (pipeline/descriptions.py): two short
          paragraphs and its "Nearby spots" line, one <p> each. Renders nothing (no placeholder)
          when the column is still null so unprocessed spots don't show a gap. The names in the
          "Nearby spots" line link to those spots' pages (lib/spotDescription); the page lists
          nearby spots nowhere else. */}
      {/* On a phone the first paragraph only, the rest behind "More" (components/DescriptionMore),
          so the tiles reach the first screen; from sm up, all of it, as before. */}
      {spot.description && (() => {
        const paras = descriptionParagraphs(spot.description, nearbySpots, spot.slug).map((parts, j) => (
          <p key={j}>
            {parts.map((part, i) =>
              part.slug ? (
                <Link key={i} href={`/spot/${part.slug}`} className="text-link hover:underline">
                  {part.text}
                </Link>
              ) : (
                part.text
              ),
            )}
          </p>
        ));
        return (
          <div className="text-ink2-muted text-[16px] leading-relaxed max-w-4xl space-y-3" data-spot-description>
            {paras[0]}
            {paras.length > 1 && <DescriptionMore>{paras.slice(1)}</DescriptionMore>}
          </div>
        );
      })()}

      {/* ON A PHONE THE CAM COMES AFTER THE FORECAST. The tiles and the surf-report card come first,
          the card right under the numbers it asks about; a 16:9 cam and its caption, about 280 px
          at 390 px wide, used to push both a third of a screen down (cams are links only since
          2026-12-08). From lg up the cam block stays above them, as before. Only the order
          changes: one cam block either way. */}
      <div className="flex flex-col gap-6">
        <div className="order-2 lg:order-1 empty:hidden" data-cam-block>
          {/* Live cams, as links only (nothing embedded), under "<Spot> surf
              cam" — the main cam's card (or its offline state), then "More
              cams here" as a short list of links. CamSection no-ops when
              cams is empty so the section disappears cleanly. */}
          <CamSection cams={cams} spotName={spot.name} timeZone={timeZone} nearby={camNearby} />
        </div>
        <div id="conditions" className="order-1 lg:order-2 space-y-6" data-forecast-block>

          {/* Hero tiles + the surf-report control. The provider is a client component taking a
              SERVER subtree as children, which is what keeps CurrentConditions (and this page)
              server components — nothing here reads cookies or headers, so all 648 routes keep
              their prerender and their 1-hour revalidate. The report card sits right under the
              tiles, always visible, asking "How big were most waves?" (components/SurfReport). */}
          {/* One current hour for the tiles and the swell breakdown (components/CurrentHour.tsx):
              the server's clock at first paint, the viewer's after mount, the same row for both. */}
          <CurrentHourProvider rows={forecasts} serverNowMs={nowMs}>
            <SurfReportProvider slug={spot.slug} timeZone={timeZone}>
              <CurrentConditions
                tideTimingOnly={timingOnly}
                offshoreDeg={spot.offshore_wind_deg}
                windowArcs={spot.swell_window_arcs}
                facingDeg={spot.orientation_deg}
              />
              <SurfReportPanel />
            </SurfReportProvider>

            {/* The swell breakdown and, drawn from the same rows, the swell compass (one card). */}
            <SwellPartitions
              windowArcs={spot.swell_window_arcs}
              facingDeg={spot.orientation_deg}
              optimalDeg={spot.optimal_swell_dir}
              offshoreDeg={spot.offshore_wind_deg}
              coastPath={coastlinePath(spot.slug)}
            />
          </CurrentHourProvider>
        </div>
      </div>

      {/* ONE PICKED HOUR across the three 48-hour charts and the forecast table (components/ChartScrub):
          hover, focus, tap or drag on a chart draws a line at that hour on all three, with a readout,
          and highlights the table row. Charts and the info cards sit above the forecast. */}
      <ChartScrubProvider points={scrubPoints} offshoreDeg={spot.offshore_wind_deg ?? null} timeZone={timeZone} timingOnly={timingOnly}>
      <div className="space-y-6">
      {/* Charts — next 48h only so curves stay legible */}
      <section className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        {/* Titled for the quantity it plots. It said "Swell components" while the
            chart drew a partition stack; that chart now draws the published swell
            height only, and the components are in the Swell breakdown panel above. */}
        <ChartCard title={`${HEADLINE_HEIGHT_LABEL} (ft) · next 48h`}>
          <SwellChart forecasts={chartForecasts} timeZone={timeZone} />
        </ChartCard>
        <ChartCard title="Wind speed (mph) · next 48h">
          <WindChart forecasts={chartForecasts} offshoreDeg={spot.offshore_wind_deg} timeZone={timeZone} />
        </ChartCard>
        {/* Where the station gives the tide's timing but not its height (lib/tideTiming.ts), the
            chart shows the high and low times, no feet, and says why. */}
        <ChartCard title={timingOnly ? 'Tide times · next 48h' : 'Tide (ft) · next 48h'}>
          <TideChart
            forecasts={chartForecasts}
            timeZone={timeZone}
            timingOnlyCaption={timingOnly
              ? timingOnlyCaption(spot.nearest_tide_station_id, spot.nearest_tide_station_dist_km)
              : undefined}
          />
        </ChartCard>
      </section>

      {/* Spot info / conditions match / buoy */}
      <section className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {/* Rows come from lib/spotInfo so WHICH ROWS EXIST is testable. There is
            no Hazards row: the column is unreviewed on all 648 spots, an em dash
            would read as "no hazards here", and a populated row is a guess. See
            spotInfoRows' comment before adding it back. */}
        <InfoBlock id="spot-info" title="Spot info">
          {spotInfoRows(spot).map((r) => (
            <Row key={r.label} k={r.label} v={r.value} />
          ))}
          <LearnLink href="/learn/glossary#spot-facts">What these mean</LearnLink>
        </InfoBlock>

        <OptimalConditions spot={spot} />

        {/* What the box says comes from lib/buoyDisplay: the distance always, no reading past
            BUOY_DISPLAY_LIMIT_KM, and only a wave reading from the last 24 hours, from the main
            buoy or else a fallback buoy, labelled. */}
        <InfoBlock id="nearest-buoy" title="Nearest buoy">
          {buoyShown.kind === 'none' ? (
            <div className="text-text-muted text-sm">No nearby buoy.</div>
          ) : buoyShown.kind === 'far' ? (
            <>
              <div className="text-text-muted text-sm">{buoyShown.text}</div>
              <NdbcLink id={buoyShown.id} />
            </>
          ) : buoyShown.kind === 'stale' ? (
            <>
              <Row k="Buoy" v={buoyShown.title} />
              <div className="text-text-muted text-sm">{buoyShown.text}</div>
              <NdbcLink id={buoyShown.id} />
            </>
          ) : (
            <>
              <Row k="Buoy" v={buoyShown.title} />
              <Row k="Hs" v={buoyShown.reading.hs !== null ? `${(buoyShown.reading.hs * 3.28084).toFixed(1)} ft` : '—'} />
              <Row k="Tp" v={fmtSec(buoyShown.reading.tp)} />
              <Row k="Dir" v={degToCardinal(buoyShown.reading.dp)} />
              <Row
                k="Water"
                v={
                  buoyShown.reading.water_temp !== null
                    ? `${(buoyShown.reading.water_temp * 9 / 5 + 32).toFixed(0)}°F`
                    : '—'
                }
              />
              <Row k={buoyShown.label} v={fmtStamp(buoyShown.reading.observed_at, timeZone)} />
              <NdbcLink id={buoyShown.id} />
            </>
          )}
          <LearnLink href="/learn/buoys">Reading a buoy</LearnLink>
        </InfoBlock>
      </section>

      {/* THE FORECAST: the best of each of the next five days as slim chips (components/WeekStrip,
          the same rule as the homepage strips: lib/spotWeek.ts daysFromRows), right above the
          hour-by-hour grid, which defaults to the next 48 hours with an in-grid expand button.
          After the 48-hour charts and the info cards. */}
      <section id="forecast" className="space-y-3" data-spot-forecast>
        <h2 className="font-cond font-bold text-[24px] sm:text-[28px] leading-tight text-ink2">{`${CLAIMED_FORECAST_LABEL} forecast`}</h2>
        <WeekStrip days={weekDays} ariaLabel="Best surf each day" ratingsHref="/learn/what-the-stars-mean" />
        {/* The compact 5-day chart (components/ForecastChart, lib/forecastChart.ts); the
            hour-by-hour table stays in the page behind "Show table". */}
        <ForecastChart data={forecastChart} />
        <ForecastTableToggle>
          <ForecastGrid forecasts={upcoming} offshoreDeg={spot.offshore_wind_deg} windowArcs={spot.swell_window_arcs} facingDeg={spot.orientation_deg} timeZone={timeZone} />
        </ForecastTableToggle>
      </section>

      </div>
      </ChartScrubProvider>
      {/* Footer breadcrumbs */}
      <div className="flex items-center justify-between flex-wrap gap-x-5 gap-y-1 pt-2 text-[14px] text-ink2-muted">
        <div className="flex items-center gap-3">
          <Link href="/map" className="tap-44 text-link hover:underline">
            Back to map
          </Link>
          <Link href="/learn/how-to-read-a-spot-page" className="tap-44 text-link hover:underline">
            How to read this page
          </Link>
          <Link href="/learn/glossary" className="tap-44 text-link hover:underline">
            What the terms mean
          </Link>
          {spot.state && (
            <Link
              href={`/region/${regionSlug(spot.state)}`}
              className="tap-44 text-link hover:underline"
            >
              More spots in {spot.state}
            </Link>
          )}
        </div>
        {/* An email, not GitHub's new-issue form, which needs an account most surfers don't have
            (lib/contact.ts). The spot's name is in the subject and its slug and page in the body. */}
        <a
          href={spotReportHref(spot.name, spot.slug, `${base}/spot/${spot.slug}`)}
          className="tap-44 text-link hover:underline"
        >
          Report incorrect data
        </a>
      </div>

      {/* CDIP attribution. CDIP's data-use page asks web displays of its data and products to link
          its homepage (lib/cdipCredit.ts). Shown on the MOP tier (swell_window_source 'cdip_mop')
          AND on every spot with a calibrated or CDIP hour among this page's rows: those heights
          are divided by a factor measured against MOP's nowcast, and the tile says "Calibrated to
          CDIP's nearshore model". Before, only the MOP tier carried it, and the 141 calibrated
          spots, none of them on that tier, named CDIP and credited it nowhere.

          A CREDIT, NOT A CLAIM ABOUT THE NUMBERS ABOVE. MOP's nowcast ends before the current hour,
          so every hour this page shows is a model estimate or a calibrated one; the credit is for
          the MOP data the pipeline reads for this spot. */}
      {showsCdipCredit(spot, forecasts) && (
        <p className="pt-1 text-[13px] text-ink2-muted">
          CDIP MOP data for this spot courtesy of{' '}
          <a
            href={CDIP_HOMEPAGE}
            target="_blank"
            rel="noreferrer"
            className="text-link hover:underline"
          >
            CDIP, Scripps Institution of Oceanography
          </a>
          .
        </p>
      )}
    </div>
    </div>
  );
}

function ChartCard({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="rounded-[4px] border border-rule bg-white p-4">
      <h3 className="font-cond font-bold text-[17px] leading-tight text-ink2 mb-2">
        {title}
      </h3>
      {children}
    </div>
  );
}

function InfoBlock({ id, title, children }: { id?: string; title: string; children: React.ReactNode }) {
  return (
    <div id={id} className="rounded-[4px] border border-rule bg-white p-4">
      <h3 className="font-cond font-bold text-[17px] leading-tight text-ink2 mb-2">
        {title}
      </h3>
      <div className="space-y-1.5">{children}</div>
    </div>
  );
}

/** A small text link to the Learn page that explains a card: the card's last line, nothing more
 *  (lib/glossary.ts SPOT_ANCHORS are the ids the glossary links back to). */
function LearnLink({ href, children }: { href: string; children: React.ReactNode }) {
  return (
    <div>
      <Link href={href} className="tap-44 inline-block mt-1 text-[13px] text-link hover:underline">
        {children}
      </Link>
    </div>
  );
}

function NdbcLink({ id }: { id: string }) {
  return (
    <a
      href={`https://www.ndbc.noaa.gov/station_page.php?station=${id}`}
      target="_blank"
      rel="noreferrer"
      className="tap-44 inline-block mt-2 text-[13px] text-link hover:underline"
    >
      View NDBC station page
    </a>
  );
}

function Row({ k, v }: { k: string; v: string }) {
  return (
    <div className="flex items-center justify-between text-sm gap-3">
      <span className="text-ink2-muted shrink-0">{k}</span>
      <span className="text-ink2 text-right truncate">{v}</span>
    </div>
  );
}

