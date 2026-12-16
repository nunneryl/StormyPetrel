'use client';

import { useState } from 'react';
import { StarRating } from '@/components/StarRating';
import { tierFromStars } from '@/lib/ratings';
import { rate, type TidePreference } from '@/lib/ratingRules';

/**
 * "BUILD A RATING" (/learn/what-the-stars-mean): set the waves, the wind, the chop, the tide and
 * the break, and see the stars the site would give, with every score that went into them.
 *
 * THE SAME RULES AS THE RATINGS, not a teaching sketch: lib/ratingRules.ts rate() copies
 * interpret.composite_stars and its factors by value, and the shared cases in
 * lib/ratingRules.cases.json hold the two to the same answers (lib/ratingRules.test.mts and
 * pipeline/tests/test_rating_rules_cases.py).
 *
 * The wind is set as the site names it (offshore ... onshore) by its angle off the spot's
 * offshore direction, and in mph. The tide is "no preference we can vouch for" (neutral, as at
 * most spots), "the spot's tide" or "the wrong tide" for a spot that works at mid tide.
 */
const OFFSHORE = 270;
const WIND_SIDES: { key: string; label: string; off: number }[] = [
  { key: 'offshore', label: 'Offshore', off: 0 },
  { key: 'cross-offshore', label: 'Cross-offshore', off: 45 },
  { key: 'cross', label: 'Cross-shore', off: 90 },
  { key: 'cross-onshore', label: 'Cross-onshore', off: 135 },
  { key: 'onshore', label: 'Onshore', off: 180 },
];
const TIDES: { key: string; label: string; pref: TidePreference; norm: number | null }[] = [
  { key: 'none', label: 'No verified preference', pref: null, norm: null },
  { key: 'right', label: 'Right tide for the spot', pref: 'mid', norm: 0.5 },
  { key: 'wrong', label: 'Wrong tide for the spot', pref: 'mid', norm: 0.1 },
];
const MS_PER_MPH = 1 / 2.23694;

export function RatingBuilder() {
  const [face, setFace] = useState(5);
  const [period, setPeriod] = useState(12);
  const [side, setSide] = useState('offshore');
  const [mph, setMph] = useState(8);
  const [chopPct, setChopPct] = useState(10);
  const [tide, setTide] = useState('none');
  const [beach, setBeach] = useState(false);

  const off = WIND_SIDES.find((w) => w.key === side)?.off ?? 0;
  const t = TIDES.find((x) => x.key === tide) ?? TIDES[0];
  const r = rate({
    faceFt: face, periodS: period, windDir: (OFFSHORE + off) % 360, windSpeedMs: mph * MS_PER_MPH,
    offshoreDeg: OFFSHORE, chopRatio: chopPct / 100, tideNorm: t.norm, tidePreference: t.pref, sandBeach: beach,
  });
  const word = tierFromStars(r.stars).label;
  const n2 = (x: number) => x.toFixed(2);

  return (
    <div className="rounded-xl border border-ink-600 bg-white shadow-card p-4 sm:p-5 my-6" data-rating-builder>
      <div className="text-[11px] uppercase tracking-widest2 font-bold text-text-secondary mb-3">
        Build a rating
      </div>
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-x-5 gap-y-3">
        <Slider label="Wave height we rate" value={face} min={0} max={16} step={0.5} unit=" ft" onChange={setFace} />
        <Slider label="Swell period" value={period} min={5} max={20} step={1} unit=" s" onChange={setPeriod} />
        <Slider label="Wind speed" value={mph} min={0} max={35} step={1} unit=" mph" onChange={setMph} />
        <Slider label="Wind sea (chop)" value={chopPct} min={0} max={100} step={10} unit="%" onChange={setChopPct} />
        <Choice label="Wind" value={side} onChange={setSide} options={WIND_SIDES.map((w) => [w.key, w.label])} />
        <Choice label="Tide" value={tide} onChange={setTide} options={TIDES.map((x) => [x.key, x.label])} />
      </div>
      <label className="tap-44 mt-3 inline-flex items-center gap-2 text-sm text-text-primary">
        <input type="checkbox" checked={beach} onChange={(e) => setBeach(e.target.checked)} className="accent-cyan-600" />
        Sand beach or jetty break
      </label>

      <div className="mt-4 rounded-lg border border-ink-600 bg-ink-900/60 p-3 sm:p-4" aria-live="polite">
        <div className="flex flex-wrap items-center gap-3">
          <StarRating score={r.stars} size="md" showScore />
          <span className="text-sm font-bold text-text-primary">{word}</span>
        </div>
        <table className="mt-3 w-full text-sm tabular-nums">
          <tbody>
            <Row k="Size score" v={r.stars === 0 ? 'under half a foot: FLAT' : n2(r.size)} />
            {beach && <Row k="Beach-break ceiling" v={`× ${n2(r.closeout)}`} />}
            <Row k="Wind score (weight 0.35)" v={n2(r.wind)} />
            <Row k="Chop score (0.25)" v={n2(r.chop)} />
            <Row k="Period score (0.25)" v={n2(r.period)} />
            <Row k="Tide score (0.15)" v={n2(r.tide)} />
            {r.stars > 0 && <Row k="Before rounding" v={n2(r.raw)} />}
            {r.cap < 5 && <Row k="Wind cap" v={`at most ${r.cap} stars`} />}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function Slider({ label, value, min, max, step, unit, onChange }: {
  label: string; value: number; min: number; max: number; step: number; unit: string;
  onChange: (v: number) => void;
}) {
  return (
    <div>
      <div className="flex items-center justify-between text-[12px] text-text-secondary mb-1">
        <span>{label}</span>
        <span className="font-mono tabular-nums text-text-primary font-bold">{value}{unit}</span>
      </div>
      <input
        type="range" min={min} max={max} step={step} value={value}
        onChange={(e) => onChange(Number(e.target.value))}
        className="w-full h-11 accent-cyan-600" aria-label={label}
      />
    </div>
  );
}

function Choice({ label, value, options, onChange }: {
  label: string; value: string; options: [string, string][]; onChange: (v: string) => void;
}) {
  return (
    <label className="block">
      <span className="block text-[12px] text-text-secondary mb-1">{label}</span>
      <select
        value={value} onChange={(e) => onChange(e.target.value)}
        className="w-full min-h-[44px] rounded-lg border border-ink-600 bg-white px-2 text-sm text-text-primary"
      >
        {options.map(([k, l]) => <option key={k} value={k}>{l}</option>)}
      </select>
    </label>
  );
}

function Row({ k, v }: { k: string; v: string }) {
  return (
    <tr>
      <td className="py-0.5 text-text-secondary">{k}</td>
      <td className="py-0.5 text-right text-text-primary">{v}</td>
    </tr>
  );
}
