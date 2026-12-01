/**
 *     node --experimental-strip-types frontend/lib/regionSlug.test.mts
 */
import { regionHref, regionSlug, slugFromSegment } from './regionSlug.ts';

let failed = 0;
function check(name: string, ok: boolean, detail = '') {
  if (ok) console.log(`  PASS  ${name}`);
  else { failed++; console.log(`  FAIL  ${name}${detail ? ` — ${detail}` : ''}`); }
}
check('one word', regionSlug('California') === 'california');
check('two words', regionSlug('New Jersey') === 'new-jersey');
check('extra spaces', regionSlug('  North   Carolina ') === 'north-carolina');
check('href', regionHref('Puerto Rico') === '/region/puerto-rico');
for (const seg of ['new%20jersey', 'New%20Jersey', 'new jersey', 'New Jersey', 'new-jersey', 'new_jersey']) {
  check(`segment ${seg}`, slugFromSegment(seg) === 'new-jersey', String(slugFromSegment(seg)));
}
check('a segment with other characters is not a region', slugFromSegment('new%2Fjersey') === null);
check('a malformed escape is not a region', slugFromSegment('%E0%A4%A') === null);
if (failed) { console.log(`${failed} failed`); process.exit(1); }
console.log('regionSlug: all passed');
