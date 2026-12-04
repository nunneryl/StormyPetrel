'use client';

/**
 * THE COMPACT 5-DAY CHART: one shared 3-hourly time axis across five days, with a thin rating band,
 * surf bars coloured by rating, wind bars and arrows coloured by quality, and the tide curve with
 * its highs and lows. The data and every word of the readout come from lib/forecastChart.ts.
 *
 * Choosing a time: hover (mouse), tap (touch), or the arrow keys once the chart has focus. The
 * readout above the chart has a fixed height, and the chosen column is an overlay, so nothing
 * moves. On a phone each day fills the width (with the next day peeking) and the days scroll
 * sideways, snapping one day at a time.
 *
 * The hour picked on the 48-hour charts (components/ChartScrub) is shown here too, lighter, while
 * nothing is chosen in this chart.
 */
import { useMemo, useRef, useState } from 'react';
import type { ChartDay, ForecastChartData, WindKind } from '@/lib/forecastChart';
import { readoutText } from '@/lib/forecastChart';
import { CLAIMED_FORECAST_LABEL } from '@/lib/forecastClaim';
import { WIND_SOFT } from '@/lib/design';
import { rowHolds, useScrubTime } from './ChartScrub';

const SCALE_BG: Record<string, string> = {
  poor: 'bg-scale-poor', poorfair: 'bg-scale-poorfair', fair: 'bg-scale-fair', good: 'bg-scale-good',
  goodepic: 'bg-scale-goodepic', epic: 'bg-scale-epic', none: 'bg-transparent border border-dashed border-ink2-muted/50',
};
// Soft wind colours, dark to light by quality (lib/design.ts WIND_SOFT).
const WIND_BAR: Record<WindKind, string> = WIND_SOFT.bar;
const WIND_ARROW: Record<WindKind, string> = WIND_SOFT.arrow;

// Row heights, shared by the label gutter and the days so the rows line up.
const ROW = { day: 24, time: 16, rating: 10, surf: 60, wind: 52, tide: 64 } as const;
const TOP = ROW.day; // the chosen-column overlay starts under the day label

