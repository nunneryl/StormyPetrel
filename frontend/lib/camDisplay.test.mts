/**
 * The spot page's cam block after Lukas's cam review (2026-12-08): the main cam first, the rest
 * as a short "More cams here" list of links (backups last, by id), every cam credited to its
 * owner ("Live cam from Playa Bowls"), YouTube always a link-out, still-image cams as <img>.
 *
 *     node --experimental-strip-types frontend/lib/camDisplay.test.mts
 */
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import {
  type Cam,
  camCredit,
  camThumbnail,
  isCamLive,
  isImageCam,
  splitCams,
  youtubeVideoId,
} from './cam-utils.ts';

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

// A YouTube link-out is live while active (no channel to resolve since the review)
check('a YouTube link-out with no resolved video is live while active',
  isCamLive(cam({ provider: 'youtube', display_mode: 'link' })));
check('...and not when offline', !isCamLive(cam({ provider: 'youtube', display_mode: 'link', status: 'offline' })));
check('an embedded YouTube cam still needs its resolved video',
  !isCamLive(cam({ provider: 'youtube', display_mode: 'embed', embed_url: 'https://www.youtube.com/embed/x' })));
check('an embed needs its embed_url', !isCamLive(cam({ display_mode: 'embed' }))
  && isCamLive(cam({ display_mode: 'embed', embed_url: 'https://v.angelcam.com/iframe?v=abc' })));

// Video ids and thumbnails
check('watch?v=', youtubeVideoId('https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=3') === 'dQw4w9WgXcQ');
check('/live/', youtubeVideoId('https://youtube.com/live/dQw4w9WgXcQ?si=x') === 'dQw4w9WgXcQ');
check('youtu.be', youtubeVideoId('https://youtu.be/dQw4w9WgXcQ') === 'dQw4w9WgXcQ');
check('a channel page has none', youtubeVideoId('https://www.youtube.com/@BeachLive/streams') === null);
check('another site has none', youtubeVideoId('https://example.com/watch?v=dQw4w9WgXcQ') === null);
check('a bad URL has none', youtubeVideoId('not a url') === null && youtubeVideoId(null) === null);
check('a YouTube link-out shows its video\'s still',
  camThumbnail(cam({ provider: 'youtube', attribution_url: 'https://www.youtube.com/watch?v=dQw4w9WgXcQ' }))
    === 'https://img.youtube.com/vi/dQw4w9WgXcQ/hqdefault.jpg');
check('...the resolved live video first', camThumbnail(cam({ provider: 'youtube', resolved_video_id: 'AAAAAAAAAAA',
  attribution_url: 'https://www.youtube.com/watch?v=dQw4w9WgXcQ' }))?.includes('/AAAAAAAAAAA/') === true);
check('other cams have no still', camThumbnail(cam({ attribution_url: 'https://www.youtube.com/watch?v=dQw4w9WgXcQ' })) === null);

// Still-image cams
check('a .jpg embed is an image cam', isImageCam(cam({ embed_url: 'https://lishore.org/data/L5BAlatest.jpg' })));
check('...with a query string too', isImageCam(cam({ embed_url: 'https://x.example/c1.snap.JPG?t=1' })));
check('a player is not', !isImageCam(cam({ embed_url: 'https://rtsp.me/embed/y3hKTZ2k/' })));

// The component: main card, then the "More cams here" list
const ui = read('components/CamEmbed.tsx');
check('the main cam is embedded only in embed mode, else a link card',
  /main\.display_mode === 'embed' \? \(\s*<CamEmbedCard cam=\{main\}[\s\S]*?\) : \(\s*<CamLinkCard cam=\{main\} \/>/.test(ui));
check('the rest go to "More cams here" under a SectionHeader',
  ui.includes('{more.length > 0 && <MoreCams cams={more} />}') && ui.includes('<SectionHeader title="More cams here" />'));
const more = ui.slice(ui.indexOf('function MoreCams'), ui.indexOf('function CamEmbedCard'));
check('...each a link in a new tab, at least 44 px tall, credited to its owner',
  more.includes('target="_blank"') && more.includes('rel="noopener noreferrer"')
  && more.includes('min-h-[44px]') && more.includes('{camCredit(c)}'));
check('the embed and link cards credit the owner', (ui.match(/\{camCredit\(cam\)\}/g) ?? []).length === 3);
check('...and no longer say "via"', !ui.includes('— via'));
check('a still-image cam is an <img>, not an iframe', /live && isImageCam\(cam\) \? \([\s\S]*?<img\s+src=\{cam\.embed_url/.test(ui));
check('the embed card\'s credit link has a 44 px tap area', /className="tap-44 text-xs font-bold text-link/.test(ui));
check('/cams credits the owner on its link-outs', read('components/CamsBrowser.tsx').includes('{camCredit(cam)} →'));

if (failed) { console.log(`${failed} failed`); process.exit(1); }
