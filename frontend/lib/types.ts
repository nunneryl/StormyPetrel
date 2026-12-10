export type Spot = {
  id: number;
  slug: string;
  name: string;
  lat: number;
  lng: number;
  state: string | null;
  region: string | null;
  orientation_deg: number | null;
  offshore_wind_deg: number | null;
  optimal_swell_dir: number | null;
  /** Inclusive bearing arcs (0..360) where this break still works.
   *  An arc wraps when min > max (e.g. {min: 350, max: 30}). */
  swell_window_arcs: { min: number; max: number; span?: number }[] | null;
  /** The spot's IANA time zone (migration 026), from its coordinates: every time shown for
   *  the spot is in it (lib/spotTime.ts). null until the pipeline first uploads it. */
  time_zone: string | null;
  break_type: string | null;
  /** Where break_type came from (migration 020). Shown plainly only when reviewed, researched
   *  or scraped; otherwise marked "(unverified)" — lib/provenance.fmtBreakType. */
  break_type_source: string | null;
  /** One of: low | low_mid | mid | mid_high | high | all | unknown.
   *
   *  A STORAGE KEY, NOT A LABEL — render it through spotInfo.fmtTidePreference,
   *  which maps the snake_case compounds to "Low to mid" / "Mid to high" and
   *  collapses "unknown" onto the same em dash as null. Rendered raw it reads
   *  "low_mid" on the page.
   *
   *  null and "unknown" are distinct in the database and identical on screen:
   *  null means nothing has ever classified this spot, "unknown" means something
   *  did and declined to guess. interpret.tide_multiplier treats both as
   *  neutral, so neither moves a rating. */
  tide_preference: string | null;
  /** Where tide_preference came from (migrations 018 and 022). The page shows the preference
   *  only when this is reviewed, researched or scraped — the sources the rating applies it
   *  from — lib/provenance.shownTidePreference. */
  tide_preference_source: string | null;
  crowd_factor: string | null;
  hazards: string[] | null;
  nearest_buoy_id: string | null;
  nearest_buoy_dist_km: number | null;
  /** Up to three more wave buoys, nearest first (migration 013); the Nearest buoy box falls back
   *  to one of them (lib/buoyDisplay). Absent on a row read before that column existed. */
  fallback_buoy_ids?: string[] | null;
  nearest_tide_station_id: string | null;
  /** Great-circle km from the spot to its tide station; the timing-only caption reads it. */
  nearest_tide_station_dist_km?: number | null;
  /** True where the station is trusted for the tide's TIMING but too far to give its HEIGHT
   *  (migration 034; the four Mendocino spots on Arena Cove today). Those spots' forecast rows
   *  carry tide_norm but no tide_level_ft, and the page shows the tide's times, not feet
   *  (lib/tideTiming.ts). Absent on a row read before the column existed: read as false. */
  tide_height_suppressed?: boolean | null;
  /** The spot's description, written once from its facts and stored (pipeline/descriptions.py):
   *  two short paragraphs and a "Nearby spots" line, separated by blank lines. Null until one is
   *  written. */
  description: string | null;
  /** Swell-source provenance: "cdip_mop" for spots fed by the CDIP MOP
   *  nearshore model (drives the CDIP attribution credit), else null. */
  swell_window_source: string | null;
};

