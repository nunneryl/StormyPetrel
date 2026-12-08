import type { Cam } from '@/lib/cam-utils';
import {
  camCredit,
  camDarkness,
  camThumbnail,
  camWatchUrl,
  isCamLive,
  isImageCam,
  providerLabel,
  splitCams,
  youtubeChannelUrl,
} from '@/lib/cam-utils';
import { SectionHeader } from '@/components/SectionHeader';

// Renders a spot's active cams. The first (the main cam) gets the big
// card: a 16:9 player when the owner allows embedding (an <img> for a
// still-image cam), otherwise a banner card that links out. The rest
// follow as a short "More cams here" list of links, backups last —
// lib/cam-utils.ts splitCams. Every cam is credited to its owner
// ("Live cam from Playa Bowls") and links to the owner's page in a
// new tab.
//
// Server component. Computes the dark-hours hint at request time so
// the visitor sees fresh "sunrise at …" copy without a hydration shim.

export function CamSection({
  cams,
  lat,
  lng,
  timeZone,
}: {
  cams: Cam[];
  lat: number | null;
  lng: number | null;
  /** The spot's IANA time zone (lib/spotTime.ts), for the sunrise time. */
  timeZone: string;
}) {
  const { main, more } = splitCams(cams);
  if (!main) return null;
  return (
    <section className="space-y-3">
      {main.display_mode === 'embed' ? (
        <CamEmbedCard cam={main} lat={lat} lng={lng} timeZone={timeZone} />
      ) : (
        <CamLinkCard cam={main} />
      )}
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

function CamEmbedCard({
  cam,
  lat,
  lng,
  timeZone,
}: {
  cam: Cam;
  lat: number | null;
  lng: number | null;
  timeZone: string;
}) {
  // YouTube cams stay status='active' even when the channel isn't
  // broadcasting; isCamLive() reads resolved_video_id for those, and
  // status + embed_url for everyone else.
  const live = isCamLive(cam);
  const channelUrl = youtubeChannelUrl(cam);
  const { isDark, sunriseLabel } = camDarkness(lat, lng, timeZone);
  return (
    <div className="rounded-[4px] overflow-hidden border border-rule bg-black">
      {live && isImageCam(cam) ? (
        // A coast camera's latest still: an image, not a player.
        // eslint-disable-next-line @next/next/no-img-element
        <img
          src={cam.embed_url ?? undefined}
          alt={cam.cam_name}
          className="block w-full aspect-video object-cover"
          loading="lazy"
        />
      ) : live ? (
        <div className="relative w-full" style={{ paddingTop: '56.25%' }}>
          <iframe
            src={cam.embed_url ?? undefined}
            title={cam.cam_name}
            allow="autoplay; encrypted-media; picture-in-picture; fullscreen"
            allowFullScreen
            frameBorder={0}
            className="absolute inset-0 w-full h-full"
          />
        </div>
      ) : (
        <OfflinePane
          providerName={providerLabel(cam.provider)}
          // For YouTube cams we know the channel URL — surface it so
          // the visitor can check upstream themselves. Falls through
          // to the generic "isn't broadcasting" message otherwise.
          channelUrl={channelUrl}
        />
      )}
      <footer className="flex items-center justify-between gap-3 px-3.5 py-2.5 text-sm bg-white">
        <div className="flex items-center gap-3 min-w-0 flex-wrap">
          {/* The cam's name, then the owner's credit, which links to
              the owner's page. */}
          <span className="font-bold text-text-primary truncate min-w-0">
            📹 {cam.cam_name}
          </span>
          {cam.attribution_url ? (
            <a
              href={cam.attribution_url}
              target="_blank"
              rel="noopener noreferrer"
              className="tap-44 text-xs font-bold text-link hover:underline whitespace-nowrap"
            >
              {camCredit(cam)}
            </a>
          ) : (
            <span className="text-xs text-text-secondary whitespace-nowrap">{camCredit(cam)}</span>
          )}
        </div>
        {isDark && sunriseLabel && (
          <span className="text-[11px] text-text-muted whitespace-nowrap">
            ☾ may be dark — sunrise at {sunriseLabel}
          </span>
        )}
      </footer>
    </div>
  );
}

function CamLinkCard({ cam }: { cam: Cam }) {
  const watchUrl = camWatchUrl(cam);
  const thumb = camThumbnail(cam);
  return (
    <a
      href={watchUrl ?? '#'}
      target="_blank"
      rel="noopener noreferrer"
      className="flex items-stretch min-h-[72px] rounded-[4px] border border-rule bg-white hover:border-cyan-500 transition overflow-hidden group"
    >
      <div className="relative w-32 sm:w-44 shrink-0 bg-ink-800 flex items-center justify-center">
        {thumb ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img
            src={thumb}
            alt={cam.cam_name}
            className="absolute inset-0 w-full h-full object-cover"
            loading="lazy"
          />
        ) : (
          <CameraIcon size={28} className="text-text-muted" />
        )}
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

function OfflinePane({
  providerName,
  channelUrl,
}: {
  providerName: string;
  channelUrl: string | null;
}) {
  return (
    <div className="relative w-full bg-ink-900" style={{ paddingTop: '56.25%' }}>
      <div className="absolute inset-0 flex flex-col items-center justify-center text-center px-4">
        <OfflineIcon className="text-text-muted mb-2" />
        <div className="text-sm font-bold text-text-secondary">
          Stream offline right now
        </div>
        <div className="text-xs text-text-muted">
          {providerName} isn&rsquo;t broadcasting at the moment.
        </div>
        {channelUrl && (
          <a
            href={channelUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="mt-2 inline-block text-xs font-bold text-link hover:underline"
          >
            Check the {providerName} channel
          </a>
        )}
      </div>
    </div>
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

function OfflineIcon({ className = '' }: { className?: string }) {
  return (
    <svg
      width="32"
      height="32"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.5"
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
      aria-hidden
    >
      <path d="M23 7l-7 5 7 5V7z" />
      <rect x="1" y="5" width="15" height="14" rx="2" ry="2" />
      <line x1="2" y1="2" x2="22" y2="22" />
    </svg>
  );
}
