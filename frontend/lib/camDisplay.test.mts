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
import {
  type Cam, camCounts, camCredit, camWatchUrl, groupByRegion, isCamDown, isCamLiveNow, lastSeenLabel,
  nearestWorkingCamSpots, splitCams, readCams, CAM_SELECT, CAM_SELECT_BEFORE_037,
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
    display_mode: 'link', status: 'active', last_resolved_at: null, last_checked_at: null,
    check_state: null, check_detail: null, fail_streak: 0, failing_since: null, last_ok_at: null, is_down: false,
    ...over,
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

// Down and live now (migration 037): down is the database's is_down (2 hard failures since the
// last ok); live now is a clean ok on the last check. Unknown is neither.
check('down only when is_down', isCamDown(cam({ is_down: true, fail_streak: 2 })) && !isCamDown(cam({ fail_streak: 1 }))
  && !isCamDown(cam({ is_down: null })));
check('a bot block (unknown) is never down, never live now',
  !isCamDown(cam({ check_state: 'unknown', check_detail: '403 cloudflare' }))
  && !isCamLiveNow(cam({ check_state: 'unknown' })));
check('live now: a clean ok', isCamLiveNow(cam({ check_state: 'ok' })) && !isCamLiveNow(cam({ check_state: null }))
  && !isCamLiveNow(cam({ check_state: 'failed', fail_streak: 1 })));
const fleet = [cam({ check_state: 'ok' }), cam({ check_state: 'ok' }), cam({ check_state: 'unknown' }),
  cam({ check_state: 'failed', fail_streak: 2, is_down: true }), cam({})];
const counts = camCounts(fleet);
check('"X cams, Y live now": 5 cams, 2 live now', counts.total === 5 && counts.liveNow === 2);

// "Last seen working", on the spot's clock
check('last seen working, in the spot\'s zone',
  lastSeenLabel(cam({ last_ok_at: '2026-12-08T03:00:00Z' }), 'America/Los_Angeles') === 'Last seen working Dec 7'
  && lastSeenLabel(cam({ last_ok_at: '2026-12-08T03:00:00Z' }), 'America/New_York') === 'Last seen working Dec 7'
  && lastSeenLabel(cam({ last_ok_at: '2026-12-08T06:00:00Z' }), 'America/New_York') === 'Last seen working Dec 8');
check('never seen working: since its first failure',
  lastSeenLabel(cam({ failing_since: '2026-12-09T18:02:00Z' }), 'Pacific/Honolulu') === 'Not seen working since Dec 9');

// The two nearest spots with a working cam (kmBetween, worked by hand: 1 degree of latitude is
// 111.19 km on the pipeline's 6371 km sphere)
const here = { slug: 'here', lat: 30, lng: -81 };
const near = nearestWorkingCamSpots(here, [
  { slug: 'here', name: 'Here', lat: 30, lng: -81 },
  { slug: 'far', name: 'Far', lat: 33, lng: -81 },
  { slug: 'b', name: 'B', lat: 30.5, lng: -81 },
  { slug: 'a', name: 'A', lat: 31, lng: -81 },
]);
check('the two nearest, nearest first, never the spot itself',
  near.map((s) => `${s.slug} ${Math.round(s.km)}`).join(', ') === 'b 56, a 111');
check('a spot with no coordinates gets none', nearestWorkingCamSpots({ slug: 'x', lat: null, lng: null }, near).length === 0);

// /cams: by region (state), regions A–Z, spots A–Z
const g = groupByRegion([
  { st: 'New Jersey', n: 'Sea Girt' }, { st: 'California', n: 'Malibu' }, { st: null, n: 'Lost' },
  { st: 'New Jersey', n: 'Asbury Park' }, { st: 'California', n: 'Del Mar' }],
  (r) => r.st, (r) => r.n);
check('grouped by region A–Z, spots A–Z, no state last',
  g.map((x) => `${x.state}: ${x.rows.map((r) => r.n).join('/')}`).join('; ')
    === 'California: Del Mar/Malibu; New Jersey: Asbury Park/Sea Girt; Other: Lost');

// The link goes to the owner's page
check('the link is the owner\'s page', camWatchUrl(cam({ attribution_url: 'https://owner.example/cam' })) === 'https://owner.example/cam');

// The component: links only
const ui = read('components/CamEmbed.tsx');
check('no player, image or iframe anywhere in the cam block',
  !/<iframe|<img|<video|embed_url|isImageCam|display_mode/.test(ui));
check('the main cam is the link card, or the offline card when it is down',
  /isCamDown\(main\) \? \(\s*<OfflineCamCard cam=\{main\} timeZone=\{timeZone\} nearby=\{nearby\} \/>\s*\) : \(\s*<CamLinkCard cam=\{main\} \/>/.test(ui));
check('the block\'s heading is "<Spot> surf cam"', ui.includes('<SectionHeader title={`${spotName} surf cam`} />'));
const off = ui.slice(ui.indexOf('function OfflineCamCard'), ui.indexOf('function MoreCams'));
check('offline: "Offline right now", last seen working, the owner\'s page in a new tab, two working cams nearby',
  off.includes('Offline right now') && off.includes('{lastSeenLabel(cam, timeZone)}')
  && off.includes('href={camWatchUrl(cam) ?? \'#\'}') && off.includes('target="_blank"') && off.includes('{camCredit(cam)}')
  && off.includes('Working cams nearby:') && off.includes('href={`/spot/${s.slug}`}'));
check('a More cams row that is down says so too',
  /isCamDown\(c\) && \([\s\S]*?Offline right now[\s\S]*?lastSeenLabel\(c, timeZone\)/.test(ui));
check('the rest go to "More cams here" under a SectionHeader',
  ui.includes('{more.length > 0 && <MoreCams cams={more} timeZone={timeZone} />}') && ui.includes('<SectionHeader title="More cams here" />'));
const more = ui.slice(ui.indexOf('function MoreCams'), ui.indexOf('function CamLinkCard'));
check('...each a link in a new tab, at least 44 px tall, credited to its owner',
  more.includes('target="_blank"') && more.includes('rel="noopener noreferrer"')
  && more.includes('min-h-[44px]') && more.includes('{camCredit(c)}'));
const card = ui.slice(ui.indexOf('function CamLinkCard'), ui.indexOf('function CameraIcon'));
check('the main card links out in a new tab, credited to its owner',
  card.includes('target="_blank"') && card.includes('rel="noopener noreferrer"') && card.includes('{camCredit(cam)}'));
check('...and no longer says "via"', !ui.includes('— via'));
const page = read('app/spot/[slug]/page.tsx');
check('the spot page passes the cams, its name, its zone and the working cams nearby',
  page.includes('<CamSection cams={cams} spotName={spot.name} timeZone={timeZone} nearby={camNearby} />'));
check('...reading the working cams only when the main cam is down',
  page.includes('const camNearby = cams[0] && isCamDown(cams[0])') && page.includes('nearestWorkingCamSpots(spot, await fetchWorkingCamSpots(), 2)'));
const browser = read('components/CamsBrowser.tsx');
check('/cams links every cam out, credited to its owner',
  browser.includes('const externalUrl = camWatchUrl(cam);') && browser.includes('{camCredit(cam)} →'));
check('/cams shows "Offline" only for a cam that is down', browser.includes('const down = isCamDown(cam);')
  && browser.includes('{down && (') && !browser.includes('isCamLive('));
check('/cams is grouped by region, one card per spot',
  browser.includes('groupByRegion(out,') && browser.includes('<CamCard key={r.slug} row={r} />'));
const camsPage = read('app/cams/page.tsx');
check('/cams: title and H1 "Live surf cams across the US", then "X cams, Y live now"',
  camsPage.includes("absolute: 'Live Surf Cams Across the US | Stormy Petrel'")
  && /<h1[^>]*>\s*Live surf cams across the US\s*<\/h1>/.test(camsPage)
  && camsPage.includes('{total} cams, {liveNow} live now') && camsPage.includes('const { total, liveNow } = camCounts(cams);'));

// Before migration 037 is run the new columns do not exist: the read falls back to the old ones
// rather than leave every page without its cams.
{
  const asked: string[] = [];
  const missing = await readCams((cols) => {
    asked.push(cols);
    return Promise.resolve(cols.includes('is_down')
      ? { data: null, error: { code: '42703', message: 'column cams.check_state does not exist' } }
      : { data: [{ id: 1 }], error: null });
  });
  check('no 037 yet: asked with the new columns, then the old, and the cams come back',
    asked.length === 2 && asked[0] === CAM_SELECT && asked[1] === CAM_SELECT_BEFORE_037
    && !CAM_SELECT_BEFORE_037.includes('check_state') && CAM_SELECT_BEFORE_037.includes('attribution_url')
    && missing.error === null && missing.data?.length === 1);
  const asked2: string[] = [];
  const other = await readCams((cols) => {
    asked2.push(cols);
    return Promise.resolve({ data: null, error: { code: '57014', message: 'statement timeout' } });
  });
  check('any other error is not retried', asked2.length === 1 && other.error?.code === '57014');
}

if (failed) { console.log(`${failed} failed`); process.exit(1); }
