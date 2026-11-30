/**
 * lib/ratingRules.ts against the hand-written cases the pipeline's own functions also pass
 * (pipeline/tests/test_rating_rules_cases.py): the Learn calculators and the ratings use the
 * same direction score and the same wind star cap.
 *
 *     node --experimental-strip-types frontend/lib/ratingRules.test.mts
 */
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import {
  directionalGain, KT_TO_MS, ktToMph, windStarCap, WIND_CAP_BLOWN_OUT, WIND_CAP_BLOWN_OUT_MS,
  WIND_CAP_CROSS, WIND_CAP_ONSHORE,
} from './ratingRules.ts';

const HERE = dirname(fileURLToPath(import.meta.url));
let failures = 0;
function check(name: string, cond: boolean, detail = ''): void {
  if (cond) console.log(`  PASS  ${name}`);
  else { failures += 1; console.log(`  FAIL  ${name}${detail ? `  — ${detail}` : ''}`); }
}

const cases = JSON.parse(readFileSync(join(HERE, 'ratingRules.cases.json'), 'utf8'));
for (const c of cases.direction) {
  const r = directionalGain({ dp: c.dp, arcs: c.arcs, optimalDeg: c.optimal, facingDeg: c.facing });
  check(`direction: ${c.name}`, Math.abs(r.gain - c.gain) <= 5e-4 && r.where === c.where,
    `got ${r.gain.toFixed(4)} ${r.where}, want ${c.gain} ${c.where}`);
}
for (const c of cases.wind_cap) {
  const cap = windStarCap(c.wind_dir, c.kt * KT_TO_MS, c.offshore, c.period);
  check(`wind cap: ${c.name}`, cap === c.cap, `got ${cap}, want ${c.cap}`);
}

// The constants by value, as pipeline/tests/test_rating_rules_cases.py names them on its side.
check('KT_TO_MS', KT_TO_MS === 0.514444);
check('onshore ladder', JSON.stringify(WIND_CAP_ONSHORE) === '[[13,3],[15,2],[20,1.5]]');
check('cross-shore ladder', JSON.stringify(WIND_CAP_CROSS) === '[[13,3],[15,2.5],[20,1.5]]');
check('blown out at 6 m/s, 2.5', WIND_CAP_BLOWN_OUT_MS === 6 && WIND_CAP_BLOWN_OUT === 2.5);
check('knots to mph', ktToMph(10) === 12 && ktToMph(13) === 15 && ktToMph(25) === 29);

if (failures) {
  console.log(`\n${failures} failure(s)`);
  process.exit(1);
}
console.log('\nall ratingRules checks passed');
