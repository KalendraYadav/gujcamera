import {
  Injectable,
  CanActivate,
  ExecutionContext,
  HttpException,
  HttpStatus,
  Optional,
} from '@nestjs/common';
import { Reflector } from '@nestjs/core';
import { RATE_LIMIT_KEY, RateLimitOptions } from '../decorators/rate-limit.decorator';
import { RedisStreamClient } from '../events/redis/redis-stream.client';

interface MemoryBucket {
  count: number;
  expiresAt: number;
}

@Injectable()
export class RateLimitGuard implements CanActivate {
  private readonly memoryBuckets = new Map<string, MemoryBucket>();

  constructor(
    private readonly reflector: Reflector,
    @Optional() private readonly redisClient?: RedisStreamClient,
  ) {}

  async canActivate(context: ExecutionContext): Promise<boolean> {
    const policy = this.reflector.getAllAndOverride<RateLimitOptions>(RATE_LIMIT_KEY, [
      context.getHandler(),
      context.getClass(),
    ]);

    if (!policy) {
      return true;
    }

    const req = context.switchToHttp().getRequest();
    const res = context.switchToHttp().getResponse();
    const ip =
      (req.headers['x-forwarded-for'] as string)?.split(',')[0]?.trim() ||
      req.ip ||
      req.socket?.remoteAddress ||
      'unknown';

    const prefix = policy.keyPrefix || `${req.method}:${req.route?.path || req.path}`;
    const emailHint =
      typeof req.body?.email === 'string' ? `:${req.body.email.trim().toLowerCase()}` : '';
    const key = `gujcamera:ratelimit:${prefix}:${ip}${emailHint}`;

    let count = await this.redisClient?.incrWithExpiry(key, policy.windowSeconds);
    if (count === null || count === undefined) {
      count = this.incrementMemoryBucket(key, policy.windowSeconds);
    }

    const remaining = Math.max(0, policy.max - count);
    if (res && typeof res.setHeader === 'function') {
      res.setHeader('X-RateLimit-Limit', String(policy.max));
      res.setHeader('X-RateLimit-Remaining', String(remaining));
    }

    if (count > policy.max) {
      throw new HttpException(
        {
          error_code: 'RATE_LIMIT_EXCEEDED',
          message: 'Too many requests. Please wait before retrying.',
        },
        HttpStatus.TOO_MANY_REQUESTS,
      );
    }

    return true;
  }

  private incrementMemoryBucket(key: string, windowSeconds: number): number {
    const now = Date.now();
    // Bounded eviction to keep heap strictly bounded
    if (this.memoryBuckets.size > 10000) {
      for (const [k, v] of this.memoryBuckets.entries()) {
        if (v.expiresAt <= now) {
          this.memoryBuckets.delete(k);
        }
      }
      if (this.memoryBuckets.size > 10000) {
        this.memoryBuckets.clear();
      }
    }

    const existing = this.memoryBuckets.get(key);
    if (!existing || existing.expiresAt <= now) {
      this.memoryBuckets.set(key, {
        count: 1,
        expiresAt: now + windowSeconds * 1000,
      });
      return 1;
    }

    existing.count += 1;
    return existing.count;
  }
}
