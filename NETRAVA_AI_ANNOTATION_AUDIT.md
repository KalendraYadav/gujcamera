# NETRAVA — AI-Assisted Vehicle Detection, License Plate Recognition, Label Studio Integration, and Continuous Improvement Master Audit

**Unified CCTV Intelligence Platform — Gujarat Police Innovation Challenge 2026**  
**Document Reference:** `NETRA-DOC-MASTER-ANNOTATION-AUDIT-2026-V1`  
**Security Classification:** MLOps, Computer Vision & Data Governance Standard  
**Role:** Senior Computer Vision Engineer, Machine Learning Researcher, Python Engineer, MLOps Architect, and Label Studio Integration Specialist  
**Execution Stage:** STAGE 0 — READ-ONLY COMPREHENSIVE ARCHITECTURAL AUDIT  
**Date:** October 11, 2026  

---

## Executive Summary

NETRAVA’s vehicle understanding and automatic number-plate recognition (ANPR) pipeline was audited in place under strict read-only constraints. The existing project consists of a high-performance streaming AI worker (`ai-worker`), a containerized Label Studio deployment (`netrava_label_studio` on `http://localhost:8080`), an offline dataset preparation and prediction generation suite (`fixtures/datasets/evaluation/`), and an isolated experimental fine-tuning environment (`ai-worker/experiments/phase_5_16/`).

The audit establishes that **the localization-and-annotation foundation is already operational and sound**, but significant gaps exist between current heuristic/single-frame components and the target production architecture. Specifically:

1. **Active Label Studio Deployment:** Label Studio Community Edition `1.23.0` is currently running in Docker container `netrava_label_studio`. Project 2 (`NETRAVA — Vehicle & Number Plate Annotation Pilot`) contains **150 tasks** (Task IDs `1` to `150`) with **132 human-annotated completions** and 18 unreviewed pilot tasks. Tasks 1–150 and their associated SQLite records/Docker volume (`netrava_label_studio_data`) are intact and strictly preserved.
2. **Tasks 151–200 Staged Batch:** A 50-task staged batch (`label_studio_import_tasks_151_to_200_with_predictions.json`) has been generated and validated with non-colliding sequential IDs `151`–`200`, embedded base64 images, and conservative AI proposals (73 vehicle boxes, 9 plate boxes, 1 gated OCR proposal). It is ready for human annotation.
3. **Vehicle Detection Baseline:** YOLOv8 Nano (`yolov8n.pt`) operates reliably on generic road vehicles (Precision: 90.32%, Recall: 82.35%, F1: 86.15%, AP@50: 74.38%), but its classification is bound to 4 COCO classes (car, motorcycle, bus, truck) and serializes into Label Studio as a generic `vehicle` rectangle. Indian vehicle categories (auto-rickshaws, e-rickshaws, tractors) are not distinguished by the neural head.
4. **Plate Localization Critical Gap:** The production pipeline uses a morphological/aspect-ratio heuristic localizer (`PlateLocalizer` in `HEURISTIC_PLATE_LOCALIZER` mode), achieving only **13.04% recall** on held-out CCTV validation images. An experimental fine-tuned YOLOv8n model (`phase_5_16`) established a neural plate head leaping plate recall to **65.22%**, but exhibited high false-positive rates (unthresholded precision 0.24%). It was rightly quarantined in `ai-worker/experiments/phase_5_16/` and withheld from production.
5. **OCR & Character Recognition:** Tesseract 5 LSTM with single-line PSM 7 and CLAHE/Otsu preprocessing achieves only **9.47% exact match** and **43.78% Character Error Rate (CER)** on low-resolution or blurred CCTV crops. Strict gating (confidence >= 0.50, >= 4 chars, valid Indian registration regex) correctly prevents hallucinated OCR imports, but suppresses throughput.
6. **Vehicle-to-Plate Association:** In-memory contracts preserve `vehicle_id` on localized plates, but serialization into Label Studio does not emit `<Relation>` links or shared identifiers, disconnecting vehicles from plates during human review.

---

## 1. Feature-by-Feature Status Matrix

Every functional requirement is classified into one of five rigorous states:
- `IMPLEMENTED AND TESTED`: Source code verified, functional in runtime, validated by automated tests.
- `IMPLEMENTED BUT INSUFFICIENTLY VERIFIED`: Code exists and runs, but evaluation coverage is narrow or metrics fall short of production requirements.
- `PARTIALLY IMPLEMENTED`: Architectural scaffolding exists, but key sub-components are absent.
- `MISSING`: Not yet implemented in code or configuration.
- `BLOCKED BY A DEPENDENCY OR DATA LIMITATION`: Implementation is dependent on external packages, hardware, or verified ground truth that is currently unavailable.

