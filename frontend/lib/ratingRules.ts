/**
 * THE RATING RULES THE LEARN PAGES TEACH, AS THE PIPELINE APPLIES THEM.
 *
 * Two of the site's rating rules are drawn on the Learn pages: how far off its best direction a
 * swell can come (/learn/swell-direction's calculator) and the wind ladder that caps the stars
 * (/learn/wind's map and table). This module is the frontend copy of each, line for line:
 *
 *   directionalGain  pipeline/interpret.py directional_gain (soft_outside on, as the raters use it)
 *   windStarCap      pipeline/interpret.py wind_star_cap, with its WIND_CAP_* constants
 *
 * ratingRules.cases.json holds hand-written cases with the expected value of each. Both
 * lib/ratingRules.test.mts (this module) and pipeline/tests/test_rating_rules_cases.py (the
 * pipeline's functions) read it, so if either side changes a number the other's test fails.
 *
 * Imports only lib/shownPeriod (arc padding), so client components and tests can use it.
 */
import { arcPadDeg, outsideWindowDeg, type WindowArc } from './shownPeriod.ts';

export type { WindowArc };

// --------------------------------------------------------------------------------------------
// Direction
// --------------------------------------------------------------------------------------------

/** The floor inside the window: a swell well off the best direction still scores this much. */
export const DIRECTION_FLOOR = 0.25;
/** Outside the window, by degrees past the nearest window edge. */
export const OUTSIDE_NEAR_DEG = 45;
export const OUTSIDE_NEAR_GAIN = 0.4;
export const OUTSIDE_FAR_DEG = 90;
export const OUTSIDE_FAR_GAIN = 0.15;

function mod360(x: number): number {
  return ((x % 360) + 360) % 360;
}

/** Signed difference a - b in (-180, 180]. */
function signedDiff(a: number, b: number): number {
  return mod360(a - b + 540) - 180;
}

/** cos²(diff / 2), floored at DIRECTION_FLOOR: the half-angle curve the pipeline calibrated. */
export function halfAngleGain(dp: number, target: number): number {
  const diff = signedDiff(dp, target);
  return Math.max(DIRECTION_FLOOR, Math.cos(((diff / 2) * Math.PI) / 180) ** 2);
}

export type DirectionInput = {
  /** The swell's direction, degrees from which it comes. */
  dp: number;
  arcs: readonly WindowArc[] | null | undefined;
  optimalDeg: number | null | undefined;
  facingDeg: number | null | undefined;
};

export type DirectionResult = {
  gain: number;
  /** 'inside' the window, 'outside' it, or 'no-window' when the spot has none. */
  where: 'inside' | 'outside' | 'no-window';
  /** Degrees outside the window's nearest edge; 0 inside or with no window. */
  outsideDeg: number;
};

/** interpret.directional_gain, soft_outside on. */
export function directionalGain({ dp, arcs, optimalDeg, facingDeg }: DirectionInput): DirectionResult {
  const target = optimalDeg ?? facingDeg ?? null;
  if (!arcs || arcs.length === 0) {
    return { gain: target === null ? 0 : halfAngleGain(dp, target), where: 'no-window', outsideDeg: 0 };
  }
  if (!insideAny(dp, arcs)) {
    const outsideDeg = outsideWindowDeg(dp, arcs);
    const gain = outsideDeg < OUTSIDE_NEAR_DEG ? OUTSIDE_NEAR_GAIN
      : outsideDeg < OUTSIDE_FAR_DEG ? OUTSIDE_FAR_GAIN : 0;
    return { gain, where: 'outside', outsideDeg };
  }
  return { gain: target === null ? 0.5 : halfAngleGain(dp, target), where: 'inside', outsideDeg: 0 };
}

function insideAny(dp: number, arcs: readonly WindowArc[]): boolean {
  return arcs.some((a) => {
    const pad = arcPadDeg(a);
    const total = mod360(a.max - a.min) + 2 * pad;
    return total >= 360 || mod360(dp - a.min + pad) <= total;
  });
}

