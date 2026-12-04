import { Injectable, UnauthorizedException, Logger, Optional } from '@nestjs/common';
import { JwtService } from '@nestjs/jwt';
import { ConfigService } from '@nestjs/config';
import * as bcrypt from 'bcryptjs';
import { v4 as uuidv4 } from 'uuid';
import { UsersService } from '../users/users.service';
import { PrismaService } from '../../prisma/prisma.service';
import { LoginDto } from './dto/login.dto';
import { RefreshTokenDto } from './dto/refresh.dto';
import { getJwtSecret, getJwtRefreshSecret } from '../../common/config/security-config.util';
import { RedisStreamClient } from '../../common/events/redis/redis-stream.client';

const REFRESH_TTL_SECONDS = 7 * 24 * 60 * 60;

@Injectable()
export class AuthService {
  private readonly logger = new Logger(AuthService.name);
  private readonly fallbackUsedJtis = new Map<string, number>();
  private readonly fallbackRevokedFamilies = new Map<string, number>();

  constructor(
    private readonly usersService: UsersService,
    private readonly jwtService: JwtService,
    private readonly configService: ConfigService,
    private readonly prisma: PrismaService,
    @Optional() private readonly redisClient?: RedisStreamClient,
  ) {}

  async login(loginDto: LoginDto, requestId?: string) {
    const user = await this.usersService.findByEmail(loginDto.email);

    if (!user || !user.isActive) {
      await this.logAuthAudit(null, 'USER_LOGIN_FAILED', { email: loginDto.email, reason: 'User not found or inactive' }, requestId);
      throw new UnauthorizedException({
        error_code: 'INVALID_CREDENTIALS',
        message: 'Invalid email or password',
      });
    }

    const isMatch = await bcrypt.compare(loginDto.password, user.passwordHash);
    if (!isMatch) {
      await this.logAuthAudit(user.id, 'USER_LOGIN_FAILED', { email: loginDto.email, reason: 'Password mismatch' }, requestId);
      throw new UnauthorizedException({
        error_code: 'INVALID_CREDENTIALS',
        message: 'Invalid email or password',
      });
    }

    // Update last login timestamp
    await this.prisma.user.update({
      where: { id: user.id },
      data: { lastLogin: new Date() },
    });

    const payload = {
      sub: user.id,
      email: user.email,
      role: user.role.name,
      departmentId: user.departmentId,
    };

    const accessToken = this.jwtService.sign(payload, {
      secret: getJwtSecret(this.configService),
      expiresIn: this.configService.get<string>('JWT_EXPIRES_IN', '15m'),
    });

    const familyId = uuidv4();
    const jti = uuidv4();
    const refreshToken = this.jwtService.sign(
      { sub: user.id, tokenType: 'refresh', jti, familyId },
      {
        secret: getJwtRefreshSecret(this.configService),
        expiresIn: this.configService.get<string>('JWT_REFRESH_EXPIRES_IN', '7d'),
      },
    );

    // Synchronous audit logging for successful login (master_architecture.md Section 7.2)
    await this.logAuthAudit(user.id, 'USER_LOGIN_SUCCESS', { email: user.email, role: user.role.name }, requestId);

    return {
      access_token: accessToken,
      refresh_token: refreshToken,
      token_type: 'Bearer',
      expires_in: 900, // 15 minutes
      user: {
        id: user.id,
        email: user.email,
        role: user.role.name,
        department_id: user.departmentId,
        department_name: user.department.name,
        mfa_enabled: user.mfaEnabled,
      },
    };
  }