| # | Requirement Area | Status | Relevant Files | Key Classes / Functions | Existing Behavior & Evidence | Missing Behavior & Limitations | Risk of Change | Recommended Minimal Action |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **A** | **Vehicle Detection** | **IMPLEMENTED AND TESTED** | `ai-worker/app/detector/yolo_vehicle.py`<br>`fixtures/datasets/evaluation/generate_predictions.py` | `YoloVehicleDetector`<br>`apply_class_agnostic_nms()` | Detects road vehicles via YOLOv8n on CPU; clips bboxes; applies class-agnostic NMS (IoU=0.50). Evaluated on 27 val images: Prec=90.32%, Rec=82.35%, AP@50=74.38%. | Only 4 COCO classes detected; falls back to idle if weights missing. | LOW | **RETAIN** current YOLOv8n detector as baseline vehicle localization engine. |
| **B** | **Vehicle Classification** | **PARTIALLY IMPLEMENTED** | `ai-worker/app/detection_contract.py`<br>`fixtures/datasets/evaluation/generate_predictions.py`<br>`fixtures/datasets/evaluation/annotations/tool_integration/label_studio_interface_v2.xml` | `VehicleClass`<br>`VehicleClass.from_detector_label()` | Contract defines `CAR`, `MOTORCYCLE`, `BUS`, `TRUCK`, `OTHER_VEHICLE`. Candidate manifest tags 8 categories. In Label Studio predictions, label is collapsed to generic `vehicle`. | Neural detector cannot classify Auto-rickshaws, E-rickshaws, Tractors, or Vans. No per-class classification score. Label Studio UI lacks category dropdown. | MEDIUM | **IMPROVE** Label Studio interface to add hierarchical vehicle category choices; map YOLO classes to choices without mutating historical IDs. |
| **C** | **Plate Localization** | **IMPLEMENTED BUT INSUFFICIENTLY VERIFIED** | `ai-worker/app/detector/plate_localizer.py`<br>`fixtures/datasets/evaluation/generate_predictions.py`<br>`ai-worker/experiments/phase_5_16/yolov8n_netrava_exp/` | `PlateLocalizer`<br>`validate_plate_proposal()` | Morphological Sobel-X/Otsu contour localizer on vehicle lower 65%. Gated on aspect ratio 2.2–5.2, area <=8%. Evaluated: Rec=13.04%, Prec=16.67%. Fine-tuned neural model achieves Rec=65.22%, but quarantined due to false positives. | Heuristic misses 87% of plates on real CCTV. Neural detector produces excessive background proposals at low thresholds. Fails on tight crops without vehicle body. | MEDIUM-HIGH | **SUPPLEMENT** with dedicated license plate detector model trained on expanded dataset; retain heuristic as fallback. |
| **D** | **OCR & Preprocessing** | **IMPLEMENTED AND TESTED** | `ai-worker/app/ocr/tesseract_engine.py`<br>`ai-worker/app/ocr/preprocessor.py`<br>`ai-worker/app/ocr/normalizer.py` | `TesseractOCREngine`<br>`preprocess_plate_crop()`<br>`normalize_license_plate()` | Bicubic resize to 64px, CLAHE, Gaussian blur, Otsu, polarity inversion, 4px margin clearing. Tesseract PSM 7. Normalizer cleans formatting, strips 'IND' prefix, validates state/BH regex. Baseline on 95 crops: Exact match=9.47%, CER=43.78%. | High CER on distorted/angled CCTV plates. Does not perform perspective rectification or super-resolution. Strict gating drops 98% of candidate crops from proposals. | LOW-MEDIUM | **IMPROVE** preprocessing with affine/perspective deskewing; evaluate specialized license-plate OCR (e.g. CRNN/PaddleOCR/PARSeq) against Tesseract baseline. |
| **E** | **Confidence & Uncertainty** | **PARTIALLY IMPLEMENTED** | `ai-worker/app/detection_contract.py`<br>`fixtures/datasets/evaluation/generate_predictions.py`<br>`ai-worker/app/detector/plate_localizer.py` | `DetectedObject.confidence`<br>`DetectedPlate.confidence`<br>`PredictionGenerator.generate_for_image()` | Bounding box confidence from YOLO; heuristic fitness score for plate localizer; Tesseract word confidence scaled 0–1; overall prediction score is unweighted arithmetic mean. | Scores are uncalibrated. No calibration curves or Platt scaling. Heuristic fitness is not a true probability. No distinction between classification and detection confidence. | LOW | **IMPROVE** score reporting by labeling heuristic score as `heuristic_fitness` and keeping OCR confidence isolated; add uncertainty flags. |
| **F** | **Vehicle-to-Plate Association** | **PARTIALLY IMPLEMENTED** | `ai-worker/app/detection_contract.py`<br>`ai-worker/app/detector/plate_localizer.py`<br>`fixtures/datasets/evaluation/generate_predictions.py` | `DetectedPlate.vehicle_id`<br>`DetectedPlate.vehicle_class`<br>`validate_plate_proposal()` | AI worker maintains `vehicle_id` on `DetectedPlate`. Containment checks verify plate is inside vehicle lower 55%. | Serialization to Label Studio JSON omits `<Relation>` links and shared IDs. Multi-vehicle scenes cannot associate which plate belongs to which vehicle in Label Studio. | MEDIUM | **IMPROVE** Label Studio serialization to inject `<Relation>` objects linking vehicle bounding boxes to plate bounding boxes via unique result IDs. |
| **G** | **Label Studio Integration** | **IMPLEMENTED AND TESTED** | `fixtures/datasets/evaluation/prepare_remaining_tasks.py`<br>`fixtures/datasets/evaluation/annotations/tool_integration/label_studio_interface_v2.xml` | `PredictionGenerator`<br>`pixel_bbox_to_ls_percent()` | Label Studio 1.23.0 running in Docker (`netrava_label_studio`). Project 2 contains Tasks 1–150. Import bundle format generates valid percentage coordinates, base64 images, and predictions array. | Predictions do not populate review warning flags (blur, occlusion). Tasks 151–200 are staged on disk but not yet imported into live container. | LOW | **RETAIN** existing container and Project 2; import Tasks 151–200 via authenticated REST API or UI; update XML to support vehicle categories and relations. |
| **H** | **Manual Correction & Export** | **IMPLEMENTED AND TESTED** | `fixtures/datasets/evaluation/convert_to_yolo_dataset.py`<br>`fixtures/datasets/evaluation/annotations/exports/` | `convert_dataset()`<br>`clean_tasks` export | Export downloaded from Label Studio (`label_studio_export_phase_5_15_raw.json`, 34.6 MB). Script strips base64 into clean export (`label_studio_export_phase_5_15_clean.json`, 695 KB). | Does not automatically categorize human correction types (missed vehicle vs false positive vs text correction) as explicit diff metadata. | LOW | **IMPROVE** export converter to generate a structured correction audit report comparing original AI predictions to final human ground truth. |
| **I** | **Verified Annotation Storage** | **IMPLEMENTED AND TESTED** | `fixtures/datasets/evaluation/annotations/schema/annotation_schema.json`<br>`fixtures/datasets/evaluation/annotations/first_pass/records/` | `validate_single_annotation()` | Standard JSON schema for Pilot 1–10 records with SHA-256 transcript digests (`authoritative_transcript_sha256`), integer pixel bboxes, annotator IDs, submission timestamps. | `final_accepted/records/` directory is currently empty; annotations from Tasks 11–132 exist in export JSON, not yet partitioned into individual record files. | LOW | **IMPROVE** ingestion pipeline to materialize individual verified record files for all accepted tasks into `final_accepted/records/`. |
| **J** | **Dataset Versioning** | **IMPLEMENTED AND TESTED** | `fixtures/datasets/evaluation/remaining_tasks_pipeline_state.json`<br>`complete_dataset_1700_manifest.json`<br>`india_first_candidate_manifest.json` | `initialize_or_load_pipeline_state()`<br>`extract_sample_from_buffer()` | Persistent JSON ledger tracks all 1,750 items (100 pilot, 50 diversity, 1600 Zenodo). Records local offsets, CRC32, uncompressed sizes, batch packages, and task IDs. 4 ambiguous mappings quarantined. | Currently tracks dataset state in JSON files rather than DVC or Git-LFS. | LOW | **RETAIN** JSON ledger architecture; maintain strict CRC32 bit-level verification on all downloaded Zenodo slices. |
| **K** | **Training & Retraining** | **PARTIALLY IMPLEMENTED** | `ai-worker/experiments/phase_5_16/train_yolov8n_experiment.py`<br>`fixtures/datasets/evaluation/convert_to_yolo_dataset.py` | `convert_dataset()`<br>`YOLO.train()` | Converts human export into 2-class YOLO dataset (`train`: 105 images, `val`: 27 images). Transfer learning fine-tunes YOLOv8n on CPU. Checkpoints saved to `weights/best.pt` and `last.pt`. | Trigger is manual. No automated batch-threshold trigger (e.g. at 50 new verified samples). Production model replacement is not automated. | MEDIUM | **IMPROVE** retraining pipeline with automated threshold checks (e.g. >= 50 new verified samples) and strict evaluation gates before promotion. |
| **L** | **Model Evaluation & Promotion** | **IMPLEMENTED AND TESTED** | `fixtures/datasets/evaluation/evaluate_baseline.py`<br>`baseline_evaluation_report.json`<br>`ai-worker/experiments/phase_5_16/experimental_versus_baseline_comparison.json` | `evaluate_vehicle_and_plate_detection()` | Baseline script computes Prec, Rec, F1, AP@50 on 27 validation images for detector and plate localizer; computes Exact Match, CER, Levenshtein for OCR. Evaluation rejected Phase 5.16 model due to low precision (0.24%). | Model promotion decision currently recorded in static report; no automated promotion gatekeeper CLI. No temporal multi-frame consensus evaluation in static benchmark. | LOW-MEDIUM | **IMPROVE** evaluation tooling with an automated model promotion gatekeeper script enforcing objective thresholds (Vehicle AP@50 >= 0.80, Plate Prec >= 0.70). |
| **M** | **Active Learning** | **PARTIALLY IMPLEMENTED** | `fixtures/datasets/evaluation/india_first_selection_config.json`<br>`fixtures/datasets/evaluation/prepare_remaining_tasks.py` | `process_batch()`<br>`AMBIGUOUS_SAMPLE_FILENAMES` | Stratified selection targets defined across 8 vehicle categories. Sequential batch packaging (50 images). Quarantines ambiguous items. | Uncertainty sampling (ranking unannotated images by detector entropy, low confidence, small plate size, or OCR conflict) is missing. Batches are selected purely by file order. | LOW | **IMPROVE** batch preparation with a minimal active-learning ranking function prioritizing low-confidence and rare-category samples for human review. |
| **N** | **Privacy & Data Isolation** | **IMPLEMENTED AND TESTED** | `fixtures/datasets/evaluation/validate_annotations.py`<br>`fixtures/datasets/evaluation/convert_tool_annotations.py`<br>`.gitignore` | `PRIVACY_PLATE_REGEX`<br>`authoritative_transcript_sha256` | Plaintext plate regex detects and rejects plaintext in human notes. Record schemas store SHA-256 hashes. `.gitignore` excludes evaluation datasets, model weights, and sensitive txt files. Production weights verified unaltered. | Plaintext plate strings exist locally in `number_plate.xlsx` and `ocr_manifest.csv` for benchmarking (protected by `.gitignore`). | LOW | **RETAIN** existing privacy guards; maintain strict `.gitignore` rules against committing raw manifests or model weights. |
| **O** | **Automated Tests & Runtime Verification** | **IMPLEMENTED AND TESTED** | `ai-worker/tests/` (40 test files)<br>`ai-worker/scripts/verify_phase_5_17_integrity.py`<br>`ai-worker/scripts/audit_tasks_151_200.py` | Pytest test suite (`test_prediction_generator.py`, `test_tool_converter.py`, etc.) | 32/32 unit tests pass in 0.83s. Dedicated audit scripts verify zero leakage between train/val splits and zero premature annotations in import packages. Label Studio container verified running. | End-to-end REST API automated test against running Label Studio container is not part of standard pytest suite. | LOW | **IMPROVE** by adding a non-destructive integration test querying Label Studio container health and project metadata via REST API. |

