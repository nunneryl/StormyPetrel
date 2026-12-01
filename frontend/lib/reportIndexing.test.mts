/**
 *     node --experimental-strip-types frontend/lib/reportIndexing.test.mts
 */
import { REPORT_INDEX_DAYS, oldestIndexedReportDate, reportIsIndexed, reportRobots } from './reportIndexing.ts';

let failed = 0;
function check(name: string, ok: boolean, detail = '') {
  if (ok) console.log(`  PASS  ${name}`);
  else { failed++; console.log(`  FAIL  ${name}${detail ? ` — ${detail}` : ''}`); }
}
const NOW = new Date('2026-12-01T18:00:00Z');
check('a week', REPORT_INDEX_DAYS === 7);
check('the oldest indexed date is a week back', oldestIndexedReportDate(NOW) === '2026-11-24', oldestIndexedReportDate(NOW));
check('today is indexed', reportIsIndexed('2026-12-01', NOW));
check('exactly a week old is indexed', reportIsIndexed('2026-11-24', NOW));
check('eight days old is not', !reportIsIndexed('2026-11-23', NOW));
check('across a month and year', oldestIndexedReportDate(new Date('2027-01-03T00:30:00Z')) === '2026-12-27');
check('a recent report sets no robots', reportRobots('2026-11-30', NOW) === undefined);
const r = reportRobots('2026-10-01', NOW);
check('an old report is noindex, follow', !!r && r.index === false && r.follow === true
  && r.googleBot.index === false && r.googleBot.follow === true, JSON.stringify(r));
if (failed) { console.log(`${failed} failed`); process.exit(1); }
console.log('reportIndexing: all passed');
