import type { Metadata, Viewport } from 'next';
import Script from 'next/script';
import './globals.css';
import { siteUrl } from '@/lib/site-url';
import { NOAA_SOURCES, RATED_SPOT_COUNT } from '@/lib/siteDescription';
import { SiteNav } from '@/components/SiteNav';
import { SpotSearchListProvider, type SpotSearchItem } from '@/components/SpotSearchList';
import { SiteFooter } from '@/components/SiteFooter';
import { fetchSpotSearchList } from '@/lib/queries';
import { analyticsEnabled, GA_ID } from '@/lib/analytics';

const SITE_URL = siteUrl();

export const metadata: Metadata = {
  metadataBase: new URL(SITE_URL),
  title: {
    default: 'Stormy Petrel — Free US Surf Forecasts',
    template: '%s · Stormy Petrel',
  },
  description:
    `Free surf forecasts for ${RATED_SPOT_COUNT} US spots. No paywall, no ads. Built on NOAA ${NOAA_SOURCES} data.`,
  applicationName: 'Stormy Petrel',
  keywords: [
    'surf forecast', 'surf report', 'free surf forecast', 'NOAA surf',
    'wave forecast', 'swell forecast', 'tide chart', 'WAVEWATCH III', 'HRRR',
    'US surf spots', 'east coast surf', 'west coast surf', 'hawaii surf',
  ],
  authors: [{ name: 'Stormy Petrel' }],
  category: 'weather',
  openGraph: {
    type: 'website',
    siteName: 'Stormy Petrel',
    title: 'Stormy Petrel — Free US Surf Forecasts',
    description:
      `Free surf forecasts for ${RATED_SPOT_COUNT} US spots. No paywall, no ads. Built on NOAA data.`,
    url: SITE_URL,
    locale: 'en_US',
  },
  twitter: {
    card: 'summary_large_image',
    title: 'Stormy Petrel — Free US Surf Forecasts',
    description:
      `Free surf forecasts for ${RATED_SPOT_COUNT} US spots. No paywall, no ads. Built on NOAA data.`,
  },
  robots: {
    index: true,
    follow: true,
    googleBot: {
      index: true,
      follow: true,
      'max-snippet': -1,
      'max-image-preview': 'large',
    },
  },
};

export const viewport: Viewport = {
  themeColor: '#FFFFFF', // matches the new white nav bar
  width: 'device-width',
  initialScale: 1,
};

export default async function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  // Fetch spot list once for the nav search dropdown. Failure is silent
  // (Vercel preview / build env may not have DB access) — the nav just
  // renders without the search box in that case.
  let searchSpots: SpotSearchItem[] = [];
  try {
    // Three columns, not the whole spots row: this runs once per page (lib/queries.ts).
    const all = await fetchSpotSearchList();
    searchSpots = all.map((s) => ({ slug: s.slug, name: s.name, state: s.state }));
  } catch {
    // ignore — nav handles empty list
  }

  return (
    <html lang="en">
      <body className="min-h-screen bg-ink-950 text-text-primary antialiased flex flex-col">
        {/* The one search list, for the nav's search and the homepage's (components/SpotSearchList). */}
        <SpotSearchListProvider spots={searchSpots}>
          <SiteNav />
          <main className="flex-1">{children}</main>
          <SiteFooter />
        </SpotSearchListProvider>

        {/* Google Analytics (gtag.js), on the production site only (lib/analytics.ts): previews,
            local builds and CI render no tag. afterInteractive defers injection until hydration
            finishes so it never blocks first paint. */}
        {analyticsEnabled() && (
          <>
            <Script
              src={`https://www.googletagmanager.com/gtag/js?id=${GA_ID}`}
              strategy="afterInteractive"
            />
            <Script id="google-analytics" strategy="afterInteractive">
              {`
                window.dataLayer = window.dataLayer || [];
                function gtag(){dataLayer.push(arguments);}
                gtag('js', new Date());
                gtag('config', '${GA_ID}');
              `}
            </Script>
          </>
        )}
      </body>
    </html>
  );
}
