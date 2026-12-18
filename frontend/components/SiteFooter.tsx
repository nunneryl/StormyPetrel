import Link from 'next/link';
import { BUOY_UPDATES, FORECAST_UPDATES } from '@/lib/updateCadence';
import { CONTACT_EMAIL, mailtoHref } from '@/lib/contact';

/**
 * The footer, in the 2026 design (lib/design.ts): the one-line description and the site's other
 * pages (About, How forecasts work, Forecast accuracy, Blog, Privacy, Terms; Blog and About moved here
 * from the header), then the data sources each forecast is built on, credited and linked, and how
 * often each updates (lib/updateCadence.ts). Every link is 44px tall to tap.
 */
const FOOT_LINKS = [
  { href: '/about', label: 'About' },
  { href: '/blog/methodology', label: 'How forecasts work' },
  { href: '/accuracy', label: 'Forecast accuracy' },
  { href: '/learn/surfline-alternative', label: 'Free Surfline alternative' },
  { href: '/blog', label: 'Blog' },
  { href: '/privacy', label: 'Privacy' },
  { href: '/terms', label: 'Terms' },
];

export function SiteFooter() {
  return (
    <footer className="border-t border-rule bg-ground font-barlow text-[14px] text-ink2-muted">
      <div className="mx-auto max-w-[1280px] px-4 sm:px-6 lg:px-10 py-6 lg:py-8 space-y-4">
        <div className="flex flex-col lg:flex-row lg:items-center gap-x-6 gap-y-1">
          <p className="text-ink2-muted">Free surf forecasts from NOAA wave models, buoys and tides.</p>
          <ul className="flex flex-wrap items-center gap-x-5">
            {FOOT_LINKS.map((l) => (
              <li key={l.href}>
                <Link href={l.href} className="inline-flex items-center min-h-[44px] text-link hover:underline">
                  {l.label}
                </Link>
              </li>
            ))}
            <li>
              <a href={mailtoHref()} className="inline-flex items-center min-h-[44px] text-link hover:underline break-all">
                {CONTACT_EMAIL}
              </a>
            </li>
            <li>
              <a
                href="https://github.com/nunneryl/StormyPetrel"
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1.5 min-h-[44px] text-link hover:underline"
              >
                <GitHubIcon /> GitHub
              </a>
            </li>
          </ul>
        </div>

        <div className="text-[13px] leading-relaxed">
          <div className="font-semibold text-ink2">Data sources</div>
          <ul className="flex flex-wrap gap-x-4 gap-y-1">
            <li>
              <a href="https://polar.ncep.noaa.gov/nwps/" target="_blank" rel="noreferrer" className="text-link hover:underline">
                NWPS
              </a>{' '}
              — nearshore wave model
            </li>
            <li>
              <a href="https://cdip.ucsd.edu/" target="_blank" rel="noreferrer" className="text-link hover:underline">
                CDIP
              </a>{' '}
              — California nearshore waves (Scripps)
            </li>
            <li>
              <a href="https://polar.ncep.noaa.gov/waves/" target="_blank" rel="noreferrer" className="text-link hover:underline">
                WAVEWATCH III
              </a>{' '}
              — spectral swell
            </li>
            <li>
              <a href="https://rapidrefresh.noaa.gov/hrrr/" target="_blank" rel="noreferrer" className="text-link hover:underline">
                HRRR
              </a>{' '}
              — 3 km wind
            </li>
            <li>
              <a href="https://www.ndbc.noaa.gov/" target="_blank" rel="noreferrer" className="text-link hover:underline">
                NDBC
              </a>{' '}
              — realtime buoys
            </li>
            <li>
              <a href="https://tidesandcurrents.noaa.gov/" target="_blank" rel="noreferrer" className="text-link hover:underline">
                CO-OPS
              </a>{' '}
              — tide predictions
            </li>
          </ul>
          <p className="mt-2">
            Forecasts {FORECAST_UPDATES}, buoys {BUOY_UPDATES}
          </p>
        </div>
      </div>
    </footer>
  );
}

function GitHubIcon() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor" aria-hidden>
      <path d="M12 .5C5.65.5.5 5.65.5 12c0 5.08 3.29 9.39 7.86 10.91.58.1.79-.25.79-.55v-1.95c-3.2.7-3.88-1.54-3.88-1.54-.52-1.32-1.27-1.67-1.27-1.67-1.04-.71.08-.7.08-.7 1.15.08 1.76 1.18 1.76 1.18 1.02 1.76 2.69 1.25 3.34.96.1-.74.4-1.25.72-1.54-2.55-.29-5.24-1.27-5.24-5.65 0-1.25.45-2.27 1.18-3.07-.12-.29-.51-1.46.11-3.05 0 0 .96-.31 3.15 1.17a10.96 10.96 0 0 1 5.74 0c2.19-1.48 3.15-1.17 3.15-1.17.62 1.59.23 2.76.11 3.05.74.8 1.18 1.82 1.18 3.07 0 4.39-2.69 5.36-5.25 5.64.41.36.78 1.07.78 2.16v3.2c0 .31.21.66.8.55C20.21 21.39 23.5 17.07 23.5 12 23.5 5.65 18.35.5 12 .5z" />
    </svg>
  );
}