// --------------------------------------------------------------------------------------------
// Wind
// --------------------------------------------------------------------------------------------

export const KT_TO_MS = 0.514444;
export const MPH_PER_KT = 1.150779;

/** Each rung: [above this many knots after the period allowance, cap]. */
export const WIND_CAP_ONSHORE: ReadonlyArray<readonly [number, number]> = [[13, 3], [15, 2], [20, 1.5]];
export const WIND_CAP_CROSS: ReadonlyArray<readonly [number, number]> = [[13, 3], [15, 2.5], [20, 1.5]];
export const WIND_CAP_PERIOD_BASE_S = 8;
export const WIND_CAP_NO_ALLOWANCE_ABOVE_KT = 20;
export const WIND_CAP_UNSURFABLE_KT = 25;
export const WIND_CAP_UNSURFABLE = 1;
export const WIND_CAP_UNSURFABLE_OFFSHORE = 2;
export const WIND_CAP_OFFSHORE_STRONG_KT = 20;
export const WIND_CAP_OFFSHORE_STRONG = 3;
export const WIND_CAP_OFFSHORE_SIDE_DEG = 90;
export const WIND_CAP_BLOWN_OUT_MS = 6;
export const WIND_CAP_BLOWN_OUT = 2.5;

export type WindClass = 'offshore' | 'cross' | 'onshore';

function angleOff(a: number, b: number): number {
  const d = mod360(Math.abs(a - b));
  return Math.min(d, 360 - d);
}

/** interpret.wind_class: under 60° off the offshore bearing is offshore, 60–120° cross-shore,
 *  120° and more onshore. */
export function windClass(windDir: number, offshoreDeg: number): WindClass {
  const ang = angleOff(windDir, offshoreDeg);
  if (ang < 60) return 'offshore';
  return ang < 120 ? 'cross' : 'onshore';
}

/** interpret.wind_star_cap: the most stars an hour can have in this wind; 5 is no cap. */
export function windStarCap(
  windDir: number | null, windSpeedMs: number | null, offshoreDeg: number | null, periodS: number | null,
): number {
  if (windDir === null || windSpeedMs === null || offshoreDeg === null) return 5;
  const cls: WindClass = angleOff(windDir, offshoreDeg) < WIND_CAP_OFFSHORE_SIDE_DEG
    ? 'offshore' : windClass(windDir, offshoreDeg);
  const kt = windSpeedMs / KT_TO_MS;
  if (kt > WIND_CAP_UNSURFABLE_KT) {
    return cls === 'offshore' ? WIND_CAP_UNSURFABLE_OFFSHORE : WIND_CAP_UNSURFABLE;
  }
  if (cls === 'offshore') return kt > WIND_CAP_OFFSHORE_STRONG_KT ? WIND_CAP_OFFSHORE_STRONG : 5;
  const tol = kt > WIND_CAP_NO_ALLOWANCE_ABOVE_KT ? 0 : Math.max(0, (periodS ?? 0) - WIND_CAP_PERIOD_BASE_S);
  let cap = 5;
  for (const [above, c] of cls === 'onshore' ? WIND_CAP_ONSHORE : WIND_CAP_CROSS) {
    if (kt - tol > above) cap = c;
  }
  if (cls === 'onshore' && windSpeedMs >= WIND_CAP_BLOWN_OUT_MS) cap = Math.min(cap, WIND_CAP_BLOWN_OUT);
  return cap;
}

/** Knots to whole mph, as the site shows wind. */
export function ktToMph(kt: number): number {
  return Math.round(kt * MPH_PER_KT);
}

// --------------------------------------------------------------------------------------------
// The whole rating (/learn/what-the-stars-mean's "build a rating"): interpret.composite_stars and
// the factors it multiplies, each copied by value. ratingRules.cases.json's "composite" cases are
// run through these here and through the pipeline's own functions in
// pipeline/tests/test_rating_rules_cases.py, so a curve changed on either side fails a test.
// --------------------------------------------------------------------------------------------

