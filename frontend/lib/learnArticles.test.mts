/**
 * The six Learn articles, held to what the site does (docs/learn_audit.md is the audit this
 * guards): read times recounted from the prose, phrases that described a different product kept
 * out, and every spot link pointing at a spot on the roster.
 *
 *     node --experimental-strip-types frontend/lib/learnArticles.test.mts
 */
import { existsSync, readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { LEARN_ARTICLES, getLearnArticle } from './learn.ts';

const FRONTEND = join(dirname(fileURLToPath(import.meta.url)), '..');
let failures = 0;
function check(name: string, cond: boolean, detail = ''): void {
  if (cond) console.log(`  PASS  ${name}`);
  else { failures += 1; console.log(`  FAIL  ${name}${detail ? `  — ${detail}` : ''}`); }
}

const read = (rel: string) => readFileSync(join(FRONTEND, rel), 'utf8');
const roster = JSON.parse(readFileSync(join(FRONTEND, '..', 'pipeline', 'spots_enriched.json'), 'utf8')) as
  { name: string; is_valid_surf_spot?: boolean }[];
const slugs = new Set(roster.filter((r) => r.is_valid_surf_spot !== false)
  .map((r) => r.name.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '')));

/** The article's visible prose: the <article> body without References, tags or entities. */
function prose(src: string): string {
  let a = src.slice(src.indexOf('<article'), src.indexOf('</article>'));
  const refs = a.indexOf('References');
  if (refs >= 0) a = a.slice(0, refs);
  return a
    .replace(/\{\/\*[\s\S]*?\*\/\}/g, '')
    .replace(/<script[\s\S]*?\/>/g, '')
    .replace(/<[^>]*>/g, ' ')
    .replace(/\{' '\}/g, ' ')
    .replace(/&[a-z]+;/g, "'")
    .replace(/[{}]/g, ' ');
}

