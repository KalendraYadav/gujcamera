import { CorsOptions } from '@nestjs/common/interfaces/external/cors-options.interface';

/**
 * Safely parses and normalizes comma- or semicolon-separated allowed CORS origins.
 * Strips wrapping quotes and trailing slashes.
 */
export function parseCorsOrigins(rawEnv?: string): string[] {
  if (!rawEnv || typeof rawEnv !== 'string') return [];
  return rawEnv
    .split(/[,;]/)
    .map((origin) => origin.trim().replace(/^['"]+|['"]+$/g, '').replace(/\/+$/, ''))
    .filter(Boolean);
}

/**
 * Validates whether an incoming HTTP Origin is authorized to access the API.
 * In production, strictly enforces explicit CORS_ORIGINS allowlist without wildcard tunnels.
 */
export function isOriginAllowed(
  origin: string,
  configuredOrigins: string[],
  nodeEnv: string = process.env.NODE_ENV || 'development',
): boolean {
  if (!origin) return true;

  const normalized = origin.trim().replace(/\/+$/, '');
  const isProd = nodeEnv === 'production';
  const allowDevWildcards =
    !isProd || process.env.ALLOW_DEV_CORS_WILDCARDS === 'true';

  // 1. Explicitly configured origins from CORS_ORIGINS environment variable (highest precedence in all envs)
  if (configuredOrigins.some((allowed) => allowed.toLowerCase() === normalized.toLowerCase())) {
    return true;
  }

  if (!allowDevWildcards) {
    return false;
  }

  // 2. Localhost and loopback interfaces (dev, e2e, local docker only)
  if (/^https?:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/i.test(normalized)) {
    return true;
  }

  // 3. Cloudflare development tunnels (non-production only)
  if (/^https:\/\/[a-zA-Z0-9-]+\.trycloudflare\.com$/i.test(normalized)) {
    return true;
  }

  // 4. Vercel preview deployments (non-production only unless explicitly placed in CORS_ORIGINS)
  if (
    /^https:\/\/[a-zA-Z0-9-]+-kalendrayadavs-projects\.vercel\.app$/i.test(normalized) ||
    /^https:\/\/gujcamera(-[a-zA-Z0-9-]+)?\.vercel\.app$/i.test(normalized)
  ) {
    return true;
  }

  return false;
}

/**
 * Builds standard NestJS/Express CorsOptions for secure cross-origin communication.
 */
export function createCorsOptions(rawOrigins?: string): CorsOptions {
  const configuredOrigins = parseCorsOrigins(rawOrigins);

  return {
    origin: (origin: string | undefined, callback: (err: Error | null, allow?: boolean) => void) => {
      // Non-browser or server-to-server requests have no origin header
      if (!origin || isOriginAllowed(origin, configuredOrigins)) {
        callback(null, true);
      } else {
        callback(null, false);
      }
    },
    credentials: true,
    methods: ['GET', 'POST', 'PUT', 'PATCH', 'DELETE', 'OPTIONS'],
    allowedHeaders: ['Content-Type', 'Authorization', 'X-Request-Id', 'X-Correlation-Id'],
    exposedHeaders: ['X-Request-Id'],
    maxAge: 86400,
  };
}
