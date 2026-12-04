import React from 'react';
import type { Metadata, Viewport } from 'next';
import '@/styles/globals.css';
import { AuthProvider } from '@/lib/auth/context';
import { NavigationProvider } from '@/lib/navigation/context';

const siteUrl = process.env.NEXT_PUBLIC_SITE_URL || 'http://localhost:3000';

export const viewport: Viewport = {
  width: 'device-width',
  initialScale: 1,
  maximumScale: 5,
  viewportFit: 'cover',
  themeColor: '#070B14',
};

export const metadata: Metadata = {
  metadataBase: new URL(siteUrl),
  title: {
    default: 'NETRAVA Unified CCTV Intelligence Platform',
    template: '%s | NETRAVA',
  },
  description:
    'Mission-critical CCTV federation, ANPR analytics, and institutional traffic command platform.',
  robots: {
    index: false,
    follow: false,
    nocache: true,
  },
  openGraph: {
    type: 'website',
    siteName: 'NETRAVA',
    title: 'NETRAVA Unified CCTV Intelligence Platform',
    description:
      'Unified CCTV federation and real-time command portal for authorized law enforcement personnel.',
  },
  twitter: {
    card: 'summary',
    title: 'NETRAVA Unified CCTV Intelligence Platform',
    description:
      'Unified CCTV federation and real-time command portal for authorized law enforcement personnel.',
  },
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body>
        <AuthProvider>
          <NavigationProvider>{children}</NavigationProvider>
        </AuthProvider>
      </body>
    </html>
  );
}
