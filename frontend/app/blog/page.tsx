import type { Metadata } from 'next';
import { allTags, listPosts } from '@/lib/blog';
import { BlogIndex } from '@/components/BlogIndex';
import { SHARE_IMAGES } from '@/lib/shareImage';

// Static, and regenerated on the revalidate period where there is one: the root layout reads the
// spots past the Data Cache (lib/queries.ts fetchAllSpots), which would otherwise render this
// page on every request.
export const dynamic = 'force-static';

export const metadata: Metadata = {
  title: { absolute: 'Blog — Surf Forecasting & Methodology | Stormy Petrel' },
  description:
    'Articles about surf forecasting methodology, understanding swell and wind, and how Stormy Petrel works.',
  alternates: { canonical: '/blog' },
  openGraph: { images: SHARE_IMAGES,
    title: 'Blog — Surf Forecasting & Methodology | Stormy Petrel',
    description:
      'Articles about surf forecasting methodology, understanding swell and wind, and how Stormy Petrel works.',
    type: 'website',
  },
};

export default function BlogIndexPage() {
  const posts = listPosts();
  const tags = allTags();

  return (
    <div className="mx-auto max-w-3xl px-4 sm:px-6 py-7 space-y-6">
      <header>
        <div className="text-[11px] uppercase tracking-widest2 text-text-secondary">
          Writing
        </div>
        <h1 className="text-3xl sm:text-4xl font-bold tracking-tightish text-text-primary">
          Blog
        </h1>
        <p className="mt-1 text-text-secondary text-sm">
          Methodology notes, surf-forecasting fundamentals, and what we&apos;re working on.
        </p>
      </header>

      <BlogIndex posts={posts} tags={tags} />
    </div>
  );
}
