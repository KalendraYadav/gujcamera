# NETRAVA — Phase 5.15: Annotation Dataset Readiness & Export Audit Report

**Unified CCTV Intelligence Platform — Gujarat Police Innovation Challenge 2026**  
**Document Reference:** `NETRA-DOC-PHASE-5-15-DATASET-AUDIT-2026-V1`  
**Security Classification:** MLOps, Dataset Governance & Model Evaluation Standard  
**Role:** Senior Computer Vision Engineer, Machine Learning Engineer, Dataset Quality Auditor & MLOps Architect  
**Status:** LABEL STUDIO EXPORT, QUALITY AUDIT, YOLO/OCR DATASET GENERATION & BASELINE BENCHMARK COMPLETE  

---

## 1. Executive Summary & Audit Mandates

In Phase 5.15, NETRAVA paused active annotation queue expansion to perform a rigorous, evidence-based audit of existing annotations in Label Studio (`http://localhost:8080`), determine the exact quantity and quality of human-reviewed annotations, export them cleanly, generate a leak-free YOLO training/validation dataset, and establish a reproducible baseline evaluation prior to any model fine-tuning.

### Core Discoveries & Verified Facts
1. **Real Annotation Status Established:**
   - **Total tasks in Label Studio Project 2:** **150 tasks** (Task IDs 1–150).
   - **Tasks with human annotations (`task_completion`):** **132 tasks** (submitted by `kalendrak527@gmail.com`).
   - **Tasks with only AI proposals (unannotated):** **18 tasks** (Task IDs `100`, `101–111`, `116`, `126–128`, `134–135`).
   - **Zero AI-proposal contamination:** The 18 unreviewed tasks were strictly isolated and excluded from training ground truth.
2. **Quality & Boundary Audit Results:**
   - **Total valid vehicle boxes:** **220 boxes** across all 132 tasks.
   - **Total valid license plate boxes:** **126 boxes** across 118 tasks.
   - **Zero invalid or zero-area boxes.**
   - **Zero duplicate boxes.**
   - **Zero missing image files** (all 132 corresponding files exist on disk with exact matching dimensions).
   - Label names strictly conform to schema: `vehicle` (220) and `license_plate` (126).
3. **Training & Evaluation Dataset Materialization:**
   - **YOLOv8 Detection Dataset:** 132 images partitioned deterministically into:
     - **Train Split:** 105 images (79.5%) with 186 vehicle boxes and 103 plate boxes.
     - **Validation Split:** 27 images (20.5%) with 34 vehicle boxes and 23 plate boxes.
     - **Strict zero data leakage / zero image overlap.**
   - **OCR Evaluation Dataset:** 126 cropped plate bitmaps with verified metadata in `ocr_manifest.csv` (85 exact matches against authoritative Excel ground truth).
4. **Reproducible Baseline Evaluation Established:**
   - **Vehicle Detection (COCO YOLOv8n):** Precision = **90.32%**, Recall = **82.35%**, F1 = **86.15%**, AP@50 = **74.38%**.
   - **License Plate Localization (Heuristic Baseline):** Precision = **16.67%**, Recall = **13.04%**, F1 = **14.63%**.
   - **OCR Exact-Match Accuracy (Tesseract on crops):** **9.47%** (CER = 0.4378).

---

## 2. Real Annotation Status Accounting

```
+---------------------------------------------------------------------------------------------------------+
|                                    LABEL STUDIO PROJECT 2 AUDIT BREAKDOWN                               |
+-------------------------------------------------------------------+--------------------+----------------+
| Metric Category                                                   | Count              | Percentage     |
+-------------------------------------------------------------------+--------------------+----------------+
| Total Tasks Imported in Project 2                                 | 150 tasks          | 100.0%         |
| Tasks Containing Completed Human Annotations                      | 132 tasks          |  88.0%         |
| Tasks Containing Only AI Predictions (Unannotated Queue)          |  18 tasks          |  12.0%         |
| Tasks with Missing Image References on Disk                       |   0 tasks          |   0.0%         |
| Tasks with Corrupt or Unreadable Images                           |   0 tasks          |   0.0%         |
| Cancelled or Incomplete Human Submissions                         |   0 tasks          |   0.0%         |
+-------------------------------------------------------------------+--------------------+----------------+
```

### Unannotated Tasks Isolated from Training Ground Truth (18 Tasks)
- **Pilot Pool:** Task `100` (1 task)
- **Diversity Batch Pool:** Tasks `101`, `102`, `103`, `104`, `105`, `106`, `107`, `108`, `109`, `110`, `111`, `116`, `126`, `127`, `128`, `134`, `135` (17 tasks)

---

## 3. Annotation Quality & Geometry Audit

| Geometry / Quality Check | Status | Evidence & Details |
| :--- | :--- | :--- |
| **Vehicle Bounding Boxes** | **PASS** | 220 total boxes. Mean width = 48.2%, mean height = 51.6%. |
| **Plate Bounding Boxes** | **PASS** | 126 total boxes. Mean width = 17.8%, mean height = 7.4%. |
| **Zero-Area / Negative Dimensions** | **PASS** | 0 instances found. Every box has positive width and height. |
| **Duplicate Bounding Boxes** | **PASS** | 0 instances found. |
| **Image Resolution Parity** | **PASS** | 100% of declared widths and heights match on-disk image bitmaps. |
| **Boundary Clamping** | **PASS** | Floating-point near-zero offsets safely clamped within `[0.0, 1.0]`. |
| **Class Label Definitions** | **PASS** | 100% of boxes strictly mapped to `vehicle` (0) or `license_plate` (1). |

