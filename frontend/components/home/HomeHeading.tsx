import Link from 'next/link';

/**
 * A homepage section heading in the 2026 design: Barlow Condensed, sentence case (no all-caps
 * labels), with its link on the right; `shortLink` is the link's phone wording.
 */
export function HomeHeading({ id, title, href, link, shortLink }: {
  id?: string;
  title: string;
  href?: string;
  link?: string;
  shortLink?: string;
}) {
  return (
    <div className="flex items-end justify-between gap-4 mb-3">
      <h2 id={id} className="font-cond font-bold text-[25px] lg:text-[30px] leading-none text-ink2">{title}</h2>
      {href && link && (
        <Link href={href} className="inline-flex items-center min-h-[44px] -mb-3 text-[15px] text-link hover:underline">
          {shortLink ? (
            <>
              <span className="lg:hidden">{shortLink}</span>
              <span className="hidden lg:inline">{link}</span>
            </>
          ) : link}
        </Link>
      )}
    </div>
  );
}
