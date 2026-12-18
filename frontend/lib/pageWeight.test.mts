/**
 * The page-weight changes of December 2026, held in place: the region page and the first screen of
 * a spot page load no charts library, /cams sends only the cam fields its cards read, and the
 * lists with a rating on every row draw it as one svg.
 *
 *     node --experimental-strip-types frontend/lib/pageWeight.test.mts
 */
import { readdirSync, readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const FRONTEND = join(dirname(fileURLToPath(import.meta.url)), '..');
const read = (rel: string) => readFileSync(join(FRONTEND, rel), 'utf8');
let failures = 0;
function check(name: string, ok: boolean, detail = '') {
  if (!ok) failures++;
  console.log(`  ${ok ? 'PASS' : 'FAIL'}  ${name}${ok || !detail ? '' : `  — ${detail}`}`);
}

// Only the Learn widgets import recharts statically; everything else waits for useNearRecharts.
const staticImporters = readdirSync(join(FRONTEND, 'components'), { recursive: true, withFileTypes: false } as never)
  .map(String).filter((f) => /\.tsx?$/.test(f))
  .filter((f) => /from 'recharts'/.test(read(`components/${f}`)));
check('recharts is imported statically only by the two Learn widgets',
  JSON.stringify(staticImporters.sort()) === JSON.stringify(['learn/BreakerComparison.tsx', 'learn/SpectrumViewer.tsx']),
  staticImporters.join(', '));
for (const chart of ['SwellChart', 'WindChart', 'TideChart']) {
  const src = read(`components/${chart}.tsx`);
  check(`${chart} draws its plot only once recharts has loaded near the screen`,
    src.includes('useNearRecharts(box)') && src.includes('{R && (') && src.includes('ref={box}'));
}
const hook = read('components/useNearRecharts.ts');
check('the hook loads recharts with a dynamic import, once, when the box is near',
  hook.includes("import('recharts')") && hook.includes('IntersectionObserver') && hook.includes('rootMargin: NEAR'));
check('the sparkline is plain SVG', !read('components/Sparkline.tsx').includes("from 'recharts'") && read('components/Sparkline.tsx').includes('sparkPaths('));

const cams = read('app/cams/page.tsx');
check('/cams sends each cam cut down to the card fields', cams.includes('.map(camCardFields)'));
check('the cams list draws one svg per rating', read('components/CamsBrowser.tsx').includes('size="xs" compact'));
check('the region list draws one svg per rating', read('components/RegionList.tsx').includes('size="sm" compact'));

if (failures) {
  console.log(`\n${failures} failure(s)`);
  process.exit(1);
}
console.log('\nall pageWeight checks passed');