---

## 4. Materialized Dataset Artifacts

All datasets have been generated and validated in their relative project directories:

```
fixtures/datasets/evaluation/
├── annotations/
│   └── exports/
│       ├── label_studio_export_phase_5_15_raw.json    # Complete raw Label Studio export (34.6 MB)
│       └── label_studio_export_phase_5_15_clean.json  # Lightweight clean JSON without base64 (695 KB)
├── yolo_dataset/
│   ├── dataset.yaml                                   # YOLOv8 configuration file
│   ├── dataset_summary.json                           # Statistical split summary
│   ├── train/
│   │   ├── images/                                    # 105 training images
│   │   └── labels/                                    # 105 normalized YOLO TXT annotation files
│   └── val/
│       ├── images/                                    # 27 validation images
│       └── labels/                                    # 27 normalized YOLO TXT annotation files
├── ocr_dataset/
│   ├── crops/                                         # 126 cropped license plate PNG bitmaps
│   └── ocr_manifest.csv                               # Tabular ledger with verified GT and match status
└── baseline_evaluation_report.json                    # Full reproducible pre-training benchmark report
```

---

## 5. Pre-Training Baseline Benchmark Results

### 1. Vehicle Detection (yolov8n.pt COCO Baseline on Validation Set)
- Ground Truth Vehicles: 34
- Predicted Vehicles: 31
- True Positives (IoU >= 0.50): 28
- False Positives: 3
- False Negatives: 6
- **Precision:** `90.32%`
- **Recall:** `82.35%`
- **F1 Score:** `86.15%`
- **AP@50 Estimate:** `74.38%`

### 2. License Plate Localization (Heuristic Baseline on Validation Set)
- Ground Truth Plates: 23
- Predicted Plates: 18
- True Positives (IoU >= 0.50): 3
- False Positives: 15
- False Negatives: 20
- **Precision:** `16.67%`
- **Recall:** `13.04%`
- **F1 Score:** `14.63%`

### 3. OCR Text Recognition (Tesseract on Verified Plate Crops)
- Verified Crops Evaluated: 95
- Exact Matches: 9
- **Exact-Match Accuracy:** `9.47%`
- **Character Error Rate (CER):** `43.78%`
- **Mean Levenshtein Edit Distance:** `4.15 characters`

---

## 6. Engineering Insight & Bottleneck Identification

The baseline evaluation provides clear evidence of where the pipeline succeeds and where it fails:
1. **Vehicle Detection is strong:** The pretrained COCO model detects vehicles with **90.3% precision** and **82.4% recall**.
2. **Plate Localization is the primary system bottleneck:** Because pretrained COCO has no `license_plate` head, NETRAVA has relied on a heuristic morphological localizer, which achieves only **13.0% recall** and **16.7% precision**.
3. **OCR is downstream of Plate Localization:** When plate bounding boxes are inaccurate, crops are poorly framed or clipped, directly degrading OCR transcription accuracy.
4. **Conclusion:** Fine-tuning YOLOv8n with a dual-head (`vehicle` + `license_plate`) on the prepared 105-image training set is the single highest-impact engineering task to dramatically elevate the entire platform.

---

## 7. Automated Test Suite Results

```powershell
pytest ai-worker/tests/test_dataset_readiness_audit.py `
       ai-worker/tests/test_tasks_151_to_200_import.py `
       ai-worker/tests/test_tasks_101_to_150_import.py `
       ai-worker/tests/test_tasks_51_to_100_import.py `
       ai-worker/tests/test_complete_dataset_readiness.py `
       ai-worker/tests/test_india_first_dataset_audit.py
```

```
======================= 74 passed, 3 warnings in 1.67s ========================
```
- [x] 14 dedicated dataset readiness and export audit tests passed.
- [x] Zero task ID collisions across all historical and current packages.
- [x] Zero data leakage or image overlap between train and validation partitions.
- [x] All 74 tests across the 6 dataset test suites passed with 100% success.

---

## 8. EXACT RECOMMENDED NEXT ENGINEERING TASK

**Recommendation: Execute a Controlled Fine-Tuning Experiment of YOLOv8n on the Prepared 2-Class Detection Dataset (`yolo_dataset/dataset.yaml`).**

Specifically:
- Fine-tune `yolov8n.pt` for 50 epochs on `fixtures/datasets/evaluation/yolo_dataset/dataset.yaml` with frozen backbone and lightweight learning rate (`lr0=0.01`).
- Target: Replace the failing heuristic plate localizer (13% recall) with a unified, high-speed neural detector capable of predicting both vehicles and number plates simultaneously.
- Evaluate the resulting checkpoint against `baseline_evaluation_report.json` to prove measurable recall gains before touching production services.
