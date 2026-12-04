// ==============================================================================
// Dashboard & Operational Command Center Service
// Gujarat Police Innovation Challenge 2026
// Source of Truth: master_architecture.md (Section 6, 8, 14.2)
//                  Phase 9 Operational Command Center Specification
//
// Provides high-performance, single-query aggregation for the Operational
// Command Center. Avoids N+1 requests by compiling system health, camera telemetry,
// active alert priorities, watchlist matches, recent CCTV sightings, jurisdiction
// distributions, and recent investigation audit events into a single payload.
// ==============================================================================

import { Injectable, Logger, Optional, Inject } from '@nestjs/common';
import { PrismaService } from '../../prisma/prisma.service';
import { RedisStreamClient } from '../../common/events/redis/redis-stream.client';
import { SightingEventConsumer } from '../../common/events/consumers/sighting-event.consumer';
import { MediaGatewayService } from '../cameras/media-gateway.service';
import { CamerasService } from '../cameras/cameras.service';
import { AuthenticatedUser } from '../../common/decorators/current-user.decorator';
import { OperationalStatus, AlertSeverity, AlertStatus, Prisma } from '@prisma/client';

export interface SystemHealthState {
  database: 'HEALTHY' | 'DEGRADED' | 'UNAVAILABLE';
  stream_gateway: 'HEALTHY' | 'DEGRADED' | 'UNAVAILABLE';
  ai_pipeline: 'HEALTHY' | 'DEGRADED' | 'UNAVAILABLE';
  event_pipeline: 'HEALTHY' | 'DEGRADED' | 'UNAVAILABLE';
  camera_network: 'ONLINE' | 'DEGRADED' | 'OFFLINE';
  postgis: 'HEALTHY' | 'DEGRADED' | 'UNAVAILABLE';
}

export interface CameraOverviewState {
  total: number;
  online: number;
  degraded: number;
  offline: number;
  error: number;
  configured_prototype_sources: number;
}

export interface AlertSummaryItem {
  id: string;
  severity: string;
  status: string;
  category: string;
  reason: string;
  plate: string;
  camera_name: string;
  city: string;
  timestamp: string;
}

export interface WatchlistSummaryItem {
  plate: string;
  category: string;
  priority: string;
  camera_name: string;
  city: string;
  timestamp: string;
  alert_id?: string;
}

export interface RecentSightingItem {
  id: string;
  plate: string;
  camera_name: string;
  city: string;
  confidence: number;
  consensus_frames: number;
  has_evidence: boolean;
  timestamp: string;
  is_watchlisted: boolean;
}

export interface JurisdictionSummaryItem {
  id: string;
  name: string;
  code: string;
  total_cameras: number;
  online_cameras: number;
  active_alerts: number;
  recent_sightings: number;
}

export interface InvestigationAuditEvent {
  id: string;
  timestamp: string;
  actor_email: string;
  actor_role: string;
  action: string;
  resource: string;
  target?: string;
}

export interface OperationalSummaryResponse {
  timestamp: string;
  system: SystemHealthState;
  cameras: CameraOverviewState;
  alerts: {
    total_active: number;
    critical: number;
    high: number;
    medium: number;
    recent: AlertSummaryItem[];
  };
  watchlists: {
    total_watchlists: number;
    active_entries: number;
    recent_matches: WatchlistSummaryItem[];
  };
  sightings: {
    recent_observations: RecentSightingItem[];
  };
  jurisdictions: JurisdictionSummaryItem[];
  investigations: {
    recent_events: InvestigationAuditEvent[];
  };
  disclaimer: string;
}

const CANONICAL_JURISDICTIONS = [
  { id: 'ahmedabad', name: 'Ahmedabad', code: 'AHM' },
  { id: 'surat', name: 'Surat', code: 'SUR' },
  { id: 'vadodara', name: 'Vadodara', code: 'VAD' },
  { id: 'rajkot', name: 'Rajkot', code: 'RJK' },
  { id: 'gandhinagar', name: 'Gandhinagar', code: 'GND' },
  { id: 'expressway', name: 'NE-1 Expressway Corridor', code: 'EXP' },
];

