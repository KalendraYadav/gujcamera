# NETRAVA — Unified CCTV Intelligence Platform
**Gujarat Police Innovation Challenge 2026 | My Bharat — Hack for Social Cause Hackathon**

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.6-blue)](https://www.typescriptlang.org/)
[![NestJS](https://img.shields.io/badge/Backend-NestJS%2010-red)](https://nestjs.com/)
[![Next.js](https://img.shields.io/badge/Frontend-Next.js%2014-black)](https://nextjs.org/)
[![PostgreSQL](https://img.shields.io/badge/Database-PostgreSQL%2016%20%2B%20PostGIS-336791)](https://www.postgresql.org/)
[![Redis](https://img.shields.io/badge/Broker-Redis%207%20Streams-dc382d)](https://redis.io/)
[![Python](https://img.shields.io/badge/AI%20Worker-Python%203.11-3776ab)](https://www.python.org/)
[![Docker](https://img.shields.io/badge/Orchestration-Docker%20Compose-2496ed)](https://www.docker.com/)

> **A mission-ready command & intelligence platform for federating, monitoring, and correlating CCTV camera feeds across municipal, district, and highway jurisdictions.**

---

## Submission Documentation Quick Links

For hackathon evaluators and judges, the required submission deliverables are structured across dedicated root-level documents:

| Deliverable | Document File | Description |
| :--- | :--- | :--- |
| **System Overview & Setup** | [**`README.md`**](./README.md) | Platform overview, quick start, prerequisites, environment variables, startup procedures, and test instructions. |
| **Technical Design Document** | [**`TECHNICAL_DESIGN.md`**](./TECHNICAL_DESIGN.md) | Full architectural specifications, system context, component contracts, database design, ER diagram, and flowcharts. |
| **Sample Data & Test Cases** | [**`SAMPLE_DATA_AND_TEST_CASES.md`**](./SAMPLE_DATA_AND_TEST_CASES.md) | Verified test commands, execution runbooks (470+ passing tests), synthetic camera datasets, event payloads, and API fixtures. |
| **Project License** | [**`LICENSE`**](./LICENSE) | Standard MIT License for platform source code, with third-party asset and model attribution details. |

---

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [Problem Statement](#2-problem-statement)
3. [Proposed Solution](#3-proposed-solution)
4. [Key Features](#4-key-features)
5. [Technology Stack](#5-technology-stack)
6. [System Architecture Overview](#6-system-architecture-overview)
7. [System Architecture Diagram](#7-system-architecture-diagram)
8. [AI Processing Workflow](#8-ai-processing-workflow)
9. [Vehicle Detection and Number-Plate Processing](#9-vehicle-detection-and-number-plate-processing)
10. [Camera Management and GIS Monitoring](#10-camera-management-and-gis-monitoring)
11. [Vehicle Sightings, Watchlists, and Alerts](#11-vehicle-sightings-watchlists-and-alerts)
12. [Backend and Database Architecture](#12-backend-and-database-architecture)
13. [Security and Access-Control Measures](#13-security-and-access-control-measures)
14. [Repository Structure](#14-repository-structure)
15. [Prerequisites](#15-prerequisites)
16. [Local Installation Instructions](#16-local-installation-instructions)
17. [Environment-Variable Configuration](#17-environment-variable-configuration)
18. [Database Initialization and Migrations](#18-database-initialization-and-migrations)
19. [Database Seeding & Demo Accounts](#19-database-seeding--demo-accounts)
20. [Starting Frontend, Backend, and AI Worker](#20-starting-frontend-backend-and-ai-worker)
21. [Running Automated Tests](#21-running-automated-tests)
22. [Running Application with Docker](#22-running-application-with-docker)
23. [Deployment Overview (PoC vs. Production)](#23-deployment-overview-poc-vs-production)
24. [Known Limitations & Technical Claims](#24-known-limitations--technical-claims)
25. [Privacy and Responsible-Use Considerations](#25-privacy-and-responsible-use-considerations)
26. [Future Improvements](#26-future-improvements)
27. [License & Third-Party Notices](#27-license--third-party-notices)
28. [Contribution & Issue Reporting](#28-contribution--issue-reporting)

---

## 1. Project Overview

**NETRAVA** (*Unified CCTV Intelligence Platform*) is an operational command-and-control software platform engineered for state police departments, municipal surveillance centers, and highway transit authorities. 

Modern surveillance networks often operate as isolated enclaves: city police commissionerates, district headquarters, municipal corporations, toll plazas, and private facilities run incompatible Video Management Systems (VMS), proprietary network enclaves, and different camera hardware. When a critical incident occurs (such as vehicle theft, kidnapping, hit-and-run, or interstate criminal flight), investigators are forced into manual, multi-hour reviews of disconnected video archives.

NETRAVA resolves this fragmentation by establishing a **unified geospatial registry**, a **protocol-agnostic video federation gateway**, an **automated AI vision pipeline** (ANPR with multi-frame consensus), and a **spatio-temporal route intelligence engine** that turns isolated camera observations into actionable, evidence-backed investigative trails.

---

## 2. Problem Statement

Across large states such as Gujarat, more than 80,000 public and institutional cameras are deployed across dozens of administrative jurisdictions:
- **Protocol & Network Partitioning**: Cameras use incompatible RTSP, ONVIF, and vendor-proprietary interfaces behind private networks.
- **Cross-Jurisdictional Blind Spots**: A sighting on an Ahmedabad city camera cannot be automatically linked to a sighting on a Gandhinagar highway camera.
- **Operator Alert Fatigue**: Traditional optical character recognition (OCR) systems produce high rates of false positives and character misreads due to glare, motion blur, and occlusions.
- **Absence of Route Intelligence**: Officers lack tools to calculate physical transit feasibility, detect velocity anomalies, or reconstruct vehicle flight trajectories across cameras.
- **Evidence Integrity Vulnerabilities**: Extracted video clips and snapshots lack verifiable cryptographic custody chains.

---

## 3. Proposed Solution

NETRAVA implements a scalable **Hybrid Intelligence Architecture**:
1. **Model 1 — Central Geospatial Registry**: A spatial PostGIS index cataloging camera coordinates, jurisdictional boundaries, stream health telemetry, and operational status.
2. **Model 3 — Protocol Federation & Streaming Gateway**: MediaMTX-powered dynamic gateway translating diverse RTSP/ONVIF streams into low-latency web-playable HLS and AI sampling streams.
3. **Computer Vision Inference Pipeline**: Neural vehicle detection, Indian High Security Registration Plate (HSRP) localization, and **multi-frame consensus majority voting** (5–8 frames) to suppress misreads.
4. **Spatio-Temporal Route Reconstruction**: Geodesic transit analysis correlating discrete sightings by time, distance, and arterial velocity, flagging impossible transit hops.
5. **Real-Time Watchlist & Alert Engine**: Immediate matching against flagged police lists, deduplication cooldown windows, and sub-second alert push via native WebSockets.
6. **Forensic Evidence Vault**: MinIO S3 object storage securing snapshots accompanied by capture-time SHA-256 cryptographic digests.

---

## 4. Key Features

- **Tactical Command Center**: Dark-mode, low-fatigue dashboard delivering live camera telemetry, alert counts, and jurisdiction-wide activity overview.
- **Live CCTV Grid (`/live`)**: Multi-camera grid powered by `HLS.js` with decoupled camera operational vs. stream playback status.
- **Interactive GIS Map (`/gis`)**: **MapLibre GL** map featuring cluster markers, jurisdictional boundaries, camera status halos, and tactical stream popups.
- **Vehicle Dossier & Route Map (`/vehicles/[plate]`)**:
  - Chronological multi-camera observation timeline.
  - Spatio-temporal route vector polyline rendering on map.
  - Anomaly detection flagging impossible transit speeds ($\ge 120\text{ km/h}$) or time gaps.
  - Phase 10 hybrid candidate matching (fuzzy plate matching + spatio-temporal transit feasibility).
- **Watchlist & Alert Triage (`/watchlist`, `/alerts`)**: Real-time triage console with audio/visual priority alerts, cooldown suppression, and incident time window filters.
- **Forensic Evidence Inspection (`/evidence/:id`)**: Frame viewer verifying stored binary bytes against the capture-time SHA-256 digest with instant tamper alerts.
- **Camera Fleet Onboarding (`/admin/onboarding`)**: RTSP/ONVIF configuration interface with live connection probe and AES-256-GCM encrypted credential storage.
- **Role-Based Access Control (RBAC)**: Five distinct roles (`SUPER_ADMIN`, `DEPARTMENT_ADMIN`, `INVESTIGATOR`, `OPERATOR`, `SYSTEM_AUDITOR`).
- **Synchronous Audit Trail**: Immutable logging of all sensitive access, searches, evidence views, and watchlist edits.

---

## 5. Technology Stack

| Domain | Technology / Library | Version | Purpose |
| :--- | :--- | :--- | :--- |
| **Frontend Framework** | Next.js (React 18, TypeScript) | `14.2.23` | Server-rendered tactical command center UI |
| **Frontend Styling** | Vanilla CSS Modules | — | High-contrast, institutional dark command theme |
| **GIS Mapping** | MapLibre GL | `6.9.0` | Open-source vector/raster geospatial map rendering |
| **Video Playback** | HLS.js | `1.7.2` | Low-latency HLS video stream decoding in browser |
| **Backend Framework** | NestJS (Node.js 20 LTS) | `10.4.15` | Modular monolith REST API & WebSocket server |
| **Database ORM** | Prisma | `5.22.0` | Type-safe database client and migrations |
| **Geospatial Database** | PostgreSQL + PostGIS | `16-3.4` | Relational data & native spatial indexing |
| **Event Broker & Cache** | Redis | `7-Alpine` | Redis Streams event bus & in-memory cache |
| **Object Storage** | MinIO (S3-Compatible) | `latest` | Immutable snapshot vault with SHA-256 digests |
| **Video Gateway** | MediaMTX | `1.11.0` | RTSP stream ingestion, transmuxing to HLS, dynamic API |
| **AI Vision Engine** | Python, Ultralytics YOLOv8 | `3.11+ / 8.4` | Vehicle detection & license plate localization |
| **OCR Engine** | Tesseract OCR + OpenCV | `4.10 / 0.3.13`| Indian HSRP character recognition & preprocessing |
| **Containerization** | Docker & Docker Compose | `24+` | Containerized infrastructure and local verification |

---

## 6. System Architecture Overview

NETRAVA partitions responsibilities across three decoupled layers:
1. **Video Ingestion & Gateway Tier**: MediaMTX receives RTSP streams from cameras or simulators and exposes internal RTSP feeds to the AI worker and external HLS streams (`http://localhost:8888/<path>/index.m3u8`) to the frontend.
2. **AI & Processing Tier**: Autonomous Python worker samples frames at 3 FPS, performs YOLO detection, runs HSRP OCR, evaluates multi-frame consensus across tracklets, stores snapshots in MinIO, and publishes sightings to Redis Streams.
3. **Backend & Command Tier**: NestJS consumer reads from Redis Streams, performs PostGIS spatial route calculations, checks watchlists, creates alerts, pushes WebSocket notifications to the Next.js UI, and commits audit logs.

For detailed architecture specifications, see [**`TECHNICAL_DESIGN.md`**](./TECHNICAL_DESIGN.md).

---

## 7. System Architecture Diagram

```mermaid
flowchart TB
    subgraph Sources["CCTV Sources"]
        RTSP_Cam["RTSP IP Cameras"]
        ONVIF_NVR["ONVIF NVR / VMS"]
        Sim_Cam["Simulated Corridor Feeds"]
    end

    subgraph GatewayTier["Media Ingestion Tier"]
        MediaMTX["MediaMTX Video Gateway (Port 8554 / 8888)"]
        MediaAPI["Control API (Port 9997)"]
    end

    subgraph AITier["Computer Vision Tier"]
        AI_Worker["AI Vision Worker (Python 3.11)"]
        YOLO["YOLOv8 Vehicle & Plate Detector"]
        OCR["Tesseract OCR + HSRP Normalizer"]
        Consensus["Consensus Majority Voter (5-8 Frames)"]
    end

    subgraph BrokerStorage["Data & Event Tier"]
        Redis_Stream[("Redis 7 Streams\ngujcamera:events:vehicle-sightings")]
        MinIO_Vault[("MinIO S3 Evidence Vault\npolice-evidence-vault")]
        PostGIS_DB[("PostgreSQL 16 + PostGIS\ngujcamera_db")]
    end

    subgraph BackendTier["Backend Application Tier (NestJS)"]
        Nest_API["NestJS REST Monolith (/api/v1)"]
        Consumer["Redis Stream Consumer Group"]
        Route_Engine["Route Intelligence Engine"]
        Watchlist_Engine["Watchlist & Alert Engine"]
        WS_Server["Native WebSocket Server (/ws/alerts)"]
    end

    subgraph ClientTier["Command Center (Next.js 14)"]
        UI_Live["Live Tactical Grid"]
        UI_GIS["GIS Corridor Map"]
        UI_Inv["Vehicle Dossier & Timeline"]
        UI_Alerts["Real-Time Alert Triage"]
    end

    %% Ingestion Flow
    RTSP_Cam --> MediaMTX
    ONVIF_NVR --> MediaMTX
    Sim_Cam --> MediaMTX
    MediaMTX -->|HLS Stream| UI_Live
    MediaMTX -->|RTSP 3 FPS| AI_Worker

    %% AI Pipeline Flow
    AI_Worker --> YOLO --> OCR --> Consensus
    Consensus -->|SHA-256 Frame| MinIO_Vault
    Consensus -->|Sighting Event| Redis_Stream

    %% Backend Processing
    Redis_Stream --> Consumer
    Consumer --> Route_Engine
    Consumer --> Watchlist_Engine
    Consumer --> PostGIS_DB

    Watchlist_Engine -->|Broadcast Alert| WS_Server
    WS_Server --> UI_Alerts

    %% API & Presentation
    Nest_API --> UI_GIS
    Nest_API --> UI_Inv
    Nest_API --> MediaAPI
```

---

## 8. AI Processing Workflow

```mermaid
sequenceDiagram
    participant Cam as MediaMTX RTSP Stream
    participant AI as AI Vision Worker
    participant S3 as MinIO Evidence Vault
    participant RS as Redis Stream
    participant BE as Backend Consumer
    participant WS as WebSocket Gateway

    Cam->>AI: Frame Stream (3 FPS)
    AI->>AI: Detect Vehicle & Localize Plate (YOLOv8)
    AI->>AI: Extract Text & Normalize HSRP Plate (Tesseract)
    AI->>AI: Buffer Tracklet (Multi-Frame Consensus)
    
    alt Consensus Achieved (5 of 8 frames match)
        AI->>AI: Compute SHA-256 Digest of Frame Buffer
        AI->>S3: Upload Frame (police-evidence-vault)
        AI->>RS: XADD gujcamera:events:vehicle-sightings
        RS-->>BE: Read Sighting via Consumer Group
        BE->>BE: Compute Route Plausibility & Velocity
        BE->>BE: Match Active Watchlists
        alt Target Vehicle Flagged
            BE->>WS: Broadcast ALERT_TRIGGERED (CRITICAL)
        end
    end
```

---

## 9. Vehicle Detection and Number-Plate Processing

- **Detection Models**: YOLOv8 neural network trained on Indian traffic distributions (`car`, `suv`, `motorcycle`, `bus`, `truck`, `auto-rickshaw`).
- **HSRP Standard Formats**: Adheres to the Ministry of Road Transport and Highways (MoRTH) standards:
  - 2 letters (State Code, e.g., `GJ`)
  - 2 digits (RTO District Code, e.g., `01`)
  - 1–2 letters (Series Code, e.g., `AB`)
  - 4 digits (Unique Number, e.g., `1234`)
- **Positional Normalization**: Disambiguates common optical confusion (e.g., character `O` is coerced to number `0` in numeric blocks; `0` is coerced to `O` in state prefixes).
- **Consensus Filtering**: Eliminates single-frame OCR misreads before database entry.

---

## 10. Camera Management and GIS Monitoring

- **Geospatial Registry**: Every camera possesses precise GPS coordinates (`latitude`, `longitude`) indexed using PostGIS spatial columns.
- **Spatial Bounding Search**: REST endpoints support radius queries (`ST_DWithin`) and bounding box queries for corridor tracking.
- **MapLibre GL Basemap**: Native canvas rendering using open tile standards, avoiding third-party commercial mapping dependencies.
- **Health Telemetry**: Background pollers inspect RTSP socket health, packet loss, and actual FPS, visualizing status halos (Green = Online, Yellow = Degraded, Red = Offline) on the GIS map.

---

## 11. Vehicle Sightings, Watchlists, and Alerts

- **Vehicle Dossier**: Typing a plate number (e.g., `GJ01AB1234`) produces a chronological trail of sightings across cameras, showing timestamps, observing camera name, confidence, and forensic frame snapshots.
- **Route Intelligence Engine**: Computes geodesic distance, elapsed transit time, and average speed between consecutive sightings. Flags anomalies:
  - `SUSPICIOUS_HIGHWAY_VELOCITY`: Speed $> 100\text{ km/h}$.
  - `IMPOSSIBLE_TRANSIT_HOP`: Speed $> 140\text{ km/h}$ or simultaneous sightings across distant cameras.
- **Watchlists**: Police officers define target plates with incident categories (`STOLEN_VEHICLE`, `KIDNAPPING_AMBER`, `HIT_AND_RUN`), priority levels, and incident time windows (`incidentStart`, `incidentEnd`).
- **Alert Deduplication**: Configurable cooldown window (default: 300 seconds) prevents repetitive alert spam for the same vehicle under the same camera.

---

## 12. Backend and Database Architecture

- **NestJS Modular Architecture**: Independent modules for Auth, Users, Cameras, Vehicles, Watchlists, Alerts, Evidence, Audit, Dashboard, and Health.
- **Prisma Client with Extensions**: Integrates PostgreSQL PostGIS extensions and UUID generation.
- **Transaction Safety**: Sensitive operations execute within atomic database transactions with synchronous audit log entries.
- **Connection Resiliency**: Includes automatic fallback to in-memory Haversine distance calculations if PostGIS is temporarily offline during testing.

---

## 13. Security and Access-Control Measures

1. **Role-Based Access Control (RBAC)**: Enforces access to data and routes based on five formal police roles.
2. **Camera Credential Encryption**: RTSP/ONVIF passwords stored in PostgreSQL are encrypted at rest with **AES-256-GCM**.
3. **Stateless JWT Security**: Short-lived access tokens (15 minutes) paired with refresh tokens (7 days).
4. **Forensic Integrity**: Stored evidence snapshots are verified against capture-time SHA-256 digests.
5. **HTTP Security Headers**: Strict CSP, cross-origin resource policy, and clickjacking protection via `helmet`.

---

## 14. Repository Structure

```
gujcamera/
├── README.md                      # Primary project documentation & quickstart
├── TECHNICAL_DESIGN.md            # Technical design document & architecture diagrams
├── SAMPLE_DATA_AND_TEST_CASES.md  # Test suites, execution runbooks & sample data
├── LICENSE                        # MIT License & third-party notices
├── docker-compose.yml             # Infrastructure orchestration (Postgres, Redis, MinIO, MediaMTX)
├── package.json                   # Root workspace scripts
├── .gitignore                     # Git exclusion rules (secrets, venvs, test videos, datasets)
├── .env.example                   # Master environment configuration template
│
├── backend/                       # NestJS Modular Monolith API
│   ├── src/                       # Application source code
│   │   ├── modules/               # Domain modules (auth, cameras, vehicles, watchlists, alerts, evidence, audit)
│   │   ├── common/                # Shared event consumers, Redis clients & config
│   │   └── main.ts                # Application entrypoint (Port 4000)
│   ├── prisma/                    # Schema, migrations & database seed scripts
│   ├── test/                      # End-to-end integration test suites
│   └── package.json               # Backend dependencies & test scripts
│
├── frontend/                      # Next.js 14 Police Command Center UI
│   ├── app/                       # App Router pages (login, live, gis, vehicles, watchlist, alerts, audit)
│   ├── components/                # Reusable tactical UI components
│   ├── lib/                       # API clients, auth context & formatters
│   ├── __tests__/                 # Vitest component & integration test suites
│   └── package.json               # Frontend dependencies & test scripts
│
├── ai-worker/                     # Python Computer Vision & ANPR Worker
│   ├── app/                       # Detection pipeline, consensus voter, OCR normalizer
│   ├── tests/                     # Pytest suites (contracts, consensus, normalizer, correlation)
│   └── requirements.txt           # Python dependencies (ultralytics, opencv, pytesseract)
│
├── video-gateway/                 # RTSP & Video Simulation Layer
│   ├── mediamtx.yml               # MediaMTX configuration
│   ├── stream-loop.sh             # FFmpeg RTSP stream broadcaster
│   └── fixtures/                  # Verified synthetic demonstration video clips
│
├── fixtures/                      # Safe synthetic demonstration manifests & datasets
│   └── manifests/                 # Judge demonstration manifests (Ahmedabad-Gandhinagar corridor)
│
├── scripts/                       # Operator orchestration & verification CLI tools
│   ├── manage_judge_demo.js       # One-command demonstration manager (start, status, reset)
│   └── manage_simulated_cctv.js   # CCTV stream integrity verification CLI
│
└── docs/                          # Detailed engineering reports, runbooks & audit logs
```

---

## 15. Prerequisites

Before running NETRAVA locally, ensure your machine has:

1. **Git** (`git --version` $\ge 2.40$)
2. **Node.js** (`node --version` $\ge 20.x$ LTS) and **npm** (`npm --version` $\ge 10.x$)
3. **Docker Desktop** (`docker --version` $\ge 24.x$) running with Compose support
4. **Python** (`python --version` $\ge 3.11$) for running the AI worker or pytest suites
5. **Tesseract OCR** (Optional: required only for local native OCR execution outside Docker)

---

## 16. Local Installation Instructions

### Step 1: Clone the Repository
```powershell
git clone https://github.com/KalendraYadav/gujcamera.git
cd gujcamera
```

### Step 2: Install Node.js Dependencies
Install root, backend, and frontend packages:
```powershell
# Install backend dependencies
cd backend
npm install

# Install frontend dependencies
cd ../frontend
npm install

# Return to root
cd ..
```

### Step 3: Install Python AI Worker Dependencies
```powershell
cd ai-worker
python -m venv .venv
# On Windows:
.venv\Scripts\activate
# On Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
cd ..
```

---

## 17. Environment-Variable Configuration

Copy `.env.example` to create your local `.env` configuration file:
```powershell
Copy-Item .env.example .env
```

### Master Environment Variables Table

| Variable Name | Purpose | Required? | Safe Default / Example Format | Consuming Component |
| :--- | :--- | :---: | :--- | :--- |
| `POSTGRES_USER` | PostgreSQL superuser username | Required | `gujcamera_admin` | Database / Backend |
| `POSTGRES_PASSWORD` | PostgreSQL development password | Required | `[dev-password-placeholder]` | Database / Backend |
| `POSTGRES_DB` | Primary database name | Required | `gujcamera_db` | Database / Backend |
| `POSTGRES_PORT` | Port mapped to PostgreSQL | Optional | `5432` | Database / Backend |
| `DATABASE_URL` | Prisma PostgreSQL connection URI | Required | `postgresql://user:pass@localhost:5432/gujcamera_db?schema=public` | Backend / Prisma |
| `REDIS_HOST` | Redis host address | Required | `localhost` | Backend / AI Worker |
| `REDIS_PORT` | Redis server port | Optional | `6379` | Backend / AI Worker |
| `REDIS_STREAM_VEHICLE_SIGHTINGS` | Redis stream for vehicle sightings | Required | `gujcamera:events:vehicle-sightings` | Backend / AI Worker |
| `REDIS_CONSUMER_GROUP_SIGHTINGS` | Backend consumer group name | Required | `gujcamera:backend:sightings-group` | Backend Consumer |
| `MINIO_ROOT_USER` | MinIO root access key | Required | `minio_admin` | MinIO S3 / Backend |
| `MINIO_ROOT_PASSWORD` | MinIO secret key ($\ge 8$ chars) | Required | `[dev-secret-placeholder]` | MinIO S3 / Backend |
| `MINIO_PORT` | MinIO S3 API port | Optional | `9000` | MinIO / Backend |
| `MINIO_BUCKET_NAME` | Evidence storage bucket | Required | `police-evidence-vault` | MinIO / Backend / AI |
| `MINIO_ENDPOINT` | MinIO endpoint URL | Required | `http://localhost:9000` | Backend / AI Worker |
| `BACKEND_PORT` | Backend API HTTP port | Optional | `4000` | Backend API |
| `API_PREFIX` | Global API route prefix | Optional | `/api/v1` | Backend API |
| `JWT_SECRET` | Secret key for JWT access tokens | Required | `[dev-jwt-secret-placeholder]` | Backend Auth |
| `JWT_EXPIRES_IN` | Lifespan of access tokens | Optional | `15m` | Backend Auth |
| `JWT_REFRESH_SECRET` | Secret key for refresh tokens | Required | `[dev-refresh-secret-placeholder]` | Backend Auth |
| `CAMERA_CREDENTIAL_ENCRYPTION_KEY` | 32-byte AES-256-GCM master key | Optional | `[32-byte-hex-or-base64-key]` | Backend Encryption |
| `FRONTEND_PORT` | Next.js local server port | Optional | `3000` | Frontend UI |
| `NEXT_PUBLIC_API_URL`| Public REST API URL | Required | `http://localhost:4000/api/v1` | Frontend UI |
| `NEXT_PUBLIC_WS_URL` | Public WebSocket Gateway URL | Required | `ws://localhost:4000` | Frontend UI |
| `RTSP_SIMULATOR_PORT`| MediaMTX RTSP stream port | Optional | `8554` | MediaMTX Gateway |
| `MEDIAMTX_API_PORT` | MediaMTX HTTP Control API | Optional | `9997` (bound to 127.0.0.1) | Backend Gateway Svc |
| `ALERT_COOLDOWN_SECONDS`| Cooldown window to suppress duplicates | Optional | `300` | Watchlist Engine |

*Notice: Never commit actual passwords, private encryption keys, or cloud credentials to Git.*

---

## 18. Database Initialization and Migrations

Ensure Docker containers are running (`docker compose up -d postgres redis minio`), then apply migrations:

```powershell
cd backend
# Generate Prisma Client
npm run prisma:generate

# Apply SQL migrations to PostgreSQL
npm run prisma:migrate

# Verify database extensions and PostGIS functionality
npm run db:verify
cd ..
```

---

## 19. Database Seeding & Demo Accounts

Populate the database with canonical Gujarat Police organizational hierarchy, demonstration cameras, and pre-configured test users:

```powershell
npm --prefix backend run prisma:seed
```

### Pre-Configured Development Demo Accounts

All seeded demo accounts share the development fixture password: `PoliceDemo@2026!`

| Role Name | Demo Email | Primary Purpose in Demonstration |
| :--- | :--- | :--- |
| **`SUPER_ADMIN`** | `admin.demo@gujcamera.local` | Platform configuration, fleet onboarding, full access. |
| **`DEPARTMENT_ADMIN`** | `deptadmin.demo@gujcamera.local`| Departmental camera and watchlist administration. |
| **`INVESTIGATOR`** | `investigator.demo@gujcamera.local` | Cross-camera vehicle search, route analysis, evidence export. |
| **`OPERATOR`** | `operator.demo@gujcamera.local` | Live CCTV monitoring, alert acknowledgement, triage. |
| **`SYSTEM_AUDITOR`** | `auditor.demo@gujcamera.local` | Compliance review, audit logs, SHA-256 evidence validation. |

*Note: The frontend login interface (`/login`) includes quick role-switching buttons for rapid testing without manual typing.*

---

## 20. Starting Frontend, Backend, and AI Worker

### Mode A: Full Development Startup (3 Terminals)

#### Terminal 1 — Infrastructure Containers
```powershell
docker compose up -d postgres redis minio video-gateway stream-simulator
```

#### Terminal 2 — Backend API Server
```powershell
cd backend
npm run start:dev
# Backend starts at: http://localhost:4000/api/v1
# Swagger docs at:   http://localhost:4000/api/docs
# WebSocket at:      ws://localhost:4000/ws/alerts
```

#### Terminal 3 — Frontend Command Console
```powershell
cd frontend
npm run dev
# Command Console opens at: http://localhost:3000
```

*(Optional) Terminal 4 — AI Worker (Live Detection)*
```powershell
cd ai-worker
python -m app.main
```

---

## 21. Running Automated Tests

All test commands in this section reflect real, executable scripts verified against the codebase. For full test descriptions and fixtures, see [**`SAMPLE_DATA_AND_TEST_CASES.md`**](./SAMPLE_DATA_AND_TEST_CASES.md).

### 1. Frontend Test Suite (Vitest)
Executes 28 test suites covering 239 component and integration tests:
```powershell
npm --prefix frontend test
```
*Expected Result: 28 test files passed, 239 tests passed (0 failures).*

### 2. Backend Unit & Service Suite (Jest)
Executes 22 test suites covering 237 service, event recovery, and route intelligence tests:
```powershell
npm --prefix backend test
```
*Expected Result: 22 test suites passed, 237 tests passed (0 failures).*

### 3. Backend End-to-End Suite (Jest E2E)
Executes HTTP and WebSocket integration tests against live infrastructure:
```powershell
npm --prefix backend run test:e2e
```

### 4. AI Worker Pytest Suite
Executes computer vision contracts, consensus voting, and plate normalization tests:
```powershell
# Run plate normalizer test
python -m pytest ai-worker/tests/test_ocr_normalizer.py

# Run multi-frame consensus test
python -m pytest ai-worker/tests/test_consensus.py

# Run detection contract test
python -m pytest ai-worker/tests/test_detection_contract.py

# Run spatio-temporal correlation test
python -m pytest ai-worker/tests/test_phase10_correlation.py
```

### 5. Static Linting & Type Checks
```powershell
npm --prefix frontend run lint
npm --prefix backend run build
```

---

## 22. Running Application with Docker

The entire platform infrastructure can be launched using Docker Compose:

```powershell
# Start all infrastructure services
docker compose up -d

# Verify container status
docker compose ps
```

| Container Name | Internal Service | Exposed Host Port | Health Check |
| :--- | :--- | :--- | :--- |
| `gujcamera_postgres` | PostgreSQL 16 + PostGIS 3.4 | `5432` | `pg_isready` |
| `gujcamera_redis` | Redis 7 Alpine | `6379` | `redis-cli ping` |
| `gujcamera_minio` | MinIO S3 Storage | `9000` (API), `9001` (Console)| `/minio/health/live` |
| `gujcamera_video_gateway` | MediaMTX RTSP/HLS Gateway | `8554` (RTSP), `8888` (HLS), `9997` (API)| Socket check |
| `gujcamera_stream_simulator`| FFmpeg RTSP Looper | — | Process active |
| `gujcamera_ai_worker` | Python Vision Worker | — | Process active |

To safely stop containers while preserving database records:
```powershell
docker compose stop
```

---

## 23. Deployment Overview (PoC vs. Production)

```
+-----------------------------------------------------------------------------------+
| HACKATHON PROOF-OF-CONCEPT ARCHITECTURE                                           |
| - Single-host Docker Compose infrastructure stack                                 |
| - Redis Streams single-node event buffer                                          |
| - Local MinIO S3 object store                                                     |
| - Simulated corridor RTSP camera feeds via MediaMTX & FFmpeg                     |
+-----------------------------------------------------------------------------------+
                                        |
                                        v
+-----------------------------------------------------------------------------------+
| TARGET PRODUCTION ARCHITECTURE (80,000+ CAMERAS)                                  |
| - Roadside / District Edge AI Workers (YOLO inference at camera node)             |
| - Multi-Node Apache Kafka event streaming clusters                                |
| - Distributed Kubernetes pod clusters for NestJS API and Next.js frontend         |
| - Cloud Object Storage with WORM (Write Once Read Many) compliance locking        |
| - Dedicated hardware VPN tunnels to authorized Police Commissionerate VMS        |
+-----------------------------------------------------------------------------------+
```

---

## 24. Known Limitations & Technical Claims

In accordance with academic integrity and engineering honesty:
1. **Simulated Live Video**: This demonstration uses recorded and synthetic traffic video loops replayed over RTSP via MediaMTX. It does not connect to live police CCTV networks.
2. **Discrete CCTV Correlation vs. GPS Tracking**: The system correlates discrete camera observations and calculates average transit velocities between known geographic coordinates. It does not perform continuous GPS vehicle tracking.
3. **Data Integrity vs. Judicial Admissibility**: SHA-256 verification confirms that stored frames have not suffered bit-level corruption or alteration. Court admissibility in legal proceedings requires statutory compliance with Section 65B of the Indian Evidence Act.
4. **Environmental ANPR Variations**: Real-world ANPR performance varies with camera angles, dirt, lighting, and weather. Multi-frame consensus reduces false positives but does not guarantee 100% recognition on non-compliant plates.

---

## 25. Privacy and Responsible-Use Considerations

NETRAVA adheres to strict privacy and ethical boundaries:
- **No Facial Recognition**: The platform strictly detects vehicles and registration plates. Human facial recognition and biometric profiling are explicitly excluded by architectural policy.
- **Strict Role Boundaries**: Operators cannot access investigative dossiers or track vehicle histories without elevated investigator permissions.
- **Tamper-Evident Audit Trails**: Every plate search, route view, and evidence download is permanently recorded with the officer's ID, timestamp, and query parameters.
- **Data Retention Policies**: Automated retention policies ensure that historical non-flagged sightings are purged in accordance with departmental guidelines.

---

## 26. Future Improvements

- **ONVIF PTZ Dynamic Control**: Direct pan-tilt-zoom control of tactical cameras from the GIS interface.
- **Edge Acceleration**: Compiling YOLOv8 models to TensorRT and OpenVINO for sub-10ms edge inference on NVIDIA Jetson roadside devices.
- **Automated Speed Calculation**: Integration with calibrated dual-line camera feeds for radar-less vehicle speed enforcement.
- **Inter-State Federation**: Integration with the National Crime Records Bureau (NCRB) and VAHAN/SARATHI national vehicle registration databases.

---

## 27. License & Third-Party Notices

### Project License
NETRAVA source code is licensed under the **[MIT License](./LICENSE)**.  
Copyright (c) 2026 Kalendra Yadav.

### Third-Party Components & Model Licenses
- **Ultralytics YOLOv8**: AGPL-3.0 / Commercial License (Ultralytics Inc.).
- **Tesseract OCR**: Apache License 2.0 (Google LLC / Tesseract contributors).
- **PostGIS Extension**: GNU General Public License v2 (GPL-2.0).
- **MapLibre GL**: BSD 3-Clause License.
- **MediaMTX**: MIT License (bluenviron).
- **OpenStreetMap Data**: Open Data Commons Open Database License (ODbL).

*Notice: Third-party model weights, dependencies, and datasets retain their respective upstream licenses.*

---

## 28. Contribution & Issue Reporting

Contributions, bug reports, and feedback are welcome!
- **Issue Tracker**: Submit bug reports and feature requests via the GitHub Issues tab: `https://github.com/KalendraYadav/gujcamera/issues`
- **Security Disclosures**: For sensitive security vulnerabilities, please contact the maintainer directly through secure repository communication channels.
