import { SetMetadata } from '@nestjs/common';

export const RATE_LIMIT_KEY = 'rate_limit_policy';

export interface RateLimitOptions {
  max: number;
  windowSeconds: number;
  keyPrefix?: string;
}

export const RateLimit = (max: number, windowSeconds: number, keyPrefix?: string) =>
  SetMetadata(RATE_LIMIT_KEY, { max, windowSeconds, keyPrefix } as RateLimitOptions);
