'use client';

import { useId, useState } from 'react';

/**
 * ON A PHONE, THE DESCRIPTION'S FIRST PARAGRAPH ONLY, THE REST BEHIND "More", so the tiles reach
 * the first screen. Under 640 px (Tailwind's sm) the rest is hidden by CSS until "More" is tapped;
 * from sm up it is always shown and the button is not. The text is in the served HTML either way
 * (hidden, not left out), so search and a reader with no script see all of it, and nothing moves
 * once the page loads: the server and the first client render agree (closed).
 */
export function DescriptionMore({ children }: { children: React.ReactNode }) {
  const [open, setOpen] = useState(false);
  const id = useId();
  return (
    <>
      <div id={id} className={`space-y-3 ${open ? '' : 'max-sm:hidden'}`} data-description-more>
        {children}
      </div>
      <button
        type="button"
        className="sm:hidden tap-44 text-[15px] text-link hover:underline"
        aria-expanded={open}
        aria-controls={id}
        onClick={() => setOpen((o) => !o)}
      >
        {open ? 'Less' : 'More'}
      </button>
    </>
  );
}
