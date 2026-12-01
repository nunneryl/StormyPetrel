/**
 * Pins for keyset paging (lib/keyset.ts) and the reads that use it.
 *
 *     node --experimental-strip-types frontend/lib/keyset.test.mts
 *
 * 1. The filter text keysetAfter() builds, written out literally.
 * 2. That text MEANS "strictly after this row": a small evaluator below parses the PostgREST logic
 *    tree it produces and applies it to in-memory rows, and paging through rows full of ties, three
 *    at a time, returns every row exactly once in order, for ascending, descending-then-ascending
 *    and four-column keys. The evaluator is this file's own reading of PostgREST's syntax, not the
 *    code under test.
 * 3. The wiring: no read pages with .range() (OFFSET) any more, each keyset read's cursor columns
 *    are its ORDER BY columns, and fetchLatestForecastPerSpot selects exactly the LatestForecast
 *    columns plus its cursor's id.
 */
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { keysetAfter, nextCursor, quoteValue, type KeyCol } from './keyset.ts';

let failed = 0;
function check(name: string, ok: boolean, detail = '') {
  if (ok) console.log(`  PASS  ${name}`);
  else { failed++; console.log(`  FAIL  ${name}${detail ? ` — ${detail}` : ''}`); }
}
function throws(f: () => unknown): boolean {
  try { f(); return false; } catch { return true; }
}

// --- 1. the text ------------------------------------------------------------------------------
check('one column', keysetAfter([{ col: 'id', value: 42 }]) === 'id.gt.42');
check('two columns, a timestamp quoted',
  keysetAfter([{ col: 'valid_time', value: '2026-12-01T22:00:00+00:00' }, { col: 'id', value: 9 }])
  === 'valid_time.gt."2026-12-01T22:00:00+00:00",and(valid_time.eq."2026-12-01T22:00:00+00:00",id.gt.9)');
check('descending then ascending',
  keysetAfter([{ col: 'report_date', value: '2026-11-30', desc: true }, { col: 'region', value: 'gulf' }])
  === 'report_date.lt."2026-11-30",and(report_date.eq."2026-11-30",region.gt."gulf")');
check('four columns',
  keysetAfter([{ col: 'a', value: 1 }, { col: 'b', value: 'x' }, { col: 'c', value: 'y' }, { col: 'd', value: 2 }])
  === 'a.gt.1,and(a.eq.1,b.gt."x"),and(a.eq.1,b.eq."x",c.gt."y"),and(a.eq.1,b.eq."x",c.eq."y",d.gt.2)');
check('a quote and a backslash are escaped', quoteValue('a"b\\c') === '"a\\"b\\\\c"');
check('a comma or parenthesis stays inside the quotes', quoteValue('x,(y)') === '"x,(y)"');
check('no columns throws', throws(() => keysetAfter([])));
check('a column name that is not a plain identifier throws', throws(() => keysetAfter([{ col: 'id;drop', value: 1 }])));
check('a non-finite number throws', throws(() => quoteValue(Number.NaN)));

// --- 2. the meaning ---------------------------------------------------------------------------
type Row = Record<string, string | number>;

