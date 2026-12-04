import { NextRequest, NextResponse } from 'next/server';

const PRIVATE_OPERATIONAL_PATHS = [
  '/',
  '/alerts',
  '/cameras',
  '/live',
  '/map',
  '/vehicles',
  '/watchlist',
  '/audit',
  '/admin',
];

function isPrivateOperationalRoute(pathname: string): boolean {
  if (pathname === '/') return true;
  return PRIVATE_OPERATIONAL_PATHS.some(
    (prefix) => prefix !== '/' && (pathname === prefix || pathname.startsWith(`${prefix}/`))
  );
}

export function middleware(request: NextRequest) {
  const response = NextResponse.next();
  const { pathname } = request.nextUrl;

  response.headers.set('X-Content-Type-Options', 'nosniff');
  response.headers.set('Referrer-Policy', 'strict-origin-when-cross-origin');
  response.headers.set('X-Frame-Options', 'DENY');

  if (isPrivateOperationalRoute(pathname)) {
    response.headers.set('X-Robots-Tag', 'noindex, nofollow, noarchive');
    response.headers.set('Cache-Control', 'no-store, no-cache, must-revalidate, private');
  }

  return response;
}

export const config = {
  matcher: ['/((?!_next/static|_next/image|favicon.ico|robots.txt|sitemap.xml).*)'],
};
