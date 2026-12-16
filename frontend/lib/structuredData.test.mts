/**
 * The technical SEO fixes of December 2026, held in place: structured data (the homepage's site
 * and publisher, breadcrumbs on spot, region and Learn pages, complete Learn articles), Learn
 * meta descriptions that fit a search result, report links that follow real reports, the
 * sitemap's lastmod, the map's heading and the analytics tag loading when the page is idle.
 *
 *     node --experimental-strip-types frontend/lib/structuredData.test.mts
 */
import { readdirSync, readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { LEARN_ARTICLES } from './learn.ts';
import { PAGE_UPDATED } from './pageDates.ts';
import { breadcrumbJsonLd, ldJson, siteJsonLd } from './structuredData.ts';

const FRONTEND = join(dirname(fileURLToPath(import.meta.url)), '..');
const read = (rel: string) => readFileSync(join(FRONTEND, rel), 'utf8');
let failures = 0;
function check(name: string, ok: boolean, detail = '') {
  if (!ok) failures++;
  console.log(`  ${ok ? 'PASS' : 'FAIL'}  ${name}${ok || !detail ? '' : `  — ${detail}`}`);
}

// ---- the helpers ----------------------------------------------------------------------------
const BASE = 'https://example.test';
const site = siteJsonLd(BASE) as { '@graph': Record<string, unknown>[] };
const types = site['@graph'].map((n) => n['@type']);
check('the site block is a WebSite and an Organization', types.join() === 'WebSite,Organization');
check('...the WebSite names its publisher by @id',
  (site['@graph'][0].publisher as { '@id': string })['@id'] === site['@graph'][1]['@id']);
check('...the Organization has a logo URL', String(site['@graph'][1].logo).startsWith(`${BASE}/`));
const crumbs = breadcrumbJsonLd([{ name: 'Regions', path: '/regions' }, { name: 'New Jersey', path: '/region/new-jersey' }], BASE) as
  { itemListElement: { position: number; name: string; item: string }[] };
check('a breadcrumb trail starts at Home and numbers from 1',
  crumbs.itemListElement.map((c) => `${c.position}:${c.name}`).join() === '1:Home,2:Regions,3:New Jersey');
check('...with absolute URLs', crumbs.itemListElement.map((c) => c.item).join() ===
  `${BASE}/,${BASE}/regions,${BASE}/region/new-jersey`);
check('ldJson cannot end its <script> early', !ldJson({ a: '</script><b>' }).includes('</script>'));

// ---- where they are used ----------------------------------------------------------------------
check('the homepage prints the site block', read('app/(home)/page.tsx').includes('ldJson(siteJsonLd())'));
const spot = read('app/spot/[slug]/page.tsx');
check('the spot page prints Home › Regions › state › spot',
  spot.includes('<BreadcrumbLd') && spot.includes("{ name: 'Regions', path: '/regions' }") && spot.includes('{ name: spot.name, path: `/spot/${spot.slug}` }'));
const region = read('app/region/[state]/page.tsx');
check('the region page prints Home › Regions › state, inside its header (a first child would take the space-y margin)',
  /<header>\s*<BreadcrumbLd crumbs=\{\[\{ name: 'Regions', path: '\/regions' \}/.test(region));
check('the Learn index and the glossary print breadcrumbs',
  read('app/learn/page.tsx').includes('<BreadcrumbLd') && read('app/learn/glossary/page.tsx').includes('<BreadcrumbLd'));

// ---- the Learn articles -----------------------------------------------------------------------
const ISO = /^\d{4}-\d{2}-\d{2}$/;
for (const a of LEARN_ARTICLES) {
  const src = read(`app/learn/${a.slug}/page.tsx`);
  check(`${a.slug}: Article and breadcrumbs from the shared component`, src.includes(`<LearnJsonLd slug="${a.slug}" description={DESCRIPTION} />`));
  check(`${a.slug}: no second hand-written JSON-LD block`, !src.includes('application/ld+json'));
  check(`${a.slug}: published and updated are dates, in order`,
    ISO.test(a.published) && ISO.test(a.updated) && a.published <= a.updated, `${a.published} ${a.updated}`);
  const m = src.match(/const DESCRIPTION =\s*(['"`])(.*?)\1;/s);
  const len = m ? m[2].replace(/\\'/g, "'").length : -1;
  check(`${a.slug}: meta description fits a search result (50-160 characters)`, len >= 50 && len <= 160, String(len));
}
check('every Learn article directory has an entry', readdirSync(join(FRONTEND, 'app/learn'), { withFileTypes: true })
  .filter((d) => d.isDirectory() && d.name !== 'glossary').every((d) => LEARN_ARTICLES.some((a) => a.slug === d.name)));

// ---- the sitemap --------------------------------------------------------------------------------
const sitemap = read('app/sitemap.ts');
for (const path of ['/about', '/privacy', '/terms', '/learn', '/learn/glossary', '/blog']) {
  const line = sitemap.split('\n').find((l) => l.includes(`url: \`\${SITE_URL}${path}\``)) ?? '';
  check(`sitemap: ${path} carries a real date, not the build time`, line !== '' && !line.includes('lastModified: now'), line.trim());
}
check('sitemap: a Learn article\'s lastmod is its updated date', sitemap.includes('lastModified: day(a.updated)'));
check('sitemap: a post\'s lastmod is its updated date, else its date', sitemap.includes('p.updated ?? p.date'));
check('page dates are dates', Object.values(PAGE_UPDATED).every((d) => ISO.test(d)));

// ---- reports, the map, analytics ------------------------------------------------------------
const report = read('app/reports/[date]/[region]/page.tsx');
check('report links follow the nearest real report, not date ± 1',
  report.includes('fetchAdjacentReportDates(') && !/addDays\(report\.report_date/.test(report));
check('...and a side with no report shows plain text, not a link', report.includes('<span className="text-text-muted">← Previous day</span>'));
check('report titles use the short date', report.includes('${shortDate(report.report_date)} | Stormy Petrel'));
check('the map page has a visually hidden h1', /<h1 className="sr-only">/.test(read('app/map/page.tsx')));
const layout = read('app/layout.tsx');
check('gtag.js loads when the page is idle', /googletagmanager\.com\/gtag\/js[^]*?strategy="lazyOnload"/.test(layout));

if (failures) {
  console.log(`\n${failures} failure(s)`);
  process.exit(1);
}
console.log('\nall structuredData checks passed');
