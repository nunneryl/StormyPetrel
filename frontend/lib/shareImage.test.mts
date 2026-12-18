/**
 * Every page shares with an image: each page that sets its own openGraph lists the site's share
 * image (lib/shareImage.ts), and the spot pages have their own (app/spot/[slug]/opengraph-image).
 *
 *     node --experimental-strip-types frontend/lib/shareImage.test.mts
 */
import { readdirSync, readFileSync, existsSync } from 'node:fs';
import { dirname, join, relative } from 'node:path';
import { fileURLToPath } from 'node:url';
import { SHARE_IMAGES, SHARE_IMAGE_PATH, shareNameSize } from './shareImage.ts';

const FRONTEND = join(dirname(fileURLToPath(import.meta.url)), '..');
const read = (rel: string) => readFileSync(join(FRONTEND, rel), 'utf8');
let failures = 0;
function check(name: string, ok: boolean, detail = '') {
  if (!ok) failures++;
  console.log(`  ${ok ? 'PASS' : 'FAIL'}  ${name}${ok || !detail ? '' : `  — ${detail}`}`);
}

function walk(dir: string): string[] {
  return readdirSync(dir, { withFileTypes: true }).flatMap((d) =>
    d.isDirectory() ? walk(join(dir, d.name)) : d.name.endsWith('.tsx') ? [join(dir, d.name)] : []);
}
const SPOT = 'app/spot/[slug]/page.tsx';
for (const abs of walk(join(FRONTEND, 'app'))) {
  const rel = relative(FRONTEND, abs);
  if (rel === 'app/layout.tsx' || rel === SPOT) continue;
  const src = read(rel);
  const og = (src.match(/openGraph: \{/g) ?? []).length;
  if (!og) continue;
  check(`${rel}: its openGraph lists the share image`, (src.match(/openGraph: \{ images: SHARE_IMAGES,/g) ?? []).length === og);
  const tw = (src.match(/twitter: \{/g) ?? []).length;
  if (tw) check(`${rel}: its twitter lists the share image`, (src.match(/twitter: \{ images: SHARE_TWITTER_IMAGES,/g) ?? []).length === tw);
}
check('the share image is the site\'s branded card', existsSync(join(FRONTEND, 'app/opengraph-image.tsx')) && SHARE_IMAGE_PATH === '/opengraph-image'
  && SHARE_IMAGES[0].width === 1200 && SHARE_IMAGES[0].height === 630);
const spotImg = read('app/spot/[slug]/opengraph-image.tsx');
check('spot pages have their own image with the name and state', spotImg.includes('{name}') && spotImg.includes('{state}') && spotImg.includes('fetchSpotBySlug'));
check('...and no forecast numbers on it (a cached image would be out of date)', !/stars|face_ft|fmtHeight/.test(spotImg));
check('...served to X too', read('app/spot/[slug]/twitter-image.tsx').includes("import SpotShareImage from './opengraph-image'"));
check('the spot page itself lists no default image (its own file takes the place)', !read(SPOT).includes('SHARE_IMAGES'));
check('long names get a smaller font', shareNameSize('Pipe') > shareNameSize('Cowell\'s Beach Children\'s Surfing Area'));

if (failures) {
  console.log(`\n${failures} failure(s)`);
  process.exit(1);
}
console.log('\nall shareImage checks passed');