/** Split a logic-tree list on its top-level commas (not inside quotes or parentheses). */
function splitTop(s: string): string[] {
  const out: string[] = [];
  let depth = 0, quoted = false, cur = '';
  for (let i = 0; i < s.length; i++) {
    const c = s[i];
    if (quoted) {
      cur += c;
      if (c === '\\') { cur += s[++i]; continue; }
      if (c === '"') quoted = false;
      continue;
    }
    if (c === '"') { quoted = true; cur += c; continue; }
    if (c === '(') depth++;
    if (c === ')') depth--;
    if (c === ',' && depth === 0) { out.push(cur); cur = ''; continue; }
    cur += c;
  }
  out.push(cur);
  return out;
}
function unquote(v: string): string | number {
  if (v.startsWith('"')) return v.slice(1, -1).replace(/\\(.)/g, '$1');
  return Number(v);
}
function cmp(a: string | number, b: string | number): number {
  return a < b ? -1 : a > b ? 1 : 0;
}
/** Does *row* satisfy the condition list *expr* joined by *join* (or / and)? */
function evalList(expr: string, row: Row, join: 'or' | 'and'): boolean {
  const parts = splitTop(expr).map((p) => {
    if (p.startsWith('and(')) return evalList(p.slice(4, -1), row, 'and');
    const m = /^([a-z_]+)\.(eq|gt|lt)\.(.*)$/s.exec(p);
    if (!m) throw new Error(`unparsed: ${p}`);
    const c = cmp(row[m[1]], unquote(m[3]));
    return m[2] === 'eq' ? c === 0 : m[2] === 'gt' ? c > 0 : c < 0;
  });
  return join === 'or' ? parts.some(Boolean) : parts.every(Boolean);
}
function sortBy(rows: Row[], cols: { col: string; desc?: boolean }[]): Row[] {
  return [...rows].sort((x, y) => {
    for (const { col, desc } of cols) {
      const c = cmp(x[col], y[col]);
      if (c) return desc ? -c : c;
    }
    return 0;
  });
}
/** Page through *rows* `page` at a time the way the reads do, returning what came back. */
function pageThrough(rows: Row[], cols: { col: string; desc?: boolean }[], page: number): Row[] {
  const ordered = sortBy(rows, cols);
  const got: Row[] = [];
  let after: KeyCol[] | null = null;
  for (let guard = 0; guard < 1000; guard++) {
    const filter = after ? keysetAfter(after) : null;
    const pageRows = ordered.filter((r) => filter === null || evalList(filter, r, 'or')).slice(0, page);
    got.push(...pageRows);
    after = nextCursor(pageRows, cols, page);
    if (!after) return got;
  }
  return []; // never reached a short page: the cursor is not advancing (each check then fails)
}
const key = (r: Row, cols: { col: string }[]) => cols.map(({ col }) => r[col]).join('|');

// Forecast-like rows: 7 hours x 5 spots, ids not in time order, so valid_time ties everywhere.
const hours = ['2026-12-01T21:00:00+00:00', '2026-12-01T22:00:00+00:00', '2026-12-01T23:00:00+00:00',
  '2026-12-02T00:00:00+00:00', '2026-12-02T01:00:00+00:00', '2026-12-02T02:00:00+00:00', '2026-12-02T03:00:00+00:00'];
const forecasts: Row[] = [];
let id = 1000;
for (let s = 0; s < 5; s++) for (const h of hours) forecasts.push({ id: (id += 7) % 97 + s * 100, valid_time: h, spot_id: s });
const fcols = [{ col: 'valid_time' }, { col: 'id' }];
for (const page of [1, 3, 5, 35, 36, 50]) {
  const got = pageThrough(forecasts, fcols, page);
  check(`forecasts, ${page} a page: all 35 rows once, in (valid_time, id) order`,
    got.length === 35 && new Set(got.map((r) => key(r, fcols))).size === 35
    && JSON.stringify(got) === JSON.stringify(sortBy(forecasts, fcols)), String(got.length));
}

// Report-index-like rows: newest day first, regions ascending within a day.
const reports: Row[] = [];
for (const d of ['2026-11-28', '2026-11-29', '2026-11-30', '2026-12-01']) {
  for (const r of ['gulf', 'hawaii', 'mid_atlantic', 'northeast', 'socal']) reports.push({ report_date: d, region: r });
}
const rcols = [{ col: 'report_date', desc: true }, { col: 'region' }];
const rgot = pageThrough(reports, rcols, 3);
check('reports, 3 a page: all 20 once, newest day first, regions in order',
  rgot.length === 20 && JSON.stringify(rgot) === JSON.stringify(sortBy(reports, rcols))
  && rgot[0].report_date === '2026-12-01' && rgot[0].region === 'gulf' && rgot[19].report_date === '2026-11-28');

// Accuracy-like rows on a four-column key.
const acc: Row[] = [];
for (const day of ['2026-11-29', '2026-11-30']) for (const source of ['nwps', 'ww3'])
  for (const region of ['California', 'Florida', 'Hawaii']) for (const lead of [0, 1, 2, 3])
    acc.push({ day, source, region, lead_day: lead });
