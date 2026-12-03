import { scaleFor } from '@/lib/design';
import { fmtHeightRange } from '@/lib/formatting';
import { HEIGHT_BASIS_MARK, type HeightBasis } from '@/lib/heightBasis';
import { HeightBasisMark } from '../HeightBasisMark';

/**
 * A day's chip: its height and its rating's word on the rating's colour (lib/design.ts: never
 * colour alone). One slim size, 40px tall, in the saved-spot strips and the best-swell card (and
 * the spot and region pages as they move to this design). `wide` shows the full word on a wide
 * screen ("Good to epic"); otherwise the short word ("Good+"), so five fit across a phone.
 *
 * The height is the site's height ladder without its "ft" (the strip's legend says feet, and which
 * basis: StripLegend). The chip's accessible name says it all: "Sat: 3-4ft model, poor".
 */
export function DayChip({ label, stars, ft, basis, wide = false }: {
  label: string;
  stars: number | null;
  ft: number | null;
  basis: HeightBasis | null;
  wide?: boolean;
}) {
  const step = scaleFor(stars);
  const height = fmtHeightRange(ft);
  const short = height.replace(/ft$/, '').replace(/^under (\d+)$/, '<$1');
  const name = ft === null
    ? `${label}: no forecast`
    : `${label}: ${height}${basis ? ` ${HEIGHT_BASIS_MARK[basis]}` : ''}, ${step.word.toLowerCase()}`;
  return (
    <div
      role="img"
      aria-label={name}
      title={name}
      className={`flex flex-col items-center justify-center gap-[3px] h-10 rounded-[3px] font-cond leading-none ${step.className}`}
      data-day-chip={step.key}
    >
      <span className="font-bold tabular-nums text-[15px]">{ft === null ? '—' : short}</span>
      <span className="font-semibold text-[10px]">
        {wide ? (
          <>
            <span className="lg:hidden">{step.short}</span>
            <span className="hidden lg:inline">{step.word}</span>
          </>
        ) : step.short}
      </span>
    </div>
  );
}

/** Under a strip: the chips' unit and the basis of their heights, from the days shown. */
export function StripLegend({ bases, inverse = false, className = 'mt-2' }: { bases: readonly (HeightBasis | null)[]; inverse?: boolean; className?: string }) {
  const shown = [...new Set(bases.filter((b): b is HeightBasis => b !== null))];
  if (shown.length === 0) return null;
  return (
    <p className={`${className} text-[12px] leading-[18px] flex flex-wrap items-center gap-x-1.5 ${inverse ? 'text-sea-soft' : 'text-ink2-muted'}`}>
      <span>Face height in feet:</span>
      {shown.map((b, i) => (
        <span key={b} className="inline-flex items-center gap-1.5">
          {i > 0 && <span aria-hidden>·</span>}
          <HeightBasisMark basis={b} inverse={inverse} />
        </span>
      ))}
    </p>
  );
}
