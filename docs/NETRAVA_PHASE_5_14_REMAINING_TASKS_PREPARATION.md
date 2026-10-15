# NETRAVA — Phase 5.14: Remaining Annotation Queue Preparation & Resumable Pipeline

**Unified CCTV Intelligence Platform — Gujarat Police Innovation Challenge 2026**  
**Document Reference:** `NETRA-DOC-PHASE-5-14-REMAINING-QUEUE-2026-V1`  
**Security Classification:** Evaluation & Dataset Engineering Operational Standard  
**Role:** Senior Computer Vision Engineer, Dataset Curator & AI-Assisted Annotation Pipeline Architect  
**Status:** AUDIT, RESUMABLE PIPELINE, BATCH 1 (TASKS 151–200) PREPARATION & VALIDATION COMPLETE  

---

## 1. Executive Summary & Operational Scope

In Phase 5.14, NETRAVA establishes a production-grade, resumable dataset preparation pipeline to process eligible source images continuing sequentially from **Task 151**, building upon the protected baseline of Tasks 1–150 without modification, renumbering, or collision.

### Key Mandates & Achievements
1. **Protection of Completed Baseline (Tasks 1–150):**
   - Tasks 1–10 (Initial Pilot), 11–15 (5-Sample Pilot), 16–50 (35-Sample Expansion), 51–100 (50-Sample Pilot), and 101–150 (50-Sample Vehicle Diversity Batch) remain 100% immutable and intact.
   - Zero image overlap and zero task ID collisions.
2. **Authoritative Source Inventory & Quarantine:**
   - Evaluated candidate universe: **1,750 total items** (100 Pilot + 50 Diversity + 1,600 Zenodo archive).
   - Zenodo DOI `10.5281/zenodo.13954136` verified against MD5 checksum `e0a3d1e121f52806abb65248c8b86149` and central directory ledger `zip_central_directory.json`.
   - Four ambiguous Zenodo author mappings (`C270.png`, `C407.png`, `DL36.png`, `WB55.png`) quarantined in `remaining_tasks_quarantine_report.json` to prevent corrupt ground-truth assignment.
3. **Resumable Range-Streaming Pipeline:**
   - Implemented `prepare_remaining_tasks.py` which dynamically requests contiguous byte slices via HTTP Range requests directly from Zenodo, inflating and verifying DEFLATE / CRC32 bit integrity without requiring the entire 1.4 GB archive in a single monolithic download.
   - Persistent ledger `remaining_tasks_pipeline_state.json` tracks the lifecycle of every sample.
4. **Batch 1 Generated & Validated (Tasks 151–200):**
   - **50 tasks prepared** with strictly sequential IDs `151` through `200`.
   - **73 vehicle proposals** generated using YOLOv8n with class-agnostic Non-Maximum Suppression (IoU=0.50).
   - **9 license-plate proposals** validated through geometric, containment, and aspect-ratio safeguards.
   - **1 OCR suggestion** gated under strict confidence (>=0.50) and Indian format regex verification. Zero garbled strings.
   - 100% of prediction coordinates clamped to Label Studio percentage bounds `[0.0, 100.0]`.
   - Stored in `fixtures/datasets/evaluation/annotations/tool_integration/label_studio_import_tasks_151_to_200_with_predictions.json`.

---

## 2. Deliverables Summary

| Deliverable Type | Relative Repository Path | Size / Count | Purpose |
| :--- | :--- | :--- | :--- |
| **Pipeline CLI Engine** | `fixtures/datasets/evaluation/prepare_remaining_tasks.py` | Executable | Resumable range-streaming, CRC32 verifying, AI inference, and packaging orchestrator. |
| **Persistent Pipeline State** | `fixtures/datasets/evaluation/remaining_tasks_pipeline_state.json` | 1,750 items | Persistent tracking ledger of protected, prepared, queued, and quarantined samples. |
| **Label Studio Import Package** | `fixtures/datasets/evaluation/annotations/tool_integration/label_studio_import_tasks_151_to_200_with_predictions.json` | 50 tasks (15.5 MB) | Standalone JSON import bundle with base64 embedded images, percentage coordinates, and AI proposals. |
| **Batch Manifest** | `fixtures/datasets/evaluation/india_first_tasks_151_to_200_manifest.json` | 50 records | Audit ledger recording SHA-256, dimensions, provenance, and proposal counts. |
| **Batch Summary CSV** | `fixtures/datasets/evaluation/india_first_tasks_151_to_200_summary.csv` | 50 rows | Tabular review report covering proposal counts and scores. |
| **Provenance Ledger** | `fixtures/datasets/evaluation/india_first_tasks_151_to_200_provenance.json` | 50 records | Cryptographic provenance record matching bit-level CRC32 and SHA-256 hashes. |
| **Quarantine Report** | `fixtures/datasets/evaluation/remaining_tasks_quarantine_report.json` | 4 records | Identifies and isolates ambiguous Zenodo author mappings. |
| **Focused Pytest Suite** | `ai-worker/tests/test_tasks_151_to_200_import.py` | 13 tests (100% PASS) | Regression and compliance test suite for Tasks 151–200. |

