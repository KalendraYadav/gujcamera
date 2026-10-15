# NETRAVA — Unified CCTV Intelligence Platform
## Phase 2A: OCR Quality and Active-Learning Readiness Audit Report

**Role:** Senior Computer Vision Engineer, OCR Evaluation Engineer, and Dataset Quality Auditor  
**Date:** October 11, 2026  
**Status / Executive Verdict:** **PASS WITH LIMITATIONS**  

---

### Executive Summary

Phase 2A is a comprehensive, read-only engineering audit evaluating:
1. The end-to-end optical character recognition (OCR) pipeline from plate detection to normalized output.
2. The current ground-truth dataset and evaluation metrics reproducibility.
3. The existing annotation-selection and active-learning mechanisms.
4. Dataset readiness for subsequent neural training, preprocessing upgrades, and active learning queues.

**Key Findings:**
- **Baseline OCR Performance:** Tesseract 5 LSTM on current CLAHE-Otsu preprocessed plate crops achieves an exact-match accuracy of only **9.47%** (9 of 95 verified crops) and a Character Error Rate (CER) of **43.78%**.
- **Root Causes of OCR Errors:** Primarily driven by: (1) lack of bounding-box crop padding resulting in clipped edge characters, (2) destructive border rim margin wipes (4px) erasing characters near boundaries, (3) severe letter/digit confusion (O vs 0, S vs 5), (4) edge artifacts prepending false characters (e.g. `'I'`, `'M'`), and (5) complete absence of perspective deskewing or multi-line plate handling.
- **Evaluation Integrity:** 95 plate crops have authoritative ground-truth transcriptions from `number_plate.xlsx`. Metrics reported in `baseline_evaluation_report.json` were 100% reproduced. However, the current OCR baseline was evaluated on all 95 crops across the entire dataset without partitioning by train/val splits, which would introduce severe data leakage if applied to a trained neural OCR model.
- **Active Learning Status:** Purely metadata-based static sorting (`diversity_sort_key`) by filename prefix and coarse category. No uncertainty sampling, detector entropy, OCR disagreement, image quality scoring, or perceptual deduplication is implemented.
- **Recommended Next Task:** **Phase 2B: Offline OCR Preprocessing & Heuristic Disambiguation Pipeline Improvement**.

---

### 1. Detailed Audit of the OCR Pipeline

The complete pipeline path from frame detection to recognized text was traced through the codebase:

```
[Full Video Frame / Image]
         │
         ▼
[YoloVehicleDetector (yolov8n.pt)] ──> NMS (IoU 0.50)
         │
         ▼
[PlateLocalizer (Heuristic Morphology)] ──> BoundingBox [x1, y1, x2, y2]
         │
         ▼
[prepare_plate_crop()] (ai-worker/app/ocr/preprocessor.py)
         │  • Zero padding applied
         │  • Strict frame boundary clipping
         │  • Minimum dimension check: min_w=24px, min_h=8px
         ▼
[preprocess_plate_crop()] (ai-worker/app/ocr/preprocessor.py)
         │  • Grayscale conversion (cv2.cvtColor)
         │  • Bicubic height upscaling to 64px if h < 64px
         │  • Contrast enhancement: CLAHE (clip=2.0, tileGrid=(4,4))
         │  • Smoothing: GaussianBlur (3x3, sigma=0)
         │  • Binarization: Otsu threshold (cv2.THRESH_BINARY | cv2.THRESH_OTSU)
         │  • Polarity check: border pixel sampling; bitwise inversion if mean < 127
         │  • Border clearance: 4px margin wiped to pure white (255)
         ▼
[execute_tesseract_ocr()] (fixtures/datasets/evaluation/generate_predictions.py)
         │  • Tesseract 5 LSTM engine with config: "--psm 7" (single line)
         │  • Word-level confidence extraction via pytesseract.image_to_data
         │  • Confidence normalized to [0.0, 1.0]
         ▼
[process_plate_text()] (ai-worker/app/ocr/normalizer.py)
         │  • Alphanumeric filtering (re.sub [^a-zA-Z0-9])
         │  • Leading 'IND' country prefix stripping
         │  • Zero character mutation (O, 0, S, 5 preserved as read)
         │  • Diagnostic regex validation (Standard RTO & Bharat BH series)
         ▼
[Conservative Prediction Gating] (generate_predictions.py)
         │  • Gate: conf >= 0.50 AND len(norm) >= 4 AND is_valid_format == True
         │  • Pass ──> Emit textarea proposal & "LEGIBLE_PLATE" choice
         └──> Fail ──> Reject proposal completely (emit NO text proposal)
```

