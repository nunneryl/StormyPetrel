'use client';

import { useEffect, useMemo, useRef, useState } from 'react';
import { basemap } from '@/lib/basemap';
import { LEARN_SPOT_PRESETS, type LearnSpot } from '@/lib/learn-spots';
import { chopLabel, classifySurface, surfaceTextClass } from '@/lib/ratings';
import { KT_TO_MS, MPH_PER_KT, windClass, windStarCap } from '@/lib/ratingRules';
// Leaflet's stylesheets, bundled with the page rather than fetched from a CDN at run time.
import 'leaflet/dist/leaflet.css';

// Same six presets (the roster's geometry, lib/learn-spots) and the same Leaflet chrome as
// SwellDirectionMap, showing a wind against the spot. Everything it reports is the site's own
// rule, not a teaching approximation:
//   wind class         lib/ratingRules windClass (pipeline/interpret.py wind_class), measured
//                      from the spot's offshore_wind_deg
//   Conditions word    lib/ratings classifySurface, what the spot page's Conditions tile says
//   star cap           lib/ratingRules windStarCap (interpret.wind_star_cap), held to the
//                      pipeline by lib/ratingRules.test.mts
// Speeds are in mph, as the site shows wind, with knots beside them.

const RADIUS_KM = 8;
const D2R = Math.PI / 180;

// --- geodesy -----------------------------------------------------------

function destination(lat: number, lng: number, bearingDeg: number, distKm: number): [number, number] {
  const R = 6371;
  const d = distKm / R;
  const φ1 = lat * D2R;
  const λ1 = lng * D2R;
  const θ = bearingDeg * D2R;
  const φ2 = Math.asin(Math.sin(φ1) * Math.cos(d) + Math.cos(φ1) * Math.sin(d) * Math.cos(θ));
  const λ2 = λ1 + Math.atan2(
    Math.sin(θ) * Math.sin(d) * Math.cos(φ1),
    Math.cos(d) - Math.sin(φ1) * Math.sin(φ2),
  );
  return [φ2 / D2R, λ2 / D2R];
}

function cardinal16(deg: number): string {
  const C = ['N', 'NNE', 'NE', 'ENE', 'E', 'ESE', 'SE', 'SSE',
             'S', 'SSW', 'SW', 'WSW', 'W', 'WNW', 'NW', 'NNW'];
  const n = ((deg % 360) + 360) % 360;
  return C[Math.round(n / 22.5) % 16];
}

// --- the site's verdict ------------------------------------------------

const CLASS_WORD = { offshore: 'Offshore', cross: 'Cross-shore', onshore: 'Onshore' } as const;
const PERIODS = [8, 12, 16];

function capText(cap: number): string {
  if (cap >= 5) return 'No cap';
  return `At most ${cap % 1 ? cap.toFixed(1) : cap.toFixed(0)} star${cap === 1 ? '' : 's'}`;
}

// --- component ---------------------------------------------------------

const SPOT_FACES_COLOR = '#1B5E91';
const WIND_COLOR = '#D85A30';

