/**
 * JSON-LD the pages share: the site and its publisher (homepage), and breadcrumb trails (spot,
 * region and Learn pages). Pages already carry their own WebPage / Article / DefinedTermSet
 * blocks; these sit beside them as separate scripts. lib/structuredData.test.mts checks them.
 *
 * WHY. The homepage carried no structured data, and WebSite + Organization is what Google reads
 * for the site name and logo it shows in results. A BreadcrumbList lets a result show
 * "Stormy Petrel › New Jersey › Manasquan Inlet" in place of the bare URL.
 */
import { siteUrl } from './site-url.ts';

export const SITE_NAME = 'Stormy Petrel';
/** The square-ish brand mark in /public, served at a fixed URL. */
export const LOGO_PATH = '/logo.png';

export type Crumb = { name: string; path: string };

/** WebSite and Organization, linked by @id, for the homepage. */
export function siteJsonLd(base: string = siteUrl()) {
  return {
    '@context': 'https://schema.org',
    '@graph': [
      {
        '@type': 'WebSite',
        '@id': `${base}/#website`,
        name: SITE_NAME,
        alternateName: 'stormypetrel.surf',
        url: `${base}/`,
        inLanguage: 'en-US',
        publisher: { '@id': `${base}/#organization` },
      },
      {
        '@type': 'Organization',
        '@id': `${base}/#organization`,
        name: SITE_NAME,
        url: `${base}/`,
        logo: `${base}${LOGO_PATH}`,
      },
    ],
  };
}

/** A BreadcrumbList from the homepage down to *crumbs*' last entry, the current page. */
export function breadcrumbJsonLd(crumbs: Crumb[], base: string = siteUrl()) {
  const trail: Crumb[] = [{ name: 'Home', path: '/' }, ...crumbs];
  return {
    '@context': 'https://schema.org',
    '@type': 'BreadcrumbList',
    itemListElement: trail.map((c, i) => ({
      '@type': 'ListItem',
      position: i + 1,
      name: c.name,
      item: c.path === '/' ? `${base}/` : `${base}${c.path}`,
    })),
  };
}

/** Escape a JSON-LD block for a <script> body: "</script>" inside a string cannot end it. */
export function ldJson(data: unknown): string {
  return JSON.stringify(data).replace(/</g, '\\u003c');
}
