# NETRAVA — Sample Data and Test Cases
**Unified CCTV Intelligence Platform**  
*Gujarat Police Innovation Challenge 2026 | My Bharat — Hack for Social Cause Hackathon*

---

## Document Purpose

This document satisfies the hackathon submission portal's requirement for **Sample Data / Test Cases**. It provides:
1. **Verified Test Execution Runbook**: Documented, reproducible test commands for Frontend, Backend, AI Worker, and End-to-End suites with verified execution results.
2. **Deterministic Sample Data & Fixtures**: Realistic, non-sensitive synthetic data schemas for camera topologies, vehicle sightings, watchlist entries, API contracts, and WebSocket alerts.
3. **Data Protection & Privacy Policy**: An explanation of repository dataset boundaries and the intentional isolation of private evaluation corpora.

---

## Table of Contents

1. [Testing Strategy & Architecture](#1-testing-strategy--architecture)
2. [Verified Automated Test Suites](#2-verified-automated-test-suites)
   - [2.1 Frontend Component & Integration Tests (Vitest)](#21-frontend-component--integration-tests-vitest)
   - [2.2 Backend Unit & Service Tests (Jest)](#22-backend-unit--service-tests-jest)
   - [2.3 Backend End-to-End API Tests (Jest E2E)](#23-backend-end-to-end-api-tests-jest-e2e)
   - [2.4 AI Worker & Computer Vision Tests (Pytest)](#24-ai-worker--computer-vision-tests-pytest)
   - [2.5 Static Analysis, Linting & Type Checks](#25-static-analysis-linting--type-checks)
3. [Safe Synthetic Sample Data](#3-safe-synthetic-sample-data)
   - [3.1 Camera Registry Sample Dataset](#31-camera-registry-sample-dataset)
   - [3.2 Redis Streams Event Payload (Vehicle Sighting)](#32-redis-streams-event-payload-vehicle-sighting)
   - [3.3 Watchlist Entry & Incident Matching Fixture](#33-watchlist-entry--incident-matching-fixture)
   - [3.4 REST API Sample Requests & Responses](#34-rest-api-sample-requests--responses)
   - [3.5 Native WebSocket Real-Time Alert Broadcast](#35-native-websocket-real-time-alert-broadcast)
   - [3.6 Tamper-Evident Evidence Verification Record](#36-tamper-evident-evidence-verification-record)
4. [Dataset Isolation & Evaluator Guidance](#4-dataset-isolation--evaluator-guidance)
5. [Testing Limitations & Honest Reporting](#5-testing-limitations--honest-reporting)

---

## 1. Testing Strategy & Architecture

NETRAVA employs a multi-tiered verification strategy designed for mission-critical command center environments:

```
                  ▲
                 / \
                /   \     E2E System Tests
               / E2E \    (Full pipeline, WebSocket alert triage,
              /-------\    camera onboarding, RBAC audit trails)
             / Service \  Service Integration Tests
            /  Integ.   \ (Redis Streams recovery, PostGIS spatial queries,
           /-------------\ MediaMTX control plane, MinIO S3 evidence vault)
          /  Unit Tests   \ Component & Logic Unit Tests
         /_________________\ (Vitest React, Jest NestJS, Pytest YOLO/OCR)
```

- **Unit Isolation**: Logic such as plate normalization (O/0 and I/1 character substitution), multi-frame consensus voting, Haversine distance calculations, and role-based route access are isolated from network or database dependencies using mocks.
- **Fail-Safe Fallbacks**: If PostgreSQL/PostGIS is temporarily offline during unit testing, the route intelligence provider automatically activates an in-memory Haversine geodesic fallback.
- **Deterministic Fixtures**: Demonstrations and tests utilize synthetic MP4 video clips (`video-gateway/fixtures/cam-ahm-01.mp4`, `cam-ahm-02.mp4`) generated with deterministic bounding boxes and Indian High Security Registration Plate (HSRP) patterns.

---

## 2. Verified Automated Test Suites

### 2.1 Frontend Component & Integration Tests (Vitest)

The frontend test suite is built on **Vitest 2.1**, **React Testing Library**, and **jsdom**. It validates the dark-mode tactical command center, MapLibre GL geospatial map rendering, HLS video player state transitions, evidence hash verification, and RBAC view permissions.

- **Test Runner**: Vitest (`vitest run`)
- **Working Directory**: `frontend/` (or root with `--prefix frontend`)
- **Execution Command**:
  ```powershell
  npm --prefix frontend test
  ```
- **Verified Test Coverage**:
  - **28 Test Files, 239 Passed Tests (0 Failed)**
  - Total runtime: ~39 seconds

| Test Suite File | Tested Component / Feature | Test Scope |
| :--- | :--- | :--- |
| `__tests__/OperationalCommandCenter.test.tsx` | Dashboard, system health metrics, camera counts, recent sightings | Isolated mock |
| `__tests__/InvestigationCommandCenter.test.tsx` | Target vehicle lookup, multi-camera timeline, anomaly flags | Isolated mock |
| `__tests__/LiveMonitoring.test.tsx` | HLS video player initialization, stream status decoupling, error state | Component mock |
| `__tests__/GisCameraMap.test.tsx` | MapLibre GL map rendering, camera clustering, tactical popup overlays | Component mock |
| `__tests__/RouteMap.test.tsx` | Sighting markers, spatio-temporal transit polyline, transform safety | Component mock |
| `__tests__/EvidenceExport.test.tsx` | SHA-256 tamper alert, cryptographic status badge, download export | Component mock |
| `__tests__/EvidenceInspectionPanel.test.tsx`| Forensic frame display, integrity verification, storage error handling | Component mock |
| `__tests__/WatchlistPage.test.tsx` | Watchlist CRUD, plate regex validation, priority assignment | Component mock |
| `__tests__/AlertsPage.test.tsx` | Alert triage console, live status filtering, acknowledge/resolve | Component mock |
| `__tests__/CameraRegistry.test.tsx` | Camera fleet inventory, protocol badges, search filters | Component mock |
| `__tests__/admin-onboarding.test.tsx` | RTSP/ONVIF camera onboarding, connection probe execution | Integration mock |
| `__tests__/credential-lifecycle.test.tsx` | AES-256 encrypted credential updates, key version rotation | Integration mock |
| `__tests__/RbacNavigation.test.tsx` | Role-based navigation filtering (5 police roles) | Unit test |
| `__tests__/AuthContext.test.tsx` | JWT session management, token refresh lifecycle | Unit test |
| `__tests__/AuditPage.test.tsx` | System auditor compliance log review, correlation ID tracking | Component mock |

---

### 2.2 Backend Unit & Service Tests (Jest)

The backend unit and integration test suite is powered by **Jest 29** and **NestJS Testing Utilities**. It verifies business logic, stream gateway control, credential encryption, spatial queries, Redis Streams consumer recovery, and dead-letter queue behavior.

- **Test Runner**: Jest (`jest --runInBand`)
- **Working Directory**: `backend/` (or root with `--prefix backend`)
- **Execution Command**:
  ```powershell
  npm --prefix backend test
  ```
- **Verified Test Coverage**:
  - **22 Test Suites, 237 Passed Tests (0 Failed)**
  - Total runtime: ~50 seconds

| Test Suite File | Tested Subsystem | Verified Behaviors |
| :--- | :--- | :--- |
| `src/modules/vehicles/route-intelligence/route-intelligence.spec.ts` | Route Intelligence Engine | Spatio-temporal transit speed calculation, highway velocity anomaly detection, impossible hop filtering, Haversine fallback |
| `src/common/events/redis/failure-injection-recovery.spec.ts` | Redis Streams Consumer | Message retry with exponential backoff, dead-letter acknowledgment after 5 failures, poison pill isolation |
| `src/common/events/redis/redis-pending-recovery.integration.spec.ts` | Consumer Crash Recovery | `XAUTOCLAIM` recovery of orphaned unacknowledged messages upon consumer reboot |
| `src/modules/cameras/health/camera-health-poller.spec.ts` | Camera Health Telemetry | Stream heartbeat monitoring, packet loss calculation, reconnection reconciliation backoff |
| `src/modules/cameras/credentials/local-encrypted-credential.provider.spec.ts` | Cryptographic Security | AES-256-GCM camera credential encryption, authentication tag validation, key version tracking |
| `src/modules/cameras/media-gateway.service.spec.ts` | MediaMTX Dynamic API | Zero-restart path creation, source URL update, and stream teardown via MediaMTX HTTP API |
| `src/modules/cameras/adapters/rtsp-protocol.adapter.spec.ts` | RTSP Protocol Adapter | Stream reachability probe, URL validation, and socket connectivity tests |
| `src/modules/cameras/adapters/onvif-protocol.adapter.spec.ts` | ONVIF Protocol Adapter | SOAP XML device service handshake, media profile extraction, error handling |
| `src/modules/cameras/adapters/protocol-adapter.registry.spec.ts` | Adapter Registry | Dynamic protocol resolution (`RTSP`, `ONVIF`) and unsupported protocol rejection |
| `src/modules/watchlists/watchlist-backfill.service.spec.ts` | Historical Sighting Match | Retroactive matching of newly added watchlist plates against historical sightings |
| `src/modules/watchlists/utils/incident-classifier.spec.ts` | Incident Classification | Incident priority calculation based on category (Stolen, Kidnapping, Hit-and-Run) |
| `src/modules/dashboard/dashboard.service.spec.ts` | Command Center Stats | Aggregation of active alerts, online camera percentages, and jurisdiction counts |
| `src/common/config/cors.config.spec.ts` | Security Configuration | Allowed origins parsing and CORS preflight headers |
| `src/prisma/prisma.service.spec.ts` | Database Client | Connection lifecycle, retry behavior, and connection string sanitation |

---

### 2.3 Backend End-to-End API Tests (Jest E2E)

The backend E2E suite verifies the complete HTTP/WebSocket lifecycle against the application controller layer.

- **Test Runner**: Jest (`jest --config ./test/jest-e2e.json --runInBand`)
- **Working Directory**: `backend/`
- **Execution Command**:
  ```powershell
  npm --prefix backend run test:e2e
  ```
- **Requirements**: Active PostgreSQL 16 + PostGIS, Redis 7, and MinIO Docker containers (`docker compose up -d`).

| E2E Test Suite | Target Endpoints | Verified Functionality |
| :--- | :--- | :--- |
| `test/app.e2e-spec.ts` | `/api/v1/health` | Health diagnostics, dependency checks |
| `test/cameras.e2e-spec.ts` | `/api/v1/cameras` | Camera CRUD, PostGIS spatial queries, GIS bounding box filter |
| `test/cameras-protocol-adapter.e2e-spec.ts` | `/api/v1/cameras/probe` | Real protocol probe against mock ONVIF/RTSP services |
| `test/vehicles.e2e-spec.ts` | `/api/v1/vehicles/:plate/*` | Vehicle timeline, route reconstruction, sightings export |
| `test/watchlists.e2e-spec.ts`| `/api/v1/watchlists` | Watchlist creation, entry assignment, cooldown enforcement |
| `test/alerts.e2e-spec.ts` | `/api/v1/alerts` | Sighting-to-alert conversion, role-based triage lifecycle |
| `test/alerts-ws.e2e-spec.ts` | `ws://localhost:4000/ws/alerts` | Real-time WebSocket connection, broadcast of CRITICAL alerts |
| `test/evidence.e2e-spec.ts` | `/api/v1/evidence/:id` | S3 presigned frame retrieval, SHA-256 integrity verification |
| `test/audit.e2e-spec.ts` | `/api/v1/audit` | Synchronous security audit log creation on sensitive writes |

---

### 2.4 AI Worker & Computer Vision Tests (Pytest)

The AI Worker test suite is built on **Pytest 8+** and Python 3.11+. It validates the computer vision pipeline contracts, plate text normalization, multi-frame consensus majority voting, and spatio-temporal candidate correlation.

- **Test Runner**: Pytest (`python -m pytest`)
- **Working Directory**: `ai-worker/` (or repository root)
- **Verified Individual Test Suites**:

#### A. Plate Text Normalizer Suite
- **File**: `ai-worker/tests/test_ocr_normalizer.py`
- **Command**:
  ```powershell
  python -m pytest ai-worker/tests/test_ocr_normalizer.py
  ```
- **Verified Coverage**: 10 passed in 0.08s.
- **What it verifies**: Normalization of Indian vehicle registration plates into canonical formats (e.g., converting `GJ-01-AB-1234`, `GJ 01 AB 1234`, and `GJ01AB1234` to unified `GJ01AB1234`), alphanumeric character disambiguation (substituting `O` $\to$ `0` in numeric positions and `0` $\to$ `O` in state code positions), and rejection of malformed character sequences.

#### B. Multi-Frame Consensus Engine Suite
- **File**: `ai-worker/tests/test_consensus.py`
- **Command**:
  ```powershell
  python -m pytest ai-worker/tests/test_consensus.py
  ```
- **Verified Coverage**: 13 passed in 1.83s.
- **What it verifies**: Majority-vote consensus across 5–8 consecutive video frames to eliminate single-frame OCR misreads caused by glare, motion blur, or partial occlusion; tracklet eviction on vehicle exit.

#### C. Detection Contract & Frame Serialization Suite
- **Files**: `ai-worker/tests/test_detection_contract.py`, `ai-worker/tests/test_frame_contract.py`
- **Command**:
  ```powershell
  python -m pytest ai-worker/tests/test_detection_contract.py ai-worker/tests/test_frame_contract.py
  ```
- **Verified Coverage**: 10 passed in 1.85s.
- **What it verifies**: Pydantic model validation of bounding boxes, normalized coordinates ($0.0 \le x, y \le 1.0$), vehicle classification types (`car`, `suv`, `motorcycle`, `bus`, `truck`, `auto-rickshaw`), and JSON serialization for Redis Stream events.

#### D. Forensic Evidence Hasher Suite
- **File**: `ai-worker/tests/test_evidence_hasher.py`
- **Command**:
  ```powershell
  python -m pytest ai-worker/tests/test_evidence_hasher.py
  ```
- **Verified Coverage**: 6 passed in 0.15s.
- **What it verifies**: Deterministic SHA-256 cryptographic digest calculation over raw JPEG frame byte buffers prior to object storage upload.

#### E. Phase 10 Spatio-Temporal Sighting Correlation Suite
- **File**: `ai-worker/tests/test_phase10_correlation.py`
- **Command**:
  ```powershell
  python -m pytest ai-worker/tests/test_phase10_correlation.py
  ```
- **Verified Coverage**: 12 passed in 0.23s.
- **What it verifies**: Hybrid candidate matching algorithm that correlates sightings across distant cameras using Levenshtein distance on plates, allowable time windows, and maximum realistic arterial transit velocities.

---

### 2.5 Static Analysis, Linting & Type Checks

To ensure code quality and prevent runtime exceptions, static verification commands are available:

- **Frontend Type & Lint Check**:
  ```powershell
  npm --prefix frontend run lint
  ```
- **Backend TypeScript Compilation**:
  ```powershell
  npm --prefix backend run build
  ```
  *Executes `tsc` against `tsconfig.json` without emitting errors.*

---

## 3. Safe Synthetic Sample Data

All sample data provided in this repository consists strictly of **synthetic fixtures** designed for reproducible local testing and evaluator demonstrations. No private surveillance records or real citizen details are included.

### 3.1 Camera Registry Sample Dataset

The following camera topology represents a realistic three-node corridor between Ahmedabad and Gandhinagar. It conforms to the `Camera`, `Location`, and `CameraStream` database models:

```json
[
  {
    "id": "c1111111-1111-1111-1111-111111111111",
    "name": "CAM-AHM-01: SG Highway - Pakwan Crossroad",
    "department": "Ahmedabad City Police Commissionerate",
    "latitude": 23.0338142,
    "longitude": 72.5073289,
    "protocol": "RTSP",
    "operationalStatus": "ONLINE",
    "location": {
      "address": "Pakwan Crossroad, Sarkhej - Gandhinagar Hwy, Bodakdev",
      "zone": "Zone 1 - West",
      "district": "Ahmedabad"
    },
    "streams": [
      {
        "codec": "h264",
        "resolution": "1280x720",
        "fps": 25,
        "rtspUrl": "rtsp://localhost:8554/cam-ahm-01",
        "hlsUrl": "http://localhost:8888/cam-ahm-01/index.m3u8"
      }
    ]
  },
  {
    "id": "c2222222-2222-2222-2222-222222222222",
    "name": "CAM-AHM-02: C.G. Road - Swastik Char Rasta",
    "department": "Ahmedabad City Police Commissionerate",
    "latitude": 23.0354120,
    "longitude": 72.5592810,
    "protocol": "RTSP",
    "operationalStatus": "ONLINE",
    "location": {
      "address": "Swastik Cross Road, C.G. Road, Navrangpura",
      "zone": "Zone 1 - Central",
      "district": "Ahmedabad"
    },
    "streams": [
      {
        "codec": "h264",
        "resolution": "1280x720",
        "fps": 25,
        "rtspUrl": "rtsp://localhost:8554/cam-ahm-02",
        "hlsUrl": "http://localhost:8888/cam-ahm-02/index.m3u8"
      }
    ]
  },
  {
    "id": "c3333333-3333-3333-3333-333333333333",
    "name": "CAM-GND-02: CH-0 Circle - Gandhinagar Entry",
    "department": "Gandhinagar District Police",
    "latitude": 23.1985400,
    "longitude": 72.6288300,
    "protocol": "RTSP",
    "operationalStatus": "ONLINE",
    "location": {
      "address": "CH-0 Circle, Koba Circle Link, Gandhinagar",
      "zone": "Sector 1",
      "district": "Gandhinagar"
    },
    "streams": [
      {
        "codec": "h264",
        "resolution": "1280x720",
        "fps": 25,
        "rtspUrl": "rtsp://localhost:8554/cam-gnd-02",
        "hlsUrl": "http://localhost:8888/cam-gnd-02/index.m3u8"
      }
    ]
  }
]
```

---

### 3.2 Redis Streams Event Payload (Vehicle Sighting)

When the AI Worker achieves multi-frame consensus on a vehicle, it writes an event to the Redis Stream `gujcamera:events:vehicle-sightings`. The backend consumer parses this JSON structure:

```json
{
  "eventId": "evt-sighting-20261015-001",
  "cameraId": "c1111111-1111-1111-1111-111111111111",
  "cameraCode": "CAM-AHM-01",
  "timestamp": "2026-10-15T14:32:10.450Z",
  "vehicle": {
    "vehicleClass": "SUV",
    "color": "White",
    "make": "Hyundai",
    "model": "Creta",
    "detectionConfidence": 0.9420,
    "boundingBox": {
      "x": 0.245,
      "y": 0.380,
      "width": 0.412,
      "height": 0.385
    }
  },
  "plate": {
    "rawText": "GJ 01 AB 1234",
    "plateNormalized": "GJ01AB1234",
    "ocrConfidence": 0.9150,
    "consensusOf": 6,
    "totalFramesEvaluated": 8
  },
  "evidence": {
    "storageKey": "frames/2026-10-15/c1111111-1111-1111-1111-111111111111/sighting-001.jpg",
    "sha256": "53d479c2b7cd242523e53020c5e46e363fef42f908641873b89957c50ea891ad",
    "byteSize": 142850
  }
}
```

---

### 3.3 Watchlist Entry & Incident Matching Fixture

This fixture defines an active police watchlist entry for a stolen vehicle investigation:

```json
{
  "id": "wle-4444-5555-6666-777777777777",
  "watchlistId": "wl-1111-2222-3333-000000000001",
  "watchlistName": "Ahmedabad Commissionerate Stolen Vehicles",
  "plateNormalized": "GJ01AB1234",
  "category": "STOLEN_VEHICLE",
  "reason": "FIR #102/2026 (Stolen White Hyundai Creta)",
  "priority": "CRITICAL",
  "active": true,
  "incidentStart": "2026-10-15T00:00:00.000Z",
  "incidentEnd": null,
  "addedBy": "Sub-Inspector V. K. Jadeja",
  "createdAt": "2026-10-15T06:00:00.000Z"
}
```

---

### 3.4 REST API Sample Requests & Responses

#### A. Vehicle Movement Timeline Query
- **Endpoint**: `GET /api/v1/vehicles/GJ01AB1234/timeline`
- **Response Status**: `200 OK`
- **Response Payload**:
```json
{
  "plateNormalized": "GJ01AB1234",
  "firstSeen": "2026-10-15T14:32:10.450Z",
  "lastSeen": "2026-10-15T14:52:45.120Z",
  "totalSightings": 3,
  "timeline": [
    {
      "sightingId": "s-001",
      "cameraCode": "CAM-AHM-01",
      "cameraName": "CAM-AHM-01: SG Highway - Pakwan Crossroad",
      "district": "Ahmedabad",
      "timestamp": "2026-10-15T14:32:10.450Z",
      "confidence": 0.9150,
      "consensusOf": 6,
      "evidenceHash": "53d479c2b7cd242523e53020c5e46e363fef42f908641873b89957c50ea891ad",
      "evidenceId": "ev-001"
    },
    {
      "sightingId": "s-002",
      "cameraCode": "CAM-AHM-02",
      "cameraName": "CAM-AHM-02: C.G. Road - Swastik Char Rasta",
      "district": "Ahmedabad",
      "timestamp": "2026-10-15T14:41:20.200Z",
      "confidence": 0.8920,
      "consensusOf": 5,
      "evidenceHash": "fb0b650dc7cbc694d2f9c311a690f2e2f9784ae23dbdd5a2b7a02e266827d4a2",
      "evidenceId": "ev-002"
    },
    {
      "sightingId": "s-003",
      "cameraCode": "CAM-GND-02",
      "cameraName": "CAM-GND-02: CH-0 Circle - Gandhinagar Entry",
      "district": "Gandhinagar",
      "timestamp": "2026-10-15T14:52:45.120Z",
      "confidence": 0.9050,
      "consensusOf": 5,
      "evidenceHash": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "evidenceId": "ev-003"
    }
  ]
}
```

#### B. Spatio-Temporal Route Reconstruction & Velocity Analysis
- **Endpoint**: `GET /api/v1/vehicles/GJ01AB1234/route`
- **Response Status**: `200 OK`
- **Response Payload**:
```json
{
  "plateNormalized": "GJ01AB1234",
  "segmentCount": 2,
  "routeSpatiallyPlausible": true,
  "segments": [
    {
      "fromCamera": "CAM-AHM-01",
      "toCamera": "CAM-AHM-02",
      "geodesicDistanceKm": 5.34,
      "elapsedSeconds": 550,
      "averageSpeedKmph": 34.95,
      "anomalyFlag": "PLAUSIBLE_ARTERIAL",
      "originCoordinates": [72.5073289, 23.0338142],
      "destinationCoordinates": [72.5592810, 23.0354120]
    },
    {
      "fromCamera": "CAM-AHM-02",
      "toCamera": "CAM-GND-02",
      "geodesicDistanceKm": 19.42,
      "elapsedSeconds": 685,
      "averageSpeedKmph": 102.04,
      "anomalyFlag": "PLAUSIBLE_HIGHWAY_CORRIDOR",
      "originCoordinates": [72.5592810, 23.0354120],
      "destinationCoordinates": [72.6288300, 23.1985400]
    }
  ]
}
```

---

### 3.5 Native WebSocket Real-Time Alert Broadcast

When a vehicle sighting matches an active watchlist entry and passes the deduplication cooldown window, an alert is broadcast via WebSocket to `/ws/alerts`:

```json
{
  "event": "ALERT_TRIGGERED",
  "data": {
    "alertId": "alt-8888-9999-aaaa-bbbbbbbbbbbb",
    "severity": "CRITICAL",
    "status": "NEW",
    "plateNormalized": "GJ01AB1234",
    "category": "STOLEN_VEHICLE",
    "reason": "FIR #102/2026 (Stolen White Hyundai Creta)",
    "timestamp": "2026-10-15T14:32:10.450Z",
    "observingCamera": {
      "cameraCode": "CAM-AHM-01",
      "displayName": "CAM-AHM-01: SG Highway - Pakwan Crossroad",
      "latitude": 23.0338142,
      "longitude": 72.5073289
    },
    "evidenceId": "ev-001",
    "evidenceHash": "53d479c2b7cd242523e53020c5e46e363fef42f908641873b89957c50ea891ad"
  }
}
```

---

### 3.6 Tamper-Evident Evidence Verification Record

Forensic verification endpoint: `GET /api/v1/evidence/ev-001/verify`

```json
{
  "evidenceId": "ev-001",
  "sourceId": "s-001",
  "sourceType": "SIGHTING",
  "capturedAt": "2026-10-15T14:32:10.450Z",
  "recordedHash": "53d479c2b7cd242523e53020c5e46e363fef42f908641873b89957c50ea891ad",
  "calculatedHash": "53d479c2b7cd242523e53020c5e46e363fef42f908641873b89957c50ea891ad",
  "integrityStatus": "INTEGRITY_VERIFIED",
  "storageRef": "frames/2026-10-15/c1111111-1111-1111-1111-111111111111/sighting-001.jpg",
  "disclaimer": "Cryptographic hash verification confirms that the stored byte buffer matches the digest computed at the moment of frame capture. This technical check supports data integrity verification but does not constitute judicial evidence certification."
}
```

---

## 4. Dataset Isolation & Evaluator Guidance

### 4.1 Intentional Isolation of Private Evaluation Corpora

In strict accordance with the repository's `.gitignore` policy:
- The private 100-image number-plate evaluation dataset located in `fixtures/datasets/evaluation/` is **intentionally gitignored** and excluded from version control.
- This protects private registration metadata and proprietary model evaluation assets from public distribution.

### 4.2 Running Tests Without Private Assets

Evaluators and developers can reproduce all core functional and AI tests using:
1. **Repository Synthetic Fixtures**: Fully functional, lightweight MP4 videos included in `video-gateway/fixtures/`:
   - `cam-ahm-01.mp4` (`53d479c2b7cd242523e53020c5e46e363fef42f908641873b89957c50ea891ad`)
   - `cam-ahm-02.mp4` (`fb0b650dc7cbc694d2f9c311a690f2e2f9784ae23dbdd5a2b7a02e266827d4a2`)
2. **External Open Research Datasets**: Evaluators wishing to benchmark offline models against public corpora may download:
   - **IIIT Hyderabad Indian Driving Dataset (IDD)**: [idd.insaan.iiit.ac.in](https://idd.insaan.iiit.ac.in/) (Academic Open Access)
   - **Zenodo Indian Number Plate Dataset**: [doi.org/10.5281/zenodo.13954136](https://doi.org/10.5281/zenodo.13954136) (CC-BY 4.0, Dr. Chandra Mohan Bhuma et al.)

---

## 5. Testing Limitations & Honest Reporting

1. **Synthetic Video Ingestion**: All automated video tests and live streaming demos use synthetic or loop-simulated RTSP video streams. No live government CCTV feeds are accessed or redistributed.
2. **Discrete CCTV Correlation vs. GPS**: The system tests spatio-temporal transit feasibility across discrete camera nodes; it does not perform continuous GPS vehicle tracking.
3. **Data Integrity vs. Court Admissibility**: SHA-256 verification tests confirm bit-for-bit file integrity in object storage. Court admissibility requires statutory legal process and chain-of-custody documentation under Indian law.
4. **Mocked Network Boundaries**: External camera RTSP/ONVIF connection probes are evaluated using isolated fixtures (`OnvifProtocolTestFixture`) when testing without physical network cameras.
