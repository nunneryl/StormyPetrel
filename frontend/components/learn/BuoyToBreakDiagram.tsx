import { WideScroll } from '@/components/WideScroll';
import EXAMPLES from '@/lib/surfHeightExamples.json';
// A cross-section from an offshore buoy to the break: where the buoy measures, where the
// nearshore model's height is read (EXAMPLES.depth_m deep), and where the wave breaks
// (EXAMPLES.gamma of the depth). Not to scale. Pure SVG, server-renderable.

const BLUE = '#185FA5';
const GREEN = '#0F6E56';
const AMBER = '#BA7517';
const MUTED = '#64748B';
const INK = '#1E293B';

function Marker({ x, n, color, title, lines }: { x: number; n: number; color: string; title: string; lines: string[] }) {
  return (
    <g>
      <line x1={x} y1={58} x2={x} y2={92} stroke={color} strokeWidth="1.5" strokeDasharray="3 3" />
      <circle cx={x} cy={40} r={13} fill={color} />
      <text x={x} y={45} textAnchor="middle" fontSize="13" fontWeight="600" fill="#FFFFFF">{n}</text>
      <text x={x} y={232} textAnchor="middle" fontSize="13" fontWeight="600" fill={INK}>{title}</text>
      {lines.map((l, i) => (
        <text key={l} x={x} y={250 + i * 16} textAnchor="middle" fontSize="12" fill={MUTED}>{l}</text>
      ))}
    </g>
  );
}

export function BuoyToBreakDiagram() {
  const breakPct = Math.round(EXAMPLES.scale * 100);
  return (
    <figure className="my-6 rounded-xl border border-ink-600 bg-white shadow-card p-4 sm:p-5">
      <WideScroll minWidth={620}>
        <svg viewBox="0 0 680 300" className="block w-full h-auto" role="img">
          <title>From the buoy to the break</title>
          <desc>
            A cross-section of the sea from an offshore buoy to the beach. The buoy measures the
            waves out at sea. The nearshore model gives a height {EXAMPLES.depth_m} m deep just off
            the spot. The wave grows as the water gets shallower and breaks when it is about{' '}
            {EXAMPLES.gamma} times as high as the water is deep; the surf height is {breakPct}% of
            that breaking height.
          </desc>
          {/* sea and seabed */}
          <path d="M0 100 H680" stroke="#94A3B8" strokeWidth="1" />
          <path d="M0 200 L300 196 L470 160 L560 120 L620 100 L680 92 V215 H0 Z" fill="#E7DCC6" />
          <path d="M0 100 H620 L560 120 L470 160 L300 196 L0 200 Z" fill="#DCEBF7" />
          {/* waves, growing toward the beach */}
          <path d="M20 100 q10 -6 20 0 t20 0 t20 0 t20 0 t20 0 t20 0" fill="none" stroke={BLUE} strokeWidth="2" />
          <path d="M360 100 q12 -10 24 0 t24 0 t24 0" fill="none" stroke={GREEN} strokeWidth="2" />
          <path d="M520 100 q10 -22 26 -24 q10 2 6 10 q-6 8 -6 14" fill="none" stroke={AMBER} strokeWidth="2.5" />
          {/* buoy */}
          <rect x="114" y="86" width="12" height="14" rx="2" fill="#EAB308" stroke="#A16207" />
          <line x1="120" y1="86" x2="120" y2="70" stroke="#A16207" strokeWidth="1.5" />
          <line x1="120" y1="100" x2="120" y2="199" stroke="#94A3B8" strokeWidth="1" strokeDasharray="2 3" />
          <text x="300" y="128" textAnchor="middle" fontSize="12" fill={MUTED}>tens of km, not to scale</text>
          <text x="430" y="150" textAnchor="middle" fontSize="12" fill={MUTED}>{EXAMPLES.depth_m} m deep</text>
          <Marker x={120} n={1} color={BLUE} title="The buoy" lines={['Hs: every wave there,', 'out at sea']} />
          <Marker x={410} n={2} color={GREEN} title="Just off the spot" lines={['The nearshore model’s', `height, ${EXAMPLES.depth_m} m deep`]} />
          <Marker x={570} n={3} color={AMBER} title="The break" lines={[`Breaks at ${EXAMPLES.gamma} × depth;`, `surf height = ${breakPct}%`]} />
        </svg>
      </WideScroll>
      <figcaption className="mt-3 text-sm text-text-secondary text-center">
        The buoy and the surf height measure the waves in different places. Not to scale.
      </figcaption>
    </figure>
  );
}
