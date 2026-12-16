/**
 * lib/glossary.ts against the site: every definition that states a rule is checked against the
 * function that draws it, every link lands on an anchor or a page that exists, and the spot
 * page's links back point at real glossary entries.
 *
 *     node --experimental-strip-types frontend/lib/glossary.test.mts
 */
import { existsSync, readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { BUOY_DISPLAY_LIMIT_KM, BUOY_STALE_HOURS } from './buoyDisplay.ts';
import { HEIGHT_STEPS_FT, fmtHeightRange, msToMph } from './formatting.ts';
import { EXAMPLE_SPOT, GLOSSARY, GLOSSARY_TERMS, SIZE_WORDS, SPOT_ANCHORS, ladderWords } from './glossary.ts';
import { HAZARD_EVENTS } from './hazardsCore.ts';
import { HEIGHT_METHOD_HREF } from './heightBasis.ts';
import { LEARN_ARTICLES } from './learn.ts';
import { MODEL_RUN_STALE_H } from './modelRunAge.ts';
import { classifySurface, classifyWind, ratingState, tierFromStars, windQualityLabel, windQualityLongLabel } from './ratings.ts';
import { fmtTidePreference } from './spotInfo.ts';
import { BUCKET_HINT_FT, SIZE_BUCKETS, SIZE_BUCKET_LABELS } from './surfReport.ts';

const FRONTEND = join(dirname(fileURLToPath(import.meta.url)), '..');
let failures = 0;
function check(name: string, cond: boolean, detail = ''): void {
  if (cond) console.log(`  PASS  ${name}`);
  else { failures += 1; console.log(`  FAIL  ${name}${detail ? `  — ${detail}` : ''}`); }
}
const read = (rel: string) => readFileSync(join(FRONTEND, rel), 'utf8');
const byId = new Map(GLOSSARY_TERMS.map((t) => [t.id, t]));
const text = (id: string) => byId.get(id)?.text ?? '';

// ---- shape ------------------------------------------------------------------------------------
const ids = [...GLOSSARY.map((g) => g.id), ...GLOSSARY_TERMS.map((t) => t.id)];
check('every group and term id is unique', new Set(ids).size === ids.length);
check('every id is a plain anchor', ids.every((i) => /^[a-z0-9-]+$/.test(i)));
check('every term has a definition of a sentence or more', GLOSSARY_TERMS.every((t) => t.text.length > 30));
check('about forty terms', GLOSSARY_TERMS.length >= 35 && GLOSSARY_TERMS.length <= 60, String(GLOSSARY_TERMS.length));

// ---- links out ---------------------------------------------------------------------------------
const roster = JSON.parse(readFileSync(join(FRONTEND, '..', 'pipeline', 'spots_enriched.json'), 'utf8')) as
  { name: string; is_valid_surf_spot?: boolean }[];
const slugs = new Set(roster.filter((r) => r.is_valid_surf_spot !== false)
  .map((r) => r.name.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '')));
check('the example spot is on the roster', slugs.has(EXAMPLE_SPOT));

const spotSources = ['app/spot/[slug]/page.tsx', 'components/OptimalConditions.tsx', 'components/SwellPartitions.tsx']
  .map(read).join('\n');
for (const anchor of Object.values(SPOT_ANCHORS)) {
  check(`the spot page carries id="${anchor}"`, spotSources.includes(`id="${anchor}"`));
}
const routes = new Set(['/learn', '/learn/glossary', '/accuracy', ...LEARN_ARTICLES.map((a) => `/learn/${a.slug}`)]);
for (const t of GLOSSARY_TERMS) {
  for (const l of [t.where, t.more].filter(Boolean) as { href: string }[]) {
    const [path, hash] = l.href.split('#');
    if (path.startsWith('/spot/')) {
      check(`${t.id}: its spot link opens the example spot at a spot-page anchor`,
        path === `/spot/${EXAMPLE_SPOT}` && (Object.values(SPOT_ANCHORS) as string[]).includes(hash ?? ''), l.href);
    } else if (path.startsWith('/blog/')) {
      check(`${t.id}: ${path} is a post`, existsSync(join(FRONTEND, 'content', 'blog', `${path.slice(6)}.md`)));
    } else {
      check(`${t.id}: ${path} is a route`, routes.has(path), path);
    }
  }
}