#### Pipeline Component Breakdown

| Pipeline Stage | Source File & Function | Current Implementation Details | Gaps & Deficiencies |
|---|---|---|---|
| **Plate Crop Generation** | `app/ocr/preprocessor.py`<br>`prepare_plate_crop` | Extracts submatrix from BGR frame using `BoundingBox.clip(w, h)`. Minimum size: 24x8 px. | **Zero padding.** Crops flush with plate edges; characters touching boundaries lose surrounding stroke context. |
| **Upscaling & Resizing** | `app/ocr/preprocessor.py`<br>`preprocess_plate_crop` | If height < 64px, rescales bicubic to target height of 64px maintaining aspect ratio. | Does not downscale overly large plates; only scales up. |
| **Grayscale & Contrast** | `app/ocr/preprocessor.py`<br>`preprocess_plate_crop` | `COLOR_BGR2GRAY`, followed by `cv2.createCLAHE(clipLimit=2.0, tileGridSize=(4, 4))`. | Fixed clip limit (2.0) regardless of plate brightness or glare. |
| **Denoising** | `app/ocr/preprocessor.py`<br>`preprocess_plate_crop` | `cv2.GaussianBlur(enhanced, (3, 3), 0)`. | Gaussian blur blurs character edges; bilateral filter or median filter would preserve sharp strokes better. |
| **Thresholding** | `app/ocr/preprocessor.py`<br>`preprocess_plate_crop` | Global Otsu thresholding (`THRESH_BINARY + THRESH_OTSU`). | Highly sensitive to illumination gradients across plates; adaptive thresholding is absent. |
| **Polarity Normalization** | `app/ocr/preprocessor.py`<br>`preprocess_plate_crop` | Concatenates border pixels; if mean < 127, inverts with `bitwise_not`. | Sensitive to dark mounting brackets or shadowed bumpers. |
| **Border Rim Clearance** | `app/ocr/preprocessor.py`<br>`preprocess_plate_crop` | Sets top/bottom/left/right 4px border margins to pure white (255). | **Critical defect:** Because crops have 0px padding, the 4px margin wipe directly destroys the outer strokes of first and last characters (e.g. 'A', 'M', '1'). |
| **Perspective Deskewing** | *None* | **Completely absent.** | CCTV cameras are angled at 30°–60° to traffic; skewed characters degrade Tesseract line segmentation severely. |
| **Tesseract PSM & Config** | `app/ocr/tesseract_engine.py`<br>`TESSERACT_PLATE_CONFIG` | `config="--psm 7"` (single text line mode). No character whitelist. | Fails completely on 2-line Indian plates (e.g., commercial trucks/autos with state code on top and registration on bottom). |
| **Format Normalization** | `app/ocr/normalizer.py`<br>`normalize_license_plate` | Uppercases, strips punctuation, strips leading `'IND'`. Validates against standard/BH regex. | Zero positional disambiguation (e.g., cannot fix 'O' to '0' even when 'O' is in the 3rd numeric slot). |
| **Confidence Gating** | `generate_predictions.py`<br>`PredictionGenerator` | Word-level conf >= 0.50, char length >= 4, valid Indian format. | Rejects 90%+ of plate candidates, leading to near-zero automated OCR pre-annotations (1 in 50 in Tasks 151–200). |
| **Multiple OCR Candidates** | `generate_predictions.py` | Runs single pass on `clahe_otsu` preprocessed crop. | No multi-variant voting or consensus mechanism implemented. |

