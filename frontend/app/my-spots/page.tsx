import type { Metadata } from 'next';
import { fetchSpotsWithLatest } from '@/lib/queries';
import { toListSpot } from '@/lib/listSpot';
import { toMySpotRow, type MySpotRow } from '@/lib/mySpotRow';
import { MySpotsList } from '@/components/MySpotsList';

export const revalidate = 900;
// Static, and regenerated on the revalidate period where there is one: the root layout reads the
// spots past the Data Cache (lib/queries.ts fetchAllSpots), which would otherwise render this
// page on every request.
export const dynamic = 'force-static';

// NOT INDEXED, NOT IN THE SITEMAP. The saved spots live only in the visitor's browser
// (lib/mySpots.ts), so the HTML a crawler gets is the same empty frame for everyone: a heading
// and how to save a spot. follow stays on, so the links in the nav and footer still count.
export const metadata: Metadata = {
  title: { absolute: 'My spots | Stormy Petrel' },
  description: 'The surf spots you saved on this device, with their current rating, height and wind.',
  alternates: { canonical: '/my-spots' },
  robots: { index: false, follow: true },
};

export default async function MySpotsPage() {
  // Every spot's current row, already computed (lib/mySpotRow.ts): the browser picks the saved
  // ones. Nothing about which spots are saved is sent anywhere.
  const spots = await fetchSpotsWithLatest();
  const rows: Record<string, MySpotRow> = {};
  for (const s of spots) rows[s.slug] = toMySpotRow(toListSpot(s));

  return (
    <div className="mx-auto max-w-3xl px-4 sm:px-6 py-6 sm:py-10">
      <header className="mb-5">
        <h1 className="text-3xl sm:text-4xl font-bold tracking-tightish text-text-primary">My spots</h1>
        <p className="mt-1 text-sm text-text-secondary">
          Saved on this device only. No account, and nothing is sent to us.
        </p>
      </header>
      <MySpotsList rows={rows} />
    </div>
  );
}