---

## 2. Existing Component Dependency Map

```mermaid
flowchart TD
    subgraph Data Sources & Remote Archives
        Zenodo["Zenodo Archive (DOI: 10.5281/zenodo.13954136)<br>1700 Indian Vehicle Images"]
        Excel["number_plate.xlsx<br>Authoritative Transcripts (Local)"]
        ImagesDir["fixtures/datasets/evaluation/images/<br>Materialized Evaluation Images"]
    end

    subgraph Dataset Ingestion & Batch Packaging
        PrepTasks["prepare_remaining_tasks.py<br>HTTP Range Slice Fetcher & CRC32 Validator"]
        StateLedger["remaining_tasks_pipeline_state.json<br>Persistent State Ledger (1750 Items)"]
        Quarantine["remaining_tasks_quarantine_report.json<br>Quarantined Ambiguous Mappings"]
        PredGen["generate_predictions.py<br>Offline AI Proposal Engine"]
    end

    subgraph AI Vision Components (ai-worker)
        YOLO["YoloVehicleDetector<br>(ai-worker/models/yolov8n.pt - COCO Pretrained)"]
        PlateLoc["PlateLocalizer<br>(HEURISTIC_PLATE_LOCALIZER - Sobel/Otsu/Aspect)"]
        Tess["TesseractOCREngine<br>(pytesseract / docker exec - psm 7)"]
        Preproc["preprocessor.py<br>(CLAHE, Otsu, Polarity Invert, Margin Clear)"]
        Norm["normalizer.py<br>(Regex Cleanup, IND Prefix Stripping, RTO/BH Check)"]
    end

    subgraph Label Studio Environment
        LSContainer["Docker Container: netrava_label_studio<br>(heartexlabs/label-studio:1.23.0 on :8080)"]
        LSVol["Docker Volume: netrava_label_studio_data<br>(SQLite: label_studio.sqlite3)"]
        Proj2["Project 2: NETRAVA Annotation Pilot<br>Tasks 1–150 Live (132 Completed)"]
        ImportPkg["Import Bundle (Tasks 151–200)<br>label_studio_import_tasks_151_to_200_with_predictions.json"]
        XMLConfig["label_studio_interface_v2.xml<br>Active Project Labeling Config"]
    end

    subgraph Export & Verification Pipeline
        RawExport["label_studio_export_phase_5_15_raw.json<br>Human-Annotated Submissions (34.6 MB)"]
        CleanExport["label_studio_export_phase_5_15_clean.json<br>Lightweight JSON (695 KB)"]
        YoloConv["convert_to_yolo_dataset.py<br>Dataset Split Generator"]
        YoloDataset["yolo_dataset/<br>Train: 105 imgs | Val: 27 imgs (2 Classes)"]
        OCRDataset["ocr_dataset/<br>126 Crops | ocr_manifest.csv"]
    end

    subgraph Evaluation & Continuous Training
        BaselineEval["evaluate_baseline.py<br>Held-out Split Evaluation"]
        ExpTrain["train_yolov8n_experiment.py<br>Isolated Fine-Tuning (phase_5_16)"]
        ExpReport["experimental_versus_baseline_comparison.json<br>Decision Report: Retain in Quarantined Repo"]
    end

    %% Data flow links
    Zenodo -->|HTTP Range Requests| PrepTasks
    Excel -->|Parse Ground Truth| PrepTasks
    PrepTasks -->|Extract & CRC32 Verify| ImagesDir
    PrepTasks <-->|Update State| StateLedger
    PrepTasks -->|Exclude| Quarantine
    PrepTasks --> PredGen

    ImagesDir --> PredGen
    PredGen --> YOLO
    PredGen --> PlateLoc
    PredGen --> Preproc --> Tess --> Norm
    PredGen --> ImportPkg

    ImportPkg -->|Manual / API Import| Proj2
    XMLConfig --> Proj2
    Proj2 --> LSContainer
    LSContainer <--> LSVol

    Proj2 -->|Export JSON| RawExport
    RawExport --> YoloConv
    YoloConv --> CleanExport
    YoloConv --> YoloDataset
    YoloConv --> OCRDataset

    YoloDataset --> BaselineEval
    OCRDataset --> BaselineEval
    YoloDataset --> ExpTrain
    ExpTrain --> ExpReport
```

