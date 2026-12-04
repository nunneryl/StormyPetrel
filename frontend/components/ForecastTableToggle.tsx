'use client';

import { useId, useState } from 'react';

/**
 * The hour-by-hour table behind "Show table", collapsed by default. The table is always in the
 * page's HTML (hidden until opened), so it is there for search engines and for anyone who wants
 * every number; opening it is the only thing that changes the layout, and only on request.
 */
export function ForecastTableToggle({ children }: { children: React.ReactNode }) {
  const [open, setOpen] = useState(false);
  const id = useId();
  return (
    <div data-forecast-table-toggle>
      <div className="flex justify-end">
        <button
          type="button"
          className="tap-44 inline-flex items-center min-h-[44px] px-1 text-[14px] font-medium text-link underline underline-offset-4 decoration-link/40 hover:decoration-link"
          aria-expanded={open}
          aria-controls={id}
          onClick={() => setOpen((o) => !o)}
        >
          {open ? 'Hide table' : 'Show table'}
        </button>
      </div>
      <div id={id} hidden={!open} className="mt-1">
        {children}
      </div>
    </div>
  );
}
