import { ConfigService } from '@nestjs/config';

const INSECURE_SECRET_PLACEHOLDERS = new Set([
  'fallback_secret_for_local_tests',
  'change_this_to_a_secure_random_string_in_production',
  'change_this_to_another_secure_random_string',
  'minio_admin',
  'minio_dev_secret_2026',
  'mediamtx_dev_secret_2026',
]);

export function getJwtSecret(configService?: ConfigService): string {
  const secret = (configService?.get<string>('JWT_SECRET') ?? process.env.JWT_SECRET ?? '').trim();
  const isProd = (configService?.get<string>('NODE_ENV') ?? process.env.NODE_ENV) === 'production';

  if (!secret) {
    throw new Error('FATAL: JWT_SECRET environment variable is required and cannot be empty.');
  }

  if (INSECURE_SECRET_PLACEHOLDERS.has(secret)) {
    throw new Error('FATAL: JWT_SECRET uses a banned insecure placeholder value.');
  }

  if (isProd && secret.length < 32) {
    throw new Error('FATAL: JWT_SECRET must be at least 32 characters in production.');
  }

  return secret;
}

export function getJwtRefreshSecret(configService?: ConfigService): string {
  const secret = (
    configService?.get<string>('JWT_REFRESH_SECRET') ??
    process.env.JWT_REFRESH_SECRET ??
    ''
  ).trim();
  const isProd = (configService?.get<string>('NODE_ENV') ?? process.env.NODE_ENV) === 'production';

  if (!secret) {
    throw new Error('FATAL: JWT_REFRESH_SECRET environment variable is required and cannot be empty.');
  }

  if (INSECURE_SECRET_PLACEHOLDERS.has(secret)) {
    throw new Error('FATAL: JWT_REFRESH_SECRET uses a banned insecure placeholder value.');
  }

  if (isProd) {
    if (secret.length < 32) {
      throw new Error('FATAL: JWT_REFRESH_SECRET must be at least 32 characters in production.');
    }
    const accessSecret = (configService?.get<string>('JWT_SECRET') ?? process.env.JWT_SECRET ?? '').trim();
    if (accessSecret && secret === accessSecret) {
      throw new Error('FATAL: JWT_REFRESH_SECRET must differ from JWT_SECRET in production.');
    }
  }

  return secret;
}

export interface ValidatedMinioConfig {
  endpoint: string;
  accessKey: string;
  secretKey: string;
  bucket: string;
}

export function getMinioConfig(configService?: ConfigService): ValidatedMinioConfig {
  const isProd = (configService?.get<string>('NODE_ENV') ?? process.env.NODE_ENV) === 'production';
  const endpoint = (
    configService?.get<string>('MINIO_ENDPOINT') ??
    process.env.MINIO_ENDPOINT ??
    ''
  ).trim();
  const accessKey = (
    configService?.get<string>('MINIO_ROOT_USER') ??
    process.env.MINIO_ROOT_USER ??
    ''
  ).trim();
  const secretKey = (
    configService?.get<string>('MINIO_ROOT_PASSWORD') ??
    process.env.MINIO_ROOT_PASSWORD ??
    ''
  ).trim();
  const bucket = (
    configService?.get<string>('MINIO_BUCKET_NAME') ??
    process.env.MINIO_BUCKET_NAME ??
    'police-evidence-vault'
  ).trim();

  if (!endpoint || !accessKey || !secretKey) {
    throw new Error(
      'FATAL: MINIO_ENDPOINT, MINIO_ROOT_USER, and MINIO_ROOT_PASSWORD must be configured.',
    );
  }

  if (
    isProd &&
    (INSECURE_SECRET_PLACEHOLDERS.has(accessKey) || INSECURE_SECRET_PLACEHOLDERS.has(secretKey))
  ) {
    throw new Error('FATAL: Default MinIO dev credentials cannot be used in production.');
  }

  return { endpoint, accessKey, secretKey, bucket };
}

export function validateStartupEnvironment(config: Record<string, unknown>): Record<string, unknown> {
  const nodeEnv = String(config.NODE_ENV || process.env.NODE_ENV || 'development');
  // Always ensure JWT secrets are present (even in dev/test, never silently fallback)
  getJwtSecret();
  getJwtRefreshSecret();

  if (nodeEnv === 'production') {
    getMinioConfig();
    const corsOrigins = String(config.CORS_ORIGINS ?? process.env.CORS_ORIGINS ?? '').trim();
    if (!corsOrigins) {
      throw new Error('FATAL: CORS_ORIGINS must be explicitly configured in production.');
    }
  }

  return config;
}
