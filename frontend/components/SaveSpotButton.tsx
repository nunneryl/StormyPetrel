'use client';

import { useState } from 'react';
import { useMySpots } from '@/lib/useMySpots';

/**
 * The heart that saves a spot to "My spots" (lib/mySpots.ts: this browser only, no account).
 * A heart, not a star: stars are the rating everywhere on the site.
 *
 * `labelled` (the spot page header) reads "Save" / "Saved" beside the heart; `icon` (the region
 * list cards) is the heart alone, with the spot's name in its accessible label. Both are a real
 * <button> with aria-pressed, 44 px tall (the icon 44 px square) to tap. On a card it sits beside the card's
 * link, never inside it (a button inside a link is invalid and opens the page on tap).
 */
export function SaveSpotButton({
  slug,
  name,
  variant = 'icon',
  className = '',
}: {
  slug: string;
  name: string;
  variant?: 'icon' | 'labelled';
  className?: string;
}) {
  const { saved, toggle } = useMySpots();
  const [blocked, setBlocked] = useState(false);
  const on = saved.includes(slug);
  const label = on ? `Remove ${name} from My spots` : `Save ${name} to My spots`;
  const title = blocked ? 'This browser is not letting the site save anything' : label;

  return (
    <button
      type="button"
      aria-pressed={on}
      aria-label={variant === 'icon' ? label : undefined}
      title={title}
      data-save-spot={slug}
      onClick={() => setBlocked(!toggle(slug))}
      className={
        variant === 'labelled'
          ? `inline-flex items-center gap-1.5 h-11 px-3.5 rounded-full border text-sm font-medium transition ${
              on
                ? 'border-rose-300 bg-rose-50 text-rose-700 hover:bg-rose-100'
                : 'border-ink-600 bg-white text-text-secondary hover:text-text-primary hover:border-cyan-500'
            } ${className}`
          : `inline-flex items-center justify-center h-11 w-11 rounded-full transition hover:bg-ink-700 ${
              on ? 'text-rose-600' : 'text-text-muted hover:text-text-primary'
            } ${className}`
      }
    >
      <Heart filled={on} />
      {variant === 'labelled' && <span>{blocked ? 'Can’t save here' : on ? 'Saved' : 'Save'}</span>}
    </button>
  );
}

function Heart({ filled }: { filled: boolean }) {
  return (
    <svg
      width="18"
      height="18"
      viewBox="0 0 24 24"
      aria-hidden="true"
      fill={filled ? 'currentColor' : 'none'}
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <path d="M12 20.5s-7.5-4.6-9.3-9.2C1.4 8 3.4 4.5 6.9 4.5c2.1 0 3.6 1.2 5.1 3 1.5-1.8 3-3 5.1-3 3.5 0 5.5 3.5 4.2 6.8-1.8 4.6-9.3 9.2-9.3 9.2z" />
    </svg>
  );
}
