import { getLearnArticle } from '@/lib/learn';
import { breadcrumbJsonLd, ldJson, SITE_NAME, type Crumb } from '@/lib/structuredData';
import { siteUrl } from '@/lib/site-url';

// Server components that print JSON-LD blocks (lib/structuredData.ts). Kept outside
// components/learn/ on purpose: lib/learnArticles.test.mts counts every component imported from
// there as a diagram in an article's read time.

/** A BreadcrumbList script: Home, then *crumbs*, the last being the current page. */
export function BreadcrumbLd({ crumbs }: { crumbs: Crumb[] }) {
  return (
    <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: ldJson(breadcrumbJsonLd(crumbs)) }} />
  );
}

/** A Learn article's Article and BreadcrumbList scripts, from its entry in lib/learn.ts. */
export function LearnJsonLd({ slug, description }: { slug: string; description: string }) {
  const a = getLearnArticle(slug);
  if (!a) return null;
  const base = siteUrl();
  const url = `${base}/learn/${slug}`;
  const article = {
    '@context': 'https://schema.org',
    '@type': 'Article',
    headline: a.title,
    description,
    url,
    mainEntityOfPage: url,
    datePublished: a.published,
    dateModified: a.updated,
    image: `${base}/opengraph-image`,
    inLanguage: 'en-US',
    isPartOf: { '@type': 'WebSite', name: SITE_NAME, url: base },
    author: { '@type': 'Organization', name: SITE_NAME, url: base },
    publisher: { '@type': 'Organization', name: SITE_NAME, url: base, logo: `${base}/logo.png` },
  };
  return (
    <>
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: ldJson(article) }} />
      <BreadcrumbLd crumbs={[{ name: 'Learn', path: '/learn' }, { name: a.title, path: `/learn/${slug}` }]} />
    </>
  );
}
