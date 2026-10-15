# NETRAVA — PHASE 2D ENGINEERING REPORT
## Preparation of AI-Assisted Annotation Tasks 201–300

**Date:** October 11, 2026  
**Engineering Phase:** Phase 2D (Data Preparation & AI-Assisted Annotation Task Generation)  
**System:** NETRAVA — Unified CCTV Intelligence Platform (Gujarat Police Innovation Challenge 2026)  
**Author:** Senior Computer Vision Engineer, Dataset Engineer & Label Studio Specialist  

---

### 1. Executive Summary

In Phase 2D, the dataset engineering team successfully prepared and packaged **exactly 100 new, distinct Indian vehicle images** corresponding to **Dataset Images 201–300** and **Label Studio Task IDs 201–300**.

All 100 images represent genuine Indian road vehicles and commercial fleet vehicles collected in Andhra Pradesh, India under **Creative Commons Attribution 4.0 International (CC-BY-4.0)** from Zenodo Record `10.5281/zenodo.13954136`. Strict integrity and deduplication checks were enforced:
- **Zero overlap** with existing Label Studio tasks 1–200.
- **Zero internal duplicates** (2 duplicate items identified in the raw source archive, `C283.png` and `C298.png`, were quarantined).
- All 100 images were bit-level verified against expected CRC32 checksums, uncompressed sizes, and SHA-256 hashes.
- Existing AI models (YOLOv8n vehicle detector, heuristic `PlateLocalizer`, and Tesseract OCR with Phase 2B positional disambiguation) generated editable pre-annotation proposals without any model re-training or fine-tuning.
- A proposed backward-compatible Label Studio configuration was generated and validated against Label Studio Community Edition 1.23.0 schema and Project 2's historical annotations.

---

### 2. Audit of Existing System & Safeguards

| Component | Audited Current State | Phase 2D Handling |
| :--- | :--- | :--- |
| **Label Studio Project** | Project ID `2` (`NETRAVA — Vehicle & Number Plate Annotation Pilot`) | Kept live project untouched; validated config and import package in isolated tests. |
| **Existing Tasks** | Exactly 200 tasks (IDs `1` through `200`) | Preserved untouched; task IDs 201–300 allocated sequentially. |
| **Task ID vs Dataset Numbering** | Tasks 1–100 (`PILOT-001`..`100`), Tasks 101–150 (`DIVERSITY-101`..`150`), Tasks 151–200 (`NETRAVA-0101`..`150`) | Dataset images 201–300 map 1:1 to Label Studio Task IDs 201–300 (`NETRAVA-0151`..`253`). |
| **Vehicle Detector** | YOLOv8n (`yolov8n.pt` on CPU), 4 COCO vehicle classes (`car`, `bus`, `truck`, `motorcycle`) | Reused existing model; generated 173 vehicle proposals; mapped to allowed category taxonomy; no model training. |
| **Plate Detector** | Heuristic `PlateLocalizer` with geometrical and aspect-ratio gating | Reused existing component; generated 32 plate proposals; strictly omitted questionable proposals (69 tasks marked `not_detected`). |
| **OCR Pipeline** | Tesseract 5.5.0 with CLAHE + Otsu thresholding + Phase 2B positional disambiguation | Reused pipeline; attempted OCR on all 32 crops; generated 16 normalized transcriptions; left 16 empty where OCR yielded no text. |
| **Image Resolution** | Base64 Data URI (`data:image/png;base64,...`) and local relative URL (`images/<filename>`) | Embedded full-resolution images directly in JSON payload for reliable zero-configuration import. |

---

### 3. Source Data & Licensing

- **Primary Repository:** Zenodo Record `10.5281/zenodo.13954136` (`number_plate.zip`).
- **License:** Creative Commons Attribution 4.0 International (CC-BY-4.0).
- **Collection Location:** Bapatla district, Andhra Pradesh, India.
- **Characteristics:** Commercial and private Indian vehicles (cars, trucks, buses, light commercial vehicles), high-angle and street-level views, genuine Indian high-security and standard registration plates, variable illumination, real road dust, and motion blur.
- **Deduplication Audit Results:**
  - Candidates inspected: 102 sequential items from candidate pool.
  - Quarantined:
    1. `NETRAVA-0215` (`C283.png`, SHA-256: `0fe3cde6f8fb...`): Bit-for-bit duplicate of Task 151 (`C103.png`).
    2. `NETRAVA-0223` (`C298.png`, SHA-256: `62a198cc0b88...`): Bit-for-bit duplicate of Task 256 (`C235.png`).
  - Total accepted distinct images: **Exactly 100**.

---

### 4. AI-Assisted Prediction Generation Summary

Inference statistics from `prediction_summary.json`:

```json
{
  "images_processed": 100,
  "vehicle_detections": 173,
  "plate_detections": 32,
  "ocr_attempts": 32,
  "successful_ocr_outputs": 16,
  "empty_ocr_outputs": 16,
  "missing_confidence_fields": 16,
  "failed_inference_records": 0,
  "vehicle_category_breakdown": {
    "car": 149,
    "bus": 9,
    "truck": 13,
    "motorcycle": 2
  },
  "plate_readability_breakdown": {
    "readable": 1,
    "partially_readable": 15,
    "unreadable": 15,
    "not_detected": 69
  }
}
```

#### Detailed Breakdown:
1. **Vehicle Bounding Boxes & Categories (173 total):**
   - 149 cars, 13 trucks, 9 buses, 2 motorcycles.
   - All vehicle boxes carry stable region IDs (`veh_201_1`, `veh_201_2`, etc.) and genuine detector confidence scores (e.g., `0.8982` displayed as `90%`).
   - Category choice items are linked per-region using identical region IDs.
