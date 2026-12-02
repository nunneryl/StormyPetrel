'use client';

import { useCallback, useSyncExternalStore } from 'react';
import { MY_SPOTS_KEY, parseMySpots, readMySpots, toggleMySpot, writeMySpots, type StorageLike } from './mySpots';

/**
 * The saved spots (lib/mySpots.ts) as React state, shared by every heart and the homepage's
 * "My spots" section on the page, and by other tabs (the browser's storage event).
 *
 * The server, and the first client render while hydrating, see an empty list
 * (getServerSnapshot), so the static HTML is the same for everyone and nothing mismatches. The
 * saved list appears right after hydration.
 */

const CHANGED = 'stormypetrel:my-spots';
const EMPTY: string[] = [];

function storage(): StorageLike | null {
  try {
    return typeof window === 'undefined' ? null : window.localStorage;
  } catch {
    return null; // some browsers throw on the property itself when site data is blocked
  }
}

// useSyncExternalStore compares snapshots with Object.is, so the parsed list is cached by the
// stored text: the same text always gives the same array.
let cachedRaw: string | null | undefined;
let cachedList: string[] = EMPTY;

function getSnapshot(): string[] {
  let raw: string | null = null;
  try {
    raw = storage()?.getItem(MY_SPOTS_KEY) ?? null;
  } catch {
    raw = null;
  }
  if (raw !== cachedRaw) {
    cachedRaw = raw;
    const parsed = parseMySpots(raw);
    cachedList = parsed.length ? parsed : EMPTY;
  }
  return cachedList;
}

function getServerSnapshot(): string[] {
  return EMPTY;
}

function subscribe(onChange: () => void): () => void {
  const onStorage = (e: StorageEvent) => {
    if (e.key === null || e.key === MY_SPOTS_KEY) onChange();
  };
  window.addEventListener('storage', onStorage);
  window.addEventListener(CHANGED, onChange);
  return () => {
    window.removeEventListener('storage', onStorage);
    window.removeEventListener(CHANGED, onChange);
  };
}

const noSubscribe = () => () => {};

export function useMySpots(): {
  saved: string[];
  /** False on the server and during hydration, when `saved` is the empty server snapshot whatever
   *  the browser holds; true once the browser's own list has been read. */
  ready: boolean;
  /** Saves or unsaves *slug*; false when this browser would not store it. */
  toggle: (slug: string) => boolean;
} {
  const saved = useSyncExternalStore(subscribe, getSnapshot, getServerSnapshot);
  const ready = useSyncExternalStore(noSubscribe, () => true, () => false);
  const toggle = useCallback((slug: string) => {
    const s = storage();
    const ok = writeMySpots(s, toggleMySpot(readMySpots(s), slug));
    if (ok) window.dispatchEvent(new Event(CHANGED));
    return ok;
  }, []);
  return { saved, ready, toggle };
}
