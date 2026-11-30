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
