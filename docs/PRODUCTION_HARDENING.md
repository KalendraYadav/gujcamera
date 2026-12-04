# NETRAVA Production Hardening & Operational Runbook

## 1. Environment Security Contracts
- **Strict Secret Enforcement (`backend/src/common/config/security-config.util.ts`)**:
  - `NODE_ENV=production` rejects missing, placeholder, or `< 32` character `JWT_SECRET` / `JWT_REFRESH_SECRET` values at bootstrap (`AppModule.onModuleInit`).
  - MinIO credentials (`MINIO_ROOT_USER`, `MINIO_ROOT_PASSWORD`) must be explicitly provided; insecure hardcoded fallbacks have been removed from both the NestJS backend and Python AI worker.
  - Swagger UI (`/api/docs`) is disabled by default when `NODE_ENV=production` unless `ENABLE_SWAGGER=true`.
- **MediaMTX Stream & Control Authentication**:
  - Configure `MEDIAMTX_STREAM_PUBLISH_USER`, `MEDIAMTX_STREAM_PUBLISH_PASS`, `MEDIAMTX_STREAM_READ_USER`, `MEDIAMTX_STREAM_READ_PASS`, `MEDIAMTX_API_USER`, and `MEDIAMTX_API_PASSWORD`.
  - Unauthenticated (`user: any`) publish/read rules were removed from `video-gateway/mediamtx.yml` and `docker-compose.yml`.

## 2. SSRF & Outbound Camera Probe Allowlisting
- All RTSP (`net.Socket`) and ONVIF HTTP probe connections validate hostnames and resolve DNS first (`backend/src/common/utils/ssrf-guard.util.ts`), pinning socket connections directly to the verified resolved IP address to mitigate DNS rebinding.
- Loopback, cloud metadata (`169.254.169.254`, `metadata.google.internal`), link-local, and multicast ranges are blocked unconditionally unless an administrator explicitly grants internal CCTV subnet access via:
  - `CAMERA_ALLOWED_CIDRS` (comma-separated CIDR ranges, e.g. `10.20.0.0/16,192.168.100.0/24`)
  - `CAMERA_ALLOWED_HOSTS` (comma-separated exact hostnames, e.g. `video-gateway`)

## 3. Authentication, WebSocket & Tenant Isolation
- `JwtStrategy.validate` verifies active user status and resolves live role/department claims via `UsersService`.
- Refresh tokens carry `jti` + `familyId` single-use rotation in Redis with reuse-detection family revocation, alongside `POST /auth/logout` and `HttpOnly; SameSite=Strict` refresh cookies.
- WebSocket gateway (`AlertsGateway`) enforces Origin validation, supports `Sec-WebSocket-Protocol` bearer transport (avoiding `?token=` query string leakage), checks active DB user status, and scopes `broadcastAlert` / `broadcastAlertUpdate` strictly by department.

## 4. Database Scalability & Migrations
- Schema migration `backend/prisma/migrations/20261204120000_production_scalability_indexes/migration.sql` adds:
  - Functional GIST index `idx_cameras_geog_gist` on `CAST(ST_SetSRID(ST_MakePoint("long", lat), 4326) AS geography)` matching `ST_DWithin` corridor queries.
  - `pg_trgm` GIN index on `vehicle_sightings(plate_normalized gin_trgm_ops)` for fast fuzzy plate correlation.
  - Standalone `ts` B-tree indexes on `vehicle_sightings`, `alerts`, and `audit_logs`, plus `camera_streams(url_or_handle)`.
  - Unique deduplication constraint `(source_sighting_id, watchlist_entry_id)` on `alerts`.
- Run migrations safely against target databases with:
  ```bash
  cd backend && npx prisma migrate deploy
  ```

## 5. AI Worker Reliability
- Silent synthetic `MockOCREngine` fallback has been disabled by default (`OCR_ALLOW_MOCK=false`); missing Tesseract binaries mark worker health telemetry as `DEGRADED` (`ocr_ready: false`) rather than emitting fabricated license plates.
- Frame ingestion threads decouple from YOLO/OCR inference through a bounded `queue.Queue(maxsize=INFERENCE_QUEUE_MAXSIZE)` dropping oldest buffered frames on backpressure and tracking `inference_queue.drops` in Redis telemetry.

## 6. SEO Governance & Accessibility
- `frontend/app/robots.ts` and `frontend/middleware.ts` prevent indexing of authenticated operational routes (`X-Robots-Tag: noindex, nofollow, noarchive` and `Cache-Control: no-store`).
- Only the public `/login` entry route is listed in `frontend/app/sitemap.ts`.
- Interactive modals share `frontend/components/ui/Modal.tsx` with `role="dialog"`, `aria-modal`, Escape handling, and focus restoration.