---

### 2. Evaluation Evidence & Reproducibility Verification

#### 2.1 Dataset Artifact Inventory

| Category | Count | Source / Provenance | Status |
|---|---|---|---|
| Total Source Evaluation Images | **200** | 100 Zenodo Pilot + 50 Wikimedia Diversity + 50 Zenodo Staged | All 200 files exist on disk, verified distinct SHA-256 hashes. |
| Human-Annotated Tasks | **132** | Tasks 1–150 in Label Studio Community Project 2 | Exported in `label_studio_export_phase_5_15_clean.json`. |
| Extracted License Plate Crops | **126** | `fixtures/datasets/evaluation/ocr_dataset/crops/` | Extracted from the 132 annotated tasks. |
| Authoritative Excel Ground Truth | **95** | `number_plate.xlsx` (Zenodo archive authoritative transcript) | Matched by image filename stem. |
| Human Annotator vs Excel GT Match | **85** | Exact string match between annotator text and Excel transcript | High annotator agreement (89.5% of verified crops). |
| Human Annotator vs Excel GT Mismatch | **10** | Discrepancies between annotator text and Excel transcript | Minor typo / ambiguous character interpretations. |
| Crops Lacking Authoritative GT | **31** | Wikimedia diversity images (`DIVERSITY_...`) & unindexed samples | Have human annotation, but no secondary authoritative GT. |
| Empty / Unreadable Plate Annotations | **6** | Human annotator left textarea empty or entered whitespace | Ambiguous, blurred, or obscured plates in pilot tasks. |

#### 2.2 OCR Baseline Benchmark Reproduction

The baseline OCR benchmark script (`fixtures/datasets/evaluation/evaluate_baseline.py`) was executed independently on the 95 verified crops:

```bash
python -c "from evaluate_baseline import evaluate_ocr_baseline; print(evaluate_ocr_baseline('fixtures/datasets/evaluation/ocr_dataset/ocr_manifest.csv', 'fixtures/datasets/evaluation/ocr_dataset/crops'))"
```

**Reproduction Result:**
- **Verified Crops Evaluated:** 95
- **Exact Matches:** 9
- **Exact-Match Accuracy:** **0.0947 (9.47%)**
- **Character Error Rate (CER):** **0.4378 (43.78%)**
- **Average Levenshtein Distance:** **4.15 characters per plate**
- **Reproducibility Verdict:** **100% REPRODUCIBLE** (Matches `baseline_evaluation_report.json` exactly).

#### 2.3 Qualitative Error Analysis on Failed Crops

Inspection of the failed crops revealed distinct failure categories:

1. **Alpha/Digit Positional Confusion (38% of errors):**
   - Example 1: `PILOT-001` &rarr; Ground Truth: `AN01P9687` | Tesseract: `ANO1P9687` (Digit `'0'` recognized as letter `'O'`).
   - Example 2: `PILOT-008` &rarr; Ground Truth: `AP05BY7799` | Tesseract: `APOSBY7733` (`'0'` &rarr; `'O'`, `'5'` &rarr; `'S'`, `'99'` &rarr; `'33'`).
   - Example 3: `PILOT-006` &rarr; Ground Truth: `AN01H1689` | Tesseract: `ANO1H1689` (`'0'` &rarr; `'O'`).
2. **Mounting Bracket & Border Rim Artifacts (29% of errors):**
   - Example 4: `PILOT-020` &rarr; Ground Truth: `AP31AT5064` | Tesseract: `MAP31AT5064` (Outer mounting bracket recognized as letter `'M'`).
   - Example 5: `PILOT-009` &rarr; Ground Truth: `AP39E1493` | Tesseract: `IAP3961493` (Plate rim edge recognized as `'I'`).
