import { sparkPaths } from '@/lib/sparkline';

// The region list's sparkline, drawn as plain SVG with the geometry recharts drew (lib/sparkline.ts),
// so the region page no longer loads the charts library for it. The box is 100 units wide and
// stretched to the container (preserveAspectRatio none): the monotone curve keeps its shape under
// that stretch, and the stroke keeps its 1.5 px width (non-scaling-stroke).
const VIEW_W = 100;

export function Sparkline({
  values,
  color = '#38BDF8',
  height = 32,
  className = '',
}: {
  values: number[];
  color?: string;
  height?: number;
  className?: string;
}) {
  const { line, area } = sparkPaths(values, VIEW_W, height);
  const id = `spark-${color.replace('#', '')}`;
  return (
    <div className={className} style={{ height, width: '100%' }}>
      {line && (
        <svg
          width="100%"
          height={height}
          viewBox={`0 0 ${VIEW_W} ${height}`}
          preserveAspectRatio="none"
          style={{ display: 'block' }}
          aria-hidden="true"
        >
          <defs>
            <linearGradient id={id} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={color} stopOpacity={0.6} />
              <stop offset="100%" stopColor={color} stopOpacity={0.05} />
            </linearGradient>
          </defs>
          <path d={area} fill={`url(#${id})`} fillOpacity={0.6} stroke="none" />
          <path d={line} fill="none" stroke={color} strokeWidth={1.5} vectorEffect="non-scaling-stroke" />
        </svg>
      )}
    </div>
  );
}

/** Simple horizontal "energy bar" — used in the partition card to show
 *  relative contribution of each swell partition. Width is a fraction of
 *  the cell, color is the partition's brand color. */
export function EnergyBar({
  fraction,
  color = '#38BDF8',
  className = '',
}: {
  fraction: number; // 0..1
  color?: string;
  className?: string;
}) {
  const w = Math.max(0, Math.min(1, fraction));
  return (
    <div className={`relative h-1.5 rounded-full bg-ink-700 overflow-hidden ${className}`}>
      <div
        className="absolute inset-y-0 left-0 rounded-full"
        style={{ width: `${w * 100}%`, background: color }}
      />
    </div>
  );
}
