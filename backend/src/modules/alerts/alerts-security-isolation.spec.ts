import { JwtService } from '@nestjs/jwt';
import { ConfigService } from '@nestjs/config';
import { UnauthorizedException } from '@nestjs/common';
import { AlertsGateway } from './alerts.gateway';
import { JwtStrategy } from '../auth/strategies/jwt.strategy';
import { AuthService } from '../auth/auth.service';
import { WebSocket } from 'ws';

describe('Phase A Security Isolation & Auth Regression Suite', () => {
  const validSecret = 'a_super_secure_jwt_secret_key_for_unit_tests_32chars';

  const makeConfig = (overrides: Record<string, string | undefined> = {}) =>
    ({
      get: jest.fn((key: string, fallback?: any) => {
        if (key in overrides) return overrides[key];
        if (key === 'JWT_SECRET') return validSecret;
        if (key === 'JWT_REFRESH_SECRET') return 'another_super_secure_refresh_secret_key_32chars';
        if (key === 'NODE_ENV') return 'production';
        if (key === 'CORS_ORIGINS') return 'https://portal.gujpolice.gov.in';
        return fallback;
      }),
    }) as unknown as ConfigService;

  describe('JwtStrategy fail-closed & active-user checks', () => {
    it('throws when JWT_SECRET is missing instead of falling back to static string', () => {
      expect(() => new JwtStrategy(makeConfig({ JWT_SECRET: '' }))).toThrow(/JWT_SECRET/);
    });

    it('rejects deactivated users even when JWT signature is valid', async () => {
      const mockUsersService: any = {
        findById: jest.fn().mockResolvedValue({
          id: 'u-1',
          email: 'deactivated@gujpolice.gov.in',
          isActive: false,
          departmentId: 'dept-ahm',
          role: { name: 'OPERATOR' },
        }),
      };

      const strategy = new JwtStrategy(makeConfig(), mockUsersService);
      await expect(
        strategy.validate({
          sub: 'u-1',
          email: 'deactivated@gujpolice.gov.in',
          role: 'OPERATOR',
          departmentId: 'dept-ahm',
        }),
      ).rejects.toThrow(UnauthorizedException);
    });
  });

  describe('AuthService refresh token rotation & reuse detection', () => {
    it('revokes entire token family when a rotated refresh token is replayed', async () => {
      const jwt = new JwtService({});
      const mockUsers: any = {
        findById: jest.fn().mockResolvedValue({
          id: 'u-1',
          email: 'op@gujpolice.gov.in',
          isActive: true,
          departmentId: 'dept-ahm',
          role: { name: 'OPERATOR' },
        }),
      };
      const mockPrisma: any = {
        auditLog: { create: jest.fn().mockResolvedValue({}) },
      };

      const authService = new AuthService(mockUsers, jwt, makeConfig(), mockPrisma);
      const token1 = jwt.sign(
        { sub: 'u-1', tokenType: 'refresh', jti: 'jti-1', familyId: 'fam-1' },
        { secret: 'another_super_secure_refresh_secret_key_32chars', expiresIn: '7d' },
      );

      // First legitimate rotation succeeds and issues token2
      const firstRefresh = await authService.refresh({ refreshToken: token1 });
      expect(firstRefresh.access_token).toBeTruthy();
      expect(firstRefresh.refresh_token).toBeTruthy();

      // Replaying token1 triggers reuse detection and revokes fam-1
      await expect(authService.refresh({ refreshToken: token1 })).rejects.toThrow(
        UnauthorizedException,
      );

      // Subsequent attempt with token2 in the revoked family MUST also fail
      await expect(
        authService.refresh({ refreshToken: firstRefresh.refresh_token }),
      ).rejects.toThrow(UnauthorizedException);
    });
  });

  describe('AlertsGateway origin check, query-token ban & department scoping', () => {
    it('rejects WebSocket connections from unauthorized browser origins', async () => {
      const gateway = new AlertsGateway(new JwtService({}), makeConfig());
      const fakeClient: any = {
        readyState: WebSocket.OPEN,
        send: jest.fn(),
        close: jest.fn(),
        on: jest.fn(),
      };

      await gateway.handleConnection(fakeClient, {
        headers: { origin: 'https://evil-tunnel.trycloudflare.com' },
        url: '/ws/alerts',
      } as any);

      expect(fakeClient.send).toHaveBeenCalledWith(
        expect.stringContaining('FORBIDDEN_ORIGIN'),
      );
    });

    it('does not accept JWT passed via ?token= query parameter', async () => {
      const jwt = new JwtService({});
      const token = jwt.sign(
        { sub: 'u-1', email: 'op@guj.gov', role: 'OPERATOR', departmentId: 'dept-ahm' },
        { secret: validSecret },
      );

      const gateway = new AlertsGateway(jwt, makeConfig());
      const fakeClient: any = {
        readyState: WebSocket.OPEN,
        send: jest.fn(),
        close: jest.fn(),
        on: jest.fn(),
      };

      await gateway.handleConnection(fakeClient, {
        headers: {},
        url: `/ws/alerts?token=${token}`,
      } as any);

      // Must NOT register client via query param; enters pending in-band auth state
      expect(gateway.getConnectedClientsCount()).toBe(0);
      gateway.handleDisconnect(fakeClient);
    });

    it('isolates alert broadcasts strictly to matching department or SUPER_ADMIN', () => {
      const gateway = new AlertsGateway(new JwtService({}), makeConfig());

      const ahmClient: any = { readyState: WebSocket.OPEN, send: jest.fn() };
      const surClient: any = { readyState: WebSocket.OPEN, send: jest.fn() };
      const superClient: any = { readyState: WebSocket.OPEN, send: jest.fn() };

      (gateway as any).authenticatedClients.set(ahmClient, {
        userId: 'u-ahm',
        email: 'ahm@guj.gov',
        role: 'OPERATOR',
        departmentId: 'dept-ahm',
        connectedAt: new Date(),
      });
      (gateway as any).authenticatedClients.set(surClient, {
        userId: 'u-sur',
        email: 'sur@guj.gov',
        role: 'OPERATOR',
        departmentId: 'dept-sur',
        connectedAt: new Date(),
      });
      (gateway as any).authenticatedClients.set(superClient, {
        userId: 'u-sup',
        email: 'admin@guj.gov',
        role: 'SUPER_ADMIN',
        departmentId: 'dept-hq',
        connectedAt: new Date(),
      });

      gateway.broadcastAlert({
        id: 'alert-1',
        severity: 'CRITICAL',
        source_sighting: { camera: { department: { id: 'dept-ahm' } } },
        watchlist_match: { watchlist: { department: { id: 'dept-ahm' } } },
      });

      expect(ahmClient.send).toHaveBeenCalledTimes(1);
      expect(superClient.send).toHaveBeenCalledTimes(1);
      expect(surClient.send).not.toHaveBeenCalled();
    });
  });
});