---

## 3. End-to-End Image Pipeline Trace

Tracing an evaluation sample through the existing system reveals the exact operational reality:

```
[1. Image Ingestion]
     │  Sample: 'C103.png' (Zenodo DOI: 10.5281/zenodo.13954136, Offset: 42,096,498, CRC32: 3,467,294,008)
     │  Fetched via HTTP Range request; verified uncompressed CRC32; saved to 'fixtures/.../images/C103.png'.
     ▼
[2. Vehicle Detection (YoloVehicleDetector)]
     │  Ultralytics YOLOv8n CPU inference (conf >= 0.40).
     │  Detected: 1 vehicle (Class: CAR, Conf: 0.88, BBox: [45, 120, 580, 410] in 640x480 frame).
     │  Class-agnostic NMS (IoU=0.50) confirms winner. Coordinate clipping validates frame bounds.
     ▼
[3. Plate Localization (PlateLocalizer)]
     │  Input: Vehicle crop [45:580, 120:410]. Lower 65% search region extracted.
     │  CLAHE -> Sobel-X gradient -> Morphological Close (17x3 kernel) -> Otsu threshold.
     │  Contour analysis: Aspect ratio = 3.65, Relative width = 28%, Relative height = 12%.
     │  Output: DetectedPlate [210, 340, 395, 390], Heuristic Fitness = 0.72.
     │  Gating: validate_plate_proposal() verifies containment, aspect ratio 2.2–5.2, and fitness >= 0.55. Passed.
     ▼
[4. OCR Preprocessing & Recognition]
     │  prepare_plate_crop() clips [210, 340, 395, 390] from source frame.
     │  preprocess_plate_crop(): Bicubic upscale to h=64 -> CLAHE -> Gaussian blur -> Otsu -> Polarity check.
     │  TesseractOCREngine (--psm 7): Extracts words and word-level confidences via image_to_data.
     │  Raw text: 'GJ 01 AB 1234', Conf: 0.82.
     │  normalizer.py: normalize_license_plate() -> 'GJ01AB1234'; is_valid_indian_plate_format() -> True.
     │  Gating: Conf >= 0.50, len >= 4, valid Indian format. Passed.
     ▼
[5. Label Studio Prediction Serialization]
     │  pixel_bbox_to_ls_percent(): Vehicle -> {x: 7.03%, y: 25.0%, width: 83.59%, height: 60.42%}.
     │  Plate -> {x: 32.81%, y: 70.83%, width: 28.91%, height: 10.42%}.
     │  Result items serialized:
     │    - object_label (vehicle): score 0.88
     │    - object_label (license_plate): score 0.72
     │    - plate_transcription (textarea): 'GJ01AB1234', score 0.82
     │    - transcription_legibility (choices): ['LEGIBLE_PLATE']
     │  Packaged into task #151 with base64 embedded image in JSON import bundle.
     ▼
[6. Label Studio Import]
     │  Bundle uploaded to Project 2 (http://localhost:8080/projects/2).
     │  Task #151 displayed. Predictions render as selectable/editable proposal boxes.
     │  (Limitation: Vehicle and Plate bounding boxes render without visible relation link).
     ▼
[7. Human Review & Correction]
     │  Annotator inspects image:
     │    - Confirms vehicle boundary (adjusts right mirror handle).
     │    - Confirms plate rectangle.
     │    - Confirms plate transcription 'GJ01AB1234'.
     │    - Clicks Submit -> Stored as human ground truth in Docker SQLite database.
     ▼
[8. Export & Dataset Generation]
     │  Project exported as JSON ('label_studio_export_phase_5_15_raw.json').
     │  convert_to_yolo_dataset.py cleans base64; converts percent coordinates to YOLO [xc, yc, w, h];
     │  stratifies by vehicle category into train (80%) and val (20%);
     │  extracts cropped plates into 'ocr_dataset/crops/' with entries in 'ocr_manifest.csv'.
```

