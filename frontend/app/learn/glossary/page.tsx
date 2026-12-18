import type { Metadata } from 'next';
import Link from 'next/link';
import { GLOSSARY } from '@/lib/glossary';
import { siteUrl } from '@/lib/site-url';
import { BreadcrumbLd } from '@/components/StructuredData';
import { SHARE_IMAGES, SHARE_TWITTER_IMAGES } from '@/lib/shareImage';

export const revalidate = 86400;
// Static, and regenerated on the revalidate period where there is one: the root layout reads the
// spots past the Data Cache (lib/queries.ts fetchAllSpots), which would otherwise render this
// page on every request.
export const dynamic = 'force-static';

const TITLE = 'Surf forecast glossary';
const DESCRIPTION =
  'Plain definitions of every term on a Stormy Petrel forecast: surf height, period, swell window, offshore wind, tide, the star rating, buoys and more.';

export const metadata: Metadata = {
  title: { absolute: `${TITLE} | Stormy Petrel` },
  description: DESCRIPTION,
  alternates: { canonical: '/learn/glossary' },
  openGraph: { images: SHARE_IMAGES, title: `${TITLE} | Stormy Petrel`, description: DESCRIPTION, type: 'article' },
  twitter: { images: SHARE_TWITTER_IMAGES, card: 'summary_large_image', title: `${TITLE} | Stormy Petrel`, description: DESCRIPTION },
};

// Every term is a DefinedTerm with its own anchor, so a spot page (or a search result) can point
// straight at one. The text is lib/glossary.ts, held to the site's own rules by its test.
export default function GlossaryPage() {
  const base = siteUrl();
  const jsonLd = {
    '@context': 'https://schema.org',
    '@type': 'DefinedTermSet',
    name: TITLE,
    description: DESCRIPTION,
    url: `${base}/learn/glossary`,
    hasDefinedTerm: GLOSSARY.flatMap((g) => g.terms).map((t) => ({
      '@type': 'DefinedTerm',
      name: t.term,
      description: t.text,
      url: `${base}/learn/glossary#${t.id}`,
    })),
  };

  return (
    <article className="mx-auto max-w-[720px] px-4 sm:px-6 py-10 sm:py-14">
      <script
        type="application/ld+json"
        // eslint-disable-next-line react/no-danger
        dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd) }}
      />
      <BreadcrumbLd crumbs={[{ name: 'Learn', path: '/learn' }, { name: TITLE, path: '/learn/glossary' }]} />

      <nav className="mb-4 text-xs text-text-muted">
        <Link href="/learn" className="hover:text-cyan-600">
          ← All guides
        </Link>
      </nav>

      <header className="mb-8">
        <div className="text-[11px] uppercase tracking-widest2 text-text-secondary">
          Learn · Reference
        </div>
        <h1 className="mt-1 text-3xl sm:text-4xl font-bold tracking-tightish text-text-primary">
          Glossary
        </h1>
        <p className="mt-3 text-base sm:text-lg text-text-secondary leading-relaxed">
          Every word and number on a forecast here, in plain terms, with where you&rsquo;ll see it.
        </p>
        <ul className="mt-4 flex flex-wrap gap-x-4 gap-y-1 text-sm" aria-label="Sections">
          {GLOSSARY.map((g) => (
            <li key={g.id}>
              <a href={`#${g.id}`} className="tap-44 text-link hover:underline">
                {g.title}
              </a>
            </li>
          ))}
        </ul>
      </header>

      <div className="space-y-10">
        {GLOSSARY.map((g) => (
          <section key={g.id} id={g.id} aria-labelledby={`${g.id}-title`}>
            <h2
              id={`${g.id}-title`}
              className="text-xl sm:text-2xl font-bold tracking-tightish text-text-primary"
            >
              {g.title}
            </h2>
            <dl className="mt-4 space-y-6">
              {g.terms.map((t) => (
                <div key={t.id} id={t.id} data-glossary-term>
                  <dt className="font-semibold text-text-primary">{t.term}</dt>
                  <dd className="mt-1 text-base text-text-primary leading-relaxed">
                    {t.text}
                    {(t.where || t.more) && (
                      <span className="mt-1 flex flex-wrap gap-x-4 text-sm">
                        {t.where && (
                          <Link href={t.where.href} className="tap-44 text-link hover:underline">
                            {t.where.label}
                          </Link>
                        )}
                        {t.more && (
                          <Link href={t.more.href} className="tap-44 text-link hover:underline">
                            {t.more.label}
                          </Link>
                        )}
                      </span>
                    )}
                  </dd>
                </div>
              ))}
            </dl>
          </section>
        ))}
      </div>

      <p className="mt-12 text-base text-text-secondary">
        <Link href="/learn" className="text-link hover:underline">
          More guides to reading the forecast →
        </Link>
      </p>
    </article>
  );
}