const acols = [{ col: 'day' }, { col: 'source' }, { col: 'region' }, { col: 'lead_day' }];
for (const page of [1, 4, 7, 48]) {
  const got = pageThrough(acc, acols, page);
  check(`accuracy, ${page} a page: all 48 once, in key order`,
    got.length === 48 && JSON.stringify(got) === JSON.stringify(sortBy(acc, acols)));
}
check('a short page ends the read', nextCursor([{ id: 1 }], [{ col: 'id' }], 2) === null);
check('a full page gives the last row as the cursor',
  JSON.stringify(nextCursor([{ id: 1 }, { id: 5 }], [{ col: 'id' }], 2)) === JSON.stringify([{ col: 'id', value: 5 }]));
check('a null cursor value throws rather than skipping rows', throws(() => nextCursor([{ id: null }], [{ col: 'id' }], 1)));

// --- 3. the wiring ----------------------------------------------------------------------------
const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const read = (p: string) => readFileSync(join(root, p), 'utf8');
const strip = (s: string) => s.replace(/\/\*[\s\S]*?\*\//g, '').replace(/\/\/.*$/gm, '');
for (const f of ['lib/queries.ts', 'lib/reports.ts', 'lib/accuracy.ts', 'lib/cams.ts', 'app/sitemap.ts',
  'app/spot/[slug]/page.tsx', 'app/region/[state]/page.tsx']) {
  check(`${f} pages with no .range() (OFFSET)`, !/\.range\(/.test(strip(read(f))));
}
function body(src: string, fn: string): string {
  const start = src.indexOf(`export async function ${fn}`);
  const end = src.indexOf('\nexport ', start + 1);
  return src.slice(start, end < 0 ? src.length : end);
}
const orders = (b: string) => [...b.matchAll(/\.order\('(\w+)'(?:,\s*\{\s*ascending:\s*(true|false)\s*\})?\)/g)]
  .map((m) => (m[2] === 'false' ? `-${m[1]}` : m[1]));
const cursorCols = (b: string) => [...(/nextCursor\(rows,\s*\[([^\]]*)\]/.exec(b)?.[1] ?? '').matchAll(/col:\s*'(\w+)'(,\s*desc:\s*true)?/g)]
  .map((m) => (m[2] ? `-${m[1]}` : m[1]));
for (const [file, fn] of [['lib/queries.ts', 'fetchLatestForecastPerSpot'], ['lib/queries.ts', 'fetchSparklineData'],
  ['lib/reports.ts', 'fetchReportIndex'], ['lib/accuracy.ts', 'fetchAccuracyRows']] as const) {
  const b = body(read(file), fn);
  const o = orders(b), c = cursorCols(b);
  check(`${fn}: the cursor columns are its ORDER BY columns (${o.join(', ')})`,
    o.length > 0 && JSON.stringify(o) === JSON.stringify(c), `order ${o.join(',')} cursor ${c.join(',')}`);
  check(`${fn}: every page after the first carries the cursor`, /\.or\(keysetAfter\(after\)\)/.test(b));
}
for (const fn of ['fetchAllSpots', 'fetchSpotSearchList']) {
  const b = body(read('lib/queries.ts'), fn);
  check(`${fn}: keyset on id`, b.includes(".order('id', { ascending: true })") && b.includes(".gt('id', afterId)"));
}
const latestSelect = /\.select\(\s*'([^']+)'/.exec(body(read('lib/queries.ts'), 'fetchLatestForecastPerSpot'))?.[1] ?? '';
const selected = latestSelect.split(',').map((c) => c.trim()).sort();
const pick = /export type LatestForecast = Pick<Forecast,([\s\S]*?)>;/.exec(read('lib/types.ts'))?.[1] ?? '';
const picked = [...pick.matchAll(/'(\w+)'/g)].map((m) => m[1]);
check('fetchLatestForecastPerSpot selects exactly the LatestForecast columns and id',
  JSON.stringify(selected) === JSON.stringify([...picked, 'id'].sort()),
  `selected ${selected.join(',')} / type ${picked.join(',')}`);
check('the root layout reads only the search list, not every spot column',
  read('app/layout.tsx').includes('await fetchSpotSearchList()') && !read('app/layout.tsx').includes('fetchAllSpots'));

if (failed) { console.log(`${failed} failed`); process.exit(1); }
console.log('keyset: all passed');
