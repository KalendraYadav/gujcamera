import { parseCorsOrigins, isOriginAllowed, createCorsOptions } from './cors.config';

describe('CORS Configuration', () => {
  describe('parseCorsOrigins', () => {
    it('returns empty array when env is undefined or empty', () => {
      expect(parseCorsOrigins(undefined)).toEqual([]);
      expect(parseCorsOrigins('')).toEqual([]);
      expect(parseCorsOrigins('   ')).toEqual([]);
    });

    it('parses comma-separated origins', () => {
      const parsed = parseCorsOrigins('https://app.gujcamera.in, https://admin.gujcamera.in');
      expect(parsed).toEqual(['https://app.gujcamera.in', 'https://admin.gujcamera.in']);
    });

    it('parses semicolon-separated origins and strips outer quotes and trailing slashes', () => {
      const parsed = parseCorsOrigins('"https://gujcamera.vercel.app/";\'https://staging.gujcamera.in/\'');
      expect(parsed).toEqual(['https://gujcamera.vercel.app', 'https://staging.gujcamera.in']);
    });
  });

  describe('isOriginAllowed', () => {
    const configuredOrigins = ['https://custom-police-portal.gov.in'];

    it('allows requests with no origin (curl, server-to-server, healthchecks)', () => {
      expect(isOriginAllowed('', configuredOrigins)).toBe(true);
      expect(isOriginAllowed(undefined as any, configuredOrigins)).toBe(true);
    });

    it('allows localhost and loopback on any port in non-production environments', () => {
      expect(isOriginAllowed('http://localhost:3000', configuredOrigins, 'development')).toBe(true);
      expect(isOriginAllowed('http://localhost:4000', configuredOrigins, 'development')).toBe(true);
      expect(isOriginAllowed('http://127.0.0.1:3000', configuredOrigins, 'development')).toBe(true);
      expect(isOriginAllowed('https://localhost:3000', configuredOrigins, 'development')).toBe(true);
    });

    it('allows Cloudflare trycloudflare tunnels ONLY in development', () => {
      expect(isOriginAllowed('https://demo-tunnel-abc123.trycloudflare.com', configuredOrigins, 'development')).toBe(true);
      expect(isOriginAllowed('https://demo-tunnel-abc123.trycloudflare.com', configuredOrigins, 'production')).toBe(false);
    });

    it('allows Vercel preview wildcards ONLY in development unless explicitly configured in production', () => {
      expect(
        isOriginAllowed(
          'https://gujcamera-bj85w3tfw-kalendrayadavs-projects.vercel.app',
          configuredOrigins,
          'development',
        ),
      ).toBe(true);
      expect(
        isOriginAllowed(
          'https://gujcamera-bj85w3tfw-kalendrayadavs-projects.vercel.app/',
          configuredOrigins,
          'development',
        ),
      ).toBe(true);
      expect(isOriginAllowed('https://gujcamera.vercel.app', configuredOrigins, 'production')).toBe(false);
      expect(
        isOriginAllowed('https://gujcamera.vercel.app', ['https://gujcamera.vercel.app'], 'production'),
      ).toBe(true);
    });

    it('allows explicitly configured origins case-insensitively across all environments', () => {
      expect(isOriginAllowed('https://custom-police-portal.gov.in', configuredOrigins, 'production')).toBe(true);
      expect(isOriginAllowed('HTTPS://CUSTOM-POLICE-PORTAL.GOV.IN', configuredOrigins, 'production')).toBe(true);
    });

    it('blocks arbitrary unknown domains', () => {
      expect(isOriginAllowed('https://attacker.evil.com', configuredOrigins)).toBe(false);
      expect(isOriginAllowed('https://random-unrelated.vercel.app', configuredOrigins)).toBe(false);
      expect(isOriginAllowed('https://other-account-kalendrayadavs-projects.evil.com', configuredOrigins)).toBe(false);
    });
  });

  describe('createCorsOptions', () => {
    it('returns valid NestJS CorsOptions with credentials and standard methods', () => {
      const options = createCorsOptions('https://custom.portal');
      expect(options.credentials).toBe(true);
      expect(options.methods).toEqual(['GET', 'POST', 'PUT', 'PATCH', 'DELETE', 'OPTIONS']);
      expect(options.allowedHeaders).toEqual(['Content-Type', 'Authorization', 'X-Request-Id', 'X-Correlation-Id']);

      const originFn = options.origin as Function;
      let callbackResult: boolean | undefined;

      originFn('https://gujcamera-bj85w3tfw-kalendrayadavs-projects.vercel.app', (err: any, allow: boolean) => {
        expect(err).toBeNull();
        callbackResult = allow;
      });
      expect(callbackResult).toBe(true);

      originFn('https://malicious.site', (err: any, allow: boolean) => {
        expect(err).toBeNull();
        callbackResult = allow;
      });
      expect(callbackResult).toBe(false);
    });
  });
});
