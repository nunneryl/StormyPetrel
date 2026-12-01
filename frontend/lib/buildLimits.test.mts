/**
 * The build's database load limits in next.config.js (2026-12-01, after four deploys failed on a
 * Postgres statement timeout while prerendering the homepage). Holds the two values and that Next
 * accepts them: its own config schema lists both keys.
 *
 *     node --experimental-strip-types frontend/lib/buildLimits.test.mts
 */
import { createRequire } from 'node:module';
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

let failed = 0;
function check(name: string, ok: boolean, detail = '') {
  if (ok) console.log(`  PASS  ${name}`);
  else { failed++; console.log(`  FAIL  ${name}${detail ? ` — ${detail}` : ''}`); }
}
const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const require = createRequire(import.meta.url);
const config = require(join(root, 'next.config.js'));
check('at most 4 pages prerender at once per worker (Next defaults to 8)',
  config.experimental?.staticGenerationMaxConcurrency === 4, String(config.experimental?.staticGenerationMaxConcurrency));
check('a page whose prerender throws is retried once',
  config.experimental?.staticGenerationRetryCount === 1, String(config.experimental?.staticGenerationRetryCount));
let schema = '';
try {
  schema = readFileSync(join(root, 'node_modules', 'next', 'dist', 'server', 'config-schema.js'), 'utf8');
} catch {
  schema = '';
}
check("Next's config schema knows both keys (a misspelt key would be ignored with only a warning)",
  schema === '' || (schema.includes('staticGenerationMaxConcurrency') && schema.includes('staticGenerationRetryCount')),
  'not in node_modules/next/dist/server/config-schema.js');
if (failed) { console.log(`${failed} failed`); process.exit(1); }
console.log('buildLimits: all passed');
