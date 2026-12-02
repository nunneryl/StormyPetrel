import type { NewsItem } from '@/lib/newsCore';
import { SectionHeader } from './SectionHeader';

/**
 * The homepage's surf news (lib/newsCore.ts): links out to the publishers, never their text.
 *
 * docs/ux_principles.md:
 *   Jakob: a swipeable row of cards on a phone, as news apps do, the next card's edge showing so
 *     it is clear there are more; no auto-rotation. Three to a row on a wide screen.
 *   Doherty: every image has a fixed 16:9 box (nothing shifts as it loads) and loads lazily; the
 *     images are the publishers' own, hotlinked, with no referrer sent.
 *   Cognitive load: six at most, headline, source and date only.
 *   Serial position: last on the page, below the forecast content people come for.
 *   Fitts: the whole card is the link.
 */
function fmtDate(iso: string): string {
  return new Intl.DateTimeFormat('en-US', { month: 'short', day: 'numeric', timeZone: 'UTC' }).format(new Date(iso));
}

export function SurfNews({ items }: { items: NewsItem[] }) {
  if (items.length === 0) return null;
  return (
    <section className="mb-10" data-surf-news>
      <SectionHeader title="Surf news" />
      <div className="-mx-4 px-4 sm:mx-0 sm:px-0">
        <ul className="flex gap-3 overflow-x-auto snap-x snap-mandatory pb-2 scrollbar-hidden sm:grid sm:grid-cols-2 lg:grid-cols-3 sm:overflow-visible">
          {items.map((n) => (
            <li key={n.link} className="w-[78%] shrink-0 snap-start sm:w-auto">
              <a
                href={n.link}
                target="_blank"
                rel="noopener noreferrer"
                className="block h-full rounded-xl border border-ink-600 bg-white shadow-card overflow-hidden hover:border-cyan-500 transition group"
                data-news-item
              >
                {n.image && (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img
                    src={n.image}
                    alt=""
                    width={320}
                    height={180}
                    loading="lazy"
                    decoding="async"
                    referrerPolicy="no-referrer"
                    className="block w-full aspect-[16/9] object-cover bg-ink-800"
                  />
                )}
                <div className="p-3">
                  <div className="font-semibold text-sm text-text-primary leading-snug line-clamp-3 group-hover:text-cyan-600">{n.title}</div>
                  <div className="mt-1.5 text-xs text-text-muted">
                    {n.source} · {fmtDate(n.date)}
                  </div>
                </div>
              </a>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}
