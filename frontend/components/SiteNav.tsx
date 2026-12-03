'use client';

import Link from 'next/link';
import Image from 'next/image';
import { useEffect, useState } from 'react';
import { flushSync } from 'react-dom';
import { usePathname } from 'next/navigation';
import { NavSearch } from './NavSearch';
import { useSpotSearchList } from './SpotSearchList';

// The 2026 header (lib/design.ts): six places, in the design's order. Blog and About are in the
// footer (components/SiteFooter.tsx).
const NAV_LINKS = [
  { href: '/my-spots', label: 'My spots' },
  { href: '/map', label: 'Map' },
  { href: '/cams', label: 'Cams' },
  { href: '/reports', label: 'Reports' },
  { href: '/regions', label: 'Regions' },
  { href: '/learn', label: 'Learn' },
];

export function SiteNav() {
  // The one shared list (components/SpotSearchList), provided by the root layout.
  const hasSearch = useSpotSearchList().length > 0;
  const [mobileOpen, setMobileOpen] = useState(false);
  // On a phone the header's search button opens this panel, focused, without the menu.
  const [searchOpen, setSearchOpen] = useState(false);
  const pathname = usePathname();

  useEffect(() => {
    setMobileOpen(false);
    setSearchOpen(false);
  }, [pathname]);

  useEffect(() => {
    if (mobileOpen) document.body.style.overflow = 'hidden';
    else document.body.style.overflow = '';
    return () => {
      document.body.style.overflow = '';
    };
  }, [mobileOpen]);

  return (
    <header className="sticky top-0 z-30 bg-sea-navy text-white font-barlow" data-site-header>
      <div className="mx-auto max-w-[1280px] px-4 sm:px-6 lg:px-10 h-14 lg:h-[70px] flex items-center justify-between gap-6">
        <Link
          href="/"
          className="flex items-center gap-2.5 shrink-0 min-h-[44px]"
          aria-label="Stormy Petrel home"
        >
          {/* The petrel on a white tile (public/brand/logo-home.png, 279x240), shown at 37x32 and
              resized by the image optimizer; width/height hold its space before it loads. */}
          <span className="flex items-center justify-center w-9 h-9 lg:w-11 lg:h-11 rounded-[4px] bg-white overflow-hidden">
            <Image src="/brand/logo-home.png" alt="" width={37} height={32} priority className="w-[30px] lg:w-[37px] h-auto" />
          </span>
          <span className="font-cond font-bold text-[22px] lg:text-[26px] leading-none tracking-[0.005em]">Stormy Petrel</span>
        </Link>

        <div className="hidden lg:flex flex-1 max-w-[460px]">
          {hasSearch && <NavSearch light={false} />}
        </div>

        <nav className="hidden lg:flex items-center gap-1 text-[15px]" aria-label="Main">
          {NAV_LINKS.map((l) => (
            <NavLink key={l.href} href={l.href} pathname={pathname}>
              {l.label}
            </NavLink>
          ))}
        </nav>

        <div className="lg:hidden flex items-center -mr-2">
          {hasSearch && (
            <button
              type="button"
              aria-label={searchOpen ? 'Close search' : 'Search spots'}
              aria-expanded={searchOpen}
              data-mobile-search-button
              onClick={() => {
                const opening = !searchOpen;
                // Render the panel now, inside the tap, and focus its input in the same tap: iOS
                // only raises the keyboard for a focus made within the user's gesture.
                flushSync(() => { setSearchOpen(opening); setMobileOpen(false); });
                if (opening) document.querySelector<HTMLInputElement>('[data-mobile-search-panel] input')?.focus();
              }}
              className="inline-flex items-center justify-center w-11 h-11 rounded-md text-white hover:bg-white/10"
            >
              {searchOpen ? <CloseIcon /> : <SearchGlyph />}
            </button>
          )}
          <button
            type="button"
            aria-label={mobileOpen ? 'Close menu' : 'Open menu'}
            aria-expanded={mobileOpen}
            onClick={() => { setMobileOpen((v) => !v); setSearchOpen(false); }}
            className="inline-flex items-center justify-center w-11 h-11 rounded-md text-white hover:bg-white/10"
          >
            {mobileOpen ? <CloseIcon /> : <BurgerIcon />}
          </button>
        </div>
      </div>

      {searchOpen && (
        <div className="lg:hidden border-t border-sea-line bg-sea-navy px-4 py-3" data-mobile-search-panel>
          <NavSearch light autoFocus />
        </div>
      )}

      {mobileOpen && (
        <div className="lg:hidden border-t border-sea-line bg-sea-navy">
          {hasSearch && (
            <div className="px-4 py-3 border-b border-sea-line">
              <NavSearch light />
            </div>
          )}
          <nav className="px-4 py-2 flex flex-col" aria-label="Main">
            {NAV_LINKS.map((l) => (
              <Link
                key={l.href}
                href={l.href}
                className={`px-2 min-h-[48px] flex items-center text-[17px] rounded-md ${
                  pathname === l.href || pathname?.startsWith(`${l.href}/`)
                    ? 'text-white bg-white/10 font-semibold'
                    : 'text-white hover:bg-white/10'
                }`}
              >
                {l.label}
              </Link>
            ))}
          </nav>
        </div>
      )}
    </header>
  );
}

function NavLink({
  href,
  pathname,
  children,
}: {
  href: string;
  pathname: string | null;
  children: React.ReactNode;
}) {
  const active = pathname === href || pathname?.startsWith(`${href}/`);
  return (
    <Link
      href={href}
      aria-current={active ? 'page' : undefined}
      className={`px-3.5 min-h-[44px] flex items-center rounded-md transition ${
        active ? 'text-white font-semibold underline underline-offset-[6px] decoration-2' : 'text-white/90 hover:text-white hover:bg-white/10'
      }`}
    >
      {children}
    </Link>
  );
}

function SearchGlyph() {
  return (
    <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
      <circle cx="11" cy="11" r="7" />
      <path d="M21 21l-4.3-4.3" />
    </svg>
  );
}

function BurgerIcon() {
  return (
    <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden>
      <path d="M4 7h16M4 12h16M4 17h16" />
    </svg>
  );
}

function CloseIcon() {
  return (
    <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden>
      <path d="M6 6l12 12M6 18L18 6" />
    </svg>
  );
}