type Curve = ReadonlyArray<readonly [number, number]>;

/** interpret._SIZE_POINTS: the rated face (ft) to size credit (stars). */
export const SIZE_POINTS: Curve = [
  [0, 0], [1, 1], [2, 2], [3, 2.5], [4, 3], [5, 3.5], [6, 4], [8, 4.5], [10, 5], [50, 5],
];
/** interpret._BEACH_SIZE_POINTS: the same for a sand beach or jetty break, which closes out big. */
export const BEACH_SIZE_POINTS: Curve = [
  [0, 0], [1, 1], [2, 2], [3, 2.5], [4, 3], [5, 3.5], [6, 4], [8, 4.5], [10, 4.5], [12, 3.5],
  [15, 2.5], [20, 1.5], [50, 1.5],
];
/** interpret.CLOSEOUT_START_FT: the beach-break ceiling starts above this face. */
export const CLOSEOUT_START_FT = 8;
/** interpret._PERIOD_QUALITY_POINTS: the swell's period (s) to its quality factor. */
export const PERIOD_QUALITY_POINTS: Curve = [
  [0, 0.5], [6, 0.5], [7, 0.6], [8, 0.7], [9, 0.8], [10, 0.85], [11, 0.9], [12, 0.95], [13, 1],
  [16, 1.05], [99, 1.05],
];
/** interpret._CHOP_POINTS: the wind sea's share of the wave height to the chop factor. */
export const CHOP_POINTS: Curve = [[0, 1], [0.2, 1], [0.4, 0.85], [0.6, 0.65], [0.8, 0.45], [1, 0.3]];
/** interpret.COMPOSITE_FACTOR_EXPONENTS: the weights of the quality factors' geometric mean. */
export const QUALITY_WEIGHTS = { wind: 0.35, tide: 0.15, chop: 0.25, period: 0.25 } as const;

/** interpret._interp: piecewise linear through *points*, clamped at both ends. */
export function interp(x: number, points: Curve): number {
  if (x <= points[0][0]) return points[0][1];
  const last = points[points.length - 1];
  if (x >= last[0]) return last[1];
  for (let i = 0; i < points.length - 1; i++) {
    const [x0, y0] = points[i];
    const [x1, y1] = points[i + 1];
    if (x0 <= x && x <= x1) return x1 === x0 ? y0 : y0 + ((x - x0) / (x1 - x0)) * (y1 - y0);
  }
  return last[1];
}

export const sizeScore = (faceFt: number) => interp(faceFt, SIZE_POINTS);
export const periodQuality = (tpS: number) => interp(tpS, PERIOD_QUALITY_POINTS);
/** interpret.chop_multiplier: an unknown share scores neutral. */
export const chopMultiplier = (chopRatio: number | null) => (chopRatio === null ? 1 : interp(chopRatio, CHOP_POINTS));

/** interpret.closeout_factor: the share of size credit a sand beach break keeps at *faceFt*. */
export function closeoutFactor(faceFt: number): number {
  if (faceFt <= CLOSEOUT_START_FT) return 1;
  return interp(faceFt, BEACH_SIZE_POINTS) / sizeScore(faceFt);
}

/** interpret.wind_multiplier: 0.44 to 1.2 from the angle off the offshore bearing, eased toward
 *  1.0 under 5 m/s, offshore's bonus dropped above 15 m/s or in heavy chop, cut 20% above 20 m/s. */
export function windMultiplier(
  windDir: number, windSpeedMs: number, offshoreDeg: number | null, chopRatio: number | null = 0,
): number {
  if (offshoreDeg === null) return 1;
  const ang = angleOff(windDir, offshoreDeg);
  let base = ang < 30 ? 1.2 : ang < 60 ? 1.0 : ang < 120 ? 0.8 : ang < 150 ? 0.6 : 0.55;
  if (windSpeedMs < 5) {
    const blend = Math.max(0, windSpeedMs) / 5;
    base = 1 * (1 - blend) + base * blend;
  }
  if (windSpeedMs > 15 && base > 1) base = 1;
  if (chopRatio !== null && chopRatio > 0.4 && base > 1) base = Math.min(base, 0.8);
  if (windSpeedMs > 20) base *= 0.8;
  return base;
}