export function WindDirectionMap() {
  const presets = LEARN_SPOT_PRESETS;
  const [preset, setPreset] = useState<LearnSpot>(presets[0]);
  const [windDir, setWindDir] = useState<number>(270);
  const [windMph, setWindMph] = useState<number>(12);
  const [period, setPeriod] = useState<number>(12);

  const ms = (windMph / MPH_PER_KT) * KT_TO_MS;
  const kt = windMph / MPH_PER_KT;
  const { cls, surface, cap } = useMemo(() => ({
    cls: windClass(windDir, preset.offshoreWindDeg),
    surface: classifySurface(windDir, ms, preset.offshoreWindDeg),
    cap: windStarCap(windDir, ms, preset.offshoreWindDeg, period),
  }), [windDir, ms, preset.offshoreWindDeg, period]);

  // --- Leaflet plumbing -------------------------------------------------
  const containerRef = useRef<HTMLDivElement | null>(null);
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const mapRef = useRef<any>(null);
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const markerRef = useRef<any>(null);
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const orientationRef = useRef<any>(null);
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const windRef = useRef<any>(null);

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;
    let cancelled = false;
    (async () => {
      const leafletNs = await import('leaflet');
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      const L: any = (leafletNs as any).default ?? leafletNs;
      if (cancelled || !containerRef.current) return;

      const map = L.map(containerRef.current, {
        center: [preset.lat, preset.lng],
        zoom: 11,
        zoomControl: false,
        // The tiles' credit (OpenStreetMap, and CARTO when its tiles are used) is required.
        attributionControl: true,
        scrollWheelZoom: false,
      });
      L.control.zoom({ position: 'bottomright' }).addTo(map);
      // CARTO with a key, OpenStreetMap without one, each with the credit its tiles require
      // (lib/basemap.ts). The env var is named in full: Next inlines NEXT_PUBLIC_* only literally.
      const tiles = basemap(process.env.NEXT_PUBLIC_CARTO_BASEMAPS_KEY);
      L.tileLayer(tiles.url, tiles.options).addTo(map);
      mapRef.current = map;

      markerRef.current = L.circleMarker([preset.lat, preset.lng], {
        radius: 7,
        color: '#0F172A',
        weight: 2,
        fillColor: '#FFFFFF',
        fillOpacity: 1,
      }).addTo(map);

      // Spot-faces polyline (solid blue, no arrow head — the line
      // itself reads as "the way the spot points").
      orientationRef.current = L.polyline(
        [
          [preset.lat, preset.lng],
          destination(preset.lat, preset.lng, preset.orientationDeg, RADIUS_KM * 0.8),
        ],
        { color: SPOT_FACES_COLOR, weight: 3 },
      ).addTo(map);

      // Wind polyline — drawn FROM the offshore "wind origin" point
      // TOWARD the spot, so the visual reads as wind arriving at the
      // break. Solid orange, no dash.
      const windOrigin = destination(preset.lat, preset.lng, windDir, RADIUS_KM * 0.8);
      windRef.current = L.polyline(
        [windOrigin, [preset.lat, preset.lng]],
        { color: WIND_COLOR, weight: 3 },
      ).addTo(map);
    })();
    return () => {
      cancelled = true;
      if (mapRef.current) {
        mapRef.current.remove();
        mapRef.current = null;
      }
      markerRef.current = null;
      orientationRef.current = null;
      windRef.current = null;
    };
    // Init runs ONCE — subsequent preset/wind changes go through the
    // two effects below.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Recenter + redraw orientation line on preset change.
  useEffect(() => {
    if (!mapRef.current) return;
    mapRef.current.setView([preset.lat, preset.lng], 11, { animate: true });
    markerRef.current?.setLatLng([preset.lat, preset.lng]);
    orientationRef.current?.setLatLngs([
      [preset.lat, preset.lng],
      destination(preset.lat, preset.lng, preset.orientationDeg, RADIUS_KM * 0.8),
    ]);
  }, [preset]);

  // Redraw the wind polyline whenever the slider moves or the
  // preset changes (the line originates from a point offset against
  // the spot, so it has to follow the spot when the preset does).
  useEffect(() => {
    if (!windRef.current) return;
    const windOrigin = destination(preset.lat, preset.lng, windDir, RADIUS_KM * 0.8);
    windRef.current.setLatLngs([windOrigin, [preset.lat, preset.lng]]);
  }, [windDir, preset]);

  return (
    <div className="rounded-xl border border-ink-600 bg-white shadow-card p-4 sm:p-5 my-6">
      <div className="flex flex-wrap items-center gap-2 mb-4">
        <span className="text-[11px] uppercase tracking-widest2 font-bold text-text-secondary mr-2">
          Spot
        </span>
        {presets.map((p) => {
          const active = p.slug === preset.slug;
          return (
            <button
              key={p.slug}
              type="button"
              onClick={() => setPreset(p)}
              className={`px-2.5 py-1 rounded-full text-[11px] font-bold transition ${
                active
                  ? 'bg-cyan-500 text-white'
                  : 'bg-ink-800 text-text-secondary hover:text-text-primary hover:bg-ink-700'
              }`}
            >
              {p.label}
            </button>
          );
        })}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-[3fr_2fr] gap-4">
        <div>
          <div
            ref={containerRef}
            className="w-full rounded-lg border border-ink-600 overflow-hidden"
            style={{ height: 360 }}
          />

          <div className="mt-3 grid grid-cols-1 sm:grid-cols-2 gap-3">
            <SliderRow
              label="Wind from"
              value={windDir}
              min={0}
              max={359}
              step={1}
              unit="°"
              extra={` (${cardinal16(windDir)})`}
              onChange={setWindDir}
              accent="orange"
            />
            <SliderRow
              label="Wind speed"
              value={windMph}
              min={0}
              max={40}
              step={1}
              unit=" mph"
              extra={` (${kt.toFixed(0)} kt)`}
              onChange={setWindMph}
              accent="cyan"
            />
          </div>
          <div className="mt-3 flex flex-wrap items-center gap-2 text-[11px] text-text-secondary">
            <span>Swell period</span>
            {PERIODS.map((p) => (
              <button
                key={p}
                type="button"
                onClick={() => setPeriod(p)}
                className={`px-2.5 py-1 rounded-full font-bold transition ${
                  p === period ? 'bg-cyan-500 text-white' : 'bg-ink-800 text-text-secondary hover:text-text-primary'
                }`}
              >
                {p} s
              </button>
            ))}
          </div>

          <Legend />
        </div>

        <div className="space-y-3">
          <div className="rounded-lg border border-ink-600 bg-ink-900/60 p-3">
            <div className="text-[10px] uppercase tracking-widest2 text-text-secondary">Conditions</div>
            <div className={`mt-1 text-2xl font-bold ${surfaceTextClass(surface) || 'text-text-primary'}`}>
              {chopLabel(surface)}
            </div>
            <div className="mt-1 text-sm text-text-primary">
              {CLASS_WORD[cls]} at {windMph} mph
            </div>
          </div>

          <div className="rounded-lg border border-ink-600 bg-ink-900/60 p-3">
            <div className="text-[10px] uppercase tracking-widest2 text-text-secondary">Star cap</div>
            <div className="mt-1 text-2xl font-bold text-text-primary">{capText(cap)}</div>
            <div className="mt-1 text-xs text-text-secondary leading-snug">
              The most stars this wind allows on a {period}-second swell, however good the waves
              otherwise are. The same cap our ratings apply.
            </div>
          </div>

          <div className="text-xs text-text-secondary tabular-nums">
            {preset.label}: offshore wind blows from {preset.offshoreWindDeg}° ({cardinal16(preset.offshoreWindDeg)}).
          </div>
        </div>
      </div>
    </div>
  );
}