// ---- links in: the spot page points at real entries --------------------------------------------
const linkedIn = [...spotSources.matchAll(/\/learn\/glossary#([a-z0-9-]+)/g)].map((m) => m[1]);
check('the spot page links into the glossary', linkedIn.length >= 2, String(linkedIn.length));
check('the spot page sends the ratings link to the stars guide', spotSources.includes('ratingsHref="/learn/what-the-stars-mean"'));
for (const a of linkedIn) check(`the spot page's #${a} is a glossary entry`, ids.includes(a));
const [, heightHash] = HEIGHT_METHOD_HREF.split('#');
check('the height note opens the surf height entry', HEIGHT_METHOD_HREF.startsWith('/learn/glossary#') && ids.includes(heightHash));
check('the surf height entry links on to the methodology post', byId.get('surf-height')?.more?.href === '/blog/methodology');
check('the glossary is in the sitemap', read('app/sitemap.ts').includes('/learn/glossary'));
check('the Learn index links the glossary', read('app/learn/page.tsx').includes('href="/learn/glossary"'));

// ---- the definitions say what the site does ---------------------------------------------------
// Height ladder: the words come from HEIGHT_STEPS_FT, and "a height on a line goes up" is fmtHeightRange.
check('the ladder words run the tile\'s steps', ladderWords().startsWith(`under ${HEIGHT_STEPS_FT[0]}, 1-2, 2-3`) && ladderWords().includes('25-30, then 5 ft steps'));
check('4.0 ft reads 4-5, as the glossary says', fmtHeightRange(4.0) === '4-5ft' && text('height-range').includes('4.0 ft reads 4-5'));

// Wind classes: the boundaries in the text are classifyWind's, with the page's words.
const off = 270;
const at = (d: number) => windQualityLongLabel(classifyWind(off + d, off));
const short = (d: number) => windQualityLabel(classifyWind(off + d, off));
check('wind classes: under 30° offshore, 30-60 cross-offshore, 60-120 cross, 120-150 cross-onshore, 150+ onshore',
  at(29) === 'offshore' && at(30) === 'cross-offshore' && at(59) === 'cross-offshore' && at(60) === 'cross'
  && at(119) === 'cross' && at(120) === 'cross-onshore' && at(149) === 'cross-onshore' && at(150) === 'onshore'
  && text('offshore').includes('under 30° is offshore, 30-60° cross-offshore, 60-120° cross, 120-150° cross-onshore, 150° and more onshore'));
check('...and the table\'s short words', short(45) === 'cross-off' && short(135) === 'cross-on'
  && text('offshore').includes('say cross-off and cross-on'));

// Conditions: classifySurface's bands, in the mph the text gives.
const surf = (d: number, ms: number) => classifySurface(off + d, ms, off);
check('Conditions: light wind is Clean from any direction, under 2.5 m/s',
  surf(180, 2.4) === 'clean' && surf(180, 2.5) !== 'clean' && text('conditions').includes(`under about ${Math.round(msToMph(2.5) as number)} mph`));
check('Conditions: offshore is Clean, cross-shore Mixed',
  surf(60, 5) === 'clean' && surf(61, 5) === 'mixed' && surf(119, 5) === 'mixed');
check('Conditions: onshore Choppy under 6 m/s, Blown out from 6 m/s',
  surf(120, 5.9) === 'choppy' && surf(120, 6) === 'blown'
  && text('conditions').includes(`onshore under about ${Math.round(msToMph(6) as number)} mph`)
  && text('conditions').includes(`onshore at about ${Math.round(msToMph(6) as number)} mph or more`));

// Ratings: the words at each half star are tierFromStars'.
const words: [number, string][] = [[1, 'POOR'], [1.5, 'POOR'], [2, 'POOR TO FAIR'], [2.5, 'FAIR'], [3, 'FAIR'],
  [3.5, 'FAIR TO GOOD'], [4, 'GOOD'], [4.5, 'GOOD TO EPIC'], [5, 'EPIC']];
check('rating words match the site at every half star', words.every(([s, w]) => tierFromStars(s).label === w));
check('the rating entry lists them as the site does',
  text('rating').includes('Poor (1-1.5), Poor to fair (2), Fair (2.5-3), Fair to good (3.5), Good (4), Good to epic (4.5), Epic (5)'));
check('FLAT is the 0 verdict and No data is no rating', ratingState(0) === 'flat' && ratingState(null) === 'none');

// Tide preference: the words the page prints for each key.
const prefs = ['low', 'low_mid', 'mid', 'mid_high', 'high', 'all'].map((k) => fmtTidePreference(k).toLowerCase());
check('tide preference words are the page\'s', prefs.every((p) => text('tide-preference').toLowerCase().includes(p)), prefs.join('|'));

// The surf report card's words, written out in the glossary, are the card's.
check('the size words are the surf report card\'s, in its order',
  JSON.stringify(SIZE_WORDS) === JSON.stringify(SIZE_BUCKETS.map((b) => [SIZE_BUCKET_LABELS[b], BUCKET_HINT_FT[b]])));

// Numbers read from the site's own constants.
check('the buoy limits are the buoy box\'s', text('nearest-buoy').includes(`${BUOY_DISPLAY_LIMIT_KM} km`) && text('nearest-buoy').includes(`${BUOY_STALE_HOURS} hours`));
check('the model-run note is at the site\'s threshold', text('model-run').includes(`${MODEL_RUN_STALE_H} hours or more`));
check('the hazard types are the three the site shows', HAZARD_EVENTS.length === 3
  && ['High Surf Warnings', 'High Surf Advisories', 'Rip Current Statements'].every((h) => text('surf-hazards').includes(h)));
check('the direction rule reads 85% at 45° and 50% at 90°', text('best-swell-direction').includes('about 85%') && text('best-swell-direction').includes('50% at 90°'));

// ---- voice --------------------------------------------------------------------------------------
const all = GLOSSARY_TERMS.map((t) => `${t.term} ${t.text}`).join(' ').toLowerCase();
const banned = ['world-class', 'nestled', 'paradise', 'gem', 'stunning', 'ultimate', 'epic swell', 'unleash',
  'game-chang', 'cutting-edge', 'revolutionary', 'knots', ' kt '];
for (const w of banned) check(`no "${w.trim()}"`, !all.includes(w));
check('no calibration claim (every spot is a model estimate since #432)', !/calibrat/.test(all));

if (failures) {
  console.log(`\n${failures} failure(s)`);
  process.exit(1);
}
console.log('\nall glossary checks passed');
