/**
 * THE GLOSSARY (/learn/glossary): every term the site shows, in plain words, each with where it
 * appears and where to read more.
 *
 * HELD TO THE SITE. Every number in a definition is read from the constant the site itself uses
 * (the buoy box's limits, the height ladder, the rating rules, the surf report's size words, the
 * hazard types), so a definition cannot drift from the page. The few written as words (the wind
 * classes, the Conditions bands, the rating words) are checked against the functions that draw
 * them in lib/glossary.test.mts. Every "where" link points at an id the spot page carries
 * (SPOT_ANCHORS, held to the page source by the same test). The surf report card's size words are written out
 * (SIZE_WORDS) and held to the card's by the test.
 *
 * Import-free apart from the site's own pure helpers, so the test runs on bare Node.
 */
import { BUOY_DISPLAY_LIMIT_KM, BUOY_STALE_HOURS } from './buoyDisplay.ts';
import { CLAIMED_FORECAST_LABEL } from './forecastClaim.ts';
import { HEIGHT_STEPS_FT, msToMph } from './formatting.ts';
import { HEIGHT_BASIS_LABEL } from './heightBasis.ts';
import { MODEL_RUN_STALE_H } from './modelRunAge.ts';
import {
  DIRECTION_FLOOR, OUTSIDE_FAR_DEG, OUTSIDE_FAR_GAIN, OUTSIDE_NEAR_DEG, OUTSIDE_NEAR_GAIN,
  halfAngleGain,
} from './ratingRules.ts';

/** The spot every "On a spot page" link opens: a beach break with a cam, a verified tide
 *  preference and a buoy within range. */
export const EXAMPLE_SPOT = 'manasquan-inlet';

/** The ids on the spot page (app/spot/[slug]/page.tsx) the glossary links to. */
export const SPOT_ANCHORS = {
  rating: 'rating',
  conditions: 'conditions',
  swell: 'swell-breakdown',
  spotInfo: 'spot-info',
  optimal: 'optimal-conditions',
  buoy: 'nearest-buoy',
  forecast: 'forecast',
} as const;

export type GlossaryLink = { label: string; href: string };
export type GlossaryTerm = {
  /** The anchor: /learn/glossary#<id>. */
  id: string;
  term: string;
  text: string;
  where?: GlossaryLink;
  more?: GlossaryLink;
};
export type GlossaryGroup = { id: string; title: string; terms: GlossaryTerm[] };

const onSpot = (anchor: string): GlossaryLink => ({
  label: 'See it on a spot page',
  href: `/spot/${EXAMPLE_SPOT}#${anchor}`,
});
const pct = (x: number) => `${Math.round(x * 100)}%`;
const mph = (ms: number) => `${Math.round(msToMph(ms) as number)} mph`;

/** "under 1, 1-2, 2-3, ... 25-30, then 5 ft steps": the tile's ladder, from HEIGHT_STEPS_FT. */
export function ladderWords(): string {
  const s = HEIGHT_STEPS_FT;
  const steps = s.slice(0, -1).map((v, i) => `${v}-${s[i + 1]}`);
  return `under ${s[0]}, ${steps.join(', ')}, then 5 ft steps`;
}

/** The surf report card's body-height words and their feet, in its order. Written out here, not
 *  imported: only validation and report-collection code may import the report modules
 *  (pipeline/tests/test_reports_never_feed_forecasts.py). lib/glossary.test.mts, which may, holds
 *  this list to the card's own labels and feet. */
export const SIZE_WORDS: readonly (readonly [string, string])[] = [
  ['Ankle', 'under 1 ft'], ['Knee', '1–2 ft'], ['Thigh', '2–2.5 ft'], ['Waist', '2.5–3.5 ft'],
  ['Chest', '3.5–4.5 ft'], ['Shoulder', '4.5–5.5 ft'], ['Head high', '5.5–6.5 ft'],
  ['Overhead', '6.5–8 ft'], ['Well overhead', '8–10 ft'], ['Double overhead', '10–13 ft'],
  ['Triple overhead +', '13 ft +'],
];

