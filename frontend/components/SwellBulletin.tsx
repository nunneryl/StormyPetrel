import Link from 'next/link';
import { fmtHeightRange } from '@/lib/formatting';
import { dayStrip, homepageLines, scopeSentence, type Bulletin, type Seg } from '@/lib/swellBulletin';
import { tierFromStars } from '@/lib/ratings';
import { HeightBasisMark } from './HeightBasisMark';
import { SectionHeader } from './SectionHeader';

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
            <Link key={i} href={`/spot/${s.slug}`} className="font-medium text-text-primary hover:text-cyan-600 hover:underline">
              {s.name}
            </Link>
          );
        }
        return (
          <span key={i} className="whitespace-nowrap">
            <span className="font-bold tabular-nums text-text-primary">{fmtHeightRange(s.ft)}</span>{' '}
            <HeightBasisMark basis={s.basis} />
          </span>
        );
      })}
    </>
  );
}

/** The homepage box: 3 to 5 lines, best zones first. Nothing when there is no bulletin yet. */
export function HomeSwellBulletin({ zones, nowMs }: { zones: Bulletin[]; nowMs: number }) {
  if (zones.length === 0) return null;
  const lines = homepageLines(zones, nowMs);
  return (
    <section className="mb-10" data-swell-bulletin>
      <SectionHeader title="This week&rsquo;s swell" />
      <ul className="rounded-xl border border-ink-600 bg-white shadow-card divide-y divide-ink-600">
        {lines.map((segs, i) => (
          <li key={i} className="px-4 py-2.5 text-sm text-text-secondary leading-relaxed">
            <Segs segs={segs} />
          </li>
        ))}
      </ul>
    </section>
  );
}

/** A region page's outlook: one sentence and the day-by-day strip. Nothing without a bulletin. */
export function RegionOutlook({ bulletin, nowMs }: { bulletin: Bulletin | null; nowMs: number }) {
  if (!bulletin) return null;
  const strip = dayStrip(bulletin, nowMs);
  return (
    <section aria-labelledby="outlook" className="space-y-2" data-region-outlook>
      <h2 id="outlook" className="text-lg font-semibold text-text-primary">This week&rsquo;s swell</h2>
      <p className="text-sm text-text-secondary leading-relaxed max-w-3xl">
        <Segs segs={scopeSentence(bulletin, nowMs)} />
      </p>
      {strip.length > 0 && (
        <ol className="flex flex-wrap gap-2" aria-label="Best surf each day">
          {strip.map((d) => (
            <li key={d.label} className="rounded-lg border border-ink-600 bg-white px-2.5 py-1.5 text-xs text-text-secondary">
              <span className="font-semibold text-text-primary">{d.label}</span>{' '}
              <span className="font-bold tabular-nums text-text-primary">{fmtHeightRange(d.ft)}</span>{' '}
              <HeightBasisMark basis={d.basis} />{' '}
              <span className="font-medium" style={{ color: tierFromStars(d.stars).hex }}>{d.rating}</span>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}