---

## 3. Preservation of Protected Work (Tasks 1–150)

| Task Range | Package Filename | Task Count | Status |
| :--- | :--- | :--- | :--- |
| **Tasks 1–10** | `label_studio_import_tasks.json` | 10 | Protected (Human Annotated Baseline) |
| **Tasks 11–15** | `label_studio_import_pilot_5_tasks_with_predictions.json` | 5 | Protected (5-Task AI Pilot) |
| **Tasks 16–50** | `label_studio_import_next_35_tasks_with_predictions.json` | 35 | Protected (35-Task AI Expansion) |
| **Tasks 51–100** | `label_studio_import_tasks_51_to_100_with_predictions.json` | 50 | Protected (Local Pilot Batch) |
| **Tasks 101–150** | `label_studio_import_tasks_101_to_150_vehicle_diversity.json` | 50 | Protected (Vehicle Diversity Batch) |
| **Tasks 151–200** | `label_studio_import_tasks_151_to_200_with_predictions.json` | 50 | **Prepared (New Staged Batch)** |

---

## 4. Vehicle Category Distribution & Diversity Strategy

Batch 1 (Tasks 151–200) strictly follows the **India-first, vehicle-category-first selection strategy**:
- **Source Series:** Bapatla Commercial Fleet (`C...png` series from Zenodo dataset).
- **Vehicle Category:** `LIGHT_COMMERCIAL` (Light Goods Vehicles, Delivery Vans, Mini-Trucks, Freight Carriers).
- **Quota Achieved:** 50 out of 50 tasks (100%) represent commercial freight and transit vehicles.
- **Zero Passenger Cars:** Private passenger cars (`Y...png` series) are deferred in favor of underrepresented commercial transit categories.

---

## 5. Technical Architecture: Range-Streaming Pipeline

Due to Zenodo bandwidth throttling (~130–200 KB/s), downloading the full 1.4 GB archive in a single pass would require over 2.5–3 hours and risk network timeouts. The NETRAVA pipeline implements byte-level range extraction:

```
[Zenodo API Content Endpoint]
            │  HTTP Range: bytes=15583129-37827670 (21.21 MB)
            ▼
[In-Memory Buffer] ──> [ZIP Local Header Parsing (PK\x03\x04)]
            │
            ├─> [Zlib Inflation (-15 window)]
            ├─> [Bit-Level CRC32 Recalculation vs Central Directory]
            ├─> [Materialize images/C*.png on Disk]
            │
            ▼
[PredictionGenerator Engine]
            ├─> YOLOv8n (Vehicle Detection) + Class-Agnostic NMS (IoU=0.50)
            ├─> PlateLocalizer + Conservative Containment & Aspect-Ratio Guards
            └─> Tesseract OCR + Strict Indian Regex & Confidence Gating
            │
            ▼
[Label Studio JSON Exporter] (Embedded Base64 + Clamped Percentage Coords)
```

---

## 6. How to Run Further Batches (Resuming the Pipeline)

To prepare subsequent batches (e.g. Tasks 201–250, 251–300, etc.):

```bash
# Check current pipeline status
python fixtures/datasets/evaluation/prepare_remaining_tasks.py --status

# Prepare the next batch of 50 tasks (will start automatically at Task 201)
python fixtures/datasets/evaluation/prepare_remaining_tasks.py --run-batch --batch-size 50
```

---

## 7. Instructions for Importing Tasks 151–200 into Label Studio

1. **Verify Label Studio Docker Container:**
   ```powershell
   docker ps --filter "name=netrava_label_studio"
   # If stopped:
   docker start netrava_label_studio
   ```

2. **Open Label Studio UI:**
   Navigate to [http://localhost:8080](http://localhost:8080) and log in.

3. **Navigate to Project:**
   Open: **NETRAVA — Vehicle & Number Plate Annotation Pilot**

4. **Import Staged Package:**
   - Click **Import**.
   - Select or drag and drop:
     `fixtures/datasets/evaluation/annotations/tool_integration/label_studio_import_tasks_151_to_200_with_predictions.json`
   - Complete import.

5. **Review Annotations:**
   - All 50 images will load with AI bounding box proposals visible.
   - Inspect proposals, adjust bounding box edges, confirm or transcribe legible plates, and submit.