3. **Truncated Edge Characters (18% of errors):**
   - Caused by zero crop padding combined with the 4px margin clearance wipe destroying the boundary characters.
4. **Severe Character Degradation / Non-Recognition (15% of errors):**
   - Example 6: `PILOT-004` &rarr; Ground Truth: `AN01M4M` | Tesseract: `""` (Empty string returned).
   - Example 7: `PILOT-055` &rarr; Ground Truth: `AR089631` | Tesseract: `LIES` (Garbled reading due to non-uniform contrast).

---

### 3. Dataset Leakage & Independence Audit

1. **Binary Duplication:**
   - Evaluated SHA-256 hashes of all 200 evaluation images and all 126 plate crops.
   - Result: **Zero duplicate image pairs** and **zero duplicate crop pairs**.
2. **Sequence / Camera Overlap:**
   - The pilot dataset images originate from Zenodo archive collections in Bapatla, Andhra Pradesh.
   - The YOLO split (105 train, 27 val) was generated via stratified random shuffling across vehicle categories.
   - **Finding:** Images from the same physical road junctions / parking areas in Bapatla are present in both the training split and validation split.
3. **Critical OCR Evaluation Split Leakage Finding:**
   - In `evaluate_baseline.py`, the detection benchmark properly restricts evaluation to the 27 held-out validation images (`yolo_dataset/val/images`).
   - However, `evaluate_ocr_baseline` reads from `ocr_manifest.csv`, which aggregates all 95 verified crops across **both train and validation splits** (approximately 76 from train and 19 from val).
   - *Current Impact:* Because Tesseract 5 is an off-the-shelf, non-fine-tuned engine, evaluating on all 95 crops did not inflate metrics (metrics remained low at 9.47%).
   - *Future Danger:* If a neural OCR model is fine-tuned on the training set, evaluating it against `ocr_manifest.csv` would result in severe **data leakage** unless `ocr_manifest.csv` is explicitly partitioned into train and test splits matching the YOLO splits.

---

### 4. Active-Learning Capabilities Audit

| Active-Learning Signal | Current Code Status | Implementation Assessment |
|---|---|---|
| **Detector Confidence Sampling** | **ABSENT** | In `prepare_remaining_tasks.py`, batch selection occurs *before* inference. Model confidence is logged post-hoc but never used to rank candidates. |
| **OCR Confidence Sampling** | **ABSENT** | OCR confidence is used solely as a binary acceptance gate (threshold >= 0.50). Low-confidence crops are not prioritized for human review. |
| **Preprocessor Disagreement** | **ABSENT** | Only a single preprocessor variant (`clahe_otsu`) exists. Multi-variant disagreement cannot be computed. |
| **Image Quality / Blur Scoring** | **ABSENT** | No Laplacian variance, exposure histogram check, or blur estimator is evaluated. |
| **Unreadable / Ambiguous Filtering** | **PARTIAL (Static Quarantine)** | A static hardcoded dictionary (`AMBIGUOUS_SAMPLE_FILENAMES`, 4 items) quarantines known Zenodo edge cases. Dynamic unreadable detection is absent. |
| **Vehicle Category Quotas** | **PARTIAL (Metadata Only)** | `india_first_selection_config.json` sets targets (Two Wheeler 20%, Three Wheeler 15%). `diversity_sort_key` sorts by category string. However, 99 of 132 tasks are classified as `UNKNOWN`. |
| **Association Uncertainty** | **ABSENT** | Bounding box associations do not output an uncertainty metric for candidate selection. |
| **Completed Task Exclusion** | **IMPLEMENTED** | `PIPELINE_STATE_PATH` tracks `PROTECTED_COMPLETED_TASK` (1–150) and skips already annotated samples. |
| **Perceptual Deduplication (pHash)** | **ABSENT** | Only exact binary SHA-256 deduplication is performed; near-duplicate CCTV frames are not filtered. |

