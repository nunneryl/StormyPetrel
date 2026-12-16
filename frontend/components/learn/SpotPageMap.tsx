/**
 * A MAP OF THE SPOT PAGE (/learn/how-to-read-a-spot-page): its sections in order down a phone
 * screen, each numbered and linked to the part of the article that explains it.
 *
 * A drawing of the layout, not a copy of a forecast: it shows where things are, so it stays true
 * whatever the surf is doing. The live page is a link away (EXAMPLE_SPOT). The order and the
 * names are the spot page's (app/spot/[slug]/page.tsx); lib/learnPages.test.mts holds the
 * sections to the article's headings.
 */
export type PageSection = { n: number; id: string; name: string; tall: number };

export const SPOT_PAGE_SECTIONS: PageSection[] = [
  { n: 1, id: 'the-top', name: 'Name, rating and model run', tall: 3 },
  { n: 2, id: 'the-description', name: 'What the spot is', tall: 2 },
  { n: 3, id: 'the-tiles', name: 'Right now: five tiles', tall: 4 },
  { n: 4, id: 'the-surf-report', name: 'How big were most waves?', tall: 2 },
  { n: 5, id: 'the-swell-breakdown', name: 'Swell breakdown', tall: 3 },
  { n: 6, id: 'the-cam', name: 'Surf cam', tall: 2 },
  { n: 7, id: 'the-charts', name: 'Next 48 hours: three charts', tall: 3 },
  { n: 8, id: 'the-info-cards', name: 'Spot info, optimal conditions, nearest buoy', tall: 3 },
  { n: 9, id: 'the-forecast', name: 'The forecast, day by day and hour by hour', tall: 4 },
  { n: 10, id: 'the-bottom', name: 'Links at the bottom', tall: 1 },
];

export function SpotPageMap() {
  return (
    <figure className="my-6" data-spot-page-map>
      <div className="mx-auto w-full max-w-[300px] rounded-[28px] border-[6px] border-ink-600 bg-white p-2 shadow-card">
        <div className="h-6 rounded-t-[18px] bg-sea-navy" aria-hidden />
        <ol className="mt-2 space-y-1.5">
          {SPOT_PAGE_SECTIONS.map((s) => (
            <li key={s.id}>
              <a
                href={`#${s.id}`}
                className="tap-44 flex items-start gap-2 rounded-md border border-ink-600 bg-ink-900/40 px-2 py-1.5 text-left text-[13px] leading-snug text-text-primary hover:border-cyan-500"
                style={{ minHeight: `${18 + s.tall * 8}px` }}
              >
                <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-cyan-600 text-[11px] font-bold text-white">
                  {s.n}
                </span>
                <span>{s.name}</span>
              </a>
            </li>
          ))}
        </ol>
      </div>
      <figcaption className="mt-2 text-center text-sm text-text-secondary">
        A spot page from top to bottom on a phone. On a wider screen the cam sits above the tiles.
        Tap a number to jump to it.
      </figcaption>
    </figure>
  );
}