@Injectable()
export class DashboardService {
  private readonly logger = new Logger(DashboardService.name);
  private readonly summaryCache = new Map<string, { expiresAt: number; payload: OperationalSummaryResponse }>();
  private static readonly SUMMARY_CACHE_TTL_MS = 10000;

  constructor(
    private readonly prisma: PrismaService,
    @Optional() @Inject(RedisStreamClient) private readonly redisClient?: RedisStreamClient,
    @Optional() @Inject(SightingEventConsumer) private readonly sightingConsumer?: SightingEventConsumer,
    @Optional() @Inject(MediaGatewayService) private readonly mediaGatewayService?: MediaGatewayService,
    @Optional() @Inject(CamerasService) private readonly camerasService?: CamerasService,
  ) {}

  /**
   * Aggregate operational intelligence summary across all modules using database-side SQL aggregations
   * and strict department/role-scoped caching.
   */
  async getOperationalSummary(user: AuthenticatedUser): Promise<OperationalSummaryResponse> {
    const isGlobalRole = user?.role === 'SUPER_ADMIN' || user?.role === 'SYSTEM_AUDITOR';
    const scopedDeptId = !isGlobalRole && user?.departmentId ? user.departmentId : undefined;
    const cacheKey = `gujcamera:dashboard:summary:${user?.role || 'ANON'}:${scopedDeptId || 'GLOBAL'}`;

    const timestamp = new Date().toISOString();
    const useSqlAgg = typeof (this.prisma as any).$queryRaw === 'function';
    const allowCache = process.env.NODE_ENV !== 'test';

    let cachedDbSlice: Omit<OperationalSummaryResponse, 'timestamp' | 'system'> | null = null;
    if (allowCache) {
      const cachedMem = this.summaryCache.get(cacheKey);
      if (cachedMem && cachedMem.expiresAt > Date.now()) {
        const { timestamp: _t, system: _s, ...slice } = cachedMem.payload;
        cachedDbSlice = slice;
      } else if (this.redisClient && typeof this.redisClient.get === 'function') {
        try {
          const cachedRedis = await this.redisClient.get(cacheKey);
          if (cachedRedis) {
            const parsed = JSON.parse(cachedRedis) as OperationalSummaryResponse;
            if (parsed && parsed.cameras && parsed.alerts && parsed.jurisdictions) {
              this.summaryCache.set(cacheKey, {
                expiresAt: Date.now() + DashboardService.SUMMARY_CACHE_TTL_MS,
                payload: parsed,
              });
              const { timestamp: _t, system: _s, ...slice } = parsed;
              cachedDbSlice = slice;
            }
          }
        } catch {
          // Proceed with live query if cache read fails
        }
      }
    }

    const alertDeptScope = scopedDeptId
      ? {
          OR: [
            { sighting: { camera: { departmentId: scopedDeptId } } },
            { watchlistEntry: { watchlist: { departmentId: scopedDeptId } } },
          ],
        }
      : {};
    const sightingDeptScope = scopedDeptId ? { camera: { departmentId: scopedDeptId } } : {};
    const watchlistDeptScope = scopedDeptId ? { departmentId: scopedDeptId } : {};

    // 1. Live Subsystem Checks (never cached so AI/Gateway/DB outages surface immediately) +
    //    SQL Aggregations (skipped when DB slice cache hit)
    const [
      dbHealthRes,
      redisHealthyRes,
      mediaGatewayRes,
      cameraHealthRes,
      jurisdictionCameraAggRes,
      jurisdictionAlertAggRes,
      camerasFallbackRes,
      activeAlertsCountRes,
      criticalAlertsCountRes,
      highAlertsCountRes,
      mediumAlertsCountRes,
      recentAlertsRes,
      watchlistsCountRes,
      activeEntriesCountRes,
      recentSightingsRes,
      recentAuditLogsRes,
    ] = await Promise.allSettled([
      this.prisma.checkHealth(),
      this.redisClient ? this.redisClient.isHealthy() : Promise.resolve(false),
      this.mediaGatewayService ? this.mediaGatewayService.checkHealth(1500) : Promise.resolve({ isHealthy: false }),
      cachedDbSlice
        ? Promise.resolve({
            total_cameras: cachedDbSlice.cameras.total,
            online: cachedDbSlice.cameras.online,
            degraded: cachedDbSlice.cameras.degraded,
            offline: cachedDbSlice.cameras.offline,
            error: cachedDbSlice.cameras.error,
          })
        : this.camerasService
        ? this.camerasService.getCameraHealthSummary(user)
        : Promise.resolve({ total_cameras: 0, online: 0, degraded: 0, offline: 0, error: 0 }),
      !cachedDbSlice && useSqlAgg
        ? this.prisma.$queryRaw<Array<{ district: string | null; total_cameras: bigint | number; online_cameras: bigint | number; sightings_count: bigint | number }>>`
            SELECT
              CASE
                WHEN UPPER(c.name) LIKE '%EXPRESSWAY%' OR UPPER(COALESCE(l.address, '')) LIKE '%EXPRESSWAY%' OR UPPER(c.name) LIKE '%CORRIDOR%'
                  THEN 'NE-1 Expressway Corridor'
                ELSE COALESCE(NULLIF(TRIM(l.district), ''), 'Gujarat')
              END AS district,
              COUNT(*)::bigint AS total_cameras,
              COUNT(*) FILTER (WHERE c.operational_status = 'ONLINE')::bigint AS online_cameras,
              COALESCE((
                SELECT COUNT(*)::bigint
                FROM vehicle_sightings vs
                INNER JOIN cameras c2 ON c2.id = vs.camera_id
                LEFT JOIN locations l2 ON l2.camera_id = c2.id
                WHERE (
                  CASE
                    WHEN UPPER(c2.name) LIKE '%EXPRESSWAY%' OR UPPER(COALESCE(l2.address, '')) LIKE '%EXPRESSWAY%' OR UPPER(c2.name) LIKE '%CORRIDOR%'
                      THEN 'NE-1 Expressway Corridor'
                    ELSE COALESCE(NULLIF(TRIM(l2.district), ''), 'Gujarat')
                  END
                ) = (
                  CASE
                    WHEN UPPER(c.name) LIKE '%EXPRESSWAY%' OR UPPER(COALESCE(l.address, '')) LIKE '%EXPRESSWAY%' OR UPPER(c.name) LIKE '%CORRIDOR%'
                      THEN 'NE-1 Expressway Corridor'
                    ELSE COALESCE(NULLIF(TRIM(l.district), ''), 'Gujarat')
                  END
                )
                ${scopedDeptId ? Prisma.sql`AND c2.department_id = ${scopedDeptId}::uuid` : Prisma.empty}
              ), 0)::bigint AS sightings_count
            FROM cameras c
            LEFT JOIN locations l ON l.camera_id = c.id
            WHERE c.is_active = true
              ${scopedDeptId ? Prisma.sql`AND c.department_id = ${scopedDeptId}::uuid` : Prisma.empty}
            GROUP BY 1
          `
        : Promise.resolve(null),
      useSqlAgg
        ? this.prisma.$queryRaw<Array<{ district: string | null; active_alerts: bigint | number }>>`
            SELECT
              CASE
                WHEN UPPER(c.name) LIKE '%EXPRESSWAY%' OR UPPER(COALESCE(l.address, '')) LIKE '%EXPRESSWAY%' OR UPPER(c.name) LIKE '%CORRIDOR%'
                  THEN 'NE-1 Expressway Corridor'
                ELSE COALESCE(NULLIF(TRIM(l.district), ''), 'Gujarat')
              END AS district,
              COUNT(*)::bigint AS active_alerts
            FROM alerts a
            INNER JOIN vehicle_sightings vs ON vs.id = a.source_sighting_id
            INNER JOIN cameras c ON c.id = vs.camera_id
            LEFT JOIN locations l ON l.camera_id = c.id
            WHERE a.status IN ('NEW', 'ACKNOWLEDGED', 'INVESTIGATING')
              ${scopedDeptId ? Prisma.sql`AND c.department_id = ${scopedDeptId}::uuid` : Prisma.empty}
            GROUP BY 1
          `
        : Promise.resolve(null),
      !useSqlAgg
        ? this.prisma.camera.findMany({
            where: { isActive: true, ...(scopedDeptId ? { departmentId: scopedDeptId } : {}) },
            take: 1000,
            select: {
              id: true,
              name: true,
              operationalStatus: true,
              location: { select: { district: true, address: true } },
              _count: { select: { sightings: true } },
            },
          })
        : Promise.resolve(null),
      this.prisma.alert.count({
        where: {
          status: { in: [AlertStatus.NEW, AlertStatus.ACKNOWLEDGED, AlertStatus.INVESTIGATING] },
          ...alertDeptScope,
        },
      }),
      this.prisma.alert.count({
        where: {
          status: { in: [AlertStatus.NEW, AlertStatus.ACKNOWLEDGED, AlertStatus.INVESTIGATING] },
          severity: AlertSeverity.CRITICAL,
          ...alertDeptScope,
        },
      }),
      this.prisma.alert.count({
        where: {
          status: { in: [AlertStatus.NEW, AlertStatus.ACKNOWLEDGED, AlertStatus.INVESTIGATING] },
          severity: AlertSeverity.HIGH,
          ...alertDeptScope,
        },
      }),
      this.prisma.alert.count({
        where: {
          status: { in: [AlertStatus.NEW, AlertStatus.ACKNOWLEDGED, AlertStatus.INVESTIGATING] },
          severity: AlertSeverity.MEDIUM,
          ...alertDeptScope,
        },
      }),
      this.prisma.alert.findMany({
        take: 6,
        where: alertDeptScope,
        orderBy: { ts: 'desc' },
        include: {
          sighting: {
            include: {
              camera: {
                include: { location: true },
              },
            },
          },
          watchlistEntry: true,
        },
      }),
      this.prisma.watchlist.count({ where: watchlistDeptScope }),
      this.prisma.watchlistEntry.count({
        where: {
          active: true,
          ...(scopedDeptId ? { watchlist: { departmentId: scopedDeptId } } : {}),
        },
      }),
      this.prisma.vehicleSighting.findMany({
        take: 8,
        where: sightingDeptScope,
        orderBy: { ts: 'desc' },
        include: {
          camera: {
            include: { location: true },
          },
          alerts: {
            select: { id: true },
          },
        },
      }),
      this.prisma.auditLog.findMany({
        take: 6,
        orderBy: { ts: 'desc' },
        include: {
          actor: {
            select: {
              email: true,
              role: { select: { name: true } },
            },
          },
        },
      }),
    ]);

    // 2. Resolve System Health
    const dbHealthy = dbHealthRes.status === 'fulfilled' && dbHealthRes.value.isHealthy;
    const redisHealthy = redisHealthyRes.status === 'fulfilled' && redisHealthyRes.value;
    const gatewayHealthy = mediaGatewayRes.status === 'fulfilled' && mediaGatewayRes.value.isHealthy;

    let aiPipelineStatus: 'HEALTHY' | 'DEGRADED' | 'UNAVAILABLE' = 'HEALTHY';
    if (!redisHealthy) {
      aiPipelineStatus = 'DEGRADED';
    } else if (this.sightingConsumer && this.sightingConsumer.totalProcessingErrors > 0) {
      aiPipelineStatus = 'DEGRADED';
    } else if (this.redisClient && typeof this.redisClient.get === 'function') {
      try {
        const telemetryRaw = await this.redisClient.get('gujcamera:telemetry:ai-worker');
        if (!telemetryRaw) {
          aiPipelineStatus = 'UNAVAILABLE';
        } else {
          const parsed = JSON.parse(telemetryRaw);
          const nowSec = Date.now() / 1000;
          const isFresh = nowSec - (parsed.timestamp || 0) < 30;
          const isProcessingStalled = Boolean(
            parsed.last_processing_timestamp &&
            nowSec - parsed.last_processing_timestamp > 30 &&
            parsed.streams?.total > 0,
          );
          if (!isFresh || parsed.status === 'STOPPED') {
            aiPipelineStatus = 'UNAVAILABLE';
          } else if (
            parsed.status === 'DEGRADED' ||
            isProcessingStalled ||
            (parsed.events?.buffer_drops && parsed.events.buffer_drops > 0) ||
            (parsed.inference?.p95_latency_ms && parsed.inference.p95_latency_ms > 350)
          ) {
            aiPipelineStatus = 'DEGRADED';
          } else {
            aiPipelineStatus = 'HEALTHY';
          }
        }
      } catch {
        aiPipelineStatus = 'DEGRADED';
      }
    }

    const camSummary = cameraHealthRes.status === 'fulfilled' ? cameraHealthRes.value : null;
    const totalCameras = camSummary?.total_cameras || 0;
    const onlineCameras = camSummary?.online || 0;
    const degradedCameras = camSummary?.degraded || 0;
    const offlineCameras = camSummary?.offline || 0;
    const errorCameras = camSummary?.error || 0;

    let cameraNetworkStatus: 'ONLINE' | 'DEGRADED' | 'OFFLINE' = 'ONLINE';
    if (totalCameras === 0 || onlineCameras === 0) {
      cameraNetworkStatus = 'OFFLINE';
    } else if (degradedCameras > 0 || offlineCameras > 0 || errorCameras > 0) {
      cameraNetworkStatus = 'DEGRADED';
    }

    const system: SystemHealthState = {
      database: dbHealthy ? 'HEALTHY' : 'UNAVAILABLE',
      postgis: dbHealthy ? 'HEALTHY' : 'UNAVAILABLE',
      stream_gateway: gatewayHealthy ? 'HEALTHY' : 'DEGRADED',
      ai_pipeline: aiPipelineStatus,
      event_pipeline: redisHealthy ? 'HEALTHY' : 'DEGRADED',
      camera_network: cameraNetworkStatus,
    };

    const cameras: CameraOverviewState = {
      total: totalCameras,
      online: onlineCameras,
      degraded: degradedCameras,
      offline: offlineCameras,
      error: errorCameras,
      configured_prototype_sources: totalCameras,
    };

    // 4. Resolve Active Alerts
    const totalActiveAlerts = activeAlertsCountRes.status === 'fulfilled' ? activeAlertsCountRes.value : 0;
    const criticalAlerts = criticalAlertsCountRes.status === 'fulfilled' ? criticalAlertsCountRes.value : 0;
    const highAlerts = highAlertsCountRes.status === 'fulfilled' ? highAlertsCountRes.value : 0;
    const mediumAlerts = mediumAlertsCountRes.status === 'fulfilled' ? mediumAlertsCountRes.value : 0;

    const rawAlerts = recentAlertsRes.status === 'fulfilled' ? recentAlertsRes.value : [];
    const recentAlerts: AlertSummaryItem[] = rawAlerts.map((a) => ({
      id: a.id,
      severity: a.severity,
      status: a.status,
      category: a.watchlistEntry?.category || 'SIGHTING_FLAG',
      reason: a.watchlistEntry?.reason || 'Flagged CCTV observation',
      plate: a.watchlistEntry?.plateNormalized || a.sighting?.plateNormalized || 'UNKNOWN',
      camera_name: a.sighting?.camera?.name || 'SURVEILLANCE CAMERA',
      city: a.sighting?.camera?.location?.district || 'Gujarat',
      timestamp: a.ts.toISOString(),
    }));

    // 5. Resolve Watchlist Matches
    const totalWatchlists = watchlistsCountRes.status === 'fulfilled' ? watchlistsCountRes.value : 0;
    const activeEntries = activeEntriesCountRes.status === 'fulfilled' ? activeEntriesCountRes.value : 0;

    const recentMatches: WatchlistSummaryItem[] = rawAlerts
      .filter((a) => a.watchlistEntry)
      .slice(0, 5)
      .map((a) => ({
        plate: a.watchlistEntry!.plateNormalized,
        category: a.watchlistEntry!.category,
        priority: a.watchlistEntry!.priority,
        camera_name: a.sighting?.camera?.name || 'SURVEILLANCE CAMERA',
        city: a.sighting?.camera?.location?.district || 'Gujarat',
        timestamp: a.ts.toISOString(),
        alert_id: a.id,
      }));

    // 6. Resolve Recent Vehicle Observations (CCTV Sightings)
    const rawSightings = recentSightingsRes.status === 'fulfilled' ? recentSightingsRes.value : [];
    const recentSightings: RecentSightingItem[] = rawSightings.map((s) => ({
      id: s.id,
      plate: s.plateNormalized,
      camera_name: s.camera?.name || 'SURVEILLANCE CAMERA',
      city: s.camera?.location?.district || 'Gujarat',
      confidence: Number(s.confidence),
      consensus_frames: s.consensusOf,
      has_evidence: Boolean(s.frameRef),
      timestamp: s.ts.toISOString(),
      is_watchlisted: Array.isArray(s.alerts) && s.alerts.length > 0,
    }));

    if (cachedDbSlice) {
      return {
        timestamp,
        system,
        ...cachedDbSlice,
      };
    }

    // 7. Resolve Jurisdiction Activity (SQL-aggregated in production; fallback for mock Prisma in isolated specs)
    const canonicalNames = new Set(CANONICAL_JURISDICTIONS.map((j) => j.name.toUpperCase()));
    let jurisdictions: JurisdictionSummaryItem[] = [];

    const sqlCamRows =
      jurisdictionCameraAggRes.status === 'fulfilled' && Array.isArray(jurisdictionCameraAggRes.value)
        ? jurisdictionCameraAggRes.value
        : null;
    const sqlAlertRows =
      jurisdictionAlertAggRes.status === 'fulfilled' && Array.isArray(jurisdictionAlertAggRes.value)
        ? jurisdictionAlertAggRes.value
        : null;

    if (sqlCamRows) {
      const camAggMap = new Map<string, { total: number; online: number; sightings: number }>();
      const alertAggMap = new Map<string, number>();
      const discoveredDistricts = new Set<string>();

      for (const row of sqlCamRows) {
        const dist = (row.district || 'Gujarat').trim();
        const keyUpper = dist.toUpperCase();
        camAggMap.set(keyUpper, {
          total: Number(row.total_cameras || 0),
          online: Number(row.online_cameras || 0),
          sightings: Number(row.sightings_count || 0),
        });
        if (!canonicalNames.has(keyUpper) && dist !== 'NE-1 Expressway Corridor') {
          discoveredDistricts.add(dist);
        }
      }

      if (sqlAlertRows) {
        for (const row of sqlAlertRows) {
          const dist = (row.district || 'Gujarat').trim().toUpperCase();
          alertAggMap.set(dist, (alertAggMap.get(dist) || 0) + Number(row.active_alerts || 0));
        }
      }

      const allJurisdictionTargets = [
        ...CANONICAL_JURISDICTIONS,
        ...Array.from(discoveredDistricts).map((dist) => ({
          id: dist.toLowerCase().replace(/[^a-z0-9]/g, '-'),
          name: dist,
          code: dist.substring(0, 3).toUpperCase(),
        })),
      ];

      jurisdictions = allJurisdictionTargets.map((j) => {
        const lookupKey = j.name.toUpperCase();
        const camStats = camAggMap.get(lookupKey) || { total: 0, online: 0, sightings: 0 };
        return {
          id: j.id,
          name: j.name,
          code: j.code,
          total_cameras: camStats.total,
          online_cameras: camStats.online,
          active_alerts: alertAggMap.get(lookupKey) || 0,
          recent_sightings: camStats.sightings,
        };
      });
    } else {
      const allCameras =
        camerasFallbackRes.status === 'fulfilled' && Array.isArray(camerasFallbackRes.value)
          ? camerasFallbackRes.value
          : [];
      const cameraCityMap = new Map<string, string>();
      const discoveredDistricts = new Set<string>();
      for (const c of allCameras) {
        const dist = c.location?.district?.trim();
        const nameUpper = (c.name || '').toUpperCase();
        const addrUpper = (c.location?.address || '').toUpperCase();
        const isExpressway =
          nameUpper.includes('EXPRESSWAY') || addrUpper.includes('EXPRESSWAY') || nameUpper.includes('CORRIDOR');
        if (dist && !isExpressway && !canonicalNames.has(dist.toUpperCase())) {
          discoveredDistricts.add(dist);
        }
      }

      const allJurisdictionTargets = [
        ...CANONICAL_JURISDICTIONS,
        ...Array.from(discoveredDistricts).map((dist) => ({
          id: dist.toLowerCase().replace(/[^a-z0-9]/g, '-'),
          name: dist,
          code: dist.substring(0, 3).toUpperCase(),
        })),
      ];

      jurisdictions = allJurisdictionTargets.map((j) => {
        const matchingCameras = allCameras.filter((c) => {
          const nameUpper = (c.name || '').toUpperCase();
          const addrUpper = (c.location?.address || '').toUpperCase();
          const distUpper = (c.location?.district || '').toUpperCase();

          if (j.id === 'expressway') {
            return nameUpper.includes('EXPRESSWAY') || addrUpper.includes('EXPRESSWAY') || nameUpper.includes('CORRIDOR');
          }
          if (nameUpper.includes('EXPRESSWAY') || addrUpper.includes('EXPRESSWAY')) {
            return false;
          }
          return distUpper === j.name.toUpperCase();
        });

        matchingCameras.forEach((c) => cameraCityMap.set(c.id, j.id));

        const onlineCount = matchingCameras.filter((c) => c.operationalStatus === OperationalStatus.ONLINE).length;
        const sightingsCount = matchingCameras.reduce((acc, c) => acc + (c._count?.sightings || 0), 0);
        const matchingAlerts = rawAlerts.filter((a) => {
          const camId = a.sighting?.cameraId;
          return camId && cameraCityMap.get(camId) === j.id;
        }).length;

        return {
          id: j.id,
          name: j.name,
          code: j.code,
          total_cameras: matchingCameras.length,
          online_cameras: onlineCount,
          active_alerts: matchingAlerts,
          recent_sightings: sightingsCount,
        };
      });
    }

    // 8. Resolve Recent Investigation Events
    const rawAuditLogs = recentAuditLogsRes.status === 'fulfilled' ? recentAuditLogsRes.value : [];
    const recentAuditEvents: InvestigationAuditEvent[] = rawAuditLogs.map((log) => {
      const details = (log.after as any) || {};
      const target = details.plate_normalized || details.plate || details.search_query || details.evidence_id || details.camera_id;
      return {
        id: log.id,
        timestamp: log.ts.toISOString(),
        actor_email: log.actor?.email || 'SYSTEM / AUTOMATED',
        actor_role: log.actor?.role?.name || 'SYSTEM',
        action: log.action,
        resource: log.resource,
        target: target ? String(target) : undefined,
      };
    });

    const response: OperationalSummaryResponse = {
      timestamp,
      system,
      cameras,
      alerts: {
        total_active: totalActiveAlerts,
        critical: criticalAlerts,
        high: highAlerts,
        medium: mediumAlerts,
        recent: recentAlerts,
      },
      watchlists: {
        total_watchlists: totalWatchlists,
        active_entries: activeEntries,
        recent_matches: recentMatches,
      },
      sightings: {
        recent_observations: recentSightings,
      },
      jurisdictions,
      investigations: {
        recent_events: recentAuditEvents,
      },
      disclaimer:
        'NETRAVA correlates discrete CCTV sightings using timestamps, camera locations and observed vehicle identifiers. Metrics reflect configured prototype and research sources, not nationwide deployment.',
    };

    if (this.summaryCache.size > 500) {
      this.summaryCache.clear();
    }
    this.summaryCache.set(cacheKey, {
      expiresAt: Date.now() + DashboardService.SUMMARY_CACHE_TTL_MS,
      payload: response,
    });
    if (this.redisClient && typeof this.redisClient.set === 'function') {
      void this.redisClient.set(
        cacheKey,
        JSON.stringify(response),
        Math.ceil(DashboardService.SUMMARY_CACHE_TTL_MS / 1000),
      );
    }

    return response;
  }
}
