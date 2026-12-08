import type { Cam } from '@/lib/cam-utils';
import { camCredit, camWatchUrl, splitCams } from '@/lib/cam-utils';
import { SectionHeader } from '@/components/SectionHeader';

// A spot's active cams, as links only: no cam is embedded anywhere on
// the site (no player, no still image, no iframe; Lukas, 2026-12-08).
// The first (the main cam) gets a card that links out; the rest follow
// as a short "More cams here" list of links, backups last —
// lib/cam-utils.ts splitCams. Every cam is credited to its owner
// ("Live cam from Playa Bowls") and opens the owner's page in a new tab.

export function CamSection({ cams }: { cams: Cam[] }) {
  const { main, more } = splitCams(cams);
  if (!main) return null;
  return (
    <section className="space-y-3">
      <CamLinkCard cam={main} />
      {more.length > 0 && <MoreCams cams={more} />}
    </section>
  );
}

function MoreCams({ cams }: { cams: Cam[] }) {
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
