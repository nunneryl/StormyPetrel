/**
 * What /my-spots sends the browser for each spot: its current rating, height, height basis and
 * wind, already computed on the server (lib/listSpot.ts toListSpot), keyed by slug. The page is
 * static, so it carries every spot's row and the browser picks the saved ones (lib/mySpots.ts):
 * nothing about which spots a visitor saved ever leaves the browser.
 *
 * A tuple, not an object, to keep about 650 of them small: about 40 bytes each.
 */
import type { HeightBasis } from './heightBasis.ts';
import type { ListSpot } from './listSpot.ts';
import type { WindQuality } from './ratings.ts';
import { msToMph } from './formatting.ts';

export type MySpotRow = [
  stars: number | null,
  faceFt: number | null,
  basis: HeightBasis | null,
  windMph: number | null,
  windDir: number | null,
  windQuality: WindQuality,
];

export function toMySpotRow(s: ListSpot): MySpotRow {
  const ms = msToMph(s.windSpeed);
  const mph = ms === null ? null : Math.round(ms);
  return [s.stars, s.faceFt, s.basis, mph, s.windDir, s.windQuality];
}