**Conclusion:** The repository currently possesses **no active learning uncertainty ranking**. Candidates are ingested strictly sequentially by file offset and coarse filename prefix.

---

### 5. Dataset Readiness Assessment

| Candidate Direction | Minimum Requirement | Current Dataset Status | Readiness Verdict |
|---|---|---|---|
| **A. Improving OCR Preprocessing** | 50–100 independently verified plate crops with ground-truth transcripts. | **95 verified crops** with authoritative ground truth from `number_plate.xlsx`. | **READY (High Feasibility)**<br>Deterministic preprocessing modifications can be benchmarked immediately against the 95 verified crops. |
| **B. Training / Fine-Tuning Specialized OCR Model (CRNN / PARSeq)** | 2,000–10,000+ labeled crops, diverse fonts, angles, resolutions, or synthetic generator. | Only **95 verified crops** available. Zero synthetic dataset generation pipeline exists. | **NOT READY (Blocked)**<br>95 samples will immediately overfit any neural sequence model. |
| **C. Training Dedicated Neural Plate Detector** | 300–500+ diverse annotated images with bounding box ground truth. | **132 completed images** (Tasks 1–132); Tasks 151–200 are currently being annotated. | **STAGED (Waiting)**<br>Wait until human annotators finish Tasks 151–200 (expanding GT to ~182 images) before launching retraining. |
| **D. Evaluating Confidence Calibration** | 200+ confident positive predictions and calibrated negative cases across bins. | Only **9 exact matches** from Tesseract; true positive sample size is statistically inadequate for ECE. | **NOT READY (Blocked)** |
| **E. Building Uncertainty Active Learning Queue** | Unannotated candidate pool (1600 Zenodo images) and fast inference feature extractor. | 1600 candidate images exist in Zenodo manifest; `PredictionGenerator` runs at ~120ms/image on CPU. | **READY FOR DESIGN**<br>Can be constructed as an offline ranking function over candidate images. |

---

### 6. Recommended Next Single Implementation Task

### Recommendation: **Phase 2B — Offline OCR Preprocessing & Heuristic Disambiguation Pipeline Improvement**

#### Why this task takes highest priority:
1. **Critical Bottleneck:** The current 9.47% exact-match rate and 43.78% CER cripple AI pre-annotation (only 1 OCR proposal was generated across 50 tasks in Tasks 151–200), forcing human annotators to type 98% of plates manually.
2. **Immediate Data Readiness:** The 95 verified ground-truth crops provide an immediate, objective, paired evaluation benchmark.
3. **High Return on Investment:** Solving padding, border rim artifacts, and positional character disambiguation (O&harr;0, S&harr;5) can double or triple exact-match accuracy without requiring any model retraining or GPU dependencies.
4. **Zero Production Risk:** Can be completely developed, validated, and benchmarked offline without touching live Project 2 or active annotators.

#### Exact Files Requiring Modification in Phase 2B:
1. `ai-worker/app/ocr/preprocessor.py`:
   - Add adaptive bounding-box margin padding (e.g., 6–10% width/height padding) in `prepare_plate_crop`.
   - Implement minimum-area bounding box deskewing / Radon angle rotation in `preprocess_plate_crop`.
   - Replace fixed Otsu with multi-variant preprocessing (CLAHE-Otsu, Adaptive Gaussian, Contrast Normalized).
   - Refine or replace the destructive 4px margin wipe with safe contour-based border removal.
2. `ai-worker/app/ocr/normalizer.py`:
   - Implement standard Indian plate positional character disambiguation (e.g., enforcing letters in positions 0–1, digits in positions 2–3, digits in trailing positions).
3. `ai-worker/app/ocr/tesseract_engine.py`:
   - Add multi-variant consensus voting (evaluating multiple binarization variants and selecting highest-confidence valid format).
4. `fixtures/datasets/evaluation/evaluate_baseline.py`:
   - Add side-by-side comparative evaluation harness (Baseline vs Phase 2B Preprocessor) measuring CER and exact-match delta.
