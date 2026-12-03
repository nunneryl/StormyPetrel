import { SkeletonBlock, SkeletonLine } from '@/components/Skeleton';

/** The homepage while it loads, in its own layout (app/(home)/page.tsx): the navy band, then the
 *  two columns, so nothing moves when the page arrives. */
export default function HomeLoading() {
  return (
    <div className="bg-ground">
      <section className="bg-ground">
        <div className="mx-auto max-w-[1280px] px-4 sm:px-6 lg:px-10 pt-7 pb-9 lg:pt-11 lg:pb-12 grid gap-8 lg:gap-12 lg:grid-cols-2">
          <div className="space-y-4">
            <div className="h-5 w-56 rounded bg-rule/70" />
            <div className="h-16 lg:h-24 w-[85%] rounded bg-rule/70" />
            <div className="h-14 max-w-[560px] rounded-xl bg-rule/70" />
          </div>
          <div className="h-[300px] rounded-[4px] bg-rule/70" />
        </div>
      </section>
      <div className="mx-auto max-w-[1280px] px-4 sm:px-6 lg:px-10 pt-9 lg:pt-12 pb-12 grid gap-11 lg:gap-12 lg:grid-cols-2">
        <div>
          <SkeletonLine width="200px" height={28} className="mb-4" />
          <SkeletonBlock height={420} className="rounded-[4px]" />
        </div>
        <div>
          <SkeletonLine width="200px" height={28} className="mb-4" />
          <SkeletonBlock height={420} className="rounded-[4px]" />
        </div>
      </div>
    </div>
  );
}
