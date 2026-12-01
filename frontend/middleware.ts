import { NextResponse, type NextRequest } from 'next/server';
import { checkBasicAuth } from './lib/adminAuth';
import { slugFromSegment } from './lib/regionSlug';

// /admin is behind HTTP basic auth: any username, the password is ADMIN_PASSWORD
// (lib/adminAuth.ts). With ADMIN_PASSWORD unset nobody gets in.
function admin(req: NextRequest): NextResponse {
  const verdict = checkBasicAuth(req.headers.get('authorization'), process.env.ADMIN_PASSWORD);
  if (verdict === 'ok') return NextResponse.next();
  const headers: Record<string, string> = { 'x-robots-tag': 'noindex, nofollow', 'cache-control': 'no-store' };
  if (verdict === 'disabled') return new NextResponse('Admin is not configured.', { status: 503, headers });
  return new NextResponse('Authentication required.', {
    status: 401,
    headers: { ...headers, 'www-authenticate': 'Basic realm="Stormy Petrel admin", charset="UTF-8"' },
  });
}

// /region/<anything but its slug> -> 308 to /region/<slug> (lib/regionSlug.ts): the old
// /region/new%20jersey links and search results, and any capitalised spelling. A segment that is
// not a region name at all is left for the page to 404.
function region(req: NextRequest): NextResponse {
  const segment = req.nextUrl.pathname.slice('/region/'.length);
  if (!segment || segment.includes('/')) return NextResponse.next();
  const slug = slugFromSegment(segment);
  if (slug === null || slug === segment) return NextResponse.next();
  const url = req.nextUrl.clone();
  url.pathname = `/region/${slug}`;
  return NextResponse.redirect(url, 308);
}

export function middleware(req: NextRequest): NextResponse {
  if (req.nextUrl.pathname.startsWith('/region/')) return region(req);
  return admin(req);
}

export const config = { matcher: ['/admin', '/admin/:path*', '/region/:path*'] };
