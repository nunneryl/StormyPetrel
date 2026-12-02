import { fmtHeightRange } from '@/lib/formatting';
import type { Seg } from '@/lib/swellBulletin';
import { HeightBasisMark } from '../HeightBasisMark';

/**
 * A bulletin sentence (lib/swellBulletin.ts): its words, its spots as plain names (the row or card
 * around it is the link), and its height on the site's ladder with the height's basis beside it.
 */
export function SegText({ segs, inverse = false }: { segs: Seg[]; inverse?: boolean }) {
  return (
    <>
      {segs.map((s, i) => {
        if (s.t === 'text') return <span key={i}>{s.text}</span>;
        if (s.t === 'spot') return <span key={i}>{s.name}</span>;
        return (
          <span key={i} className="whitespace-nowrap">
            {fmtHeightRange(s.ft)} <HeightBasisMark basis={s.basis} inverse={inverse} />
          </span>
        );
      })}
    </>
  );
}
