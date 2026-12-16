// 0–5 star rating display, classic MSW-style. Half-step granularity.
//
// 0 stars renders as the FLAT word in muted gray — empty stars look
// confusing for "no surf" because they imply a rating exists; FLAT
// reads as an explicit "ocean's flat" verdict.
//
// NO RATING (null, undefined, not a number) renders "No data", in sentence case so it does not
// read as one more tier beside FLAT. It used to be treated as 0 and render FLAT: a spot with no
// forecast row, or the whole site during an outage, read as a confident "no surf"
// (lib/ratings.ts ratingState).
//
import { NO_DATA_TEXT, ratingState } from '@/lib/ratings';

// Filled = #F59E0B (amber/gold), empty outline = #D1D5DB (light gray).
// Half-stars are a left-half gold over a full gray base, clipped via
// inset() so we don't pull in another SVG asset.

type Size = 'xs' | 'sm' | 'md' | 'lg' | 'xl';

const SIZE_PX: Record<Size, number> = {
  xs: 12,
  sm: 14,
  md: 16,
  lg: 20,
  xl: 24,
};

const FILLED = '#F59E0B';
const EMPTY = '#D1D5DB';
const FLAT_COLOR = '#94A3B8'; // text-muted

export function StarRating({
  score,
  size = 'md',
  showScore = false,
  className = '',
  tone,
  compact = false,
}: {
  /** Draw the five stars as ONE svg instead of five or six (same size, gap and colours). For lists
   *  with a rating on every row (/cams, the region list), where the separate svgs were most of
   *  each row's markup. */
  compact?: boolean;
  /** Star colours for a cell filled with a rating colour (the forecast table): ink or white
   *  stars, so they read on every step of the scale. Gold on grey otherwise. */
  tone?: 'ink' | 'white';
  /** 0..5, half-step granularity. 0 → FLAT; null/undefined → "No data". */
  score: number | null | undefined;
  size?: Size;
  /** Append the numeric score (e.g. "3.5") next to the stars. */
  showScore?: boolean;
  className?: string;
}) {
  const px = SIZE_PX[size];
  const state = ratingState(score);
  const filled = tone === 'ink' ? '#10212C' : tone === 'white' ? '#FFFFFF' : FILLED;
  const empty = tone === 'ink' ? 'rgba(16,33,44,0.28)' : tone === 'white' ? 'rgba(255,255,255,0.4)' : EMPTY;
  const flatColor = tone ? filled : FLAT_COLOR;

  if (state === 'none') {
    return (
      <span
        className={`inline-flex items-center font-medium whitespace-nowrap ${className}`}
        style={{ color: FLAT_COLOR, fontSize: Math.max(11, px * 0.7) }}
        aria-label="No rating available"
        data-rating="none"
      >
        {NO_DATA_TEXT}
      </span>
    );
  }
  const s = score as number;

  if (state === 'flat') {
    return (
      <span
        className={`inline-flex items-center font-bold uppercase tracking-widest2 ${className}`}
        style={{ color: flatColor, fontSize: Math.max(10, px * 0.65) }}
      >
        FLAT
      </span>
    );
  }

  const rounded = Math.round(s * 2) / 2;

  if (compact && !showScore) {
    return (
      <span
        className={`inline-flex items-center ${className}`}
        aria-label={`${rounded} out of 5 stars`}
      >
        <CompactStars rounded={rounded} size={px} gap={Math.max(1, px / 12)} filled={filled} empty={empty} />
      </span>
    );
  }

  return (
    <span
      className={`inline-flex items-center ${className}`}
      style={{ gap: Math.max(1, px / 12) }}
      aria-label={`${rounded} out of 5 stars`}
    >
      {[0, 1, 2, 3, 4].map((i) => {
        const fill = Math.max(0, Math.min(1, rounded - i));
        return <Star key={i} fill={fill > 0 && fill < 1 ? 0.5 : (fill >= 1 ? 1 : 0)} size={px} filled={filled} empty={empty} />;
      })}
      {showScore && (
        <span
          className="ml-1.5 font-bold tabular-nums"
          style={{ color: '#0F172A', fontSize: Math.max(11, px * 0.75) }}
        >
          {rounded.toFixed(1)}
        </span>
      )}
    </span>
  );
}

function Star({ fill, size, filled, empty }: { fill: 0 | 0.5 | 1; size: number; filled: string; empty: string }) {
  if (fill === 1) return <StarSvg size={size} color={filled} />;
  if (fill === 0) return <StarSvg size={size} color={empty} />;
  return (
    <span
      style={{
        position: 'relative',
        display: 'inline-block',
        width: size,
        height: size,
        lineHeight: 0,
      }}
    >
      <span style={{ position: 'absolute', inset: 0 }}>
        <StarSvg size={size} color={empty} />
      </span>
      <span style={{ position: 'absolute', inset: 0, clipPath: 'inset(0 50% 0 0)' }}>
        <StarSvg size={size} color={filled} />
      </span>
    </span>
  );
}

const STAR_PATH = 'M12 2 L14.6 8.6 L21.6 9.2 L16.3 13.8 L18 20.6 L12 16.9 L6 20.6 L7.7 13.8 L2.4 9.2 L9.4 8.6 Z';

/** The five stars in one svg, laid out as the separate ones are: *size* square, *gap* apart, a
 *  half star as the empty star with the left half of a filled one over it (a nested svg half as
 *  wide, which clips to its box). */
function CompactStars({ rounded, size, gap, filled, empty }: { rounded: number; size: number; gap: number; filled: string; empty: string }) {
  const w = 5 * size + 4 * gap;
  const k = size / 24;
  return (
    <svg width={w} height={size} viewBox={`0 0 ${w} ${size}`} style={{ display: 'block' }} aria-hidden>
      {[0, 1, 2, 3, 4].map((i) => {
        const fill = Math.max(0, Math.min(1, rounded - i));
        const x = i * (size + gap);
        if (fill > 0 && fill < 1) {
          return (
            <g key={i}>
              <path d={STAR_PATH} fill={empty} transform={`translate(${x} 0) scale(${k})`} />
              <svg x={x} y={0} width={size / 2} height={size} viewBox="0 0 12 24">
                <path d={STAR_PATH} fill={filled} />
              </svg>
            </g>
          );
        }
        return <path key={i} d={STAR_PATH} fill={fill >= 1 ? filled : empty} transform={`translate(${x} 0) scale(${k})`} />;
      })}
    </svg>
  );
}

function StarSvg({ size, color }: { size: number; color: string }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill={color}
      style={{ display: 'block' }}
      aria-hidden
    >
      <path d="M12 2 L14.6 8.6 L21.6 9.2 L16.3 13.8 L18 20.6 L12 16.9 L6 20.6 L7.7 13.8 L2.4 9.2 L9.4 8.6 Z" />
    </svg>
  );
}
