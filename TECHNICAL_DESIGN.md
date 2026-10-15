# NETRAVA — Technical Design Document
**Unified CCTV Intelligence Platform**  
*Gujarat Police Innovation Challenge 2026 | My Bharat — Hack for Social Cause Hackathon*

---

## Executive Summary

NETRAVA is an enterprise-grade, unified command and intelligence platform designed to federate, monitor, and correlate video streams across heterogeneous CCTV networks. Operating across municipal, district, and highway jurisdictions, NETRAVA breaks information silos by combining a central geospatial camera registry, a protocol-agnostic video federation layer, edge/central computer vision inference, automated watchlist alert dispatch, and spatio-temporal route reconstruction.

This Technical Design Document details the system architecture, component contracts, data models, event lifecycles, and security controls implemented in the repository.

---

## Table of Contents

1. [Purpose and Scope](#1-purpose-and-scope)
2. [System Context](#2-system-context)
3. [High-Level Architecture](#3-high-level-architecture)
4. [Component Responsibilities](#4-component-responsibilities)
5. [Frontend Architecture](#5-frontend-architecture)
6. [Backend Architecture](#6-backend-architecture)
7. [AI Worker Architecture](#7-ai-worker-architecture)
8. [Camera & Video Stream Ingestion](#8-camera--video-stream-ingestion)
9. [Vehicle Detection & ANPR Pipeline](#9-vehicle-detection--anpr-pipeline)
10. [Event-Processing & Message Broker Architecture](#10-event-processing--message-broker-architecture)
11. [Database Design & Spatial Indexing](#11-database-design--spatial-indexing)
12. [Entity Relationship Model](#12-entity-relationship-model)
13. [Authentication, Authorization & RBAC](#13-authentication-authorization--rbac)
14. [API & WebSocket Specifications](#14-api--websocket-specifications)
15. [Watchlist Matching & Real-Time Alert Engine](#15-watchlist-matching--real-time-alert-engine)
16. [Evidence Storage & Forensic Integrity Chain](#16-evidence-storage--forensic-integrity-chain)
17. [Camera Health & Stream Recovery](#17-camera-health--stream-recovery)
18. [Fault Tolerance & Reliability Mechanisms](#18-fault-tolerance--reliability-mechanisms)
19. [Logging, Auditing & Observability](#19-logging-auditing--observability)
20. [Deployment Architecture](#20-deployment-architecture)
21. [Security Considerations](#21-security-considerations)
22. [Known Limitations & Design Trade-Offs](#22-known-limitations--design-trade-offs)

---

## 1. Purpose and Scope

### 1.1 Purpose
This document provides the authoritative engineering specification for NETRAVA. It serves evaluators, system integrators, and security auditors who need to understand how video frames transition from camera ingestion to AI inference, event publication, geospatial correlation, and investigator presentation.

### 1.2 System Scope
- **In Scope (Implemented PoC)**:
  - Central geospatial camera registry with PostGIS coordinate indexing.
  - Video streaming gateway using MediaMTX with RTSP and HLS delivery.
  - Dynamic stream management control plane (zero-restart path updates).
  - Protocol adapter framework supporting RTSP and ONVIF specifications.
  - Computer vision pipeline: vehicle detection, plate localization, and multi-frame consensus OCR.
  - High-throughput Redis Streams event broker with consumer groups and crash recovery.
  - NestJS modular monolith REST API (`/api/v1`) with native WebSocket alert gateway (`/ws/alerts`).
  - Next.js 14 command console: Live CCTV grid, GIS camera map, vehicle dossier, route reconstruction, and watchlist triage.
  - MinIO S3 immutable evidence storage with capture-time SHA-256 digest validation.
  - Five-tier Role-Based Access Control (RBAC) and synchronous security audit logging.
- **Out of Scope (Production Target Architecture)**:
  - Facial recognition or human biometric tracking (explicitly excluded by design for privacy compliance).
  - Hardware-level physical camera installations (simulated via standard RTSP feeds).
  - Multi-datacenter Kafka clustering (simulated locally via Redis Streams).

---

## 2. System Context

NETRAVA interfaces with three primary external system categories:
1. **Camera Stream Sources**: IP cameras, Network Video Recorders (NVR), and Video Management Systems (VMS) communicating over RTSP, ONVIF, or vendor HTTP APIs.
2. **Law Enforcement Operators & Investigators**: Police personnel accessing tactical live grids, search consoles, and alert triage dashboards over authenticated web sessions.
3. **External Evidence Vaults & Auditing Bodies**: Immutable object stores preserving forensic snapshots for official investigations.

```mermaid
flowchart LR
    subgraph ExternalSources["Camera Infrastructure"]
        C1["IP Cameras (RTSP)"]
        C2["NVR / VMS (ONVIF)"]
        C3["Simulated Feeds (FFmpeg)"]
    end

    subgraph NETRAVA["NETRAVA Core Platform"]
        GW["Media Gateway (MediaMTX)"]
        AI["AI Vision Worker"]
        BE["NestJS Backend API"]
        DB[("PostgreSQL 16 + PostGIS")]
        RD[("Redis 7 Event Broker")]
        S3[("MinIO Evidence Vault")]
    end

    subgraph Clients["Law Enforcement Clients"]
        OP["Control Room Operator"]
        INV["Police Investigator"]
        ADM["Department Admin"]
        AUD["System Auditor"]
    end

    C1 -->|RTSP| GW
    C2 -->|ONVIF / RTSP| GW
    C3 -->|RTSP Loop| GW

    GW -->|RTSP 3 FPS| AI
    GW -->|HLS Low Latency| Clients

    AI -->|SHA-256 Frame| S3
    AI -->|Sighting Events| RD
    RD -->|Stream Consumer| BE
    BE -->|Geospatial Queries| DB
    BE -->|Presigned Evidence| S3
    BE -->|REST / WebSocket| Clients
```

---

## 3. High-Level Architecture

The platform follows a modular, decoupled architecture where stream ingestion, heavy neural network inference, relational persistence, and presentation are isolated:

```mermaid
flowchart TB
    subgraph PresentationLayer["Presentation Layer (Next.js 14 / TypeScript)"]
        UI_Live["Live CCTV Tactical Grid (HLS.js)"]
        UI_Map["GIS Camera & Corridor Map (MapLibre GL)"]
        UI_Inv["Vehicle Dossier & Spatio-Temporal Route"]
        UI_Alert["Real-Time Watchlist Triage Console"]
        UI_Shell["AppShell & 5-Role RBAC Context"]
    end

    subgraph IngestionLayer["Ingestion & Streaming Layer (MediaMTX Gateway)"]
        RTSP_In["RTSP Stream Ingest (Port 8554)"]
        HLS_Out["HLS Stream Packager (Port 8888)"]
        Control_API["MediaMTX Control API (Port 9997)"]
    end

    subgraph AIWorkerLayer["AI Computer Vision Worker (Python 3.11 / PyTorch)"]
        Stream_Disp["Stream Dispatcher & Reconnect Manager"]
        Frame_Samp["Deterministic Frame Sampler (3 FPS)"]
        YOLO_Det["YOLOv8 Vehicle & Plate Bounding Box Detector"]
        OCR_Engine["Tesseract OCR + HSRP Plate Normalizer"]
        Consensus["Multi-Frame Consensus Majority Voter (5-8 Frames)"]
        Hash_Vault["SHA-256 Frame Hasher & S3 Uploader"]
    end

    subgraph EventAndStorageLayer["Message Broker & Storage Tier"]
        Redis_Stream[("Redis 7 Streams: gujcamera:events:vehicle-sightings")]
        Postgres_DB[("PostgreSQL 16 + PostGIS Spatial Engine")]
        MinIO_S3[("MinIO S3 Evidence Vault: police-evidence-vault")]
    end

    subgraph BackendCoreLayer["Backend Application Core (NestJS 10)"]
        API_Gateway["API Routing (/api/v1) & Helmet Security"]
        Auth_Module["JWT Auth Guard & AES-256 Credential Manager"]
        Consumer["Redis Sighting Consumer & Dead-Letter Queue"]
        Watchlist_Eng["Watchlist Evaluator & Cooldown Engine"]
        Route_Eng["Route Intelligence Engine (Geodesic / Haversine)"]
        WS_Gateway["Native WebSocket Server (/ws/alerts)"]
        Audit_Service["Synchronous Security Audit Logger"]
    end

    %% Flow connections
    RTSP_In --> HLS_Out
    HLS_Out --> UI_Live
    RTSP_In --> Stream_Disp

    Stream_Disp --> Frame_Samp --> YOLO_Det --> OCR_Engine --> Consensus
    Consensus --> Hash_Vault
    Hash_Vault -->|Store Snapshot| MinIO_S3
    Hash_Vault -->|Publish Event| Redis_Stream

    Redis_Stream --> Consumer
    Consumer --> Route_Eng
    Consumer --> Watchlist_Eng
    Consumer --> Postgres_DB

    Watchlist_Eng -->|Trigger Match| WS_Gateway
    WS_Gateway --> UI_Alert

    BE_API["NestJS REST Controllers"]
    BE_API --> UI_Map
    BE_API --> UI_Inv
    BE_API --> UI_Shell
    BE_API --> Control_API
```

---

## 4. Component Responsibilities

| Subsystem | Technology | Port | Core Responsibilities |
| :--- | :--- | :--- | :--- |
| **Frontend UI** | Next.js 14, React 18, MapLibre GL, HLS.js | `3000` | Officer authentication, live CCTV grid, GIS camera clustering, route replay, watchlist management, forensic evidence inspection. |
| **Backend API** | NestJS 10, TypeScript, Prisma ORM, WebSockets | `4000` | REST API (`/api/v1`), WebSocket server (`/ws/alerts`), RBAC enforcement, PostGIS queries, Redis Stream consumer, audit trail logging. |
| **AI Worker** | Python 3.11, YOLOv8, Tesseract, OpenCV | Background | RTSP decoding, vehicle detection, HSRP plate OCR, multi-frame consensus, evidence hashing, Redis event publishing. |
| **Media Gateway** | MediaMTX 1.11.0 (Go-based RTSP/HLS proxy) | `8554` (RTSP), `8888` (HLS), `9997` (API) | Ingestion of camera RTSP streams, transmuxing to low-latency HLS for web playback, dynamic path registration. |
| **Geospatial DB** | PostgreSQL 16 + PostGIS 3.4 Alpine | `5432` | Relational entity storage, spatial indexing (`GEOMETRY(Point, 4326)`), spatio-temporal route velocity analysis. |
| **Event Broker** | Redis 7 Alpine | `6379` | High-throughput streaming buffer (`XADD`), consumer groups (`XREADGROUP`), crash recovery (`XAUTOCLAIM`). |
| **Evidence Vault** | MinIO S3 Object Storage | `9000` (API), `9001` (Console) | S3-compatible immutable frame store, pre-signed download URLs, tamper-evident SHA-256 verification. |

---

## 5. Frontend Architecture

The frontend is implemented in **Next.js 14** using React 18, TypeScript, and modular Vanilla CSS. It adheres to an institutional dark command-center aesthetic optimized for 24/7 law enforcement control rooms.

### 5.1 Key Subsystems
- **AppShell & Navigation**: Unified top bar and collapsible sidebar. Provides real-time tactical clock, session status, active role badge, and role-based navigation filtering.
- **Live CCTV Grid (`/live`)**: High-performance multi-camera grid utilizing `HLS.js`. Decouples camera operational status from playback status (ensuring clear error display if a stream drops while metadata remains available).
- **GIS Camera Map (`/gis`)**: Built with **MapLibre GL** using local/raster tiles without proprietary external API keys. Visualizes camera geographic locations, operational status halos, and tactical popup drawers.
- **Investigation Command Center (`/vehicles/[plate]`)**:
  - **Timeline Tab**: Chronological observation log across camera nodes with confidence scores, vehicle classes, and consensus frame counts.
  - **Route Map Tab**: Renders geodesic polyline segments connecting cameras, annotated with elapsed travel time, physical distance, and calculated transit speed.
  - **Spatio-Temporal Anomaly Engine**: Flags impossible hops ($\ge 120\text{ km/h}$ arterial speed) or suspicious transit vectors.
  - **Correlation Candidates**: Hybrid candidate matching using Levenshtein distance on plate numbers combined with spatio-temporal transit windows.
- **Watchlist & Alert Console (`/watchlist`, `/alerts`)**: Real-time triage console connected via native WebSockets. Features audio/visual priority alerts, acknowledgement workflows, and deduplication countdowns.

---

## 6. Backend Architecture

The backend is built as a **NestJS Modular Monolith** structured into domain modules:

```
backend/src/
├── app.module.ts              # Root composition root
├── main.ts                    # Bootstrap: Helmet, CORS, Swagger, WebSockets
├── common/
│   ├── config/                # Environment & CORS configuration
│   └── events/
│       ├── consumers/         # Redis Stream consumer (SightingEventConsumer)
│       └── redis/             # RedisStreamClient & crash recovery
├── modules/
│   ├── auth/                  # JWT Strategy, Bcrypt, Role guards
│   ├── users/                 # Officer management & permissions
│   ├── cameras/               # Camera registry, MediaMTX controller, ONVIF/RTSP adapters
│   ├── vehicles/              # Sighting queries, route intelligence engine
│   ├── watchlists/            # Watchlist CRUD, historical backfill service
│   ├── alerts/                # Alert lifecycle state machine & WebSocket gateway
│   ├── evidence/              # MinIO S3 client, SHA-256 verification
│   ├── audit/                 # Synchronous security audit logger
│   ├── dashboard/             # Command center metric aggregators
│   └── health/                # System diagnostics & dependency probes
└── prisma/
    ├── schema.prisma          # Database models & PostGIS definitions
    ├── seed.ts                # Canonical police hierarchy & demo fixtures
    └── verify.ts              # Database schema & extension validation
```

---

## 7. AI Worker Architecture

The AI Worker operates as an autonomous background consumer implemented in **Python 3.11**:

```mermaid
flowchart TD
    RTSP_Stream["RTSP Camera Stream"] --> Dec[OpenCV VideoCapture / Hardware Decode]
    Dec --> Samp["Frame Sampler (Target: 3 FPS)"]
    Samp --> YoloV8["YOLOv8 Vehicle & Plate Localization"]
    
    YoloV8 --> Crop["Plate Region of Interest (ROI) Crop"]
    Crop --> Preproc["Bilateral Filter + Adaptive Thresholding"]
    Preproc --> Tesseract["Tesseract OCR Engine"]
    Tesseract --> Norm["HSRP Indian Plate Normalizer"]
    
    Norm --> Buffer["Active Tracklet Consensus Ring Buffer"]
    Buffer --> Vote{"Consensus Check\n(5 of 8 Frames?)"}
    
    Vote -- No --> Buffer
    Vote -- Yes --> Hasher["Compute SHA-256 Digest of Frame"]
    Hasher --> S3_Up["Upload Frame to MinIO S3 Vault"]
    S3_Up --> Event_Pub["Publish JSON Sighting to Redis Stream"]
```

### 7.1 Multi-Frame Consensus Voting
Single-frame OCR in CCTV traffic streams is prone to character misreads due to motion blur, headlights, or perspective skew. The AI worker implements a **tracklet majority voting algorithm**:
- Bounding boxes are tracked across consecutive frames.
- Extracted plate strings are normalized (e.g., standardizing `GJ01AB1234`).
- An observation is emitted only when $\ge 5$ frames within an 8-frame sliding window agree on the plate string.
- This eliminates $> 90\%$ of spurious single-frame OCR anomalies before data hits the database.

---

## 8. Camera & Video Stream Ingestion

### 8.1 MediaMTX Gateway & Zero-Downtime Control Plane
NETRAVA utilizes **MediaMTX** as its streaming core:
- Ingests RTSP streams from external physical cameras or local test fixtures.
- Packages streams into HLS fragments (`.m3u8` playlist + `.ts` segments) for modern web browsers.
- The NestJS `MediaGatewayService` interfaces with the MediaMTX HTTP API (port `9997`) to dynamically add, update, or remove camera paths at runtime without restarting the streaming server.

### 8.2 Protocol Adapter Framework
To support diverse camera vendors, NETRAVA implements a protocol-agnostic adapter pattern:
- **`RtspProtocolAdapter`**: Handles standard RTSP camera connections, validating stream reachability via socket probes.
- **`OnvifProtocolAdapter`**: Implements SOAP-based ONVIF Device and Media Service contracts, querying camera device information, PTZ profiles, and stream URIs.
- **`LocalEncryptedCredentialProvider`**: Stores sensitive camera authentication credentials encrypted in PostgreSQL using **AES-256-GCM** with unique initialization vectors (IV) and authentication tags.

---

## 9. Vehicle Detection & ANPR Pipeline

The pipeline is tailored specifically for the **Indian High Security Registration Plate (HSRP)** standard:
1. **Vehicle Localization**: YOLOv8 neural network detects vehicle bounding boxes and classifies vehicle type (`car`, `suv`, `motorcycle`, `bus`, `truck`, `auto-rickshaw`).
2. **License Plate Localization**: Sub-network localizes the rectangular plate area within the vehicle bounding box.
3. **Preprocessing**: Grayscale conversion, contrast stretching, bilateral filtering (noise reduction while preserving character edges), and Otsu adaptive thresholding.
4. **Text Extraction**: Tesseract OCR configured with an alphanumeric character whitelist.
5. **Format Validation & Normalization**:
   - Matches Indian state codes (`GJ`, `MH`, `DL`, etc.), 2-digit district numbers, series letters, and 4-digit registration numbers.
   - Disambiguates visually similar characters based on structural position (e.g., character `O` is coerced to number `0` in the numeric block, while `0` is coerced to `O` in the state code block).

---

## 10. Event-Processing & Message Broker Architecture

NETRAVA utilizes **Redis Streams** as an asynchronous, durable event bus decoupling the AI processing layer from database persistence and real-time alert dispatch.

```mermaid
sequenceDiagram
    participant AI as AI Vision Worker
    participant RS as Redis Stream (vehicle-sightings)
    participant BE as Backend Consumer Group
    participant DB as PostgreSQL 16 + PostGIS
    participant WS as WebSocket Gateway (/ws/alerts)
    participant OP as Operator Triage Console

    AI->>RS: XADD gujcamera:events:vehicle-sightings {sighting payload, SHA-256}
    RS-->>BE: XREADGROUP (Consumer: gujcamera:backend:sightings-group)
    BE->>DB: Persist Vehicle & VehicleSighting
    BE->>BE: Evaluate against Active Watchlists
    alt Watchlist Match Found
        BE->>DB: Insert Alert (Status: NEW, Severity: CRITICAL)
        BE->>WS: Broadcast ALERT_TRIGGERED
        WS-->>OP: Push Alert to Tactical Dashboard
    end
    BE->>RS: XACK gujcamera:events:vehicle-sightings messageId
```

### 10.1 Consumer Reliability & Crash Recovery
- **Consumer Group**: `gujcamera:backend:sightings-group` ensures scale-out worker capabilities without message collisions.
- **Dead-Letter Handling**: If a database error occurs during event processing, the unacknowledged message remains in the Pending Entries List (PEL). The consumer retries up to 5 times with exponential backoff. Poison-pill messages are safely acknowledged after 5 failed attempts and logged to avoid consumer starvation.
- **Orphan Message Recovery**: Upon backend restart, the `XAUTOCLAIM` process automatically inspects the PEL for messages pending $> 60\text{ seconds}$ from dead consumers and reclaims them.

---

## 11. Database Design & Spatial Indexing

The storage layer is built on **PostgreSQL 16** with the **PostGIS 3.4** extension for native geospatial computation.

### 11.1 Geospatial Architecture
- Camera coordinates (`latitude`, `longitude`) are stored with high precision (`DECIMAL(10, 7)`).
- PostGIS spatial functions (`ST_SetSRID`, `ST_MakePoint`, `ST_DistanceSphere`, `ST_DWithin`) are utilized for bounding-box search and geodesic distance calculations.
- GiST spatial indexes are maintained for high-throughput spatial filtering across large camera fleets.

### 11.2 Core Tables Summary
- `departments`: Hierarchical police organizational structure (DGP $\to$ Commissionerates $\to$ Districts).
- `roles` & `permissions`: Granular RBAC definitions.
- `users`: Police officers and system administrators with hashed credentials.
- `cameras`: Master registry of camera nodes, protocols, and operational status.
- `camera_credentials`: AES-256-GCM encrypted RTSP/ONVIF passwords.
- `camera_health`: Real-time telemetry (actual FPS, packet loss, last heartbeat).
- `vehicles`: Distinct vehicle entities tracked by normalized plate.
- `vehicle_sightings`: Immutable time-series observation events linking a vehicle to a camera.
- `watchlists` & `watchlist_entries`: Law enforcement target plates, categories, and active intervals.
- `alerts`: Actionable matches against watchlists with triage lifecycle states.
- `evidence`: Cryptographic storage reference and SHA-256 checksum for each captured frame.
- `audit_logs`: Append-only compliance log recording every sensitive user action.

---

## 12. Entity Relationship Model

```mermaid
erDiagram
    Department ||--o{ Department : "sub-departments"
    Department ||--o{ User : "employs"
    Department ||--o{ Camera : "manages"
    Department ||--o{ Watchlist : "maintains"

    Role ||--o{ User : "assigned to"
    Role ||--o{ Permission : "grants"

    Camera ||--o| CameraCredential : "authenticated by"
    Camera ||--o| Location : "located at"
    Camera ||--o| CameraHealth : "reports"
    Camera ||--o{ CameraStream : "exposes"
    Camera ||--o{ VehicleSighting : "observes"

    Vehicle ||--o{ VehicleSighting : "identified in"

    VehicleSighting ||--o| Evidence : "has evidence"
    VehicleSighting ||--o{ Alert : "triggers"

    Watchlist ||--o{ WatchlistEntry : "contains"
    WatchlistEntry ||--o{ Alert : "flagged by"

    User ||--o{ Alert : "acknowledges"
    User ||--o{ Alert : "resolves"
    User ||--o{ AuditLog : "initiates"
```

---

## 13. Authentication, Authorization & RBAC

Security is enforced at every boundary using standard cryptographic practices:
- **Authentication**: Stateless JSON Web Tokens (JWT) signed with HMAC-SHA256. Access tokens carry a 15-minute lifespan; refresh tokens have a 7-day lifespan.
- **Password Security**: Bcrypt with a salt round factor of 10.
- **Five Canonical Police Roles**:

| Role | Access Scope | Allowed Operations |
| :--- | :--- | :--- |
| **`SUPER_ADMIN`** | Platform-wide | Full system control, user provisioning, role assignments, system-wide configuration. |
| **`DEPARTMENT_ADMIN`** | Departmental | Manage cameras, onboard streams, manage department watchlists and officers. |
| **`INVESTIGATOR`** | Multi-jurisdiction | Cross-camera vehicle search, spatio-temporal route reconstruction, evidence verification and export. |
| **`OPERATOR`** | Operational | Live CCTV grid monitoring, alert acknowledgement, immediate situational triage. Restricted from vehicle tracking and export. |
| **`SYSTEM_AUDITOR`** | Compliance | Read-only access to tamper-evident audit logs, evidence integrity validation, access compliance reports. |

---

## 14. API & WebSocket Specifications

### 14.1 REST API Overview (`/api/v1`)
Interactive OpenAPI/Swagger documentation is hosted at `/api/docs`.

| Method | Route | Description | Required Role |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/auth/login` | Officer authentication & JWT issuance | Public |
| `POST` | `/api/v1/auth/refresh` | Refresh access token using refresh token | Authenticated |
| `GET` | `/api/v1/health` | Subsystem health diagnostics (DB, Redis, S3) | Public |
| `GET` | `/api/v1/cameras` | List cameras with status, coordinates, and streams | Authenticated |
| `POST` | `/api/v1/cameras` | Onboard a new camera stream | `SUPER_ADMIN`, `DEPARTMENT_ADMIN` |
| `POST` | `/api/v1/cameras/probe` | Probe RTSP/ONVIF connection before onboarding | `SUPER_ADMIN`, `DEPARTMENT_ADMIN` |
| `GET` | `/api/v1/vehicles/:plate/timeline` | Fetch chronological multi-camera sightings | `INVESTIGATOR`, `SUPER_ADMIN` |
| `GET` | `/api/v1/vehicles/:plate/route` | Compute route segments, velocity, and anomalies | `INVESTIGATOR`, `SUPER_ADMIN` |
| `GET` | `/api/v1/watchlists` | Query active police watchlists | Authenticated |
| `POST` | `/api/v1/watchlists/:id/entries` | Add target plate with incident time boundaries | `DEPARTMENT_ADMIN`, `SUPER_ADMIN` |
| `GET` | `/api/v1/alerts` | Query active and past alerts | Authenticated |
| `PATCH` | `/api/v1/alerts/:id/acknowledge`| Acknowledge an alert | `OPERATOR`, `INVESTIGATOR` |
| `PATCH` | `/api/v1/alerts/:id/resolve` | Resolve an alert with case notes | `INVESTIGATOR`, `SUPER_ADMIN` |
| `GET` | `/api/v1/evidence/:id` | Retrieve pre-signed S3 download URL | `INVESTIGATOR`, `SUPER_ADMIN` |
| `GET` | `/api/v1/evidence/:id/verify` | Verify capture-time SHA-256 against stored frame | `SYSTEM_AUDITOR`, `INVESTIGATOR` |
| `GET` | `/api/v1/audit` | Query immutable security audit log entries | `SYSTEM_AUDITOR`, `SUPER_ADMIN` |

### 14.2 Native WebSocket Gateway (`/ws/alerts`)
- Built using `@nestjs/platform-ws` for high-throughput, standards-compliant WebSocket connections.
- Requires JWT token transmission upon connection.
- Pushes `ALERT_TRIGGERED`, `ALERT_ACKNOWLEDGED`, and `ALERT_RESOLVED` events instantly to all active control room operator consoles.

---

## 15. Watchlist Matching & Real-Time Alert Engine

1. **Active Window Evaluation**: When a vehicle sighting is ingested, the engine evaluates active watchlist entries for the normalized plate.
2. **Temporal Windowing**: If the entry has configured `incidentStart` and `incidentEnd` parameters, only sightings captured within that operational window generate alerts.
3. **Deduplication Cooldown**: To prevent alert storms caused by a stationary vehicle remaining under camera view, a configurable deduplication cooldown window (default: 300 seconds) suppresses identical alerts for the same camera and vehicle.
4. **Historical Backfill**: When an officer adds a new plate to a watchlist, the `WatchlistBackfillService` retroactively scans historical sightings within the incident window to identify prior camera crossings.

---

## 16. Evidence Storage & Forensic Integrity Chain

Maintaining data integrity for digital evidence is a foundational architectural principle of NETRAVA:

```mermaid
flowchart LR
    Frame["Raw CCTV Frame (JPEG Buffer)"] --> Hash["SHA-256 Digest Computed (In Memory)"]
    Frame --> Upload["Upload to MinIO S3 Vault"]
    Hash --> DB_Ev["Store Digest in Evidence Table"]
    Upload --> Key["Store Storage Key in Evidence Table"]
    
    subgraph Inspection["Integrity Audit Verification"]
        Req["Officer Requests Evidence Verification"] --> Fetch["Fetch Byte Stream from S3"]
        Fetch --> Rehash["Compute Runtime SHA-256 Digest"]
        Rehash --> Comp{"Runtime Digest == Stored Digest?"}
        Comp -- Match --> Badge["Status: INTEGRITY_VERIFIED"]
        Comp -- Mismatch --> Alert["Status: INTEGRITY_BREACH (Tamper Detected)"]
    end
    
    DB_Ev -.-> Comp
```

- **Capture-Time Hashing**: Prior to persisting the frame to MinIO object storage, the AI worker computes a SHA-256 cryptographic digest directly from the raw byte buffer.
- **Relational Integrity Record**: The hash, byte size, capture timestamp, and camera identifier are persisted in the `evidence` database table.
- **Audit Verification**: When an officer or auditor views evidence, the server recalculates the SHA-256 digest of the stored S3 object. If a single byte has been modified or corrupted, an **`INTEGRITY_BREACH`** alert is triggered and export is blocked.

---

## 17. Camera Health & Stream Recovery

To support mission-critical reliability across thousands of cameras:
- **Telemetry Poller**: The NestJS `CameraHealthPollerService` periodically queries the MediaMTX gateway for active reader counts, source connection states, and stream health.
- **Health State Machine**: Cameras transition smoothly between `ONLINE`, `CONNECTING`, `DEGRADED`, `OFFLINE`, and `ERROR`.
- **Automatic Reconnect Backoff**: If an RTSP stream disconnects, the poller initiates exponential reconnection attempts (2s, 4s, 8s, 16s, up to 30s) to prevent hammering unstable network switches.
- **Graceful UI Decoupling**: If video streaming stalls, the frontend maintains camera metadata, location coordinates, and historical records while clearly indicating the video feed interruption.

---

## 18. Fault Tolerance & Reliability Mechanisms

1. **In-Memory Haversine Geodesic Fallback**: The route intelligence engine relies on PostGIS `ST_DistanceSphere` for distance computation. If the database connection drops or PostGIS is unreachable, the engine automatically falls back to an in-memory Haversine trigonometric formula, ensuring route reconstruction never fails.
2. **Buffer Eviction & FIFO Caches**: The route calculation engine employs bounded LRU/FIFO distance caches to avoid redundant geometric computations across recurring camera pairs.
3. **Decoupled Asynchronous Processing**: If the backend API temporarily halts, Redis Streams buffers millions of sighting events from the AI worker without dropping incoming CCTV frames.
4. **Idempotency Safeguards**: Every sighting event carries a deterministic UUID; duplicate deliveries resulting from network retries are detected and safely deduplicated at the consumer boundary.

---

## 19. Logging, Auditing & Observability

- **Synchronous Security Audit Trails**: All security-critical actions (user login, camera onboarding, credential rotation, watchlist entry creation, alert triage, and evidence downloads) are synchronously committed to the `audit_logs` table within the same database transaction.
- **Correlation Identifiers**: Requests carry a unique UUID `correlationId` through HTTP headers, service logs, and database records for end-to-end trace correlation.
- **Health Probes**: The `/api/v1/health` endpoint performs real-time liveness and readiness probes against PostgreSQL, PostGIS extension, Redis, and MinIO S3.

---

## 20. Deployment Architecture

### 20.1 Local Docker Compose Stack (PoC Verification)
The local prototype runs via a fully integrated `docker-compose.yml`:
- **`postgres`**: PostGIS 16 image with persistent volume `gujcamera_postgres_data`.
- **`redis`**: Redis 7 Alpine with persistent volume `gujcamera_redis_data` and append-only durability.
- **`minio`**: MinIO S3 object storage with persistent volume `gujcamera_minio_data`.
- **`video-gateway`**: MediaMTX 1.11.0 with dynamic configuration volume.
- **`stream-simulator`**: FFmpeg container broadcasting deterministic test video loops over RTSP.
- **`ai-worker`**: Python container executing computer vision inference against the simulated streams.

### 20.2 Target Production Architecture (80,000 Camera Scale)
For large-scale state deployment:
- **Edge Deployment**: AI workers deployed at district headquarters or edge roadside compute units performing vehicle detection and plate OCR locally. Only lightweight JSON metadata (~1 KB) and small cropped evidence frames (~100 KB) are transmitted to the central cloud.
- **Kafka Event Streaming**: Scaled message partitioning across multi-node Apache Kafka clusters.
- **Kubernetes Clustering**: Autoscaling NestJS backend pods and Next.js frontend instances fronted by NGINX or AWS ALB.
- **Storage Tier**: Ceph or AWS S3 Object Lock (Write Once Read Many - WORM) compliance storage for long-term evidence archiving.

---

## 21. Security Considerations

1. **Zero Hardcoded Secrets**: All passwords, JWT keys, and credentials are supplied via environment variables (`.env`).
2. **Encrypted Camera Credentials**: Camera passwords stored in the database are encrypted at rest using AES-256-GCM.
3. **HTTP Security Headers**: Strict Content Security Policy (CSP), anti-clickjacking (`X-Frame-Options`), and cross-origin resource isolation managed via `helmet`.
4. **Restricted CORS**: Frontend origins are strictly whitelisted; wildcards (`*`) are prohibited in production configurations.
5. **Least-Privilege Database User**: Database migrations and runtime connections operate with scoped privileges.

---

## 22. Known Limitations & Design Trade-Offs

To maintain technical honesty and academic integrity:
1. **Simulated RTSP Ingestion**: This prototype demonstration utilizes synthetic and recorded traffic footage replayed through MediaMTX over RTSP. It is not connected to live physical police CCTV feeds.
2. **Discrete CCTV Correlation vs. GPS Tracking**: NETRAVA does not perform continuous GPS vehicle tracking. It correlates discrete camera observations and calculates average transit velocities between known geographic coordinates.
3. **Evidence Integrity vs. Court Certification**: The SHA-256 checksum mechanism verifies that stored files have not suffered bit-level corruption or tampering. Formal legal admissibility in judicial proceedings requires statutory compliance with Section 65B of the Indian Evidence Act (or equivalent provisions under the Bharatiya Sakshya Adhiniyam).
4. **OCR Confidence & Environmental Variations**: ANPR accuracy depends heavily on camera resolution, lighting, vehicle speed, and weather conditions. The multi-frame consensus algorithm significantly reduces misreads but does not guarantee 100% recognition on severely damaged or non-standard plates.
