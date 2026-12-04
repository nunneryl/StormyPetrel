'use client';

/**
 * ONE SELECTED HOUR FOR THE SPOT PAGE'S THREE 48-HOUR CHARTS AND ITS FORECAST TABLE.
 *
 * Hovering (or keyboard focus on) any of the surf, wind and tide charts picks an hour; all three
 * draw a vertical line at it, the chart in use shows a small readout of that hour (time, surf
 * height, wind speed, direction and quality, tide height and whether it is rising or falling), and
 * the forecast table's row for that hour is highlighted. On a phone a tap or a sideways drag across
 * a chart picks the hour; vertical drags still scroll the page (touch-action: pan-y).
 *
 * Nothing here takes space in the layout: the hit area and the readout are absolutely positioned
 * over the chart, and the table's highlight is a background colour. No layout shift.
 *
 * The hour snaps to the charts' own rows (`points`, one per forecast hour), so the readout's
 * numbers are the same numbers the curves and the table show for that hour.
 */
import { createContext, useCallback, useContext, useMemo, useState } from 'react';
import { readoutLines, type ScrubPoint } from '@/lib/chartScrub';

export { rowHolds, type ScrubPoint } from '@/lib/chartScrub';

type Ctx = {
  points: ScrubPoint[];
  t: number | null;
  /** Which chart is in use: it alone shows the readout. */
  source: string | null;
  pick: (t: number | null, source: string | null) => void;
  offshoreDeg: number | null;
  timeZone: string;
  timingOnly: boolean;
};

const ScrubContext = createContext<Ctx | null>(null);

export function ChartScrubProvider({
  points,
  offshoreDeg,
  timeZone,
  timingOnly,
  children,
}: {
  points: ScrubPoint[];
  offshoreDeg: number | null;
  timeZone: string;
  timingOnly: boolean;
  children: React.ReactNode;
}) {
  const [sel, setSel] = useState<{ t: number | null; source: string | null }>({ t: null, source: null });
  const pick = useCallback((t: number | null, source: string | null) => {
    setSel((cur) => (cur.t === t && cur.source === source ? cur : { t, source }));
  }, []);
  const value = useMemo(
    () => ({ points, t: sel.t, source: sel.source, pick, offshoreDeg, timeZone, timingOnly }),
    [points, sel, pick, offshoreDeg, timeZone, timingOnly],
  );
  return <ScrubContext.Provider value={value}>{children}</ScrubContext.Provider>;
}

/** The selected hour (ms), or null; null outside a provider too, so a chart works on its own. */
export function useScrubTime(): number | null {
  return useContext(ScrubContext)?.t ?? null;
}

/** The colour of the line every chart draws at the selected hour. */
export const SCRUB_LINE = '#10212C';

function nearestIndex(points: readonly ScrubPoint[], t: number): number {
  let best = 0;
  for (let i = 1; i < points.length; i++) if (Math.abs(points[i].t - t) < Math.abs(points[best].t - t)) best = i;
  return best;
}

/**
 * The hit area over one chart: pointer, touch and keyboard pick an hour; the readout floats beside
 * the line while this chart is in use. `plotLeft`/`plotRight` are the chart's plot-area insets in
 * px (margin plus Y-axis width, and the right margin); `domain` its x range in ms.
 */
export function ScrubLayer({
  id,
  domain,
  plotLeft,
  plotRight,
  label,
}: {
  id: string;
  domain: [number, number] | null;
  plotLeft: number;
  plotRight: number;
  label: string;
}) {
  const ctx = useContext(ScrubContext);
  if (!ctx || !domain || ctx.points.length === 0 || domain[1] <= domain[0]) return null;
  const { points, t, source, pick, offshoreDeg, timeZone, timingOnly } = ctx;
  const [lo, hi] = domain;

  const fromEvent = (e: React.PointerEvent<HTMLDivElement>) => {
    const box = e.currentTarget.getBoundingClientRect();
    const w = box.width - plotLeft - plotRight;
    if (w <= 0) return;
    const frac = Math.min(1, Math.max(0, (e.clientX - box.left - plotLeft) / w));
    pick(points[nearestIndex(points, lo + frac * (hi - lo))].t, id);
  };

  const idx = t === null ? -1 : nearestIndex(points, t);
  const inRange = t !== null && t >= lo && t <= hi;
  const frac = inRange ? (t - lo) / (hi - lo) : 0;
  const showReadout = inRange && source === id && idx >= 0;
  const lines = idx >= 0 ? readoutLines(points, idx, offshoreDeg, timeZone, timingOnly) : null;
  const x = `calc(${plotLeft}px + ${frac} * (100% - ${plotLeft + plotRight}px))`;

  const step = (by: number | 'start' | 'end') => {
    const cur = idx >= 0 ? idx : 0;
    const next = by === 'start' ? 0 : by === 'end' ? points.length - 1 : Math.min(points.length - 1, Math.max(0, cur + by));
    pick(points[next].t, id);
  };

  return (
    <div
      className="absolute inset-0 z-[1] cursor-crosshair outline-none focus-visible:ring-2 focus-visible:ring-link focus-visible:ring-offset-2 rounded-[2px]"
      style={{ touchAction: 'pan-y' }}
      role="slider"
      tabIndex={0}
      aria-label={`${label}: choose an hour`}
      aria-valuemin={0}
      aria-valuemax={points.length - 1}
      aria-valuenow={idx >= 0 ? idx : 0}
      aria-valuetext={lines && idx >= 0 ? `${lines.time}. Surf ${lines.surf}. Wind ${lines.wind}. Tide ${lines.tide}.` : 'No hour chosen'}
      data-scrub-layer={id}
      onPointerMove={(e) => {
        if (e.pointerType === 'mouse' || e.buttons > 0) fromEvent(e);
      }}
      onPointerDown={(e) => {
        if (e.pointerType !== 'mouse') e.currentTarget.setPointerCapture?.(e.pointerId);
        fromEvent(e);
      }}
      onPointerLeave={(e) => {
        if (e.pointerType === 'mouse') pick(null, null);
      }}
      // Keyboard focus only: a click or tap focuses the layer too, and has already picked its hour.
      onFocus={(e) => {
        if (!e.currentTarget.matches(':focus-visible')) return;
        if (t === null) step(0); else pick(t, id);
      }}
      onBlur={() => pick(null, null)}
      onKeyDown={(e) => {
        const k = e.key;
        if (k === 'ArrowRight' || k === 'ArrowUp') step(1);
        else if (k === 'ArrowLeft' || k === 'ArrowDown') step(-1);
        else if (k === 'PageUp') step(6);
        else if (k === 'PageDown') step(-6);
        else if (k === 'Home') step('start');
        else if (k === 'End') step('end');
        else if (k === 'Escape') { pick(null, null); return; }
        else return;
        e.preventDefault();
      }}
    >
      {showReadout && lines && (
        <div
          className="pointer-events-none absolute top-1 w-max max-w-[min(190px,calc(100%-16px))] rounded-[4px] border border-rule bg-white/95 px-2 py-1.5 text-[12px] leading-[16px] text-ink2 shadow-sm"
          style={{ left: x, transform: frac > 0.5 ? 'translateX(calc(-100% - 8px))' : 'translateX(8px)' }}
          data-scrub-readout
          aria-hidden
        >
          <div className="font-semibold">{lines.time}</div>
          <div><span className="text-ink2-muted">Surf</span> {lines.surf}</div>
          <div><span className="text-ink2-muted">Wind</span> {lines.wind}</div>
          <div><span className="text-ink2-muted">Tide</span> {lines.tide}</div>
        </div>
      )}
    </div>
  );
}
