'use client';

import { useMemo, useState } from 'react';
import Link from 'next/link';
// IMPORTANT: this is a client component, so it must NOT import from
// '@/lib/cams' — that file pulls in the Supabase client and would
// drag the server SDK into the browser bundle. Import pure types +
// helpers from '@/lib/cam-utils' instead.
import type { CamCardFields } from '@/lib/cam-utils';
import {
  camCredit,
  camWatchUrl,
  groupByRegion,
  isCamDown,
  providerLabel,
  REGION_OTHER,
} from '@/lib/cam-utils';
// Pure string helpers, no Supabase client — safe in a client component.
import { fmtHeightRange } from '@/lib/formatting';
import { regionHref } from '@/lib/regionSlug';
// Pure too: the type and the label tables, nothing that reaches the database.
import type { HeightBasis } from '@/lib/heightBasis';
import { HeightBasisMark } from './HeightBasisMark';
import { SectionHeader } from './SectionHeader';
import { StarRating } from './StarRating';

const PROVIDER_BG: Record<string, string> = {
  youtube:  'bg-red-100 text-red-700',
  surfchex: 'bg-cyan-100 text-cyan-700',
  explore:  'bg-emerald-100 text-emerald-700',
  hdontap:  'bg-violet-100 text-violet-700',
  nysea:    'bg-amber-100 text-amber-700',
  webcam:   'bg-slate-100 text-slate-700',
};

export type CamSpot = {
  slug: string;
  name: string;
  state: string | null;
  stars: number | null;
  face_ft: number | null;
  /** heightBasis() of the same latest row — see app/cams/page.tsx. */
  height_basis: HeightBasis | null;
};

/** One spot and its cams, main cam first (lib/cam-utils splitCams). */
export type CamRow = {
  spot: CamSpot | null;
  slug: string;
  cams: CamCardFields[];
};

const OTHER = REGION_OTHER;

export function CamsBrowser({ rows }: { rows: CamRow[] }) {
  const [selectedState, setSelectedState] = useState<string | null>(null);
  const [query, setQuery] = useState('');

  // States with at least one spot with a cam, with their counts. Alphabetical so
  // the pill row is scannable.
  const stateCounts = useMemo(() => {
    const counts = new Map<string, number>();
    for (const r of rows) {
      const st = r.spot?.state;
      if (!st) continue;
      counts.set(st, (counts.get(st) ?? 0) + 1);
    }
    return Array.from(counts.entries()).sort((a, b) =>
      a[0].localeCompare(b[0]),
    );
  }, [rows]);

  // Filter (state) + search (spot name OR any of its cam names, case-insensitive substring).
  const groups = useMemo(() => {
    const q = query.trim().toLowerCase();
    const out = rows.filter((r) => {
      if (selectedState && r.spot?.state !== selectedState) return false;
      if (q) {
        const sn = (r.spot?.name ?? '').toLowerCase();
        if (!sn.includes(q) && !r.cams.some((c) => c.cam_name.toLowerCase().includes(q))) return false;
      }
      return true;
    });
    return groupByRegion(out, (r) => r.spot?.state ?? null, (r) => r.spot?.name ?? r.slug);
  }, [rows, selectedState, query]);

  const shown = groups.reduce((n, g) => n + g.rows.length, 0);
  const isFiltered = selectedState !== null || query.trim().length > 0;

  return (
    <>
      <div className="flex flex-wrap items-center gap-1.5">
        <FilterPill
          active={selectedState === null}
          onClick={() => setSelectedState(null)}
          label="All"
          count={rows.length}
        />
        {stateCounts.map(([state, n]) => (
          <FilterPill
            key={state}
            active={selectedState === state}
            onClick={() => setSelectedState(state)}
            label={state}
            count={n}
          />
        ))}
      </div>

      <div className="relative">
        <input
          type="search"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search by spot or cam name…"
          className="w-full rounded-xl border border-ink-600 bg-white px-4 py-2.5 pl-9 text-sm text-text-primary placeholder:text-text-muted focus:outline-none focus:border-cyan-500 transition"
        />
        <SearchIcon className="absolute left-3 top-1/2 -translate-y-1/2 text-text-muted" />
      </div>

      {isFiltered && (
        <div className="text-xs text-text-secondary tabular-nums">
          Showing {shown} of {rows.length} spots
        </div>
      )}

      {shown === 0 ? (
        <div className="rounded-xl border border-ink-600 bg-white p-8 text-center text-text-muted text-sm">
          No cams match your filter.
        </div>
      ) : (
        // One section per region, spots A–Z; one card per spot, its main cam on it. Uniform
        // compact cards — same layout for every provider so the grid stays a tidy matrix.
        <div className="space-y-6">
          {groups.map((g) => (
            <section key={g.state} data-cam-region={g.state}>
              <SectionHeader
                title={g.state}
                right={g.state === OTHER ? undefined : (
                  <Link href={regionHref(g.state)} className="tap-44 text-xs font-bold text-link hover:underline">
                    {g.state} forecast →
                  </Link>
                )}
              />
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
                {g.rows.map((r) => (
                  <CamCard key={r.slug} row={r} />
                ))}
              </div>
            </section>
          ))}
        </div>
      )}
    </>
  );
}