export type Forecast = {
  spot_id: number;
  valid_time: string;
  /** Which writer produced this row — the third leg of the table's
   *  UNIQUE(spot_id, valid_time, source) key. 'nwps' is db_import's rated
   *  output and the only source any page renders; 'ecmwf' is ecmwf_wam's raw
   *  comparison feed, which populates hs/tp/dp and leaves every rated column
   *  null. Every query that reads this table filters .eq('source', 'nwps').
   *
   *  Selected even though PostgREST would let us filter on it without
   *  selecting it: an invisible discriminator is how unfiltered ecmwf rows
   *  reached the spot page unnoticed. Typed nullable because the column is
   *  `source TEXT DEFAULT 'nwps'` with no NOT NULL — the default only applies
   *  when a writer omits the column, so the DDL permits a null that no writer
   *  in this repo actually produces. */
  source: string | null;
  hs: number | null;
  swell_hs: number | null;
  tp: number | null;
  dp: number | null;
  swell_tp: number | null;
  swell_dp: number | null;
  swell_1_hs: number | null;
  swell_1_tp: number | null;
  swell_1_dp: number | null;
  swell_2_hs: number | null;
  swell_2_tp: number | null;
  swell_2_dp: number | null;
  swell_3_hs: number | null;
  swell_3_tp: number | null;
  swell_3_dp: number | null;
  wind_wave_hs: number | null;
  wind_wave_tp: number | null;
  wind_wave_dp: number | null;
  swell_source: string | null;
  wind_speed: number | null;
  wind_dir: number | null;
  face_ft: number | null;
  /** face_ft as it stood before the calibration divided it (migration 017). Equal to face_ft
   *  wherever nothing divided; lib/heightBasis reads the difference to label the height.
   *  NULL on a row written before the migration. */
  face_ft_raw: number | null;
  /** The provenance stamp (migration 017), with "+surf:..." appended where
   *  pipeline/forecast/surf_height.py wrote face_ft; lib/heightBasis reads the mark. */
  face_correction_version: string | null;
  dir_gain: number | null;
  wind_mult: number | null;
  tide_mult: number | null;
  chop_ratio: number | null;
  chop_mult: number | null;
  period_quality: number | null;
  effective_size_ft: number | null;
  stars: number | null;
  tide_level_ft: number | null;
  /** Where the tide is in the station's predicted range at this hour, 0 (lowest) to 1 (highest),
   *  over the station's prediction window. Its highs and lows fall at the tide's high and low
   *  times; the page reads it only for a spot whose tide height is withheld (lib/tideTiming.ts). */
  tide_norm?: number | null;
  /** The NWPS cycle this hour was read from (migration 019), as PostgREST returns a timestamptz;
   *  null on an hour no NWPS cycle supplied. lib/modelRunAge reads it for the "Wave model run is
   *  N h old" note; nothing rated reads it. */
  nwps_cycle: string | null;
};

export type BuoyObservation = {
  buoy_id: string;
  observed_at: string;
  hs: number | null;
  tp: number | null;
  dp: number | null;
  wind_speed: number | null;
  wind_dir: number | null;
  water_temp: number | null;
};

/**
 * The columns lib/queries.ts fetchLatestForecastPerSpot reads for each spot's current hour: what
 * the home, region, map and cams pages use (rating, height and its basis, the shown swell train,
 * wind, tide). Narrower than Forecast on purpose, so a page reading a column that is not fetched
 * fails to type-check instead of reading undefined.
 */
export type LatestForecast = Pick<Forecast,
  | 'spot_id' | 'valid_time' | 'tp' | 'dp' | 'swell_tp' | 'swell_dp'
  | 'swell_1_hs' | 'swell_1_tp' | 'swell_1_dp' | 'swell_2_hs' | 'swell_2_tp' | 'swell_2_dp'
  | 'swell_3_hs' | 'swell_3_tp' | 'swell_3_dp' | 'wind_wave_hs' | 'wind_wave_tp' | 'wind_wave_dp'
  | 'swell_source' | 'wind_speed' | 'wind_dir' | 'face_ft' | 'face_ft_raw' | 'face_correction_version'
  | 'stars' | 'tide_level_ft'>;

export type SpotWithLatest = Spot & {
  latest: LatestForecast | null;
  /** Direction the tide is moving at the latest forecast time. Computed
   *  by comparing the latest tide_level_ft to the next forecast row's
   *  reading; null when we don't have two adjacent samples. */
  tide_trend: 'rising' | 'falling' | null;
};
