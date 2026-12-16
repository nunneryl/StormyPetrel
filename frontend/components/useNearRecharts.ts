'use client';

/**
 * THE CHARTS LIBRARY, LOADED WHEN A CHART COMES NEAR THE SCREEN.
 *
 * The spot page's three 48-hour charts (SwellChart, WindChart, TideChart) are the only things on
 * it that use recharts, about 100 KiB of script, and they sit below the first screen. Each chart
 * keeps its frame, hover layer and caption in the page as before; only the plot inside waits for
 * this hook, which loads recharts once the chart's box is within NEAR of the viewport (or at once
 * where IntersectionObserver is missing; never for a render with no box). Until then the box is the same fixed-height frame the
 * server always sent (recharts' ResponsiveContainer draws nothing before it can measure), so
 * nothing moves when the plot appears.
 *
 * One import for the whole page: the module promise is shared, so the second and third charts
 * get the same load.
 */
import { useEffect, useState, type RefObject } from 'react';

type Recharts = typeof import('recharts');

/** How far outside the viewport a chart starts loading: about a screen ahead on a phone. */
export const NEAR = '600px 0px';

let loaded: Recharts | null = null;
let pending: Promise<Recharts> | null = null;
function load(): Promise<Recharts> {
  pending ??= import('recharts').then((m) => (loaded = m));
  return pending;
}

/** recharts, once *ref*'s element has come within NEAR of the viewport; null until then. */
export function useNearRecharts(ref: RefObject<Element | null>): Recharts | null {
  const [mod, setMod] = useState<Recharts | null>(null);
  useEffect(() => {
    if (mod) return;
    let live = true;
    const go = () => {
      void load().then((m) => {
        if (live) setMod(m);
      });
    };
    if (loaded) {
      setMod(loaded);
      return;
    }
    const el = ref.current;
    // No box on this render (a chart showing "No tide data", or a parent whose child draws the
    // plot): nothing to load for.
    if (!el) return;
    if (typeof IntersectionObserver === 'undefined') {
      go();
      return () => {
        live = false;
      };
    }
    const io = new IntersectionObserver(
      (entries) => {
        if (entries.some((e) => e.isIntersecting)) {
          io.disconnect();
          go();
        }
      },
      { rootMargin: NEAR },
    );
    io.observe(el);
    return () => {
      live = false;
      io.disconnect();
    };
  }, [mod, ref]);
  return mod;
}
