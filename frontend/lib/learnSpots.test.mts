/**
 * The Learn maps' six presets say what their spot pages say: every value in lib/learn-spots.ts
 * against the spot's row in pipeline/spots_enriched.json (which db_import writes to the spots
 * table the spot pages read).
 *
 *     node --experimental-strip-types frontend/lib/learnSpots.test.mts
 */
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { LEARN_SPOT_PRESETS } from './learn-spots.ts';

const FRONTEND = join(dirname(fileURLToPath(import.meta.url)), '..');
let failures = 0;
function check(name: string, cond: boolean, detail = ''): void {
  if (cond) console.log(`  PASS  ${name}`);
  else { failures += 1; console.log(`  FAIL  ${name}${detail ? `  — ${detail}` : ''}`); }
}

type Row = { name: string; lat: number; lng: number; orientation_deg: number; optimal_swell_dir: number;
  offshore_wind_deg: number; swell_window_arcs: { min: number; max: number; span?: number }[];
  is_valid_surf_spot?: boolean; swell_window_source?: string };
const roster = JSON.parse(readFileSync(join(FRONTEND, '..', 'pipeline', 'spots_enriched.json'), 'utf8')) as Row[];
const slugOf = (name: string) => name.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '');
const bySlug = new Map(roster.filter((r) => r.is_valid_surf_spot !== false).map((r) => [slugOf(r.name), r]));

check('six presets', LEARN_SPOT_PRESETS.length === 6);
// Spots whose stored best direction or window disagrees with surf guides (docs/learn_audit.md, the
// preset check of 2026-11-29) are not taught with until their data is fixed.
const UNDER_REVIEW = ['rincon', 'cape-hatteras-lighthouse'];
check('no preset is a spot whose stored geometry is under review',
  !LEARN_SPOT_PRESETS.some((p) => UNDER_REVIEW.includes(p.slug)));
for (const p of LEARN_SPOT_PRESETS) {
  const r = bySlug.get(p.slug);
  if (!r) { check(`${p.slug} is on the roster`, false); continue; }
  check(`${p.slug}: position within 50 m`, Math.abs(r.lat - p.lat) < 0.0005 && Math.abs(r.lng - p.lng) < 0.0005,
    `${r.lat},${r.lng} vs ${p.lat},${p.lng}`);
  check(`${p.slug}: facing ${r.orientation_deg}`, r.orientation_deg === p.orientationDeg, String(p.orientationDeg));
  check(`${p.slug}: best swell ${r.optimal_swell_dir}`, r.optimal_swell_dir === p.optimalSwellDir, String(p.optimalSwellDir));
  check(`${p.slug}: offshore wind ${r.offshore_wind_deg}`, r.offshore_wind_deg === p.offshoreWindDeg, String(p.offshoreWindDeg));
  // components/learn/SwellDirectionMap scores the swell as the NWPS rater does (no window cut).
  check(`${p.slug}: an NWPS spot`, r.swell_window_source === 'nwps', String(r.swell_window_source));
  check(`${p.slug}: swell window`, JSON.stringify(r.swell_window_arcs) === JSON.stringify(p.windowArcs),
    `${JSON.stringify(r.swell_window_arcs)} vs ${JSON.stringify(p.windowArcs)}`);
}

if (failures) {
  console.log(`\n${failures} failure(s)`);
  process.exit(1);
}
console.log('\nall learnSpots checks passed');
