import { WideScroll } from '@/components/WideScroll';
// Vertical stack of four layer cards showing the forecast chain from the weather model down to
// the star rating, as this site builds it: no human step (the rating is computed the same way at
// every spot; visitor reports never feed it). No interactivity — pure SVG, server-renderable.

type LayerProps = {
  num: number;
  color: string;
  title: string;
  description: string;
};

function Layer({ num, color, title, description }: LayerProps) {
  return (
    <g>
      <rect
        x="20"
        y="0"
        width="640"
        height="60"
        rx="8"
        fill="#F8FAFC"
        stroke="#E2E8F0"
        strokeWidth="0.5"
      />
      <circle cx="55" cy="30" r="18" fill={color} />
      <text
        x="55"
        y="35"
        textAnchor="middle"
        fill="#FFFFFF"
        fontSize="14"
        fontWeight="500"
      >
        {num}
      </text>
      <text x="90" y="24" fontSize="15" fontWeight="500" fill="#1E293B">
        {title}
      </text>
      <text x="90" y="42" fontSize="12" fill="#64748B">
        {description}
      </text>
    </g>
  );
}

function FlowLabel({ y, text }: { y: number; text: string }) {
  return (
    <g transform={`translate(340, ${y})`}>
      <text
        x="0"
        y="0"
        textAnchor="middle"
        fontSize="11"
        fontStyle="italic"
        fill="#64748B"
      >
        {text}
      </text>
      <line x1="0" y1="5" x2="0" y2="20" stroke="#CBD5E1" strokeWidth="1.5" />
      <polygon points="-4,15 0,22 4,15" fill="#CBD5E1" />
    </g>
  );
}

const LAYERS = [
  {
    num: 1,
    color: '#185FA5',
    title: 'Weather model',
    description: 'GFS across the ocean, HRRR at U.S. coasts — predicts the wind',
    flow: 'wind forecast',
  },
  {
    num: 2,
    color: '#1D9E75',
    title: 'Global wave model',
    description: 'WAVEWATCH III — grows and propagates waves across the ocean',
    flow: 'open-ocean swell: size, period, direction',
  },
  {
    num: 3,
    color: '#0F6E56',
    title: 'Nearshore wave model',
    description: 'NOAA NWPS (SWAN) — bends and shoals the swell over your coast',
    flow: 'surf height at the spot',
  },
  {
    num: 4,
    color: '#BA7517',
    title: 'Wind, tide and the spot',
    description: 'Local wind, NOAA tides and each spot’s own geometry, scored the same way everywhere',
    flow: 'star rating',
  },
];

export function ForecastPipelineDiagram() {
  return (
    <div className="my-6 rounded-xl border border-ink-600 bg-white shadow-card p-4 sm:p-5">
      <WideScroll minWidth={620}>
        <svg viewBox="0 0 680 490" className="block w-full h-auto" role="img">
          <title>Forecast pipeline</title>
          <desc>
            Vertical flow showing how a surf forecast is built from atmospheric
            models down to a star rating.
          </desc>
          {LAYERS.map((layer, i) => (
            <g key={layer.num}>
              <g transform={`translate(0, ${20 + i * 100})`}>
                <Layer
                  num={layer.num}
                  color={layer.color}
                  title={layer.title}
                  description={layer.description}
                />
              </g>
              <FlowLabel y={95 + i * 100} text={layer.flow} />
            </g>
          ))}
          <rect
            x="200"
            y="440"
            width="280"
            height="38"
            rx="19"
            fill="#185FA5"
            stroke="#0F4B85"
            strokeWidth="0.5"
          />
          <text
            x="340"
            y="464"
            textAnchor="middle"
            fontSize="15"
            fontWeight="500"
            fill="#FFFFFF"
          >
            ⭐ &ldquo;3&ndash;4 ft, 3 stars&rdquo;
          </text>
        </svg>
      </WideScroll>
    </div>
  );
}