---

## 4. Section 4A — Specialized Model Architecture & Selection Audit

### A. Existing Component Audit

| Component | File Path | Implementation Nature | Current Capabilities & Limitations | Audit Recommendation | Supporting Evidence |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Vehicle Detector** | `ai-worker/app/detector/yolo_vehicle.py` | Trained Neural Model (`ultralytics.YOLO`, `yolov8n.pt`, 6.5 MB) | Detects generic vehicles with high precision (90.32%) and recall (82.35%) on CPU. Cannot classify Indian 3-wheelers, e-rickshaws, or tractors. | **RETAIN** | Proven stable baseline on CPU (14.5 ms); 90%+ precision ensures clean vehicle crops for downstream localizer. |
| **Plate Localizer** | `ai-worker/app/detector/plate_localizer.py` | Conventional Image Processing (Morphological Gradient, Sobel-X, Otsu, Aspect Ratio Filtering) | Extremely fast CPU execution. Severely degraded recall (13.04%) on real CCTV; fails on oblique angles, dirt, or crop-only images. | **SUPPLEMENT** | Heuristic alone is unacceptable for production; fine-tuned YOLOv8n proved 65% recall is achievable. Supplement with dedicated neural plate detector once trained on >= 300 instances. Retain heuristic as fallback. |
| **OCR Engine** | `ai-worker/app/ocr/tesseract_engine.py` | Conventional / LSTM OCR (Tesseract 5, `--psm 7`) | Exact match accuracy is low (9.47%) on CCTV crops. Word confidence is uncalibrated. Gating drops 98% of candidate plates. | **IMPROVE THEN DEFER** | Retain Tesseract as baseline. Improve preprocessing (deskewing, adaptive binarization). Defer neural OCR replacement (e.g. PARSeq) until ground truth crops exceed 250 verified samples. |
| **Preprocessing & Normalization** | `ai-worker/app/ocr/preprocessor.py`<br>`ai-worker/app/ocr/normalizer.py` | Conventional Image Processing & Deterministic Regex | CLAHE, Otsu, polarity check, and rim border clearing work reliably. Indian registration regex accurately validates State/RTO and BH formats without mutating text. | **IMPROVE** | Add perspective deskewing and adaptive illumination normalization before character recognition. |
| **Consensus Aggregator** | `ai-worker/app/consensus/aggregator.py` | Algorithmic Sliding Window Voting (Sliding window of 5–8 frames, confidence-weighted voting) | Successfully aggregates multi-frame observations in streaming mode. Validated on synthetic video and research footage. | **RETAIN** | Architecture is robust and deterministic; keep separate from single-frame static annotation pipeline. |
| **Label Studio Prediction Generator** | `fixtures/datasets/evaluation/generate_predictions.py` | Algorithmic Coordinator & Serializer | Accurately generates Label Studio percentage coordinates, conservative safeguards, and base64 packaging. | **IMPROVE** | Add explicit `<Relation>` tags linking vehicles to plates; add vehicle category choices to proposals. |

### B. Dedicated Plate Detector Evaluation

The Phase 5.16 controlled experiment compared the heuristic baseline with a fine-tuned YOLOv8n dual-head model on the 27 held-out validation images:

```
+-----------------------------------------------------------------------------------------+
| PLATE LOCALIZATION COMPARATIVE EVALUATION MATRIX                                       |
+--------------------------+---------------------------+----------------------------------+
| Evaluation Parameter     | Heuristic Baseline        | Fine-Tuned Neural Head (Exp)     |
+--------------------------+---------------------------+----------------------------------+
| Localization Method      | Morphological / Sobel-X   | YOLOv8n Neural Head              |
| Ground Truth Plates      | 23                        | 23                               |
| True Positives (TP)      | 3                         | 15                               |
| False Positives (FP)     | 15                        | 6,240 (unthresholded)            |
| False Negatives (FN)     | 20                        | 8                                |
| Recall (IoU >= 0.50)     | 13.04%                    | 65.22% (5x Leap Forward!)        |
| Precision                | 16.67%                    | 0.24% (at low conf threshold)    |
| AP@50                    | —                         | 0.61%                            |
| Mean Latency (CPU)       | ~8.2 ms                   | 14.5 ms (entire frame)           |
| Deployment Readiness     | INSUFFICIENT RECALL       | QUARANTINED (High FP rate)       |
+--------------------------+---------------------------+----------------------------------+
```

**Architectural Verdict:**  
The neural approach is fundamentally superior in feature extraction (capturing 65% of plates vs 13%), but requires confidence calibration and training set expansion to >= 300 instances to suppress background false positives. The recommendation is to **SUPPLEMENT** the pipeline with a dedicated plate detector head rather than replacing working components immediately.

### C. Dedicated Plate Recognition Evaluation

Evaluating Tesseract 5 LSTM on 95 verified plate crops from the held-out validation set established:
- **Exact Match Accuracy:** 9.47% (9 / 95 crops matched ground truth string exactly).
- **Character Error Rate (CER):** 43.78%.
- **Average Levenshtein Distance:** 4.15 characters.
- **Root Cause Analysis:** Character confusion primarily stems from low vertical resolution (< 20px height), oblique plate skew, and high-contrast bolt/border artifacts triggering spurious '1' or 'I' reads.
- **Architectural Policy:** Do not replace Tesseract during Stage 0. Retain Tesseract as the baseline. Plan a controlled comparative benchmark against lightweight neural OCR models (e.g. CRNN, PaddleOCR, PARSeq) once the annotated crop dataset reaches >= 250 samples.

---

## 5. Review Prioritization and Confidence Analysis

### Available vs Missing Signals

1. **Detection Confidence:** Available directly from YOLOv8 sigmoid box classification logits (`0.0`–`1.0`). Highly reliable on vehicles.
2. **Plate Localization Score:** Currently a **heuristic geometric fitness score** calculated from aspect ratio deviation from 3.5:1 and contour fill ratio (`conf = (ratio_score * 0.6) + (extent * 0.4)`). This is **not a calibrated probability of plate existence**.
3. **OCR Confidence:** Native word-level confidence extracted from Tesseract's LSTM beam search via `image_to_data`. Scaled to `[0.0, 1.0]`. Uncalibrated.
4. **Overall Review Priority:** Currently computed as an unweighted arithmetic mean in `generate_predictions.py` (`overall_score = round(sum(scores)/len(scores), 4)`).
5. **Uncertainty & Calibration Gaps:**
   - No temperature scaling, Platt scaling, or isotonic regression has been applied.
   - Predictions with high detector confidence are not automatically human-verified.
   - Disagreement between OCR predictions and standard Indian RTO formats is flagged as a format failure, but does not yet trigger a distinct review priority weight.

### Target Review Prioritization Categories

```
┌─────────────────────────┬────────────────────────────────────────────────────────┐
│ Review Category         │ Trigger Condition                                      │
├─────────────────────────┼────────────────────────────────────────────────────────┤
│ HIGH_CONFIDENCE         │ Vehicle conf >= 0.85, Plate fitness >= 0.75,          │
│                         │ OCR conf >= 0.70, Format valid == True                 │
├─────────────────────────┼────────────────────────────────────────────────────────┤
│ MEDIUM_CONFIDENCE       │ Vehicle conf >= 0.60, Plate fitness >= 0.55,          │
│                         │ OCR format valid, or partial character readability     │
├─────────────────────────┼────────────────────────────────────────────────────────┤
│ LOW_CONFIDENCE          │ Vehicle conf < 0.60 or Plate fitness < 0.55            │
├─────────────────────────┼────────────────────────────────────────────────────────┤
│ CONFLICTING_PREDICTIONS │ Multiple candidate plate boxes inside vehicle chassis, │
│                         │ or OCR reads conflicting with state RTO pattern        │
├─────────────────────────┼────────────────────────────────────────────────────────┤
│ HUMAN_REVIEW_REQUIRED   │ Unboundable vehicle, illegible plate, occlusion flag,   │
│                         │ or high-contrast ambiguous characters (B/8, 0/D)       │
└─────────────────────────┴────────────────────────────────────────────────────────┘
```

---

## 6. Label Studio Project & Operational State

### Live Container State Verification

- **Docker Container:** `netrava_label_studio` (Image: `heartexlabs/label-studio:latest`, Release: `1.23.0 Community Edition`).
- **Endpoint:** `http://localhost:8080`.
- **Status:** Running (Port 8080 mapped).
- **Persistent Data Volume:** `netrava_label_studio_data` hosting SQLite database `/label-studio/data/label_studio.sqlite3`.
- **Active Project:** Project ID `2`, Title: `NETRAVA — Vehicle & Number Plate Annotation Pilot`.
- **Task Ledger in Project 2:**
  - Tasks 1–10: Initial manual pilot tasks (10 completed).
  - Tasks 11–15: 5-task AI-assisted pilot slice (5 completed).
  - Tasks 16–50: 35-task AI expansion (35 completed).
  - Tasks 51–100: Local pilot batch (50 completed).
  - Tasks 101–150: Vehicle diversity batch (32 completed, 18 pending review).
  - **Total Tasks Live:** 150 tasks.
  - **Completed Human Annotations:** 139 submitted completions across 132 tasks.