/** Diagrams: JSX tags of components imported from components/learn. */
function diagrams(src: string): number {
  const names = [...src.matchAll(/import \{ (\w+)[^}]*\} from '@\/components\/learn\//g)].map((m) => m[1]);
  return names.reduce((n, name) => n + (src.match(new RegExp(`<${name}[\\s/>]`, 'g'))?.length ?? 0), 0);
}

const FORBIDDEN: [RegExp, string][] = [
  [/human overlay/i, 'a human step the site does not have'],
  [/nudg/i, 'a forecaster nudging the rating'],
  [/LOTUS/, 'another service\'s model'],
  [/spot&rsquo;s\s+potential|spot's potential|normalized to each/i, 'stars relative to a spot\'s potential'],
  [/upcoming\s+article|future\s+guide/i, 'a promise of an article'],
  [/shorebreak slab/i, 'a break type the site does not use'],
  [/Every 20 minutes/i, 'a buoy reporting interval NDBC does not use'],
  [/older than an hour/i, 'a freshness rule the buoy box does not follow'],
  [/CDIP 067|CDIP 029 \(Mavericks\)/, 'a wrong CDIP station'],
  [/faces about 340/, 'Pipeline\'s facing (315 on the roster)'],
  [/updates every hour out to 18 hours/, 'how this site uses HRRR'],
  [/3\.2\s+stars/, 'decimal stars'],
];

for (const a of LEARN_ARTICLES) {
  const rel = `app/learn/${a.slug}/page.tsx`;
  check(`${a.slug}: page exists`, existsSync(join(FRONTEND, rel)));
  const src = read(rel);
  const words = prose(src).split(/\s+/).filter((w) => /[A-Za-z0-9]/.test(w)).length;
  const want = Math.round(words / 230 + 0.5 * diagrams(src));
  check(`${a.slug}: "${a.readTime}" (${words} words, ${diagrams(src)} diagrams = ${want} min)`,
    a.readTime === `${want} min read`);
  check(`${a.slug}: the header reads the index's read time`, src.includes(`getLearnArticle('${a.slug}')?.readTime`)
    && !/Learn · \d+ min read/.test(src));
  for (const [rx, why] of FORBIDDEN) check(`${a.slug}: no ${why}`, !rx.test(src), src.match(rx)?.[0]);
  const spotLinks = [...src.matchAll(/href="\/spot\/([a-z0-9-]+)"/g)].map((m) => m[1]);
  check(`${a.slug}: links to at least one spot page`, spotLinks.length > 0);
  for (const s of spotLinks) check(`${a.slug}: /spot/${s} is on the roster`, slugs.has(s));
  check(`${a.slug}: title in title case`, a.title.split(' ').filter((w) => w.length > 3)
    .every((w) => /^[A-Z(]/.test(w)), a.title);
}

const forecasts = read('app/learn/forecasts/page.tsx');
check('the forecasts article no longer carries the old star widget', !forecasts.includes('StarRatingDecomposition'));
check('the forecasts and wind articles link to /accuracy',
  forecasts.includes('href="/accuracy"') && read('app/learn/wind/page.tsx').includes('href="/accuracy"'));
check('the buoys article links to /accuracy', read('app/learn/buoys/page.tsx').includes('href="/accuracy"'));
for (const rel of ['components/learn/ForecastPipelineDiagram.tsx', 'lib/learn.ts']) {
  check(`${rel}: no human step`, !/human|forecaster|LOTUS/i.test(read(rel).replace(/no human step/i, '')));
}
check('the skill curve stops at the 5-day forecast', /dayMax = 5;/.test(read('components/learn/ForecastSkillCurve.tsx')));
// The old blog primer is retired: gone from the blog, and its URL a 308 to the spot-page guide.
check('the blog primer is retired', !existsSync(join(FRONTEND, 'content/blog/understanding-forecasts.md')));
check('...and redirects permanently to How to Read a Spot Page',
  /source: '\/blog\/understanding-forecasts', destination: '\/learn\/how-to-read-a-spot-page', permanent: true/
    .test(read('next.config.js')));

// The two start-here pages.
const howTo = read('app/learn/how-to-read-a-spot-page/page.tsx');
const mapSrc = read('components/learn/SpotPageMap.tsx');
const sectionCount = (mapSrc.match(/\{ n: \d+, id: '/g) ?? []).length;
check('the spot-page guide has a section for every block of its map',
  sectionCount === 10 && Array.from({ length: sectionCount }, (_, i) => `<Section n={${i + 1}}>`).every((t) => howTo.includes(t)));
check('the map runs in the phone\'s order: tiles, surf report and swell breakdown before the cam',
  mapSrc.indexOf("'the-tiles'") < mapSrc.indexOf("'the-surf-report'")
  && mapSrc.indexOf("'the-surf-report'") < mapSrc.indexOf("'the-swell-breakdown'")
  && mapSrc.indexOf("'the-swell-breakdown'") < mapSrc.indexOf("'the-cam'"));
const starsPage = read('app/learn/what-the-stars-mean/page.tsx');
check('the stars page reads its numbers from the rating rules, and carries the builder',
  starsPage.includes("from '@/lib/ratingRules'") && starsPage.includes('<RatingBuilder />')
  && starsPage.includes('SIZE_POINTS') && starsPage.includes('WIND_CAP_ONSHORE'));
check('the builder rates with ratingRules.rate', read('components/learn/RatingBuilder.tsx').includes('rate({'));
const index = read('app/learn/page.tsx');
check('the Learn index starts with the two guides, then the glossary, then the topics',
  index.indexOf('LEARN_ARTICLES.slice(0, 2)') < index.indexOf('href="/learn/glossary"')
  && index.indexOf('href="/learn/glossary"') < index.indexOf('LEARN_ARTICLES.slice(2)')
  && LEARN_ARTICLES[0].slug === 'how-to-read-a-spot-page' && LEARN_ARTICLES[1].slug === 'what-the-stars-mean');
check('the spot page links to both guides', read('app/spot/[slug]/page.tsx').includes('href="/learn/how-to-read-a-spot-page"')
  && read('app/spot/[slug]/page.tsx').includes('ratingsHref="/learn/what-the-stars-mean"'));
check('the region page ends on the spot-page guide', read('app/region/[state]/page.tsx').includes('href="/learn/how-to-read-a-spot-page"'));

// Surf height vs buoy height, and the numbers article it pairs with.
const surfPage = read('app/learn/surf-height-vs-buoy-height/page.tsx');
check('the surf height page prints the formula\'s own examples (held to it by test_surf_height_examples.py)',
  surfPage.includes("from '@/lib/surfHeightExamples.json'") && surfPage.includes('<BuoyToBreakDiagram />'));
check('the spot-page guide sends "Why it isn\'t the buoy\'s number" to it',
  howTo.includes('href="/learn/surf-height-vs-buoy-height"'));
check('the numbers article keeps its URL under its new title',
  getLearnArticle('forecasts')?.title === 'Where Our Numbers Come From' && forecasts.includes("getLearnArticle('forecasts')"));
check('the numbers article credits CDIP', forecasts.includes('CDIP_HOMEPAGE'));

// The two short guides, held to the roster and the rating rules.
const tidePage = read('app/learn/best-tide-for-surfing/page.tsx');
const fullRoster = JSON.parse(readFileSync(join(FRONTEND, '..', 'pipeline', 'spots_enriched.json'), 'utf8')) as
  { is_valid_surf_spot?: boolean; tide_preference?: string | null; tide_preference_source?: string | null }[];
const TRUSTED = ['reviewed', 'researched', 'scraped'];
const LABEL: Record<string, string> = { all: 'All tides', low_mid: 'Low to mid', mid: 'Mid', mid_high: 'Mid to high', low: 'Low', high: 'High' };
const counted: Record<string, number> = {};
for (const r of fullRoster) {
  if (r.is_valid_surf_spot === false || !r.tide_preference || !TRUSTED.includes(r.tide_preference_source ?? '')) continue;
  const l = LABEL[r.tide_preference];
  if (l) counted[l] = (counted[l] ?? 0) + 1;
}
const stated = Object.fromEntries([...tidePage.matchAll(/\['([A-Za-z ]+)', (\d+)\]/g)].map((m) => [m[1], Number(m[2])]));
check('the tide table matches the roster\'s verified preferences', JSON.stringify(Object.keys(counted).sort().map((k) => [k, counted[k]]))
  === JSON.stringify(Object.keys(stated).sort().map((k) => [k, stated[k]])), JSON.stringify({ counted, stated }));
check('the tide page reads its rule from the rating rules', tidePage.includes("from '@/lib/ratingRules'") && tidePage.includes('tideMultiplier(')
  && tidePage.includes('QUALITY_WEIGHTS.tide'));
const beginner = read('app/learn/beginner-wave-size/page.tsx');
check('the beginner page reads the size words, the size credit and the rater',
  beginner.includes("SIZE_WORDS } from '@/lib/glossary'") && beginner.includes('SIZE_POINTS') && beginner.includes('rate({'));
check('the spot-page guide is titled for search, at its old URL',
  getLearnArticle('how-to-read-a-spot-page')?.title === 'How to Read a Surf Forecast'
  && read('app/learn/how-to-read-a-spot-page/page.tsx').includes("const TITLE = 'How to Read a Surf Forecast'"));
// The Surfline comparison: dated, sourced, no images, no affiliation, linked from the footer.
const alt = read('app/learn/surfline-alternative/page.tsx');
check('the comparison is dated and lists its sources', /const AS_OF = '\d{1,2} \w+ \d{4}'/.test(alt)
  && alt.includes('apps.apple.com/us/app/surfline-wave-surf-reports') && alt.includes('en.wikipedia.org/wiki/Surfline'));
check('...shows no images or logos', !/<img|<Image|<svg|\.png|\.svg/.test(alt.split('const SOURCES')[1] ?? alt));
check('...says it is not affiliated', alt.includes('not\n          affiliated with Surfline') || /not affiliated with Surfline/.test(alt.replace(/\s+/g, ' ')));
check('...quotes no price', !/\$\d/.test(alt));
check('...is linked from the About page, not the site-wide footer',
  read('app/about/page.tsx').includes('href="/learn/surfline-alternative"')
  && !read('components/SiteFooter.tsx').includes('/learn/surfline-alternative'));
check('...sources the Magicseaweed line to its own app listing', alt.includes('apps.apple.com/us/app/-/id322103952')
  && alt.includes('has joined Surfline and is no longer being supported'));

if (failures) {
  console.log(`\n${failures} failure(s)`);
  process.exit(1);
}
console.log('\nall learnArticles checks passed');
