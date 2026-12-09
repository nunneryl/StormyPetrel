/**
 * The spot page's cam block after Lukas's cam review (2026-12-08): links only. No cam is embedded
 * anywhere (no player, no still image, no iframe). The main cam is a card that links out, the rest
 * a short "More cams here" list of links (backups last, by id), every cam credited to its owner
 * ("Live cam from Playa Bowls") and opening in a new tab.
 *
 *     node --experimental-strip-types frontend/lib/camDisplay.test.mts
 */
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { type Cam, camCredit, camWatchUrl, isCamLive, splitCams } from './cam-utils.ts';

let failed = 0;
function check(name: string, ok: boolean, detail = '') {
  if (ok) console.log(`  PASS  ${name}`);
  else { failed++; console.log(`  FAIL  ${name}${detail ? ` — ${detail}` : ''}`); }
}
const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const read = (p: string) => readFileSync(join(root, p), 'utf8');

function cam(over: Partial<Cam>): Cam {
  return {
    id: 1, spot_slug: 's', cam_name: 'Cam', provider: 'webcam', channel_id: null, iframe_url: null,
    resolved_video_id: null, embed_url: null, attribution: null, attribution_url: null,
    display_mode: 'link', status: 'active', last_resolved_at: null, last_checked_at: null, ...over,
  };
}

// The credit
check('credited to the owner', camCredit(cam({ attribution: 'Playa Bowls' })) === 'Live cam from Playa Bowls');
check('...the provider when the owner is missing', camCredit(cam({ provider: 'surfchex', attribution: ' ' })) === 'Live cam from SurfChex');

// Main, then the rest in id order
const three = [cam({ id: 4, cam_name: 'main' }), cam({ id: 5, cam_name: 'more' }), cam({ id: 9, cam_name: 'backup' })];
const split = splitCams(three);
check('the first cam is the main cam', split.main?.cam_name === 'main');
check('...the rest follow in order, backups last', split.more.map((c) => c.cam_name).join(',') === 'more,backup');
check('no cams: no main and nothing more', splitCams([]).main === null && splitCams([]).more.length === 0);

// Live means active, whatever the provider or a stale display_mode says
check('an active YouTube cam with no resolved video is live', isCamLive(cam({ provider: 'youtube' })));
check('...an embed-mode row too (nothing is embedded)', isCamLive(cam({ display_mode: 'embed' })));
check('an offline cam is not', !isCamLive(cam({ status: 'offline' })));

// The link goes to the owner's page
check('the link is the owner\'s page', camWatchUrl(cam({ attribution_url: 'https://owner.example/cam' })) === 'https://owner.example/cam');

// The component: links only
const ui = read('components/CamEmbed.tsx');
check('no player, image or iframe anywhere in the cam block',
  !/<iframe|<img|<video|embed_url|isImageCam|display_mode/.test(ui));
check('the main cam is always the link card', /const \{ main, more \} = splitCams\(cams\);[\s\S]*?<CamLinkCard cam=\{main\} \/>/.test(ui));
check('the rest go to "More cams here" under a SectionHeader',
  ui.includes('{more.length > 0 && <MoreCams cams={more} />}') && ui.includes('<SectionHeader title="More cams here" />'));
const more = ui.slice(ui.indexOf('function MoreCams'), ui.indexOf('function CamLinkCard'));
check('...each a link in a new tab, at least 44 px tall, credited to its owner',
  more.includes('target="_blank"') && more.includes('rel="noopener noreferrer"')
  && more.includes('min-h-[44px]') && more.includes('{camCredit(c)}'));
const card = ui.slice(ui.indexOf('function CamLinkCard'), ui.indexOf('function CameraIcon'));
check('the main card links out in a new tab, credited to its owner',
  card.includes('target="_blank"') && card.includes('rel="noopener noreferrer"') && card.includes('{camCredit(cam)}'));
check('...and no longer says "via"', !ui.includes('— via'));
const page = read('app/spot/[slug]/page.tsx');
check('the spot page passes only the cams', page.includes('<CamSection cams={cams} />'));
const browser = read('components/CamsBrowser.tsx');
check('/cams links every cam out, credited to its owner',
  browser.includes('const externalUrl = camWatchUrl(cam);') && browser.includes('{camCredit(cam)} →'));

if (failed) { console.log(`${failed} failed`); process.exit(1); }
