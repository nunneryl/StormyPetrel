/**
 * THE 2026 DESIGN TOKENS (the homepage first; spot and region pages follow in their own PR).
 * tailwind.config.js holds the same colours as classes (sea-*, ground, ink2, link, rule, hazard-*,
 * scale-*); this file holds them as values, for the rating scale's mapping and for
 * lib/design.test.mts, which checks every text/background pairing against the 4.5:1 contrast the
 * UX principles ask for (docs/ux_principles.md).
 *
 * THE RATING SCALE. Six colours, always shown with the rating's word, never colour alone
 * (docs/ux_principles.md, Von Restorff and accessibility):
 *   Poor #DCE5EA, Poor to fair #B4D0DB, Fair #6FB3C6, Good #1E7F96 (white text),
 *   Good to epic #FBE1BD, Epic #F6BE74 (softened 3 Dec 2026 from #F5C27A / #EE9B2F).
 * The site's rating ladder (lib/ratings.ts) has two more words than the scale has colours: FLAT
 * takes Poor's colour and FAIR TO GOOD takes Fair's; each keeps its own word, so nothing reads as
 * something it is not. No rating at all is an outline, never a filled colour.
 *
 * Import-free apart from lib/ratings.ts, so the tests run on bare Node.
 */
import { ratingState, tierFromStars } from './ratings.ts';

export const COLORS = {
  navy: '#0E2C40',
  navyCard: '#123850',
  navySoft: '#B9CCD8',
  ground: '#F3F7F9',
  white: '#FFFFFF',
  text: '#10212C',
  muted: '#51636F',
  link: '#13627A',
  rule: '#D8E2E8',
  hazardBg: '#FDF0DB',
  hazardText: '#6B3D00',
} as const;

export type ScaleKey = 'poor' | 'poorfair' | 'fair' | 'good' | 'goodepic' | 'epic';

export const SCALE: Readonly<Record<ScaleKey, { hex: string; text: string }>> = {
  poor: { hex: '#DCE5EA', text: COLORS.text },
  poorfair: { hex: '#B4D0DB', text: COLORS.text },
  fair: { hex: '#6FB3C6', text: COLORS.text },
  good: { hex: '#1E7F96', text: COLORS.white },
  // Softer warm fills with dark text (3 Dec 2026): still the warmest steps, so they stand out,
  // without large areas of saturated orange.
  goodepic: { hex: '#FBE1BD', text: COLORS.text },
  epic: { hex: '#F6BE74', text: COLORS.text },
};

/** Tailwind classes for each scale step (literal, so Tailwind sees them: lib/ is in its content). */
const CLASSES: Readonly<Record<ScaleKey | 'none', string>> = {
  poor: 'bg-scale-poor text-ink2',
  poorfair: 'bg-scale-poorfair text-ink2',
  fair: 'bg-scale-fair text-ink2',
  good: 'bg-scale-good text-white',
  goodepic: 'bg-scale-goodepic text-ink2',
  epic: 'bg-scale-epic text-ink2',
  none: 'bg-transparent text-current border border-dashed border-current',
};

const KEY_OF: Readonly<Record<string, ScaleKey>> = {
  FLAT: 'poor',
  POOR: 'poor',
  'POOR TO FAIR': 'poorfair',
  FAIR: 'fair',
  'FAIR TO GOOD': 'fair',
  GOOD: 'good',
  'GOOD TO EPIC': 'goodepic',
  EPIC: 'epic',
};

/** The short words for a day chip too narrow for the full one (the phone's "Good+"). */
const SHORT: Readonly<Record<string, string>> = {
  'NO DATA': 'No data',
  FLAT: 'Flat',
  POOR: 'Poor',
  'POOR TO FAIR': 'Poor+',
  FAIR: 'Fair',
  'FAIR TO GOOD': 'Fair+',
  GOOD: 'Good',
  'GOOD TO EPIC': 'Good+',
  EPIC: 'Epic',
};

export type ScaleStep = {
  key: ScaleKey | 'none';
  /** The rating's word, sentence case: "Good to epic", "No data". */
  word: string;
  /** The short word for a narrow chip: "Good+". */
  short: string;
  /** Background and text classes. */
  className: string;
};

/** The scale step for a stars value: its colour classes and its word. */
export function scaleFor(stars: number | null | undefined): ScaleStep {
  const label = tierFromStars(stars).label;
  const word = label.charAt(0) + label.slice(1).toLowerCase();
  if (ratingState(stars) === 'none') return { key: 'none', word, short: SHORT[label], className: CLASSES.none };
  const key = KEY_OF[label];
  return { key, word, short: SHORT[label], className: CLASSES[key] };
}

// ---- wind quality on the 5-day chart --------------------------------------------------------- //

/**
 * The 5-day chart's wind colours: soft, so the wind row sits behind the surf bars, and stepping
 * from dark (offshore) through mid (cross) to light (onshore), so the three read apart by lightness
 * alone for a reader who cannot tell green from red. The arrows are one step darker than the bars
 * so they hold their shape on white. The speed is always written beside them, and the readout
 * names the quality, so colour is never the only cue. lib/design.test.mts pins the order.
 */
export const WIND_SOFT = {
  bar: { offshore: '#4E8166', cross: '#BC9C67', onshore: '#F1B8A9', unknown: '#C9D2D8' },
  arrow: { offshore: '#2B684B', cross: '#A37B41', onshore: '#D58777', unknown: '#8B99A3' },
} as const;

// ---- contrast (WCAG 2) ---------------------------------------------------------------------- //

function channel(c: number): number {
  const s = c / 255;
  return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
}

export function luminance(hex: string): number {
  const n = parseInt(hex.replace('#', ''), 16);
  return 0.2126 * channel((n >> 16) & 255) + 0.7152 * channel((n >> 8) & 255) + 0.0722 * channel(n & 255);
}

/** The contrast ratio of two colours, 1 to 21. */
export function contrast(a: string, b: string): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}