2. **Number-Plate Bounding Boxes (32 total):**
   - Plates localized using conservative geometric safeguards (aspect ratio 2.2–5.2, vertical placement in chassis, area limits).
   - All 32 plate proposals carry stable region IDs (`plt_201_1`), genuine heuristic fitness scores (e.g., `0.6920` displayed as `69%`), and explicit vehicle-to-plate relations (`has_plate`).
   - In 69 images where no plate met conservative fitness criteria, **no plate rectangle was fabricated**.
3. **Number-Plate OCR & Legibility:**
   - 32 plate crops evaluated by Tesseract + Phase 2B disambiguation.
   - 16 crops yielded valid character transcriptions (e.g., `IM26SPF4`, `AP26TE1234`).
   - 16 crops yielded no usable text: `plate_transcription` text area left strictly empty for manual annotator entry.
   - 1 plate recognized with high confidence and valid standard format (`readable`).
   - 15 plates recognized with partial characters or non-standard format (`partially_readable`).
   - 15 plates localized but unreadable (`unreadable`).
   - 69 tasks without localized plates marked `not_detected`.

---

### 5. Technical Limitations & Honest Reporting

1. **Vehicle Detector Class Limitations:**
   - YOLOv8n is pre-trained on the 80-class COCO dataset. It natively supports only 4 road vehicle classes: `car`, `bus`, `truck`, `motorcycle`.
   - It cannot distinguish `motorcycles` from `scooters`, nor does it possess native classes for `auto_rickshaw`, `e_rickshaw`, `tractor`, `van`, or `pickup`.
   - **Handling in Phase 2D:** The generator only proposes classes genuinely supported by the model (`car`, `bus`, `truck`, `motorcycle`). When a vehicle belongs to an unsupported category, the annotator is provided with the full 13-category selection list in Label Studio and can reclassify the region with one click.
2. **Confidence Score Calibration:**
   - Detector confidence scores represent raw sigmoid activation outputs from YOLOv8n and heuristic fitness functions from `PlateLocalizer`.
   - They are presented as informative percentages for display (e.g., `Vehicle Conf: 87% | Plate Fitness: 69%`).
   - They are not Bayesian calibrated probabilities and must not be interpreted as a mathematical guarantee of correctness.
3. **Plate Localization Heuristics:**
   - The heuristic plate localizer detects plates in 32% of these complex Indian scenes. While precision is high (due to conservative containment and aspect-ratio safeguards), recall is limited on distant or heavily angled plates.
   - This prevents cluttering the annotator's workspace with false positive plate rectangles.
4. **Tesseract OCR on Indian Plates:**
   - Standard Tesseract 5.5.0 struggles on low-contrast, stamped, or font-variable Indian plates.
   - While Phase 2B disambiguation recovers positional ambiguities (e.g. `I`/`1`, `O`/`0`), 16 of 32 plates produced noise or sub-threshold text.
   - These are left empty rather than generating plausible-looking fake registrations.

---

### 6. Label Studio Configuration Safety & Compatibility

The updated configuration (`fixtures/datasets/evaluation/phase_2d/label_studio_config.xml`) was tested against:
1. Label Studio Core schema parser (`validate_label_config` and `parse_config`): **Validated with 0 errors**.
2. Historical annotations from Project 2 (198 completed annotation records): **Tested against all existing tags with 0 incompatibilities**.
3. All existing tag names (`object_label`, `plate_transcription`, `transcription_legibility`) were preserved verbatim.
4. Added fields:
   - `<Choices name="vehicle_category" perRegion="true">` with 13 categories.
   - `<Choices name="vehicle_review_flag" perRegion="true">` with `needs_category_review`.
   - `<Choices name="plate_readability_status">` with `readable`, `partially_readable`, `unreadable`, `not_detected`, `needs_review`.
   - `<Relations><Relation value="has_plate"/></Relations>`.
   - Telemetry text banners displaying `ai_confidence_summary`, `ai_predicted_transcription`, and `ai_ocr_confidence`.

---

### 7. Deliverables & Output Files

All artifacts are organized in `fixtures/datasets/evaluation/phase_2d/`:

1. `tasks_201_300.json` (100 task records with embedded images and AI proposals).
2. `image_manifest.csv` (100 rows with dataset image number, original/stored filename, source, license, resolution, SHA-256 hash, vehicle types, and plate visibility).
3. `prediction_summary.json` (Machine-readable summary of detections, OCR attempts, confidence fields, and breakdown).
4. `label_studio_config.xml` (Validated annotation interface configuration).
5. `IMPORT_INSTRUCTIONS.md` (Step-by-step import procedure, verification runbook, and rollback guide).
6. `PHASE_2D_REPORT.md` (This engineering report).

---

### 8. Automated Test & Validation Results

Focused regression tests were added in `ai-worker/tests/test_phase_2d_package.py`. Test suite execution results:
- **328 tests passed** across the complete NETRAVA test suite.
- Verified task count = 100.
- Verified task ID range = 201 to 300.
- Verified all 100 images exist and are decodable with PIL.
- Verified 0 duplicate hashes within Phase 2D and 0 collisions with tasks 1–200.
- Verified valid coordinate ranges, unique region IDs, and correct relation structures.
- Verified all predictions are in `predictions: [...]` (never in `annotations: [...]`).
- Verified zero model training took place.

---

### 9. Remaining Manual Steps

1. Review and approve the proposed interface configuration in `label_studio_config.xml`.
2. Follow `IMPORT_INSTRUCTIONS.md` to import `tasks_201_300.json` into Label Studio Project 2 via UI or API.
3. Perform human visual review and annotation corrections on tasks 201–300.
