// ==============================================================================
// Real-Time Alert WebSocket Gateway
// Gujarat Police Innovation Challenge 2026
// Source of Truth: master_architecture.md (Section 7.1, Section 8.2: WS /ws/alerts)
// ==============================================================================

import {
  WebSocketGateway,
  WebSocketServer,
  OnGatewayInit,
  OnGatewayConnection,
  OnGatewayDisconnect,
} from '@nestjs/websockets';
import { Server, WebSocket } from 'ws';
import { Logger, Injectable, Optional } from '@nestjs/common';
import { JwtService } from '@nestjs/jwt';
import { ConfigService } from '@nestjs/config';
import { IncomingMessage } from 'http';
import { getJwtSecret } from '../../common/config/security-config.util';
import { isOriginAllowed, parseCorsOrigins } from '../../common/config/cors.config';
import { UsersService } from '../users/users.service';

export interface AuthenticatedClientContext {
  userId: string;
  email: string;
  role: string;
  departmentId?: string;
  connectedAt: Date;
}

const AUTHORIZED_ROLES = new Set([
  'OPERATOR',
  'INVESTIGATOR',
  'DEPARTMENT_ADMIN',
  'SUPER_ADMIN',
]);

const AUTH_TIMEOUT_MS = 5000;

@Injectable()
@WebSocketGateway({ path: '/ws/alerts' })
export class AlertsGateway
  implements OnGatewayInit, OnGatewayConnection, OnGatewayDisconnect
{
  private readonly logger = new Logger(AlertsGateway.name);

  @WebSocketServer()
  server: Server;

  private readonly authenticatedClients = new Map<WebSocket, AuthenticatedClientContext>();
  private readonly pendingAuthTimeouts = new Map<WebSocket, NodeJS.Timeout>();

  constructor(
    private readonly jwtService: JwtService,
    private readonly configService: ConfigService,
    @Optional() private readonly usersService?: UsersService,
  ) {}

  afterInit(server: Server) {
    this.logger.log('AlertsGateway initialized on path /ws/alerts');
  }

  async handleConnection(client: WebSocket, req: IncomingMessage) {
    this.logger.debug('New WebSocket connection attempt on /ws/alerts');

    // Enforce browser Origin allowlist during WebSocket handshake
    const origin = req.headers.origin;
    if (origin) {
      const configuredOrigins = parseCorsOrigins(this.configService.get<string>('CORS_ORIGINS'));
      const nodeEnv = this.configService.get<string>('NODE_ENV');
      if (!isOriginAllowed(origin, configuredOrigins, nodeEnv)) {
        this.logger.warn(`Rejected WebSocket connection from disallowed Origin: ${origin}`);
        this.rejectClient(client, 'FORBIDDEN_ORIGIN', 'WebSocket origin not permitted', 4403);
        return;
      }
    }

    // 1. Try immediate authentication from HTTP headers or Sec-WebSocket-Protocol
    const tokenFromHeader = this.extractTokenFromRequest(req);
    if (tokenFromHeader) {
      const authResult = await this.validateToken(tokenFromHeader);
      if (authResult.valid && authResult.context) {
        this.registerAuthenticatedClient(client, authResult.context);
        return;
      } else {
        this.rejectClient(client, authResult.errorCode || 'UNAUTHORIZED', authResult.message || 'Authentication failed', 4401);
        return;
      }
    }

    // 2. No immediate token: Wait for in-band auth message within AUTH_TIMEOUT_MS
    const timeout = setTimeout(() => {
      if (!this.authenticatedClients.has(client)) {
        this.logger.warn('WebSocket client failed to authenticate within timeout. Closing connection.');
        this.rejectClient(client, 'AUTH_TIMEOUT', 'Authentication timeout: auth message expected within 5 seconds', 4408);
      }
    }, AUTH_TIMEOUT_MS);

    this.pendingAuthTimeouts.set(client, timeout);

    // Setup message listener for in-band authentication
    client.on('message', async (data: any) => {
      try {
        const text = typeof data === 'string' ? data : data.toString('utf8');
        const message = JSON.parse(text);

        if (message.type === 'auth') {
          const authResult = await this.validateToken(message.token);
          if (authResult.valid && authResult.context) {
            this.registerAuthenticatedClient(client, authResult.context);
          } else {
            this.rejectClient(
              client,
              authResult.errorCode || 'UNAUTHORIZED',
              authResult.message || 'Authentication failed',
              authResult.errorCode === 'FORBIDDEN_RESOURCE' ? 4403 : 4401,
            );
          }
        } else if (message.type === 'ping') {
          this.safeSend(client, { event: 'pong', timestamp: new Date().toISOString() });
        }
      } catch (err: any) {
        this.logger.warn(`Malformed WebSocket message from client: ${err.message}`);
      }
    });
  }

  handleDisconnect(client: WebSocket) {
    // Clear pending timeout if any
    const timeout = this.pendingAuthTimeouts.get(client);
    if (timeout) {
      clearTimeout(timeout);
      this.pendingAuthTimeouts.delete(client);
    }

    const context = this.authenticatedClients.get(client);
    if (context) {
      this.authenticatedClients.delete(client);
      this.logger.debug(
        `WebSocket client disconnected [User: ${context.email} (${context.role})]. Remaining active: ${this.authenticatedClients.size}`,
      );
    }
  }

  private isClientAuthorizedForAlert(context: AuthenticatedClientContext, alert: any): boolean {
    if (context.role === 'SUPER_ADMIN') {
      return true;
    }
    if (!context.departmentId) {
      return false;
    }

    const cameraDeptId =
      alert?.source_sighting?.camera?.department?.id ||
      alert?.sighting?.camera?.department?.id ||
      alert?.sighting?.camera?.departmentId;
    const watchlistDeptId =
      alert?.watchlist_match?.watchlist?.department?.id ||
      alert?.watchlistEntry?.watchlist?.departmentId;

    return cameraDeptId === context.departmentId || watchlistDeptId === context.departmentId;
  }

  /**
   * Broadcast newly created alert to all authenticated and authorized clients within department scope
   */
  broadcastAlert(alert: any) {
    if (this.authenticatedClients.size === 0) {
      this.logger.debug(`[WS Broadcast] No connected clients to receive alert '${alert.id}'`);
      return;
    }

    const payload = {
      event: 'alert.created',
      data: alert,
      timestamp: new Date().toISOString(),
    };

    let deliveredCount = 0;
    for (const [client, context] of this.authenticatedClients.entries()) {
      if (client.readyState === WebSocket.OPEN && this.isClientAuthorizedForAlert(context, alert)) {
        this.safeSend(client, payload);
        deliveredCount++;
      }
    }

    this.logger.log(
      `[WS Broadcast] Alert '${alert.id}' (${alert.severity}) broadcast to ${deliveredCount}/${this.authenticatedClients.size} authorized clients`,
    );
  }

  /**
   * Broadcast alert status transition (acknowledged, investigating, resolved, dismissed) within department scope
   */
  broadcastAlertUpdate(alert: any) {
    if (this.authenticatedClients.size === 0) {
      return;
    }

    const payload = {
      event: 'alert.updated',
      data: alert,
      timestamp: new Date().toISOString(),
    };

    let deliveredCount = 0;
    for (const [client, context] of this.authenticatedClients.entries()) {
      if (client.readyState === WebSocket.OPEN && this.isClientAuthorizedForAlert(context, alert)) {
        this.safeSend(client, payload);
        deliveredCount++;
      }
    }

    this.logger.log(
      `[WS Broadcast] Alert update '${alert.id}' (${alert.status}) broadcast to ${deliveredCount}/${this.authenticatedClients.size} authorized clients`,
    );
  }

  /**
   * Get active authenticated client count
   */
  getConnectedClientsCount(): number {
    return this.authenticatedClients.size;
  }

  /**
   * Register validated client, clear timeout, and send connection acknowledgement
   */
  private registerAuthenticatedClient(client: WebSocket, context: AuthenticatedClientContext) {
    // Clear auth timeout
    const timeout = this.pendingAuthTimeouts.get(client);
    if (timeout) {
      clearTimeout(timeout);
      this.pendingAuthTimeouts.delete(client);
    }

    this.authenticatedClients.set(client, context);

    this.logger.log(
      `WebSocket client authenticated [User: ${context.email}, Role: ${context.role}]. Active connections: ${this.authenticatedClients.size}`,
    );

    // Send explicit connection acknowledgement
    this.safeSend(client, {
      event: 'connection_ack',
      data: {
        status: 'AUTHENTICATED',
        user_id: context.userId,
        email: context.email,
        role: context.role,
        department_id: context.departmentId,
      },
      timestamp: new Date().toISOString(),
    });
  }

  /**
   * Validate JWT access token and ensure role authorization
   */
  private async validateToken(token?: string): Promise<{
    valid: boolean;
    context?: AuthenticatedClientContext;
    errorCode?: string;
    message?: string;
  }> {
    if (!token || typeof token !== 'string') {
      return { valid: false, errorCode: 'UNAUTHORIZED', message: 'Missing authentication token' };
    }

    try {
      const secret = getJwtSecret(this.configService);
      const decoded: any = await this.jwtService.verifyAsync(token, { secret });

      if (!decoded || !decoded.sub || !decoded.role) {
        return { valid: false, errorCode: 'UNAUTHORIZED', message: 'Malformed token payload' };
      }

      let resolvedRole = decoded.role;
      let resolvedDepartmentId = decoded.departmentId;
      let resolvedEmail = decoded.email || 'unknown';

      if (this.usersService) {
        const activeUser = await this.usersService.findById(decoded.sub);
        if (!activeUser || !activeUser.isActive) {
          return {
            valid: false,
            errorCode: 'UNAUTHORIZED',
            message: 'User account is inactive or revoked',
          };
        }
        resolvedRole = activeUser.role.name;
        resolvedDepartmentId = activeUser.departmentId;
        resolvedEmail = activeUser.email;
      }

      // Role check: Only authorized law enforcement roles can subscribe to live alerts
      if (!AUTHORIZED_ROLES.has(resolvedRole)) {
        return {
          valid: false,
          errorCode: 'FORBIDDEN_RESOURCE',
          message: `Role '${resolvedRole}' is not authorized to subscribe to live alert telemetry`,
        };
      }

      return {
        valid: true,
        context: {
          userId: decoded.sub,
          email: resolvedEmail,
          role: resolvedRole,
          departmentId: resolvedDepartmentId,
          connectedAt: new Date(),
        },
      };
    } catch (err: any) {
      return {
        valid: false,
        errorCode: 'UNAUTHORIZED',
        message: 'Invalid or expired JWT token',
      };
    }
  }

  /**
   * Extract token from HTTP upgrade request (Authorization header or Sec-WebSocket-Protocol only; query strings disallowed)
   */
  private extractTokenFromRequest(req: IncomingMessage): string | null {
    // 1. Authorization header: Bearer <token>
    const authHeader = req.headers.authorization;
    if (authHeader && authHeader.startsWith('Bearer ')) {
      return authHeader.substring(7).trim();
    }

    // 2. Optional Sec-WebSocket-Protocol: "bearer, <token>"
    const proto = req.headers['sec-websocket-protocol'];
    if (typeof proto === 'string' && proto.toLowerCase().includes('bearer,')) {
      const parts = proto.split(',').map((s) => s.trim());
      if (parts.length >= 2 && parts[0].toLowerCase() === 'bearer' && parts[1]) {
        return parts[1];
      }
    }

    return null;
  }

  /**
   * Reject and terminate an unauthorized or malformed client connection
   */
  private rejectClient(client: WebSocket, errorCode: string, message: string, closeCode = 4401) {
    this.safeSend(client, {
      event: 'error',
      data: {
        error_code: errorCode,
        message,
      },
      timestamp: new Date().toISOString(),
    });

    setTimeout(() => {
      try {
        client.close(closeCode, message);
      } catch {
        // Ignore error if already closed
      }
    }, 50);
  }

  /**
   * Safely transmit stringified JSON over active WebSocket
   */
  private safeSend(client: WebSocket, payload: any) {
    if (client.readyState === WebSocket.OPEN) {
      try {
        client.send(JSON.stringify(payload));
      } catch (err: any) {
        this.logger.warn(`Failed to send WebSocket message: ${err.message}`);
      }
    }
  }
}