export type TidePreference = 'low' | 'low_mid' | 'mid' | 'mid_high' | 'high' | 'all' | null;
/** interpret.tide_multiplier: 0.6 to 1.0, the tide's place in its range (0 low, 1 high) against a
 *  verified preference; no preference, or "all", is neutral. */
export function tideMultiplier(tideNorm: number | null, preference: TidePreference): number {
  if (tideNorm === null || preference === null || preference === 'all') return 1;
  switch (preference) {
    case 'low': return tideNorm < 0.3 ? 1 : tideNorm < 0.7 ? 0.8 : 0.6;
    case 'low_mid': return tideNorm <= 0.7 ? 1 : 0.7;
    case 'mid': return tideNorm >= 0.3 && tideNorm <= 0.7 ? 1 : 0.7;
    case 'mid_high': return tideNorm >= 0.3 ? 1 : 0.7;
    case 'high': return tideNorm > 0.7 ? 1 : tideNorm > 0.3 ? 0.8 : 0.6;
    default: return 1;
  }
}

export type RatingInput = {
  /** The rated face, ft: the swell's height at the spot after its direction score. */
  faceFt: number;
  periodS: number;
  windDir: number;
  windSpeedMs: number;
  offshoreDeg: number;
  chopRatio: number | null;
  tideNorm: number | null;
  tidePreference: TidePreference;
  /** A sand beach or jetty break: the closeout ceiling applies. */
  sandBeach: boolean;
};
export type RatingResult = {
  stars: number;
  size: number; closeout: number;
  wind: number; tide: number; chop: number; period: number;
  /** The size credit times the weighted quality, before rounding, the cap and the floor. */
  raw: number;
  cap: number;
};

/** Python's round(): an exact half goes to the even neighbour (round(4.5) is 4), where JavaScript's
 *  Math.round goes up. composite_stars rounds raw x 2 this way. */
export function roundHalfEven(x: number): number {
  const f = Math.floor(x);
  const d = x - f;
  if (d > 0.5) return f + 1;
  if (d < 0.5) return f;
  return f % 2 === 0 ? f : f + 1;
}

/** interpret.composite_stars with its factors as the raters build them (rule_keywords): FLAT (0)
 *  under half a foot, else size credit x the weighted geometric mean of wind, tide, chop and
 *  period, rounded to half stars, capped by the wind and floored at 1. */
export function rate(i: RatingInput): RatingResult {
  const wind = windMultiplier(i.windDir, i.windSpeedMs, i.offshoreDeg, i.chopRatio);
  const tide = tideMultiplier(i.tideNorm, i.tidePreference);
  const chop = chopMultiplier(i.chopRatio);
  const period = periodQuality(i.periodS);
  const cap = windStarCap(i.windDir, i.windSpeedMs, i.offshoreDeg, i.periodS);
  const size = sizeScore(i.faceFt);
  const closeout = i.sandBeach ? closeoutFactor(i.faceFt) : 1;
  const eps = 1e-9;
  const raw = size * closeout
    * Math.max(eps, wind) ** QUALITY_WEIGHTS.wind * Math.max(eps, tide) ** QUALITY_WEIGHTS.tide
    * Math.max(eps, chop) ** QUALITY_WEIGHTS.chop * Math.max(eps, period) ** QUALITY_WEIGHTS.period;
  const stars = i.faceFt < 0.5 ? 0 : Math.max(1, Math.min(5, cap, roundHalfEven(raw * 2) / 2));
  return { stars, size, closeout, wind, tide, chop, period, raw, cap };
}
