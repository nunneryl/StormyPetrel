// The six spots the /learn/swell-direction and /learn/wind maps teach with.
//
// THE GEOMETRY IS THE ROSTER'S. Each value below is the spot's own row in
// pipeline/spots_enriched.json, which db_import writes to the spots table the spot pages read,
// so a preset says exactly what its spot page says (its facing, best swell direction, swell
// window and offshore wind). lib/learnSpots.test.mts fails when the roster moves and a value
// here does not. It was hand-curated until 2026-11-29, and four presets disagreed with their own
// spot pages (Rincon's best swell 290 here, 192 there).

import type { WindowArc } from './shownPeriod.ts';

export type LearnSpot = {
  slug: string;
  label: string;
  lat: number;
  lng: number;
  /** orientation_deg: the bearing the spot faces, toward open water. */
  orientationDeg: number;
  /** optimal_swell_dir: the swell direction (from) the spot works best on. */
  optimalSwellDir: number;
  /** offshore_wind_deg: the wind direction (from) that blows straight offshore. */
  offshoreWindDeg: number;
  /** swell_window_arcs, as stored (min/max ray bearings and the sector's span). */
  windowArcs: WindowArc[];
};

/** @deprecated name kept for imports; every preset now carries the full geometry. */
export type LearnSpotCore = LearnSpot;

export const LEARN_SPOT_PRESETS: LearnSpot[] = [
  { slug: 'banzai-pipeline', label: 'Pipeline, HI', lat: 21.664, lng: -158.054,
    orientationDeg: 315, optimalSwellDir: 324, offshoreWindDeg: 135,
    windowArcs: [{ min: 257, max: 31, span: 138 }] },
  { slug: 'huntington-beach-pier', label: 'Huntington Beach, CA', lat: 33.6546, lng: -118.0047,
    orientationDeg: 220, optimalSwellDir: 204, offshoreWindDeg: 40,
    windowArcs: [{ min: 145, max: 224, span: 83 }, { min: 248, max: 275, span: 31 }] },
  { slug: 'narragansett-beach', label: 'Narragansett, RI', lat: 41.4345, lng: -71.4535,
    orientationDeg: 130, optimalSwellDir: 130, offshoreWindDeg: 310,
    windowArcs: [{ min: 50, max: 210, span: 160 }] },
  { slug: 'sebastian-inlet', label: 'Sebastian Inlet, FL', lat: 27.863, lng: -80.4465,
    orientationDeg: 80, optimalSwellDir: 72, offshoreWindDeg: 260,
    windowArcs: [{ min: 1, max: 147, span: 150 }] },
  { slug: 'rincon', label: 'Rincon, CA', lat: 34.3718, lng: -119.4785,
    orientationDeg: 210, optimalSwellDir: 192, offshoreWindDeg: 30,
    windowArcs: [{ min: 145, max: 192, span: 51 }, { min: 228, max: 267, span: 43 }] },
  { slug: 'cape-hatteras-lighthouse', label: 'Cape Hatteras, NC', lat: 35.2259, lng: -75.5407,
    orientationDeg: 161, optimalSwellDir: 140, offshoreWindDeg: 341,
    windowArcs: [{ min: 53, max: 231, span: 182 }] },
];
