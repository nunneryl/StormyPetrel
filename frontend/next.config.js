const path = require('path');

/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  // Pin tracing root so Next stops climbing past frontend/ into the
  // home-directory lockfile it discovered upstream.
  outputFileTracingRoot: path.join(__dirname),
  experimental: {
    serverActions: {
      bodySizeLimit: '2mb',
    },
    // BUILD LOAD ON THE DATABASE (2026-12-01). A deploy prerenders about 695 pages, each reading
    // Supabase. Next renders 8 pages at a time per build worker by default, about 3 workers on
    // Vercel's 4 cores: roughly 24 pages and 100+ reads in flight. Four deploys that evening failed
    // when one homepage read hit Postgres's statement timeout (57014) while the forecasts table
    // was busy. Half the pages at a time, and one retry for a page whose prerender throws, so a
    // single transient timeout no longer fails the whole deploy. lib/buildLimits.test.mts.
    staticGenerationMaxConcurrency: 4,
    staticGenerationRetryCount: 1,
  },
  // 308 permanent redirect from the old /blog/about post URL to the
  // standalone /about page so external links + already-indexed
  // search results stay live.
  async redirects() {
    return [
      { source: '/blog/about', destination: '/about', permanent: true },
      // The old forecasts primer, retired for the Learn pages (docs/learn_audit.md).
      { source: '/blog/understanding-forecasts', destination: '/learn/how-to-read-a-spot-page', permanent: true },
      { source: '/spot/trees', destination: '/spot/3-mile', permanent: true },
      { source: '/spot/little-wind-an-sea', destination: '/spot/wind-and-sea', permanent: true },
      { source: '/spot/p-b-boys-club', destination: '/spot/palm-beach', permanent: true },
      { source: '/spot/antonio-s-rincon', destination: '/spot/antonio-s', permanent: true },
      { source: '/spot/sandy-beach-rincon', destination: '/spot/sandy-beach', permanent: true },
      { source: '/spot/pools-rincon', destination: '/spot/pools', permanent: true },
      { source: '/spot/marias-rincon', destination: '/spot/maria-s', permanent: true },
      { source: '/spot/indicators-rincon', destination: '/spot/indicators', permanent: true },
      // Misspelt roster names fixed in place (pipeline/migrations/025).
      { source: '/spot/indiatlantic', destination: '/spot/indialantic', permanent: true },
      { source: '/spot/ventor-pier', destination: '/spot/ventnor-pier', permanent: true },
    ];
  },
};

module.exports = nextConfig;