function SliderRow({
  label, value, min, max, step, unit, extra, onChange, accent,
}: {
  label: string;
  value: number;
  min: number;
  max: number;
  step: number;
  unit: string;
  extra?: string;
  onChange: (v: number) => void;
  accent: 'cyan' | 'orange';
}) {
  return (
    <div>
      <div className="flex items-center justify-between text-[11px] text-text-secondary mb-1">
        <span>{label}</span>
        <span className="font-mono tabular-nums text-text-primary font-bold">
          {value}{unit}{extra ?? ''}
        </span>
      </div>
      <input
        type="range"
        min={min}
        max={max}
        step={step}
        value={value}
        onChange={(e) => onChange(Number(e.target.value))}
        className={accent === 'orange' ? 'w-full accent-orange-500' : 'w-full accent-cyan-600'}
        aria-label={label}
      />
    </div>
  );
}

function Legend() {
  return (
    <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1 text-[11px] text-text-secondary">
      <LegendDot color={SPOT_FACES_COLOR} label="Spot faces seaward" />
      <LegendDot color={WIND_COLOR} label="Wind direction" />
    </div>
  );
}

function LegendDot({ color, label }: { color: string; label: string }) {
  return (
    <span className="inline-flex items-center gap-1.5">
      <span className="inline-block w-5 h-1.5 rounded-sm" style={{ background: color }} />
      {label}
    </span>
  );
}
