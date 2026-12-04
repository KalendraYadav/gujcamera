import type { Metadata } from 'next';
import { LoginPageClient } from '@/components/auth/LoginPageClient';

export const metadata: Metadata = {
  title: 'Authorized Operator Sign In',
  description:
    'NETRAVA Unified CCTV Intelligence Platform secure authentication portal for authorized police command personnel.',
  alternates: {
    canonical: '/login',
  },
  robots: {
    index: true,
    follow: false,
  },
};

export default function LoginPage() {
  return <LoginPageClient />;
}