export function ForecastChart({ data }: { data: ForecastChartData }) {
  const { days, timingOnly } = data;
  const flat = useMemo(() => days.flatMap((d, di) => d.cols.map((c, ci) => ({ di, ci, c }))), [days]);
  const [sel, setSel] = useState<number | null>(null);
  const scrubT = useScrubTime();
  const scroller = useRef<HTMLDivElement | null>(null);
  const dayRefs = useRef<(HTMLDivElement | null)[]>([]);

  if (flat.length === 0) {
    return <div className="rounded-[4px] border border-rule bg-white p-6 text-ink2-muted text-[15px]">No forecast for the next few days.</div>;
  }

  const chosen = sel === null ? null : flat[sel];
  const scrubIdx = sel === null && scrubT !== null
    ? flat.findIndex((f) => rowHolds(f.c.t, null, scrubT))
    : -1;

  const move = (to: number) => {
    const i = Math.max(0, Math.min(flat.length - 1, to));
    setSel(i);
    // Keep the chosen day in view when the keyboard walks across days (phones scroll by day).
    const el = dayRefs.current[flat[i].di];
    const sc = scroller.current;
    if (el && sc && (el.offsetLeft < sc.scrollLeft || el.offsetLeft + el.offsetWidth > sc.scrollLeft + sc.clientWidth + 1)) {
      sc.scrollTo({ left: el.offsetLeft, behavior: 'smooth' });
    }
  };

  const tideLabel = timingOnly ? 'Tide' : 'Tide (ft)';
  const flatIndex = (di: number, ci: number) => flat.findIndex((f) => f.di === di && f.ci === ci);

  return (
    <div className="rounded-[4px] border border-rule bg-white" data-forecast-chart onMouseLeave={() => setSel(null)}>
      {/* The readout: fixed height, so choosing a time moves nothing. */}
      <div className="h-[66px] sm:h-[46px] px-3 sm:px-4 py-2 border-b border-rule text-[13px] leading-[17px] overflow-hidden" data-forecast-readout aria-hidden>
        {chosen ? (
          <div className="flex flex-wrap items-center gap-x-3 gap-y-0.5">
            <span className="font-semibold text-ink2">{chosen.c.readout.when}</span>
            <span className={`inline-flex items-center h-[18px] px-1.5 rounded-[3px] text-[12px] font-semibold ${scaleText(chosen.c.scale)}`}>{chosen.c.readout.rating}</span>
            <Item k="Surf" v={chosen.c.readout.surf} />
            <Item k="Swell" v={chosen.c.readout.swell} />
            <Item k="Wind" v={chosen.c.readout.wind} />
            <Item k="Tide" v={chosen.c.readout.tide} />
          </div>
        ) : (
          <span className="text-ink2-muted">
            <span className="hidden sm:inline">Hover over the chart, or focus it and use the arrow keys, to see any 3-hour slot.</span>
            <span className="sm:hidden">Tap a time for its details. Swipe for more days.</span>
          </span>
        )}
      </div>

      <div className="flex">
        {/* Row labels. */}
        <div className="shrink-0 w-[52px] sm:w-[64px] pl-3 sm:pl-4 text-[11px] leading-none text-ink2-muted" aria-hidden>
          <div style={{ height: ROW.day + ROW.time }} />
          <div style={{ height: ROW.rating }} className="flex items-center">Rating</div>
          <div style={{ height: ROW.surf }} className="flex items-end pb-1">Surf (ft)</div>
          <div style={{ height: ROW.wind }} className="flex items-end pb-1">Wind (mph)</div>
          <div style={{ height: ROW.tide }} className="flex items-center">{tideLabel}</div>
        </div>

        <div
          ref={scroller}
          className="min-w-0 flex-1 overflow-x-auto snap-x snap-mandatory sm:snap-none scrollbar-hidden outline-none focus-visible:ring-2 focus-visible:ring-link focus-visible:ring-inset"
          tabIndex={0}
          role="slider"
          aria-label={`${CLAIMED_FORECAST_LABEL} forecast chart: choose a 3-hour slot`}
          aria-valuemin={0}
          aria-valuemax={flat.length - 1}
          aria-valuenow={sel ?? 0}
          aria-valuetext={chosen ? readoutText(chosen.c.readout) : 'No time chosen'}
          data-forecast-chart-scroll
          onKeyDown={(e) => {
            const k = e.key;
            const cur = sel ?? -1;
            if (k === 'ArrowRight') move(cur + 1);
            else if (k === 'ArrowLeft') move(cur < 0 ? 0 : cur - 1);
            else if (k === 'PageDown' || k === 'PageUp') {
              // A day at a time.
              const di = cur < 0 ? 0 : flat[cur].di + (k === 'PageDown' ? 1 : -1);
              const target = days[Math.max(0, Math.min(days.length - 1, di))];
              if (target) move(flatIndex(days.indexOf(target), 0));
            } else if (k === 'Home') move(0);
            else if (k === 'End') move(flat.length - 1);
            else if (k === 'Escape') { setSel(null); return; }
            else return;
            e.preventDefault();
          }}
        >
          <div className="flex pr-3 sm:pr-4">
            {days.map((day, di) => (
              <Day
                key={day.key}
                day={day}
                refCb={(el) => { dayRefs.current[di] = el; }}
                chosenCol={chosen && chosen.di === di ? chosen.ci : null}
                scrubCol={scrubIdx >= 0 && flat[scrubIdx].di === di ? flat[scrubIdx].ci : null}
                onPick={(ci, mouse) => {
                  const i = flatIndex(di, ci);
                  if (mouse) setSel(i);
                  else setSel((s) => (s === i ? null : i));
                }}
              />
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

function Item({ k, v }: { k: string; v: string }) {
  return <span className="whitespace-nowrap"><span className="text-ink2-muted">{k}</span> <span className="text-ink2">{v}</span></span>;
}

function scaleText(key: string): string {
  return key === 'good' ? 'bg-scale-good text-white' : key === 'none' ? 'border border-dashed border-ink2-muted text-ink2' : `${SCALE_BG[key]} text-ink2`;
}

function Day({
  day, refCb, chosenCol, scrubCol, onPick,
}: {
  day: ChartDay;
  refCb: (el: HTMLDivElement | null) => void;
  chosenCol: number | null;
  scrubCol: number | null;
  onPick: (ci: number, mouse: boolean) => void;
}) {
  const n = day.cols.length;
  const colPct = 100 / n;
  // How the last press came (a click event does not say everywhere): a mouse chooses by hovering.
  const pressType = useRef<string>('mouse');
  const path = tidePath(day.tide);
  return (
    <div
      ref={refCb}
      // Phone: a full day (8 slots) is the scroller's width less a 28 px peek of the next day, and a
      // part day gets its share, so every slot is the same width. From sm up the days share the
      // width by their number of slots.
      className="relative shrink-0 grow-0 snap-start basis-[calc((100%-28px)*var(--cols)/8)] sm:shrink sm:basis-0 sm:[flex-grow:var(--cols)] sm:min-w-[calc(var(--cols)*26px)] border-l border-rule first:border-l-0"
      style={{ ['--cols' as string]: n } as React.CSSProperties}
      data-forecast-day={day.key}
    >
      <div style={{ height: ROW.day }} className="flex items-end px-2 pb-1 text-[13px] font-semibold text-ink2 whitespace-nowrap">
        {/* A day of one or two slots (the rest of today) is too narrow for the date: the weekday alone. */}
        {n <= 2 ? day.label.split(',')[0] : day.label}
      </div>

      {/* Column highlights: the chosen slot, or the hour picked on the 48-hour charts. */}
      {scrubCol !== null && chosenCol === null && (
        <div className="pointer-events-none absolute bottom-0 bg-sea-navy/[0.05]" style={{ top: TOP, left: `${scrubCol * colPct}%`, width: `${colPct}%` }} />
      )}
      {chosenCol !== null && (
        <div className="pointer-events-none absolute bottom-0 bg-sea-navy/[0.08] border-x border-ink2/30" style={{ top: TOP, left: `${chosenCol * colPct}%`, width: `${colPct}%` }} data-forecast-chosen />
      )}

      <Cols n={n} h={ROW.time}>
        {day.cols.map((c) => <div key={c.t} className="text-center text-[10px] leading-4 text-ink2-muted tabular-nums">{c.label}</div>)}
      </Cols>
      <Cols n={n} h={ROW.rating} gap>
        {day.cols.map((c) => <div key={c.t} className={`self-center h-[6px] rounded-[1px] ${SCALE_BG[c.scale]}`} />)}
      </Cols>
      <Cols n={n} h={ROW.surf} gap>
        {day.cols.map((c) => (
          <div key={c.t} className="flex flex-col items-stretch justify-end h-full pb-1">
            <span className="text-center text-[10px] leading-3 font-semibold text-ink2 tabular-nums mb-0.5">{c.surfText}</span>
            {c.surf !== null && <div className={`rounded-t-[2px] ${SCALE_BG[c.scale]}`} style={{ height: Math.max(2, Math.round(c.surf * 40)) }} />}
          </div>
        ))}
      </Cols>
      <Cols n={n} h={ROW.wind} gap>
        {day.cols.map((c) => (
          <div key={c.t} className="flex flex-col items-center justify-end h-full pb-1">
            {c.windDir !== null && (
              <svg width="12" height="12" viewBox="0 0 12 12" aria-hidden className="mb-0.5" style={{ transform: `rotate(${(c.windDir + 180) % 360}deg)`, color: WIND_ARROW[c.windKind] }}>
                <path d="M6 1 L10 9 L6 7 L2 9 Z" fill="currentColor" />
              </svg>
            )}
            <span className="text-[10px] leading-3 text-ink2 tabular-nums mb-0.5">{c.windText}</span>
            {c.wind !== null && <div className="w-full rounded-t-[2px]" style={{ height: Math.max(2, Math.round(c.wind * 18)), background: WIND_BAR[c.windKind] }} />}
          </div>
        ))}
      </Cols>
      <div className="relative" style={{ height: ROW.tide }}>
        {path && (
          <svg className="absolute inset-x-0 top-[14px] w-full h-[34px]" viewBox="0 0 1000 100" preserveAspectRatio="none" aria-hidden>
            <path d={`${path} L1000,100 L0,100 Z`} fill="#14B8A6" fillOpacity="0.14" stroke="none" />
            <path d={path} fill="none" stroke="#0F9488" strokeWidth="2" vectorEffect="non-scaling-stroke" />
          </svg>
        )}
        {day.turns.map((tr) => {
          const top = 14 + (1 - tr.y) * 34;
          // The label stays inside the day; the dot sits on the curve.
          // Shifting the label left by its own width times x keeps it inside the day at both edges.
          const labelLeft = tr.x * 100;
          return (
            <span key={tr.text + tr.x} className="pointer-events-none" data-tide-turn={tr.kind}>
              <span className="absolute block w-[5px] h-[5px] -ml-[2.5px] -mt-[2.5px] rounded-full bg-[#0F766E]" style={{ left: `${tr.x * 100}%`, top }} />
              <span
                className="absolute whitespace-nowrap text-[10px] leading-3 font-semibold text-[#0F766E]"
                style={{ left: `${labelLeft}%`, transform: `translateX(-${labelLeft}%)`, top: tr.kind === 'high' ? Math.max(0, top - 15) : Math.min(ROW.tide - 12, top + 4) }}
              >
                {tr.text}
              </span>
            </span>
          );
        })}
      </div>

      {/* Hit areas: one per column, over every row. */}
      <div className="absolute inset-x-0 bottom-0 grid" style={{ top: TOP, gridTemplateColumns: `repeat(${n}, minmax(0, 1fr))` }}>
        {day.cols.map((c, ci) => (
          <div
            key={c.t}
            className="cursor-crosshair"
            onPointerEnter={(e) => { if (e.pointerType === 'mouse') onPick(ci, true); }}
            onPointerDown={(e) => { pressType.current = e.pointerType; }}
            onClick={() => { if (pressType.current !== 'mouse') onPick(ci, false); }}
            data-forecast-col={c.t}
          />
        ))}
      </div>
    </div>
  );
}

function Cols({ n, h, gap = false, children }: { n: number; h: number; gap?: boolean; children: React.ReactNode }) {
  return (
    <div className={`grid ${gap ? 'gap-x-[3px] px-[2px]' : ''}`} style={{ height: h, gridTemplateColumns: `repeat(${n}, minmax(0, 1fr))` }}>
      {children}
    </div>
  );
}

/** The day's tide as an SVG path in a 1000 x 100 box (y down). */
function tidePath(pts: { x: number; y: number }[]): string | null {
  if (pts.length < 2) return null;
  return pts.map((p, i) => `${i ? 'L' : 'M'}${(p.x * 1000).toFixed(1)},${((1 - p.y) * 100).toFixed(1)}`).join(' ');
}