  async refresh(refreshTokenDto: RefreshTokenDto, cookieToken?: string, requestId?: string) {
    const rawToken = (cookieToken || refreshTokenDto?.refreshToken || '').trim();
    if (!rawToken) {
      throw new UnauthorizedException({
        error_code: 'INVALID_REFRESH_TOKEN',
        message: 'Refresh token is required',
      });
    }

    try {
      const decoded: any = this.jwtService.verify(rawToken, {
        secret: getJwtRefreshSecret(this.configService),
      });

      if (decoded.tokenType !== 'refresh' || !decoded.sub) {
        throw new UnauthorizedException({
          error_code: 'INVALID_REFRESH_TOKEN',
          message: 'Invalid refresh token type',
        });
      }

      if (decoded.familyId && (await this.isFamilyRevoked(decoded.familyId))) {
        throw new UnauthorizedException({
          error_code: 'REFRESH_TOKEN_REVOKED',
          message: 'Session has been revoked',
        });
      }

      // Single-use refresh token rotation check & replay detection
      if (decoded.jti) {
        const consumedFresh = await this.consumeRefreshJti(decoded.jti);
        if (!consumedFresh) {
          if (decoded.familyId) {
            await this.revokeFamily(decoded.familyId);
          }
          await this.logAuthAudit(
            decoded.sub,
            'REFRESH_TOKEN_REUSE_DETECTED',
            { family_id: decoded.familyId || null, jti: decoded.jti },
            requestId,
          );
          throw new UnauthorizedException({
            error_code: 'REFRESH_TOKEN_REUSE_DETECTED',
            message: 'Refresh token reuse detected; session family revoked',
          });
        }
      }

      const user = await this.usersService.findById(decoded.sub);
      if (!user || !user.isActive) {
        throw new UnauthorizedException({
          error_code: 'INVALID_REFRESH_TOKEN',
          message: 'User no longer active',
        });
      }

      const payload = {
        sub: user.id,
        email: user.email,
        role: user.role.name,
        departmentId: user.departmentId,
      };

      const newAccessToken = this.jwtService.sign(payload, {
        secret: getJwtSecret(this.configService),
        expiresIn: this.configService.get<string>('JWT_EXPIRES_IN', '15m'),
      });

      const nextFamilyId = decoded.familyId || uuidv4();
      const nextJti = uuidv4();
      const newRefreshToken = this.jwtService.sign(
        { sub: user.id, tokenType: 'refresh', jti: nextJti, familyId: nextFamilyId },
        {
          secret: getJwtRefreshSecret(this.configService),
          expiresIn: this.configService.get<string>('JWT_REFRESH_EXPIRES_IN', '7d'),
        },
      );

      return {
        access_token: newAccessToken,
        refresh_token: newRefreshToken,
        token_type: 'Bearer',
        expires_in: 900,
      };
    } catch (err: any) {
      if (err instanceof UnauthorizedException) {
        throw err;
      }
      throw new UnauthorizedException({
        error_code: 'INVALID_REFRESH_TOKEN',
        message: 'Refresh token expired or invalid',
      });
    }
  }

  async logout(userId: string, refreshToken?: string, requestId?: string) {
    if (refreshToken) {
      try {
        const decoded: any = this.jwtService.verify(refreshToken, {
          secret: getJwtRefreshSecret(this.configService),
          ignoreExpiration: true,
        });
        if (decoded?.familyId) {
          await this.revokeFamily(decoded.familyId);
        }
        if (decoded?.jti) {
          await this.consumeRefreshJti(decoded.jti);
        }
      } catch {
        // Ignore malformed token on logout cleanup
      }
    }

    await this.logAuthAudit(userId, 'USER_LOGOUT', { user_id: userId }, requestId);
    return { status: 'LOGGED_OUT' };
  }

  private async consumeRefreshJti(jti: string): Promise<boolean> {
    const key = `gujcamera:auth:rt:used:${jti}`;
    const redisAcquired = await this.redisClient?.setNxEx(key, '1', REFRESH_TTL_SECONDS);
    if (redisAcquired !== null && redisAcquired !== undefined) {
      return redisAcquired;
    }

    const now = Date.now();
    this.pruneExpiredEntries(this.fallbackUsedJtis, now);
    if (this.fallbackUsedJtis.has(jti)) {
      return false;
    }
    this.fallbackUsedJtis.set(jti, now + REFRESH_TTL_SECONDS * 1000);
    return true;
  }

  private async revokeFamily(familyId: string): Promise<void> {
    const key = `gujcamera:auth:rt:revoked-family:${familyId}`;
    const redisSet = await this.redisClient?.set(key, '1', REFRESH_TTL_SECONDS);
    if (!redisSet) {
      const now = Date.now();
      this.pruneExpiredEntries(this.fallbackRevokedFamilies, now);
      this.fallbackRevokedFamilies.set(familyId, now + REFRESH_TTL_SECONDS * 1000);
    }
  }

  private async isFamilyRevoked(familyId: string): Promise<boolean> {
    const key = `gujcamera:auth:rt:revoked-family:${familyId}`;
    const redisVal = await this.redisClient?.get(key);
    if (redisVal === '1') return true;
    const expiry = this.fallbackRevokedFamilies.get(familyId);
    if (expiry && expiry > Date.now()) return true;
    return false;
  }

  private pruneExpiredEntries(store: Map<string, number>, now: number) {
    if (store.size < 5000) return;
    for (const [k, exp] of store.entries()) {
      if (exp <= now) store.delete(k);
    }
  }

  private async logAuthAudit(actorId: string | null, action: string, details: any, correlationId?: string) {
    const validUuid =
      correlationId && /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(correlationId)
        ? correlationId
        : null;
    try {
      await this.prisma.auditLog.create({
        data: {
          actorId,
          action,
          resource: 'Auth',
          before: null,
          after: details,
          correlationId: validUuid,
        },
      });
    } catch (err) {
      this.logger.error(`CRITICAL AUDIT FAILURE (${action}): ${(err as Error).message}`);
    }
  }
}