function CamCard({ row }: { row: CamRow }) {
  const { spot } = row;
  const cam = row.cams[0];
  const more = row.cams.length - 1;
  const providerCls = PROVIDER_BG[cam.provider] ?? 'bg-ink-800 text-text-secondary';
  // Offline only when the cam is down (two hard failures since its last ok check); a bot
  // block or rate limit never shows it.
  const down = isCamDown(cam);
  // Every cam is a link-out (nothing is embedded since 2026-12-08): the
  // watch link goes to the owner's page, credited ("Live cam from …").
  const externalUrl = camWatchUrl(cam);
  const internalUrl = `/spot/${row.slug}`;

  return (
    <article className="flex h-full flex-col gap-2 rounded-xl border border-ink-600 bg-white shadow-card p-3.5 hover:border-cyan-500 transition">
      <div className="flex items-start justify-between gap-2">
        <Link
          href={internalUrl}
          className="font-bold text-text-primary hover:text-cyan-600 truncate min-w-0"
        >
          {spot?.name ?? row.slug}
        </Link>
        <span
          className={`shrink-0 inline-flex items-center px-2 py-0.5 rounded text-[10px] font-bold uppercase tracking-widest2 ${providerCls}`}
        >
          {providerLabel(cam.provider)}
        </span>
      </div>

      <div className="flex items-center gap-2 text-xs text-text-secondary min-w-0">
        <span className="truncate">{cam.cam_name}</span>
        {down && (
          <span className="shrink-0 inline-flex items-center px-1.5 py-0.5 rounded text-[10px] font-bold uppercase tracking-widest2 bg-ink-800 text-text-muted">
            Offline
          </span>
        )}
      </div>

      <RatingSwellRow
        stars={spot?.stars ?? null}
        faceFt={spot?.face_ft ?? null}
        basis={spot?.height_basis ?? null}
      />

      <div className="mt-auto pt-1 flex flex-wrap items-center gap-x-4 gap-y-1">
        {externalUrl && (
          <a
            href={externalUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="tap-44 inline-block text-xs font-bold text-cyan-600 hover:underline"
          >
            {camCredit(cam)} →
          </a>
        )}
        {more > 0 && (
          <Link href={internalUrl} className="tap-44 inline-block text-xs font-bold text-cyan-600 hover:underline">
            {more} more cam{more === 1 ? '' : 's'}
          </Link>
        )}
      </div>
    </article>
  );
}

function RatingSwellRow({
  stars,
  faceFt,
  basis,
}: {
  stars: number | null;
  faceFt: number | null;
  basis: HeightBasis | null;
}) {
  if (stars === null && faceFt === null) return null;
  return (
    <div className="flex items-center gap-2 text-xs">
      {stars !== null && <StarRating score={stars} size="xs" compact />}
      {faceFt !== null && (
        <span className="font-bold text-text-primary tabular-nums">
          {fmtHeightRange(faceFt)}
        </span>
      )}
      {faceFt !== null && <HeightBasisMark basis={basis} />}
    </div>
  );
}

function FilterPill({
  active,
  onClick,
  label,
  count,
}: {
  active: boolean;
  onClick: () => void;
  label: string;
  count: number;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[11px] font-bold transition ${
        active
          ? 'bg-cyan-500 text-white'
          : 'bg-ink-800 text-text-secondary hover:text-text-primary hover:bg-ink-700'
      }`}
    >
      {label}
      <span
        className={`tabular-nums ${
          active ? 'text-white/70' : 'text-text-muted'
        }`}
      >
        {count}
      </span>
    </button>
  );
}

function SearchIcon({ className = '' }: { className?: string }) {
  return (
    <svg
      width="15"
      height="15"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
      aria-hidden
    >
      <circle cx="11" cy="11" r="7" />
      <line x1="21" y1="21" x2="16.65" y2="16.65" />
    </svg>
  );
}
