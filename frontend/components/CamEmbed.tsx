import Link from 'next/link';
import type { Cam, WorkingCamSpot } from '@/lib/cam-utils';
import { camCredit, camWatchUrl, isCamDown, lastSeenLabel, splitCams } from '@/lib/cam-utils';
import { fmtKm } from '@/lib/buoyDisplay';
import { SectionHeader } from '@/components/SectionHeader';

// A spot's active cams, as links only: no cam is embedded anywhere on
// the site (no player, no still image, no iframe; Lukas, 2026-12-08).
// The first (the main cam) gets a card that links out; the rest follow
// as a short "More cams here" list of links, backups last —
// lib/cam-utils.ts splitCams. Every cam is credited to its owner
// ("Live cam from Playa Bowls") and opens the owner's page in a new tab.
//
// A cam that is down (two or more hard failures since its last ok
// check, migration 037) is never hidden: it says "Offline right now"
// and when it was last seen working, still links to its owner's page,
// and, for the main cam, points to the two nearest spots with a
// working cam. A bot block, rate limit or reset connection never makes a
// cam down.

export function CamSection({
  cams,
  spotName,
  timeZone,
  nearby = [],
}: {
  cams: Cam[];
  /** The spot's shown name: the block's heading is "<Spot> surf cam". */
  spotName: string;
  /** The spot's IANA time zone (lib/spotTime.ts), for "last seen working". */
  timeZone: string;
  /** The nearest spots with a working cam, for a main cam that is offline. */
  nearby?: (WorkingCamSpot & { km: number })[];
}) {
  const { main, more } = splitCams(cams);
  if (!main) return null;
  return (
    <section className="space-y-3">
      <SectionHeader title={`${spotName} surf cam`} />
      {isCamDown(main) ? (
        <OfflineCamCard cam={main} timeZone={timeZone} nearby={nearby} />
      ) : (
        <CamLinkCard cam={main} />
      )}
      {more.length > 0 && <MoreCams cams={more} timeZone={timeZone} />}
    </section>
  );
}

function OfflineCamCard({
  cam,
  timeZone,
  nearby,
}: {
  cam: Cam;
  timeZone: string;
  nearby: (WorkingCamSpot & { km: number })[];
}) {
  return (
    <div
      className="flex items-stretch min-h-[72px] rounded-[4px] border border-rule bg-white overflow-hidden"
      data-cam-offline
    >
      <div className="relative w-32 sm:w-44 shrink-0 bg-ink-800 flex items-center justify-center">
        <CameraIcon size={28} className="text-text-muted" />
      </div>
      <div className="flex-1 min-w-0 px-3.5 py-3 flex flex-col justify-center gap-1">
        <div className="font-bold text-text-primary truncate">📹 {cam.cam_name}</div>
        <div className="text-sm">
          <span className="font-bold text-text-primary">Offline right now</span>
          <span className="text-text-secondary"> · {lastSeenLabel(cam, timeZone)}</span>
        </div>
        <a
          href={camWatchUrl(cam) ?? '#'}
          target="_blank"
          rel="noopener noreferrer"
          className="tap-44 self-start text-xs font-bold text-link hover:underline"
        >
          {camCredit(cam)}
        </a>
        {nearby.length > 0 && (
          <div className="text-xs text-text-secondary" data-cam-nearby>
            Working cams nearby:{' '}
            {nearby.map((s, i) => (
              <span key={s.slug}>
                {i > 0 && ' · '}
                <Link href={`/spot/${s.slug}`} className="tap-44 font-bold text-link hover:underline">
                  {s.name}
                </Link>{' '}
                ({fmtKm(s.km)})
              </span>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

function MoreCams({ cams, timeZone }: { cams: Cam[]; timeZone: string }) {
  return (
    <div data-more-cams>
      <SectionHeader title="More cams here" />
      <ul className="rounded-[4px] border border-rule bg-white divide-y divide-rule">
        {cams.map((c) => (
          <li key={c.id}>
            <a
              href={camWatchUrl(c) ?? '#'}
              target="_blank"
              rel="noopener noreferrer"
              className="flex flex-col justify-center min-h-[44px] px-3.5 py-2 group"
            >
              <span className="text-sm font-bold text-link group-hover:underline">
                {camCredit(c)}
              </span>
              <span className="text-xs text-text-secondary truncate">{c.cam_name}</span>
              {isCamDown(c) && (
                <span className="text-xs text-text-secondary">
                  <span className="font-bold text-text-primary">Offline right now</span>
                  {' · '}
                  {lastSeenLabel(c, timeZone)}
                </span>
              )}
            </a>
          </li>
        ))}
      </ul>
    </div>
  );
}

function CamLinkCard({ cam }: { cam: Cam }) {
  return (
    <a
      href={camWatchUrl(cam) ?? '#'}
      target="_blank"
      rel="noopener noreferrer"
      className="flex items-stretch min-h-[72px] rounded-[4px] border border-rule bg-white hover:border-cyan-500 transition overflow-hidden group"
    >
      <div className="relative w-32 sm:w-44 shrink-0 bg-ink-800 flex items-center justify-center">
        <CameraIcon size={28} className="text-text-muted" />
      </div>
      <div className="flex-1 min-w-0 px-3.5 py-3 flex flex-col justify-center gap-1">
        <div className="font-bold text-text-primary truncate">📹 {cam.cam_name}</div>
        <span className="text-xs font-bold text-link group-hover:underline">
          {camCredit(cam)}
        </span>
      </div>
    </a>
  );
}

function CameraIcon({
  className = '',
  size = 13,
}: {
  className?: string;
  size?: number;
}) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
      aria-hidden
    >
      <path d="M23 7l-7 5 7 5V7z" />
      <rect x="1" y="5" width="15" height="14" rx="2" ry="2" />
    </svg>
  );
}
