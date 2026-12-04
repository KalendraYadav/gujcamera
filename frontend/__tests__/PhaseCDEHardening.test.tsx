import React from 'react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import robots from '@/app/robots';
import sitemap from '@/app/sitemap';
import { Modal } from '@/components/ui/Modal';
import { apiClient } from '@/lib/api/client';
import { tokenStorage } from '@/lib/auth/session';

describe('Phase C/D/E Hardening Verification', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    tokenStorage.clearTokens();
  });

  describe('Phase D SEO Governance (robots.ts & sitemap.ts)', () => {
    it('disallows confidential operational routes and API endpoints in robots.txt', () => {
      const config = robots();
      const rule = Array.isArray(config.rules) ? config.rules[0] : config.rules;
      expect(rule.userAgent).toBe('*');
      expect(rule.allow).toContain('/login');
      expect(rule.disallow).toEqual(
        expect.arrayContaining([
          '/alerts',
          '/cameras',
          '/live',
          '/map',
          '/vehicles',
          '/watchlist',
          '/audit',
          '/admin',
          '/api/',
        ])
      );
      expect(config.sitemap).toMatch(/\/sitemap\.xml$/);
    });

    it('exposes only approved public /login entry in sitemap.xml', () => {
      const entries = sitemap();
      expect(entries.length).toBe(1);
      expect(entries[0].url).toMatch(/\/login$/);
    });
  });

  describe('Phase E Accessible Modal Component', () => {
    it('renders dialog semantics, handles Escape key, and restores focus on close', () => {
      function TestHarness() {
        const [open, setOpen] = React.useState(false);
        return (
          <div>
            <button type="button" onClick={() => setOpen(true)}>
              Launch Modal
            </button>
            <Modal isOpen={open} onClose={() => setOpen(false)} title="Inspect Telemetry">
              <p>Telemetry Payload</p>
              <button type="button" onClick={() => setOpen(false)}>
                Dismiss
              </button>
            </Modal>
          </div>
        );
      }

      render(<TestHarness />);
      const trigger = screen.getByText('Launch Modal');
      trigger.focus();
      expect(document.activeElement).toBe(trigger);

      fireEvent.click(trigger);
      const dialog = screen.getByRole('dialog');
      expect(dialog).toHaveAttribute('aria-modal', 'true');

      fireEvent.keyDown(document, { key: 'Escape' });
      expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
      expect(document.activeElement).toBe(trigger);
    });
  });

  describe('Phase C ApiClient Single-Flight Refresh Rejection', () => {
    it('rejects all queued 401 callers when refresh token request fails', async () => {
      tokenStorage.setTokens('expired-access', 'expired-refresh');

      const mockFetch = vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.endsWith('/auth/refresh')) {
          return {
            ok: false,
            status: 401,
            json: async () => ({ error_code: 'TOKEN_REVOKED', message: 'Session expired' }),
          } as Response;
        }
        return {
          ok: false,
          status: 401,
          json: async () => ({ error_code: 'UNAUTHORIZED', message: 'Expired' }),
        } as Response;
      });
      global.fetch = mockFetch as unknown as typeof fetch;

      const results = await Promise.allSettled([
        apiClient.get('/cameras'),
        apiClient.get('/alerts'),
      ]);

      expect(results[0].status).toBe('rejected');
      expect(results[1].status).toBe('rejected');
    });
  });
});