/** "Ankle (under 1 ft), Knee (1–2 ft), ...". */
export function sizeWords(): string {
  return SIZE_WORDS.map(([w, ft]) => `${w} (${ft})`).join(', ');
}

export const GLOSSARY: GlossaryGroup[] = [
  {
    id: 'how-big',
    title: 'How big',
    terms: [
      {
        id: 'surf-height',
        term: 'Surf height',
        text:
          'Our estimate of how big the waves are as they break at the spot, measured up the front of ' +
          'the wave, in feet. We take the wave height from the nearshore model at a point just off ' +
          'the spot, carry it in to where it breaks (a wave breaks when it is about 0.78 of the water ' +
          'depth) at the swell\'s period, then scale it down so it describes most of the bigger ' +
          'waves, not the biggest sets. Every spot uses the same formula.',
        where: onSpot(SPOT_ANCHORS.conditions),
        more: { label: 'The full method', href: '/blog/methodology' },
      },
      {
        id: 'height-range',
        term: 'Height range (4-5 ft)',
        text:
          `The surf height on a fixed ladder of steps: ${ladderWords()}. A height right on a line ` +
          'goes to the step above, so 4.0 ft reads 4-5.',
        where: onSpot(SPOT_ANCHORS.conditions),
      },
      {
        id: 'surf-ft',
        term: 'Surf (ft)',
        text:
          'The same surf height as one number for each hour, in the forecast table and the 48-hour ' +
          'chart, before it goes on the ladder.',
        where: onSpot(SPOT_ANCHORS.forecast),
      },
      {
        id: 'model-estimate',
        term: HEIGHT_BASIS_LABEL.model,
        text:
          'The label beside every surf height. The number comes from wave models and the formula ' +
          'above, not from anyone measuring the waves at the spot.',
        where: onSpot(SPOT_ANCHORS.conditions),
        more: { label: 'Surf height vs buoy height', href: '/learn/surf-height-vs-buoy-height' },
      },
      {
        id: 'size-words',
        term: 'Ankle to triple overhead',
        text:
          'The body-height words on the "How big were most waves?" card, for a surfer about 6 ft ' +
          `tall: ${sizeWords()}. Your answer is how we check our forecast; it never changes a rating.`,
        where: onSpot(SPOT_ANCHORS.conditions),
      },
    ],
  },
  {
    id: 'swell-and-period',
    title: 'Swell',
    terms: [
      {
        id: 'swell',
        term: 'Swell',
        text:
          'Waves made by wind far out at sea that have travelled to the coast. The Swell tile shows ' +
          'the main one now: the direction it comes from and its period.',
        where: onSpot(SPOT_ANCHORS.conditions),
      },
      {
        id: 'period',
        term: 'Period',
        text:
          'The seconds between one wave and the next. A longer period means the swell came from ' +
          'farther away, carries more energy and breaks bigger for the same height offshore. Under ' +
          '8 seconds is mostly local wind chop; 13 seconds and up is a solid groundswell.',
        where: onSpot(SPOT_ANCHORS.conditions),
        more: { label: 'Understanding swell period', href: '/learn/swell-period' },
      },
      {
        id: 'swell-direction',
        term: 'Swell direction',
        text:
          'Where the swell comes from, as a compass point and in degrees clockwise from north: 90° ' +
          'is east, 180° is south, 270° is west.',
        where: onSpot(SPOT_ANCHORS.conditions),
        more: { label: 'Why swell direction matters', href: '/learn/swell-direction' },
      },
      {
        id: 'swell-breakdown',
        term: 'Swell breakdown',
        text:
          'Every swell in the water this hour, biggest first: the primary, secondary and tertiary ' +
          'swell and the wind sea, each with its height, period and direction. The heights come from ' +
          'the global wave model, out at sea, not at the beach. The percentage is each one\'s share of ' +
          'the wave height at the spot.',
        where: onSpot(SPOT_ANCHORS.swell),
      },
      {
        id: 'wind-sea',
        term: 'Wind sea',
        text:
          'Short-period waves raised by the wind close to the coast: the chop. It reads "Wind sea ' +
          '(the surf)" when it outweighs the swell and is what is actually breaking; then the period ' +
          'and direction on the Swell tile are its.',
        where: onSpot(SPOT_ANCHORS.swell),
      },
      {
        id: 'swell-mix',
        term: '% wind sea',
        text:
          'Under the Conditions tile: how much of the wave height at the spot is wind sea rather than ' +
          'swell. The higher it is, the messier the waves.',
        where: onSpot(SPOT_ANCHORS.conditions),
      },
      {
        id: 'best-swell-direction',
        term: 'Best swell direction',
        text:
          'The direction this spot works best from ("Swell" under Optimal conditions, "Best swell" on ' +
          'the swell card). The rating counts a swell a little less the further it comes from this: ' +
          `about ${pct(halfAngleGain(45, 0))} of its size at 45° off, ${pct(halfAngleGain(90, 0))} at ` +
          `90° off, and never less than ${pct(DIRECTION_FLOOR)}.`,
        where: onSpot(SPOT_ANCHORS.optimal),
        more: { label: 'Why swell direction matters', href: '/learn/swell-direction' },
      },
      {
        id: 'swell-window',
        term: 'Swell window',
        text:
          'The range of directions open ocean can reach the spot from, shaded on the compass ' +
          '("Window ENE–S"). Swell from outside it has to bend around land or islands to get in. ' +
          'Where our height comes from the nearshore model, that model already sees the land. Where ' +
          `it comes from the global model, a swell up to ${OUTSIDE_NEAR_DEG}° outside the window counts ` +
          `${pct(OUTSIDE_NEAR_GAIN)}, ${OUTSIDE_NEAR_DEG}-${OUTSIDE_FAR_DEG}° outside counts ` +
          `${pct(OUTSIDE_FAR_GAIN)}, and beyond that nothing.`,
        where: onSpot(SPOT_ANCHORS.swell),
        more: { label: 'Why swell direction matters', href: '/learn/swell-direction' },
      },
    ],
  },
  {
    id: 'wind-and-surface',
    title: 'Wind',
    terms: [
      {
        id: 'wind',
        term: 'Wind',
        text:
          'Speed in mph and the direction it blows from (the letters). The arrows in the charts and ' +
          'the table point where it blows to. In the lower 48 states the first 48 hours come from ' +
          'HRRR and the rest from NWPS; Hawaii and Puerto Rico use NWPS throughout.',
        where: onSpot(SPOT_ANCHORS.conditions),
        more: { label: 'How wind makes or breaks a session', href: '/learn/wind' },
      },
      {
        id: 'offshore',
        term: 'Offshore, cross-offshore, cross, cross-onshore, onshore',
        text:
          'How the wind lines up with the spot. Offshore blows from the land out to sea and holds the ' +
          'waves up; onshore blows in from the sea and knocks them down. We measure the angle from the ' +
          'spot\'s straight-offshore direction: under 30° is offshore, 30-60° cross-offshore, ' +
          '60-120° cross, 120-150° cross-onshore, 150° and more onshore. The table and chart, short ' +
          'on room, say cross-off and cross-on.',
        where: onSpot(SPOT_ANCHORS.conditions),
        more: { label: 'How wind makes or breaks a session', href: '/learn/wind' },
      },
      {
        id: 'best-wind',
        term: 'Best wind',
        text:
          'The "Wind" row under Optimal conditions: the spot\'s offshore direction, straight from the ' +
          'beach out to sea.',
        where: onSpot(SPOT_ANCHORS.optimal),
      },
      {
        id: 'conditions',
        term: 'Conditions: Clean, Mixed, Choppy, Blown out',
        text:
          'The water\'s surface, from the wind alone. Clean: wind under about ' + mph(2.5) +
          ' from any direction, or blowing offshore. Mixed: cross-shore. Choppy: onshore under about ' +
          mph(6) + '. Blown out: onshore at about ' + mph(6) + ' or more.',
        where: onSpot(SPOT_ANCHORS.conditions),
        more: { label: 'How wind makes or breaks a session', href: '/learn/wind' },
      },
    ],
  },
  {
    id: 'tides',
    title: 'Tide',
    terms: [
      {
        id: 'tide',
        term: 'Tide',
        text:
          'The tide\'s height in feet from NOAA\'s predictions for the nearest tide station, and ' +
          'whether it is rising, falling or slack (barely moving over the next hour). At most ' +
          'stations 0 ft is the average of the lower low tides, so a minus tide is a very low one.',
        where: onSpot(SPOT_ANCHORS.conditions),
        more: { label: 'Tides and surfing', href: '/learn/tides' },
      },
      {
        id: 'tide-times',
        term: 'H and L',
        text: 'High and low tide times, in the forecast table.',
        where: onSpot(SPOT_ANCHORS.forecast),
      },
      {
        id: 'tide-times-only',
        term: 'Tide times only',
        text:
          'A few Mendocino spots are too far from a station that predicts the tide\'s height, so ' +
          'they show high and low times only, with no feet.',
      },
    ],
  },
  {
    id: 'ratings',
    title: 'Rating',
    terms: [
      {
        id: 'rating',
        term: 'Rating (stars)',
        text:
          'Our verdict on the surf for the hour: 1 to 5 stars in half steps, or FLAT. It starts from ' +
          'the size of the waves and goes up or down for the wind, the swell\'s period, chop and, ' +
          'where we know it, the tide; strong or onshore wind caps it. The words: Poor (1-1.5), ' +
          'Poor to fair (2), Fair (2.5-3), Fair to good (3.5), Good (4), Good to epic (4.5), Epic (5).',
        where: onSpot(SPOT_ANCHORS.rating),
        more: { label: 'What the stars mean', href: '/learn/what-the-stars-mean' },
      },
      {
        id: 'flat',
        term: 'FLAT',
        text: 'No surf to speak of: the waves we rate come in under half a foot.',
        where: onSpot(SPOT_ANCHORS.forecast),
      },
      {
        id: 'no-data',
        term: 'No data',
        text:
          'We have no rating for that hour, usually a gap in the model data. It is not the same as ' +
          'flat.',
      },
      {
        id: 'forecast',
        term: `${CLAIMED_FORECAST_LABEL} forecast`,
        text:
          'The day chips show each day\'s best daylight rating (6am to 6pm local) and the surf ' +
          'height at that hour; the chart and table below go hour by hour.',
        where: onSpot(SPOT_ANCHORS.forecast),
      },
      {
        id: 'model-run',
        term: 'Model run',
        text:
          '"Model run 10 h ago" is how old the nearshore wave model run behind the forecast is. A ' +
          `run is usually 8 to 20 hours old by the time it reaches the page; at ${MODEL_RUN_STALE_H} ` +
          'hours or more the page says so.',
        where: onSpot(SPOT_ANCHORS.rating),
      },
    ],
  },
  {
    id: 'spot-facts',
    title: 'Spot facts',
    terms: [
      {
        id: 'break-type',
        term: 'Break',
        text: 'What the waves break over: beach (sand), reef, point, jetty or rivermouth.',
        where: onSpot(SPOT_ANCHORS.spotInfo),
      },
      {
        id: 'unverified',
        term: '(unverified)',
        text:
          'Beside a break type we haven\'t yet checked against a source. It is our best information ' +
          'until we have.',
        where: onSpot(SPOT_ANCHORS.spotInfo),
      },
      {
        id: 'tide-preference',
        term: 'Tide preference',
        text:
          'The tide a spot works best on: Low, Low to mid, Mid, Mid to high, High or All. We show ' +
          'it only where it comes from a source we can point to, and only then does it change the ' +
          'rating. Elsewhere it reads "—" and the tide doesn\'t move the stars.',
        where: onSpot(SPOT_ANCHORS.spotInfo),
        more: { label: 'Tides and surfing', href: '/learn/tides' },
      },
      {
        id: 'crowd',
        term: 'Crowd',
        text: 'How busy the spot tends to get (light, moderate or heavy), where we have it. A rough guide.',
        where: onSpot(SPOT_ANCHORS.spotInfo),
      },
      {
        id: 'nearby-spots',
        term: 'Nearby spots',
        text: 'The closest spots to this one, with their distance, at the end of the spot\'s description.',
      },
      {
        id: 'cam-offline',
        term: 'Offline right now',
        text:
          'Cams are links to the owner\'s page. A cam reads offline when its page failed our daily ' +
          'check twice in a row (gone, or not found); a page that blocks our checker doesn\'t count.',
      },
    ],
  },
  {
    id: 'sources-and-buoys',
    title: 'Sources and buoys',
    terms: [
      {
        id: 'nwps',
        term: 'NWPS',
        text:
          'NOAA\'s Nearshore Wave Prediction System, run by National Weather Service offices for their ' +
          'stretch of coast. It gives the wave height close to shore, where most of our surf heights ' +
          'start, out to about six days.',
        more: { label: 'Accuracy', href: '/accuracy' },
      },
      {
        id: 'wavewatch-iii',
        term: 'WAVEWATCH III',
        text:
          'NOAA\'s global wave model. It gives each swell\'s direction and period, and the height ' +
          'where NWPS doesn\'t reach.',
        more: { label: 'Accuracy', href: '/accuracy' },
      },
      {
        id: 'hrrr',
        term: 'HRRR',
        text:
          'NOAA\'s High-Resolution Rapid Refresh, a 3 km weather model of the lower 48 states. Our wind ' +
          'for the first 48 hours there.',
        more: { label: 'Where our numbers come from', href: '/learn/forecasts' },
      },
      {
        id: 'cdip-mop',
        term: 'CDIP MOP',
        text:
          'Scripps\' detailed wave model of the California coast. We don\'t use it to set our heights; ' +
          'we compare our California heights with it every week to catch a spot whose setup is off.',
        more: { label: 'Where our numbers come from', href: '/learn/forecasts' },
      },
      {
        id: 'nearest-buoy',
        term: 'Nearest buoy',
        text:
          `A NOAA (NDBC) buoy within ${BUOY_DISPLAY_LIMIT_KM} km of the spot, with its distance. We ` +
          `show its latest wave reading from the last ${BUOY_STALE_HOURS} hours; if it has none, a ` +
          'backup buoy\'s, labelled as one. A buoy measures the waves out at sea, before they reach ' +
          'the spot, so its height is not the surf height.',
        where: onSpot(SPOT_ANCHORS.buoy),
        more: { label: 'How to read a buoy report', href: '/learn/buoys' },
      },
      {
        id: 'hs',
        term: 'Hs',
        text:
          'Significant wave height at the buoy: roughly the average of the biggest third of the ' +
          'waves, out at sea and not yet breaking.',
        where: onSpot(SPOT_ANCHORS.buoy),
        more: { label: 'Why it isn\'t the surf height', href: '/learn/surf-height-vs-buoy-height' },
      },
      {
        id: 'tp',
        term: 'Tp',
        text: 'The dominant period at the buoy: the period carrying the most energy.',
        where: onSpot(SPOT_ANCHORS.buoy),
      },
      {
        id: 'dir',
        term: 'Dir',
        text: 'The direction the waves at the dominant period come from.',
        where: onSpot(SPOT_ANCHORS.buoy),
      },
      {
        id: 'water',
        term: 'Water',
        text: 'The sea temperature at the buoy, in °F.',
        where: onSpot(SPOT_ANCHORS.buoy),
      },
      {
        id: 'surf-hazards',
        term: 'Surf hazard warnings',
        text:
          'National Weather Service High Surf Warnings, High Surf Advisories and Rip Current ' +
          'Statements for the stretch of coast, shown on that region\'s page while one is active.',
      },
      {
        id: 'bias',
        term: 'Bias',
        text:
          'On the accuracy page: how far high (+) or low (−) a model\'s wave height runs on average ' +
          'against what the buoys measured.',
        where: { label: 'See it on the accuracy page', href: '/accuracy' },
      },
      {
        id: 'typical-miss',
        term: 'Typical miss',
        text:
          'On the accuracy page: how far off a model\'s wave height usually is, high or low, against ' +
          'the buoys.',
        where: { label: 'See it on the accuracy page', href: '/accuracy' },
      },
    ],
  },
];

export const GLOSSARY_TERMS: GlossaryTerm[] = GLOSSARY.flatMap((g) => g.terms);
