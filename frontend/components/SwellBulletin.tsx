import Link from 'next/link';
import { fmtHeightRange } from '@/lib/formatting';
import { dayStrip, homepageLines, scopeSentence, type Bulletin, type Seg } from '@/lib/swellBulletin';
import { HeightBasisMark } from './HeightBasisMark';
import { WeekStrip } from './WeekStrip';

/**
 * The swell bulletins on the page: the homepage's "This week's swell" box and a region page's
 * outlook. Every word comes from the fixed templates in lib/swellBulletin.ts; a height is printed
 * on the site's ladder with its basis mark beside it, and a spot's name links to its page.
 * Rendered on the server, at the page's regeneration; nothing here runs in the browser.
 */
function Segs({ segs }: { segs: Seg[] }) {
  return (
    <>
      {segs.map((s, i) => {
        if (s.t === 'text') return <span key={i}>{s.text}</span>;
        if (s.t === 'spot') {
          return (
            <Link key={i} href={`/spot/${s.slug}`} className="font-medium text-ink2 hover:text-link hover:underline">
              {s.name}
            </Link>
          );
        }
        return (
          <span key={i} className="whitespace-nowrap">
            <span className="font-bold tabular-nums text-ink2">{fmtHeightRange(s.ft)}</span>{' '}
            <HeightBasisMark basis={s.basis} />
          </span>
        );
      })}
    </>
  );
}

export function RegionOutlook({ bulletin, nowMs }: { bulletin: Bulletin | null; nowMs: number }) {
  if (!bulletin) return null;
  const strip = dayStrip(bulletin, nowMs);
  return (
    <section aria-labelledby="outlook" className="space-y-3" data-region-outlook>
      <h2 id="outlook" className="font-cond font-bold text-[24px] sm:text-[28px] leading-tight text-ink2">This week&rsquo;s swell</h2>
      <p className="text-[15px] text-ink2-muted leading-relaxed max-w-3xl">
        <Segs segs={scopeSentence(bulletin, nowMs)} />
      </p>
      {/* Each day's best as the same slim chips as the homepage and the spot pages. */}
      <WeekStrip days={strip.map((d) => ({ key: d.label, label: d.label, stars: d.stars, ft: d.ft, basis: d.basis }))} ariaLabel="Best surf each day" />
    </section>
  );
}
