'use client';

import { useEffect, useMemo, useRef, useState } from 'react';
import Link from 'next/link';
import { NO_RESULTS_TEXT, searchSpots } from '@/lib/spotSearch';
import { useSpotSearchList } from './SpotSearchList';

export function NavSearch({
  light = true,
  autoFocus = false,
}: {
  /** Light variant — input on white nav. Kept for symmetry with a future
   *  inverse usage. Currently always light since the nav is white. */
  light?: boolean;
  /** Focus the input on mount: the mobile header's search button opens straight into typing. */
  autoFocus?: boolean;
}) {
  // The one shared list (components/SpotSearchList), provided by the root layout.
  const spots = useSpotSearchList();
  const [q, setQ] = useState('');
  const [open, setOpen] = useState(false);
  const [activeIdx, setActiveIdx] = useState(0);
  const ref = useRef<HTMLDivElement | null>(null);
  const inputRef = useRef<HTMLInputElement | null>(null);

  // Accents and the ʻokina are optional (lib/spotSearch.ts).
  const results = useMemo(() => searchSpots(spots, q), [q, spots]);

  useEffect(() => {
    function onClick(e: MouseEvent) {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    }
    document.addEventListener('mousedown', onClick);
    return () => document.removeEventListener('mousedown', onClick);
  }, []);

  useEffect(() => {
    if (autoFocus) inputRef.current?.focus();
  }, [autoFocus]);

  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        inputRef.current?.focus();
      }
    }
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, []);

  // Light: on a white panel (the phone's search panel, the 404 page). Dark: in the navy header
  // (lib/design.ts), 44px tall (docs/ux_principles.md, Fitts).
  const inputClass = light
    ? 'w-full h-11 pl-10 pr-14 text-base rounded-md bg-white border border-rule text-ink2 placeholder:text-ink2-muted focus:border-link focus:outline-none transition'
    : 'w-full h-11 pl-10 pr-14 text-[15px] rounded-md bg-sea-field border border-sea-line text-white placeholder:text-sea-soft focus:border-white focus:outline-none transition';

  return (
    <div ref={ref} className="relative w-full">
      <div className="relative">
        <span className={`absolute left-3 top-1/2 -translate-y-1/2 ${light ? 'text-ink2-muted' : 'text-sea-soft'}`}>
          <SearchIcon />
        </span>
        <input
          ref={inputRef}
          type="search"
          value={q}
          onChange={(e) => {
            setQ(e.target.value);
            setOpen(true);
            setActiveIdx(0);
          }}
          onFocus={() => setOpen(true)}
          onKeyDown={(e) => {
            if (e.key === 'ArrowDown') {
              e.preventDefault();
              setActiveIdx((i) => Math.min(results.length - 1, i + 1));
            } else if (e.key === 'ArrowUp') {
              e.preventDefault();
              setActiveIdx((i) => Math.max(0, i - 1));
            } else if (e.key === 'Enter' && results[activeIdx]) {
              window.location.href = `/spot/${results[activeIdx].slug}`;
            } else if (e.key === 'Escape') {
              setOpen(false);
            }
          }}
          placeholder="Find a spot: Rincon, Pipe, Manasquan"
          aria-label="Find a spot"
          className={inputClass}
        />
        <kbd className={`hidden lg:flex absolute right-3 top-1/2 -translate-y-1/2 items-center px-1.5 py-0.5 text-[10px] font-mono rounded ${light ? 'text-ink2-muted border border-rule' : 'text-sea-soft border border-sea-line'}`}>
          ⌘K
        </kbd>
      </div>
      {open && q.trim() !== '' && results.length === 0 && (
        <div className="absolute z-40 mt-1 w-full rounded-md border border-ink-600 bg-white shadow-2xl px-3 py-2 text-sm text-text-muted" role="status">
          {NO_RESULTS_TEXT}
        </div>
      )}
      {open && results.length > 0 && (
        <div className="absolute z-40 mt-1 w-full rounded-md border border-ink-600 bg-white shadow-2xl max-h-96 overflow-auto">
          {results.map((r, i) => (
            <Link
              key={r.slug}
              href={`/spot/${r.slug}`}
              onMouseEnter={() => setActiveIdx(i)}
              className={`flex items-center justify-between px-3 py-2 text-sm transition ${
                i === activeIdx ? 'bg-ink-800' : ''
              }`}
              onClick={() => setOpen(false)}
            >
              <span className="font-medium text-text-primary">{r.name}</span>
              <span className="text-xs text-text-muted">{r.state ?? ''}</span>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}

function SearchIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
      <circle cx="11" cy="11" r="7" />
      <path d="M21 21l-4.3-4.3" />
    </svg>
  );
}
