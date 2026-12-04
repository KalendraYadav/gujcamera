import { Module, MiddlewareConsumer, NestModule } from '@nestjs/common';
import { ConfigModule } from '@nestjs/config';
import { APP_GUARD, APP_FILTER, APP_INTERCEPTOR } from '@nestjs/core';
import { PrismaModule } from './prisma/prisma.module';
import { RedisModule } from './common/events/redis/redis.module';
import { UsersModule } from './modules/users/users.module';
import { AuthModule } from './modules/auth/auth.module';
import { HealthModule } from './modules/health/health.module';
import { CamerasModule } from './modules/cameras/cameras.module';
import { VehiclesModule } from './modules/vehicles/vehicles.module';
import { WatchlistsModule } from './modules/watchlists/watchlists.module';
import { AlertsModule } from './modules/alerts/alerts.module';
import { AuditModule } from './modules/audit/audit.module';
import { EvidenceModule } from './modules/evidence/evidence.module';
import { DashboardModule } from './modules/dashboard/dashboard.module';
import { EventsModule } from './common/events/events.module';
import { RequestIdMiddleware } from './common/middleware/request-id.middleware';
import { JwtAuthGuard } from './common/guards/jwt-auth.guard';
import { RolesGuard } from './common/guards/roles.guard';
import { RateLimitGuard } from './common/guards/rate-limit.guard';
import { HttpExceptionFilter } from './common/filters/http-exception.filter';
import { LoggingInterceptor } from './common/interceptors/logging.interceptor';
import { validateStartupEnvironment } from './common/config/security-config.util';

@Module({
  imports: [
    ConfigModule.forRoot({
      isGlobal: true,
      envFilePath: ['.env', '../.env'],
      validate: validateStartupEnvironment,
    }),
    PrismaModule,
    RedisModule,
    UsersModule,
    AuthModule,
    HealthModule,
    CamerasModule,
    VehiclesModule,
    WatchlistsModule,
    AlertsModule,
    AuditModule,
    EvidenceModule,
    DashboardModule,
    EventsModule,
  ],
  providers: [
    // Global per-route rate limiting guard (respects @RateLimit() metadata)
    {
      provide: APP_GUARD,
      useClass: RateLimitGuard,
    },
    // Global JWT authentication guard (respects @Public() decorator)
    {
      provide: APP_GUARD,
      useClass: JwtAuthGuard,
    },
    // Global server-side RBAC guard (respects @Roles() decorator)
    {
      provide: APP_GUARD,
      useClass: RolesGuard,
    },
    // Global standardized error envelope filter
    {
      provide: APP_FILTER,
      useClass: HttpExceptionFilter,
    },
    // Global structured logging interceptor with request IDs
    {
      provide: APP_INTERCEPTOR,
      useClass: LoggingInterceptor,
    },
  ],
})
export class AppModule implements NestModule {
  configure(consumer: MiddlewareConsumer) {
    consumer.apply(RequestIdMiddleware).forRoutes('*');
  }
}
