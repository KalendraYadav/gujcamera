# PHASE 2C-B: VERIFIED ANNOTATION EXPORT AND LEAKAGE-SAFE DATASET PREPARATION REPORT
**NETRAVA — Unified CCTV Intelligence Platform**  
**Role:** Senior Computer Vision Dataset Engineer, Label Studio Integration Engineer, and QA Engineer  
**Document Reference:** `NETRA-DOC-PHASE-2C-B-DATASET-PREPARATION-2026-V1`  
**Security Classification:** MLOps, Dataset Governance, & Quality Assurance Deliverable  
**Date:** October 11, 2026  
**Status:** PASS WITH LIMITATIONS  

---

## 1. Executive Verdict & Summary

### **Verdict: PASS WITH LIMITATIONS**

### Key Accomplishments:
1. **Live Project 2 State Verified (Read-Only):**
   - Live Label Studio Project 2 contains **200 tasks** with **192 completed human annotations** (96.0% completion rate).
   - Only **8 tasks remain unannotated** in the entire project (Tasks 116, 127, 195, 196, 197, 198, 199, and 200).
   - Tasks 191, 192, 193, and 194 were reviewed and submitted by the human annotator today with verified bounding box structures.
2. **Standardized Versioned Export Created:**
   - Raw export: [fixtures/datasets/evaluation/exports/phase_2c_b/label_studio_export_phase_2c_b_raw.json](file:///d:/web/project/gujcamera/fixtures/datasets/evaluation/exports/phase_2c_b/label_studio_export_phase_2c_b_raw.json) (71.4 MB, all 200 tasks).
   - Clean export: [fixtures/datasets/evaluation/exports/phase_2c_b/label_studio_export_phase_2c_b_clean.json](file:///d:/web/project/gujcamera/fixtures/datasets/evaluation/exports/phase_2c_b/label_studio_export_phase_2c_b_clean.json) (1.04 MB, 192 human-annotated tasks with heavy base64 URIs replaced by relative paths).
   - Complete metadata, task-image mapping CSV, and SHA-256 cryptographic checksums generated.
3. **Annotation Quality Validated (Zero Malformed Boxes):**
   - 100% of the 192 annotated images resolve on disk.
   - All 363 vehicle boxes and 192 plate boxes validated: **zero zero-area boxes, zero inverted coordinates, and zero corrupt labels**.
   - 5 bounding boxes with minor floating-point overruns ($x + w > 100.0\%$) safely clamped to 1.0.
4. **Leak-Free Candidate YOLO Dataset Materialized:**
   - Materialized in dedicated candidate path: [fixtures/datasets/evaluation/yolo_dataset_phase_2c_b/](file:///d:/web/project/gujcamera/fixtures/datasets/evaluation/yolo_dataset_phase_2c_b/).
   - **Zero modification to the frozen historical dataset** (`fixtures/datasets/evaluation/yolo_dataset/` remains untouched).
   - **Strict Validation Preservation:** All 27 images from the existing validation split remain strictly in validation (**0 original validation images leaked into training**).
   - **Training Set Expanded by +46.6%:** Training plate instances increased from **103 to 151**, providing the critical sample density required to train a dedicated plate detector.
5. **Why PASS WITH LIMITATIONS:**
   - 8 tasks remain unannotated (Tasks 116, 127, and Tasks 195–200).
   - Dedicated detector training can proceed on the 192 validated images, but the final 8 tasks should be completed to finalize the 200-task pilot benchmark.

---

## 2. Live Project 2 Verification Results

Verification was performed through read-only Django ORM serialization and SQLite queries against `netrava_label_studio`:

| Metric | Verified Value | Evidence / Method |
| :--- | :---: | :--- |
| **Project ID** | `2` | `SELECT id FROM project WHERE id = 2` |
| **Project Title** | `NETRAVA — Vehicle & Number Plate Annotation Pilot` | Verified in database |
| **Label Config SHA-256** | `16e42896c651796bb8e1cd4b0cab6861fec1809679e68c896af92696bf89da2c` | Verified unchanged |
| **Total Task Count** | 200 tasks (IDs 1 to 200) | Exact contiguous range 1–200 |
| **Completed Tasks** | **192 tasks (96.0%)** | `SELECT count(distinct task_id) FROM task_completion` |
| **Uncompleted Tasks** | **8 tasks (4.0%)** | Task IDs `116`, `127`, `195`, `196`, `197`, `198`, `199`, `200` |
| **Cancelled Submissions** | 0 | `was_cancelled == 0` for all completions |
| **Total Human Vehicle Boxes** | **363 boxes** | Rectangle labels verified (`vehicle`) |
| **Total Human Plate Boxes** | **192 boxes** | Rectangle labels verified (`license_plate`) |
| **Tasks with Both Vehicle & Plate** | **170 tasks** | 22 tasks have vehicles without visible plates |
| **Tasks with Explicit Relations** | 0 tasks | Historical annotations used Interface v1/v2 without `<Relation>` |

---

## 3. Review of Remaining Tasks

### A. Skipped Tasks from Diversity Batch (Tasks 116 & 127)

| Task ID | Image Filename | Staged AI Predictions | Human Completion Status | Root Cause / Reason for Skipping |
| :---: | :---: | :---: | :---: | :--- |
| **116** | `DIVERSITY_116.jpg` | 0 veh, 0 plt | **Unannotated** | Model proposed 0 boxes; annotator skipped without manual box drawing. Scene contains extreme background clutter. |
| **127** | `DIVERSITY_127.jpg` | 1 veh (`x=0, y=0.4, w=100, h=97.1`), 0 plt | **Unannotated** | Huge full-frame vehicle proposal with 0 plate proposed; skipped by annotator due to ambiguous boundary or crop artifacts. |

*Action Required:* Keep Tasks 116 and 127 quarantined from training ground truth until an annotator manually draws boundaries or flags them as negative samples.

### B. Staged Batch Tasks 191–200 Status

| Task ID | Image Filename | Completed? | Verified Human Annotations | Notes |
| :---: | :---: | :---: | :---: | :--- |
| **191** | `C167.png` | **YES** | 2 vehicles, 1 license plate | Completed today (lead time: 593s) |
| **192** | `C168.png` | **YES** | 1 vehicle, 1 license plate | Completed today (lead time: 167s) |
| **193** | `C169.png` | **YES** | 1 vehicle, 1 license plate | Completed today |
| **194** | `C171.png` | **YES** | 4 vehicles, 1 license plate | Completed today (multi-vehicle scene) |
| **195** | `C173.png` | **NO** | 0 (AI proposed 1 vehicle) | Awaiting human review |
| **196** | `C174.png` | **NO** | 0 (AI proposed 1 vehicle) | Awaiting human review |
| **197** | `C176.png` | **NO** | 0 (AI proposed 2 veh, 1 plt) | Awaiting human review |
| **198** | `C177.png` | **NO** | 0 (AI proposed 0 boxes) | Awaiting human review |
| **199** | `C178.png` | **NO** | 0 (AI proposed 3 veh, 1 plt) | Awaiting human review |
| **200** | `C179.png` | **NO** | 0 (AI proposed 4 veh, 1 plt) | Awaiting human review |

### Concise Human Review Checklist for the Remaining 8 Tasks:
To reach 100% completion in Label Studio Project 2:
1. Log in to Label Studio (`http://localhost:8080`) &rarr; **Project 2**.
2. Filter queue to Task IDs: **`116`**, **`127`**, **`195`**, **`196`**, **`197`**, **`198`**, **`199`**, **`200`**.
3. For each task:
   - Verify/adjust vehicle bounding boxes to enclose full chassis.
   - Draw tight `license_plate` box if a registration plate is visible.
   - If plate is illegible or occluded, leave plate unboxed or tag `ILLEGIBLE`.
   - Click **Submit** to finalize the annotation.

---

## 4. Export Artifacts & Cryptographic Provenance

The export was written to a dedicated versioned directory, strictly preserving the historical Phase 5.15 files:

- **Target Directory:** [fixtures/datasets/evaluation/exports/phase_2c_b/](file:///d:/web/project/gujcamera/fixtures/datasets/evaluation/exports/phase_2c_b/)

| Export Artifact | File Size | Description | SHA-256 Digest |
| :--- | :---: | :--- | :--- |
| `label_studio_export_phase_2c_b_raw.json` | 71.4 MB | Full Label Studio export containing all 200 project tasks with complete task data, embedded images, annotations, and prediction entries. | `d0f622e039f9bba6898d9ee883e470878e3c1554fa82cfaea56545b7ee293ca9` |
| `label_studio_export_phase_2c_b_clean.json` | 1.04 MB | Lightweight export of the 192 human-annotated tasks with base64 URIs replaced by clean relative image paths (`images/filename.png`). | `3c87f2ff0d603a11815b3c3c1cbcc8ff997063da5394ef3425ea3b11c6d3df3e` |
| `image_task_manifest.csv` | 10.3 KB | CSV ledger mapping task ID, image filename, sample ID, completion status, and box counts for every task. | `c68fbbf71212fb94715ecda06cf112ff7696c21e646274fe0ad70d5dd6898dae` |
| `manifest_rows.json` | 33.5 KB | Structured JSON representation of the task-to-image manifest. | `0ca04b9015c92c572e947d4e5f73d42c3d59e382d6199a4c845b41cf43c6838a` |
| `export_metadata.json` | 1.2 KB | Metadata recording timestamp, source project ID (2), task counts, box aggregates, and checksums. | Verified on disk |

---

## 5. Annotation Validation & Conversion

All 192 clean tasks were parsed and validated through [scratch/convert_and_validate_phase_2c_b.py](file:///d:/web/project/gujcamera/scratch/convert_and_validate_phase_2c_b.py):

| Quality Gate | Checked Criteria | Result | Notes |
| :--- | :--- | :---: | :--- |
| **Image Existence** | `os.path.isfile("images/" + filename)` | **192 / 192 PASS** | All 192 source images resolve and decode properly. |
| **Zero-Area Boxes** | Width &le; 0 or Height &le; 0 | **0 instances (PASS)** | Zero degenerate or zero-area boxes found. |
| **Coordinate Ranges** | $x, y \ge 0.0$ and $x+w \le 100.0, y+h \le 100.0$ | **PASS** | 5 boxes with floating-point overruns safely clamped within `[0.0, 1.0]`. |
| **Class Label Mappings** | `rectanglelabels` mapped to `{0: vehicle, 1: license_plate}` | **100% PASS** | Zero unknown or confused class labels. |
| **Duplicate Regions** | Identical boxes within the same task | **0 instances (PASS)** | Zero duplicate bounding boxes detected. |
| **Target Class Isolation** | License plates mapped strictly to class `1` | **PASS** | License plate targets are isolated for plate-detector training. |
| **Rejected / Ambiguous** | Bounding boxes failing validation | **0 (PASS)** | Recorded in `rejected_ambiguous_manifest.json`. |

---

## 6. Leakage-Safe Dataset Partitions

A new candidate dataset was materialized in [fixtures/datasets/evaluation/yolo_dataset_phase_2c_b/](file:///d:/web/project/gujcamera/fixtures/datasets/evaluation/yolo_dataset_phase_2c_b/):

### Partitioning Rules Implemented:
1. **Preserve Existing Validation Set (Mandatory Rule 14):**
   - All **27 validation images** from `fixtures/datasets/evaluation/yolo_dataset/val/images/` were placed strictly in the candidate validation split.
   - **Zero existing validation images were placed into training.**
2. **Preserve Existing Training Set:**
   - All **105 training images** from `fixtures/datasets/evaluation/yolo_dataset/train/images/` remained in the training split.
3. **Deterministic Partition of Newly Available Images (60 images):**
   - The 60 newly verified images were sorted deterministically by task ID and split with `random_seed=42`:
     - **48 images (80%)** assigned to training.
     - **12 images (20%)** assigned to validation.

### Candidate vs. Frozen Dataset Comparison:

```
+---------------------------------------------------------------------------------------------------------+
|                                  NETRAVA DATASET PARTITION COMPARISON                                   |
+------------------------------+---------------------------+---------------------------+------------------+
| Metric Category              | Frozen Dataset (Ph 5.15)  | Candidate Dataset (Ph 2C) | Delta / Gain     |
+------------------------------+---------------------------+---------------------------+------------------+
| TOTAL DATASET:               |                           |                           |                  |
|   • Human-Annotated Images   | 132 images                | 192 images                | +60 (+45.5%)     |
|   • Vehicle Bounding Boxes   | 220 boxes                 | 363 boxes                 | +143 (+65.0%)    |
|   • Plate Bounding Boxes     | 126 boxes                 | 192 boxes                 | +66 (+52.4%)     |
+------------------------------+---------------------------+---------------------------+------------------+
| TRAINING PARTITION:          |                           |                           |                  |
|   • Training Images          | 105 images                | 153 images                | +48 (+45.7%)     |
|   • Training Vehicle Boxes   | 186 boxes                 | 286 boxes                 | +100 (+53.8%)    |
|   • Training Plate Boxes     | 103 boxes                 | 151 boxes                 | +48 (+46.6%)     |
+------------------------------+---------------------------+---------------------------+------------------+
| VALIDATION PARTITION:        |                           |                           |                  |
|   • Validation Images        | 27 images                 | 39 images                 | +12 (+44.4%)     |
|   • Validation Vehicle Boxes | 34 boxes                  | 77 boxes                  | +43 (+126.5%)    |
|   • Validation Plate Boxes   | 23 boxes                  | 41 boxes                  | +18 (+78.3%)     |
|   • Original Val Preserved?  | YES (27/27)               | YES (27/27 preserved!)    | 100% Compliant   |
|   • Cross-Partition Overlap? | 0 images (Disjoint)       | 0 images (Disjoint)       | Zero Leakage     |
+------------------------------+---------------------------+---------------------------+------------------+
```

---

## 7. Automated Test Execution Results

All focused tests were executed against Python 3.14 via `pytest`:

```powershell
python -m pytest "ai-worker/tests/test_phase_2c_b_export_and_dataset.py" "ai-worker/tests/test_dataset_readiness_audit.py" -v
```

### Execution Log:
```text
============================= test session starts =============================
platform win32 -- Python 3.14.6, pytest-9.1.1, pluggy-1.6.0
rootdir: D:\web project\gujcamera\ai-worker
configfile: pytest.ini
collected 20 items

ai-worker\tests\test_phase_2c_b_export_and_dataset.py::test_phase_2c_b_export_artifacts_exist PASSED [  5%]
ai-worker\tests\test_phase_2c_b_export_and_dataset.py::test_historical_export_compatibility_preserved PASSED [ 10%]
ai-worker\tests\test_phase_2c_b_export_and_dataset.py::test_frozen_dataset_remains_untouched PASSED [ 15%]
ai-worker\tests\test_phase_2c_b_export_and_dataset.py::test_candidate_yolo_dataset_structure_and_yaml PASSED [ 20%]
ai-worker\tests\test_phase_2c_b_export_and_dataset.py::test_candidate_yolo_dataset_zero_leakage PASSED [ 25%]
ai-worker\tests\test_phase_2c_b_export_and_dataset.py::test_yolo_label_coordinate_bounds_and_classes PASSED [ 30%]
ai-worker\tests\test_dataset_readiness_audit.py::TestLabelStudioExportFidelity::test_raw_and_clean_exports_exist PASSED [ 35%]
ai-worker\tests\test_dataset_readiness_audit.py::TestLabelStudioExportFidelity::test_exactly_132_annotated_tasks_exported PASSED [ 40%]
ai-worker\tests\test_dataset_readiness_audit.py::TestLabelStudioExportFidelity::test_unannotated_tasks_are_not_exported PASSED [ 45%]
ai-worker\tests\test_dataset_readiness_audit.py::TestCoordinateAndClassMapping::test_class_map_contract PASSED [ 50%]
ai-worker\tests\test_dataset_readiness_audit.py::TestCoordinateAndClassMapping::test_coordinate_conversion_center_and_scale PASSED [ 55%]
ai-worker\tests\test_dataset_readiness_audit.py::TestCoordinateAndClassMapping::test_coordinate_clamping PASSED [ 60%]
ai-worker\tests\test_dataset_readiness_audit.py::TestYoloDatasetSplitAndIntegrity::test_directories_exist PASSED [ 65%]
ai-worker\tests\test_dataset_readiness_audit.py::TestYoloDatasetSplitAndIntegrity::test_image_label_exact_correspondence PASSED [ 70%]
ai-worker\tests\test_dataset_readiness_audit.py::TestYoloDatasetSplitAndIntegrity::test_zero_leakage_between_train_and_val PASSED [ 75%]
ai-worker\tests\test_dataset_readiness_audit.py::TestYoloDatasetSplitAndIntegrity::test_total_image_count_matches_132 PASSED [ 80%]
ai-worker\tests\test_dataset_readiness_audit.py::TestYoloDatasetSplitAndIntegrity::test_yolo_labels_have_valid_classes_and_ranges PASSED [ 85%]
ai-worker\tests\test_dataset_readiness_audit.py::TestYoloDatasetSplitAndIntegrity::test_yaml_config_exists PASSED [ 90%]
ai-worker\tests\test_dataset_readiness_audit.py::TestOCRDatasetSeparation::test_ocr_manifest_and_crops_exist PASSED [ 95%]
ai-worker\tests\test_dataset_readiness_audit.py::TestOCRDatasetSeparation::test_ocr_crops_count_matches_manifest PASSED [100%]

============================= 20 passed in 0.30s ==============================
```

---

## 8. Safety & Compliance Checklist

- [x] **Project 2 tasks unmodified:** Zero tasks created, deleted, or updated in Label Studio Project 2.
- [x] **Labeling config unmodified:** Project 2 configuration SHA-256 verified identical before and after export.
- [x] **Human annotations unmodified:** Existing annotations in Project 2 were read strictly via Django ORM serialization.
- [x] **Frozen datasets preserved:** `fixtures/datasets/evaluation/yolo_dataset/` and `label_studio_export_phase_5_15_clean.json` remained 100% unaltered.
- [x] **No model training occurred:** Zero neural training or fine-tuning executed during Phase 2C-B.
- [x] **Zero AI predictions marked as ground truth:** Unannotated tasks (8 tasks) were strictly excluded from training labels.
- [x] **No original validation images leaked:** 100% of the 27 historical validation images were preserved in validation and 0 in training.

---

## 9. Is Detector Training Now Justified?

**YES, with clear experimental guardrails.**

### Technical Rationale:
1. **Critical Mass Achieved:** Training plate instances have increased from **103 to 151 (+46.6%)**, and validation plate instances have increased from **23 to 41 (+78.3%)**.
2. **Separating License Plate as Dedicated Class:** The candidate dataset provides 151 clean, tightly bounded plate instances and 286 vehicle bodies with strictly normalized coordinates.
3. **Addressing the 13% Heuristic Bottleneck:** Because the current production plate localizer is capped at 13.04% recall, fine-tuning YOLOv8n on this 151-instance candidate dataset is fully justified to establish a dedicated, neural plate localization head.

---

## 10. Exactly One Recommended Next Implementation Action

### **Phase 2C-C: Controlled Fine-Tuning and Calibration of Dedicated YOLOv8n Plate Detector**

### Plan:
1. Conduct an isolated transfer-learning experiment fine-tuning `yolov8n.pt` on `fixtures/datasets/evaluation/yolo_dataset_phase_2c_b/`.
2. Apply learning rate warmup, box loss weighting (`box=7.5, cls=1.0`), and train for 20 epochs with patience=10.
3. Benchmark against the heuristic localizer baseline (13.04% recall, 16.67% precision) on the held-out validation split.
4. Quarantining output weights in `ai-worker/experiments/phase_2c_c/` before any production promotion consideration.
