import type { NewsItem } from '@/lib/newsCore';
import { HomeHeading } from './home/HomeHeading';

/**
 * The homepage's surf news (lib/newsCore.ts): links out to the publishers, never their text.
 *
 * docs/ux_principles.md:
 *   Jakob: a swipeable row of cards on a phone, as news apps do, the next card's edge showing so
 *     it is clear there are more; no auto-rotation. Four across on a wide screen.
 *   Doherty: every image has a fixed 16:10 box (nothing shifts as it loads) and loads lazily; the
 *     images are the publishers' own, hotlinked, with no referrer sent.
 *   Cognitive load: six at most (four on a wide screen), headline, source and date only.
 *   Serial position: below the forecast content people come for.
 *   Fitts: the whole card is the link.
 */
function fmtDate(iso: string): string {
  return new Intl.DateTimeFormat('en-US', { month: 'short', day: 'numeric', timeZone: 'UTC' }).format(new Date(iso));
}

export function SurfNews({ items }: { items: NewsItem[] }) {
  if (items.length === 0) return null;
  return (
    <section data-surf-news aria-labelledby="surf-news-h">
      <HomeHeading id="surf-news-h" title="Surf news" />
      <div className="-mx-4 px-4 sm:mx-0 sm:px-0">
        <ul className="flex gap-4 overflow-x-auto snap-x snap-mandatory pb-2 scrollbar-hidden sm:grid sm:grid-cols-2 lg:grid-cols-4 lg:gap-5 sm:overflow-visible lg:[&>li:nth-child(n+5)]:hidden">
          {items.map((n) => (
            <li key={n.link} className="w-[78%] shrink-0 snap-start sm:w-auto">
              <a
                href={n.link}
                target="_blank"
                rel="noopener noreferrer"
                className="block h-full group"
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
                    className="block w-full aspect-[16/10] object-cover rounded-[3px] bg-rule"
                  />
                )}
                <div className="pt-2.5">
                  <div className="font-semibold text-[16px] text-ink2 leading-snug line-clamp-3 group-hover:text-link group-hover:underline underline-offset-2">{n.title}</div>
                  <div className="mt-1 text-[14px] text-ink2-muted">
                    {n.source}, {fmtDate(n.date)}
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