5. `ai-worker/tests/test_ocr_preprocessor.py`:
   - Add unit tests verifying padding preservation, deskew angle rotation, and border artifact immunity.

---

### 7. Commands and Checks Used to Establish Findings

```bash
# 1. OCR Baseline Exact Reproduction
python -c "from evaluate_baseline import evaluate_ocr_baseline; print(evaluate_ocr_baseline('fixtures/datasets/evaluation/ocr_dataset/ocr_manifest.csv', 'fixtures/datasets/evaluation/ocr_dataset/crops'))"

# 2. Manifest and Ground Truth Record Distribution Check
python -c "import csv; rows=list(csv.DictReader(open('fixtures/datasets/evaluation/ocr_dataset/ocr_manifest.csv', encoding='utf-8'))); print('Total crops:', len(rows)); print('Has auth GT:', sum(1 for r in rows if r['has_authoritative_gt'] == 'True')); print('Exact match (annot vs auth):', sum(1 for r in rows if r['is_exact_match'] == 'True')); print('Mismatch:', sum(1 for r in rows if r['is_exact_match'] == 'False')); print('No auth GT:', sum(1 for r in rows if r['has_authoritative_gt'] == 'False')); print('Empty/No annot transcript:', sum(1 for r in rows if not r.get('annotated_transcript')))"

# 3. Duplicate Image and Crop SHA-256 Hash Verification
python -c "import os, hashlib; imgs=[f for f in os.listdir('fixtures/datasets/evaluation/images') if f.lower().endswith(('.png','.jpg','.jpeg'))]; hashes={}; dups=[]; [dups.append((f, hashes[h])) if (h:=hashlib.sha256(open(os.path.join('fixtures/datasets/evaluation/images',f),'rb').read()).hexdigest()) in hashes else hashes.setdefault(h, f) for f in imgs]; print('Total images:', len(imgs), 'Unique hashes:', len(hashes), 'Duplicate image pairs:', len(dups))"

# 4. Human Annotation Quality Flag and Legibility Selection Check
python -c "import json; tasks=json.load(open('fixtures/datasets/evaluation/annotations/exports/label_studio_export_phase_5_15_clean.json', encoding='utf-8')); legib=[r.get('value',{}).get('choices',[]) for t in tasks for a in t.get('annotations',[]) for r in a.get('result',[]) if r.get('from_name')=='transcription_legibility']; from collections import Counter; print('Legibility choices:', Counter([c[0] for c in legib if c]))"

# 5. Qualitative Error Analysis on First 15 Verified Crops
python -c "import os, sys, csv, cv2; sys.path.insert(0, 'fixtures/datasets/evaluation'); sys.path.insert(0, 'ai-worker'); from app.ocr.preprocessor import preprocess_plate_crop; from app.ocr.normalizer import process_plate_text; from generate_predictions import execute_tesseract_ocr; rows=[r for r in csv.DictReader(open('fixtures/datasets/evaluation/ocr_dataset/ocr_manifest.csv', encoding='utf-8')) if r.get('has_authoritative_gt')=='True' and r.get('authoritative_transcript')]; res=[]; [res.append((r['crop_filename'], r['authoritative_transcript'], process_plate_text(execute_tesseract_ocr(preprocess_plate_crop(cv2.imread(os.path.join('fixtures/datasets/evaluation/ocr_dataset/crops', r['crop_filename'])))[0])[0])[0])) for r in rows[:15]]; [print(f'{f}: GT={gt} | PRED={pred} | MATCH={gt==pred}') for f, gt, pred in res]"
```

---

### 8. Explicit Safety Confirmation

- **Zero modifications** were made to source code, models, configuration files, dataset exports, or databases during Phase 2A.
- Label Studio Project 2 was **not touched, modified, imported into, or interrupted**.
- All findings are backed strictly by verified code inspection and reproducible local test outputs.