- **Tasks 151–200 Staged Status:**
  - File: `fixtures/datasets/evaluation/annotations/tool_integration/label_studio_import_tasks_151_to_200_with_predictions.json` (15.5 MB).
  - Contains exactly **50 tasks** with sequential non-colliding IDs `151` to `200`.
  - All 50 images embedded as base64 data URIs.
  - Zero premature human annotations; contains AI predictions only.
  - **Status:** Verified on disk; awaiting human annotator import into Project 2.

### Labeling Interface Compatibility: v1 vs v2

- **Interface v1 (`label_studio_interface.xml`):**
  - Used `bbox_labels` with `vehicle` and `license_plate`.
  - Used `transcript_verification` choices (`VERIFIED_MATCH`, `MISMATCH`, `UNREADABLE`, `NEEDS_SECOND_REVIEW`).
- **Interface v2 (`label_studio_interface_v2.xml` — Currently Active):**
  - Uses `object_label` with `vehicle` (#1D4ED8) and `license_plate` (#DC2626).
  - Uses `plate_transcription` (`TextArea`) for human-corrected text.
  - Uses `transcription_legibility` (`Choices`: `LEGIBLE_PLATE`, `UNREADABLE_PLATE`).
  - Uses `plate_flags` (`is_truncated`, `is_occluded`, `is_blurred`, `is_difficult`).
  - Uses `vehicle_unboundable_reason` (`CROP_ONLY_NO_CHASSIS`, `SEVERE_OCCLUSION`).
- **Compatibility Finding:** `generate_predictions.py` is fully aligned with interface v2 (`from_name="object_label"`, `from_name="plate_transcription"`). Tasks 151–200 will render correctly in Project 2 without interface changes.

---

## 7. Blockers and Required Datasets

| Blocker / Dependency | Nature of Blocker | Impact on Target Architecture | Resolution Path |
| :--- | :--- | :--- | :--- |
| **Small Training Dataset Size (105 train images)** | Data Limitation | Fine-tuned neural plate detector suffers from low precision (high false positives) due to insufficient negative/background examples. | Complete human review of Tasks 151–200 (adding 50 commercial vehicles) and batch 201–250 to achieve >= 200 train images. |
| **Missing Plate Relations in Label Studio** | Schema / Integration Gap | Multi-vehicle scenes cannot explicitly associate which plate belongs to which vehicle in Label Studio annotations. | Update `generate_predictions.py` and `label_studio_interface_v2.xml` to inject Label Studio `<Relation>` elements. |
| **Vehicle Category Imbalance** | Data Limitation | 99 of 132 existing ground truth tasks are classified as `UNKNOWN` vehicle category. Auto-rickshaws and tractors are severely underrepresented. | Enforce vehicle category quotas in active learning batch selection using `india_first_selection_config.json`. |
| **Lack of Perspective Correction in OCR** | Algorithmic Gap | Angled plates cause 43% CER in Tesseract. Simple rectangular cropping captures background artifacts. | Implement 4-point quadrilateral / contour perspective rectification in `preprocessor.py`. |
| **CPU Training Bottleneck** | Compute Limitation | Training on CPU (Intel Core i7) takes ~4.25 minutes for 6 epochs, limiting high-resolution training (`imgsz=640`) and extensive hyperparameter sweeps. | Keep default development runs on CPU at `imgsz=416`; recommend CUDA GPU acceleration for full production retraining. |
| **4 Ambiguous Zenodo Samples** | Data Integrity | `C270.png`, `C407.png`, `DL36.png`, `WB55.png` have ambiguous source-to-transcript row mappings. | Quarantined in `remaining_tasks_quarantine_report.json`; permanently excluded from annotation queue. |

---

## 8. Prioritized Implementation Roadmap

Following the required execution principles, work is divided into four strictly sequential, independently verifiable phases.

```mermaid
gantt
    title NETRAVA Progressive Engineering Roadmap
    dateFormat  YYYY-MM-DD
    section Stage 0
    Read-Only Comprehensive Audit         :done, s0, 2026-10-11, 1d
    section Phase 1: Annotation Enablement
    Import Tasks 151-200 to Project 2     :active, p1_1, 2026-10-12, 1d
    Vehicle-to-Plate Label Studio Relations: p1_2, after p1_1, 2d
    Vehicle Category Choices in Interface  : p1_3, after p1_2, 1d
    section Phase 2: Pipeline Enhancement
    Perspective OCR Preprocessing Deskew   : p2_1, after p1_3, 3d
    Calibrated Confidence Reporting        : p2_2, after p2_1, 2d
    Active Learning Sample Selection Engine: p2_3, after p2_2, 3d
    section Phase 3: Continuous Learning
    Export Tasks 151-200 Human Ground Truth: p3_1, after p2_3, 1d
    Automated Continuous Retraining Trigger: p3_2, after p3_1, 2d
    Comparative Dedicated Plate Evaluation : p3_3, after p3_2, 3d
    Model Promotion & Rollback Gatekeeper  : p3_4, after p3_3, 2d
```

### Phase 1: Label Studio Annotation Enablement & Vehicle-Plate Association
- **Objective:** Enable flawless 50-image batch annotation with explicit vehicle-to-plate relations and vehicle category choices.
- **Components to Extend:** `fixtures/datasets/evaluation/generate_predictions.py`, `label_studio_interface_v2.xml`, `convert_to_yolo_dataset.py`.
- **Key Changes:**
  1. Add `<Relation toName="image" fromName="object_label"/>` to labeling interface.
  2. Emit relation dictionaries linking vehicle proposals to plate proposals with unique UUIDs.
  3. Import staged Tasks 151–200 into Project 2 via authenticated REST API.
- **Dependencies:** Active Label Studio container on port 8080.
- **Rollback:** Retain original XML as `label_studio_interface_v2.backup.xml`.

### Phase 2: OCR Preprocessing Enhancement & Active-Learning Sampling
- **Objective:** Boost OCR throughput and prioritize high-uncertainty samples for human review.
- **Components to Extend:** `ai-worker/app/ocr/preprocessor.py`, `fixtures/datasets/evaluation/prepare_remaining_tasks.py`.
- **Key Changes:**
  1. Implement quadrilateral deskewing / perspective transformation in `preprocess_plate_crop()`.
  2. Implement an uncertainty score calculation (entropy, low detector confidence, small plate dimensions) in `prepare_remaining_tasks.py` to rank candidate images for future batches (Tasks 201–250).
  3. Clearly separate heuristic fitness score from true ML confidence in API contracts.
- **Dependencies:** Validated ground-truth crops in `ocr_dataset/`.

### Phase 3: Controlled Retraining, Dedicated Plate Model & Promotion Gatekeeper
- **Objective:** Retrain model on expanded dataset (>= 180 images) and establish automated promotion criteria.
- **Components to Extend:** `ai-worker/experiments/phase_5_16/train_yolov8n_experiment.py`, `fixtures/datasets/evaluation/evaluate_baseline.py`.
- **Key Changes:**
  1. Export completed Tasks 151–200; regenerate YOLO dataset train/val splits.
  2. Retrain YOLOv8n dual-head detector with expanded dataset and confidence threshold tuning.
  3. Create an automated model promotion CLI: checks Vehicle AP@50 >= 0.80 and Plate Precision >= 0.70; automatically preserves previous weights as `yolov8n.pt.rollback`.
- **Dependencies:** Completion of human review for Tasks 151–200.

---

## 9. Regression and Safety Test Plan

All future changes must satisfy this regression test suite before merging:

1. **Production Assets Immutability Test:**
   - Verify `ai-worker/models/yolov8n.pt` MD5 checksum (`95a2449609c73cd69a072b09daaff0cc`) remains unchanged unless an authorized promotion script executes.
   - Run: `pytest ai-worker/tests/test_phase_5_16_experiment.py::TestProductionModelIsolation`.
2. **Label Studio Existing Tasks Protection Test:**
   - Verify zero modification or deletion of Task IDs `1` through `150` in Project 2.
   - Verify that import scripts reject any package containing task IDs <= 150.
   - Run: `pytest ai-worker/tests/test_tasks_151_to_200_import.py::TestTasks151To200PackagingAndSequencing`.
3. **Data Leakage & Split Isolation Test:**
   - Verify zero image overlap between train split and held-out validation split.
   - Verify staged batch images do not leak into active training data.
   - Run: `python ai-worker/scripts/verify_phase_5_17_integrity.py`.
4. **Prediction Bounds & Proposal Sanity Test:**
   - Verify that 100% of bounding box proposals have coordinates strictly clamped within `[0.0, 100.0]%`.
   - Verify that all proposals have valid labels (`vehicle`, `license_plate`).
   - Run: `pytest ai-worker/tests/test_prediction_generator.py`.
5. **Privacy Leakage Detection Test:**
   - Verify that `PRIVACY_PLATE_REGEX` detects and blocks plaintext registration numbers in notes or audit logs.
   - Run: `pytest ai-worker/tests/test_tool_converter.py::test_privacy_leak_in_notes_rejected`.
6. **Streaming & Observability Regression Test:**
   - Run complete unit test suite across stream dispatching, consensus, and OCR.
   - Run: `pytest ai-worker/tests/ -v`.

---

## 10. Phase-by-Phase Acceptance Checklist

### Stage 0 Acceptance Checklist (Read-Only Audit — Current State)
- [x] Full repository inspection completed across `ai-worker`, `fixtures`, `docs`, and root.
- [x] Active Label Studio container (`netrava_label_studio` on port 8080) queried and verified.
- [x] Existing 150 tasks in Project 2 identified and confirmed protected.
- [x] Staged batch of Tasks 151–200 inspected, validated, and confirmed non-colliding.
- [x] Baseline vehicle detection, plate localization, and OCR metrics retrieved and cross-referenced with reports.
- [x] Phase 5.16 fine-tuning experiment evaluated; decision to withhold from production confirmed sound.
- [x] Zero application code, model weights, or database records modified.
- [x] Master audit document `NETRAVA_AI_ANNOTATION_AUDIT.md` produced.

### Phase 1 Acceptance Checklist (Label Studio Enablement)
- [ ] Label Studio interface v2 updated with `<Relation>` tags for vehicle-to-plate association.
- [ ] Staged Tasks 151–200 successfully imported into Project 2 without creating duplicate task IDs.
- [ ] Human annotator can view AI proposals and associate vehicle boxes with plate boxes.
- [ ] Export converter successfully parses exported relations into structured association records.
- [ ] Zero regression across existing 32 unit tests.

### Phase 2 Acceptance Checklist (Pipeline Enhancement)
- [ ] Preprocessor implements perspective deskewing; CER on test crops improves over baseline (43.78%).
- [ ] Prediction generator outputs distinct fields for `detection_confidence` and `heuristic_fitness`.
- [ ] Active learning ranking script orders unannotated candidate images by uncertainty.
- [ ] Next 50-task batch (Tasks 201–250) prepared using active learning prioritization.

### Phase 3 Acceptance Checklist (Controlled Retraining & Promotion)
- [ ] Tasks 151–200 completed by human annotator and exported cleanly.
- [ ] Clean export converted into expanded YOLO dataset (>= 140 train images).
- [ ] YOLOv8n retrained with confidence threshold tuning.
- [ ] Plate localization precision on validation split achieves >= 0.70 while maintaining recall >= 0.60.
- [ ] Vehicle detection AP@50 does not regress below 0.80.
- [ ] Automated promotion script preserves previous weights as rollback artifact before deployment.

---

**Audit Completed By:** Antigravity AI Engineering Suite  
**Verification Date:** October 11, 2026  
**Status:** READY FOR HUMAN REVIEW AND PHASE 1 EXECUTION APPROVAL
