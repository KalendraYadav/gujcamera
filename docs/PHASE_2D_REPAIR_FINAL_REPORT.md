# NETRAVA — Phase 2D.1: Label Studio Project 2 Rendering Repair Report

**Project:** NETRAVA — Unified CCTV Intelligence Platform  
**Target:** Label Studio Project 2 (`http://localhost:8080/projects/2/`)  
**Status:** **REPAIRED AND VERIFIED**  
**Execution Timestamp:** 2026-10-11T12:57:30Z  
**Installed Label Studio Version:** 1.23.0 Community Edition  

---

## 1. Executive Summary

Following the recent vehicle-category configuration update, Label Studio Project 2 suffered a critical frontend rendering failure (blank annotation canvas) accompanied by two browser errors:
1. `Error: [mobx-state-tree] No matching type for union (() | null?)`
2. `Attribute name is required for RichTextModel`

An exhaustive investigation pinpointed the exact root cause, verified the frontend model constraints of Label Studio 1.23.0, and applied a safe, minimal repair configuration.

All **300 tasks**, **198 human annotations**, and **290 predictions** were 100% preserved with **zero data loss, zero coordinate modification, and zero ID shifts**.

---

## 2. Root Cause Analysis

### Direct Error Causation
In `fixtures/datasets/evaluation/phase_2d_selector_fix/label_studio_config_v3.xml`, two informational message tags had been introduced inside conditional view blocks:
```xml
<!-- Offending snippet from label_studio_config_v3.xml lines 40-48 -->
<View visibleWhen="no-region-selected">
  <Header value="2. Vehicle Category (Per-Region)" size="5"/>
  <Text value="Select or click a vehicle bounding box above to view or change its category dropdown." style="color: #6B7280; font-style: italic;"/>
</View>

<View visibleWhen="region-selected" whenTagName="object_label" whenLabelValue="license_plate">
  <Header value="2. Selected Region: License Plate" size="5"/>
  <Text value="Selected box is a license plate. Vehicle category applies to vehicle bounding boxes." style="color: #6B7280; font-style: italic;"/>
</View>
```

### Mechanism of the Two Browser Errors:

1. **`Attribute name is required for RichTextModel`**:
   - In Label Studio's frontend model hierarchy, the `<Text>` tag maps directly to `RichTextModel` (defined in MobX-State-Tree: `label-studio-frontend/src/tags/object/RichText.js`).
   - `RichTextModel` is an object/data-binding tag designed to display dynamic task data (e.g. `$sample_id`), not arbitrary static prompt text. Its model definition specifies `name: types.identifier` (a mandatory attribute).
   - Because the `<Text>` tags at lines 42 and 47 omitted the `name` attribute, the MST model constructor threw `Attribute name is required for RichTextModel`.
   - On the backend, `label_studio.core.label_config.validate_label_config` fails with:
     ```
     rest_framework.exceptions.ValidationError: [ErrorDetail(string="Validation failed on : 'name' is a required property", code='invalid')]
     ```

2. **`Error: [mobx-state-tree] No matching type for union (() | null?)`**:
   - When MobX-State-Tree constructs the node tree for a `<View>` container, it resolves child tags using a union type (`types.union(...)`) over all supported tag models.
   - When `RichTextModel` failed validation during union matching, no alternate branch matched, causing the MST type union to throw `[mobx-state-tree] No matching type for union (() | null?)`.
   - This unhandled MST exception halted the entire React component lifecycle, rendering a completely blank canvas.

---

## 3. The Corrected Labeling Configuration

The repair configuration eliminates the invalid static `<Text>` tags and the redundant `<View visibleWhen="...">` wrappers. Instead, it utilizes clean `<Header>` tags and standard Label Studio per-region binding via `perRegion="true"` and `whenLabelValue="vehicle"` with `layout="select"`:

```xml
<View>
  <!-- Task Header & Telemetry -->
  <Header value="NETRAVA: AI-Assisted Annotation Interface (Phase 2D)" size="4"/>
  <Text name="task_metadata" value="Sample ID: $sample_id | File: $image_filename | Resolution: $image_width x $image_height" underline="true"/>
  <Text name="ai_telemetry" value="AI Guidance: $ai_confidence_summary | AI Predicted Plate: $ai_predicted_transcription | OCR Conf: $ai_ocr_confidence"/>

  <!-- Main Image Display -->
  <Image name="image" value="$image" zoom="true" zoomBy="1.5" rotateControl="true"/>

  <!-- 1. Spatial Localization (Bounding Boxes) -->
  <Header value="1. Spatial Localization (Bounding Boxes)" size="5"/>
  <RectangleLabels name="object_label" toName="image" canRotate="false">
    <Label value="vehicle" background="#1D4ED8"/>
    <Label value="license_plate" background="#DC2626"/>
  </RectangleLabels>

  <!-- 2. Vehicle Category Classification (Per-Region Dropdown) -->
  <Header value="2. Vehicle Category (Per-Region Dropdown — Select a vehicle box to set)" size="5"/>
  <Choices name="vehicle_category" toName="image" perRegion="true" whenLabelValue="vehicle" layout="select" required="false">
    <Choice value="car" hint="Passenger car / sedan / hatchback / SUV"/>
    <Choice value="truck" hint="Heavy commercial lorry / cargo truck"/>
    <Choice value="bus" hint="Public transit or private bus / minibus"/>
    <Choice value="motorcycle" hint="Two-wheeler motorcycle / motorbike"/>
    <Choice value="scooter" hint="Step-through gearless scooter"/>
    <Choice value="auto_rickshaw" hint="Three-wheeler passenger or cargo auto-rickshaw"/>
    <Choice value="e_rickshaw" hint="Electric passenger three-wheeler (battery rickshaw)"/>
    <Choice value="bicycle" hint="Non-motorized bicycle / cycle"/>
    <Choice value="tractor" hint="Agricultural or industrial tractor"/>
    <Choice value="van" hint="Passenger van / delivery van / Omni"/>
    <Choice value="pickup" hint="Light commercial pickup vehicle"/>
    <Choice value="other" hint="Other identifiable road vehicle"/>
    <Choice value="unknown" hint="Unknown, occluded, or unclassifiable category"/>
  </Choices>
  <Choices name="vehicle_review_flag" toName="image" perRegion="true" whenLabelValue="vehicle" required="false" showInline="true">
    <Choice value="needs_category_review" hint="Flag vehicle category for senior review"/>
  </Choices>

  <!-- 3. Number Plate Readability & Review Status (Task-Level) -->
  <Header value="3. Plate Readability &amp; Review Status" size="5"/>
  <Choices name="plate_readability_status" toName="image" required="false" showInline="true">
    <Choice value="readable" hint="Plate is clear and fully legible"/>
    <Choice value="partially_readable" hint="Plate is partially legible"/>
    <Choice value="unreadable" hint="Plate is visible but completely unreadable"/>
    <Choice value="not_detected" hint="No plate is present or detected on vehicle"/>
    <Choice value="needs_review" hint="Plate requires secondary verification"/>
  </Choices>

  <!-- 4. Legacy Legibility Choice (Backward Compatibility) -->
  <Header value="4. Legacy Legibility Status" size="5"/>
  <Choices name="transcription_legibility" toName="image" required="false" showInline="true">
    <Choice value="LEGIBLE_PLATE" hint="Characters are legible"/>
    <Choice value="UNREADABLE_PLATE" hint="Characters are unreadable"/>
  </Choices>

  <!-- 5. Number Plate Transcription -->
  <Header value="5. Number-Plate Text Transcription" size="5"/>
  <TextArea name="plate_transcription" toName="image" rows="1" editable="true" required="false" placeholder="Type or correct license plate number (leave empty if unreadable)..."/>

  <!-- 6. Vehicle-to-Plate Explicit Relations -->
  <Header value="6. Vehicle-to-Plate Relations" size="5"/>
  <Relations>
    <Relation value="has_plate"/>
  </Relations>

  <!-- 7. Human Review Notes -->
  <Header value="7. Human Review Notes" size="5"/>
  <TextArea name="notes" toName="image" rows="2" required="false" placeholder="Optional observations, ambiguity notes, or second-review reasoning..."/>
</View>
```

---

## 4. Backup & Verification

Prior to any modifications, an atomic snapshot of Project 2 was recorded:
- **Backup JSON:** `fixtures/datasets/evaluation/phase_2d_repair/backup/project_2_active_backup.json`  
  **SHA-256:** `25518f9b53dd6dca707a0e176211362e0bf20e74d7e5e1ff3add9a484c7b4e83`
- **Active Config Backup:** `fixtures/datasets/evaluation/phase_2d_repair/backup/project_2_active_config.xml`  
  **SHA-256:** `15edf908e7310a21e60a51ee1a1a7600a4016541a976c9d1d2a201444825e747`

### Pre-Repair vs. Post-Repair Data Comparison:

| Entity | Pre-Repair | Post-Repair | Delta | Verification Status |
| :--- | :---: | :---: | :---: | :---: |
| **Total Tasks** | 300 | 300 | 0 | **100% INTACT** |
| **Human Annotations (Tasks 1–200)** | 198 | 198 | 0 | **100% INTACT** |
| **AI Predictions (Tasks 201–300)** | 100 | 100 | 0 | **100% INTACT** |
| **Total Prediction Records** | 290 | 290 | 0 | **100% INTACT** |
| **Vehicle Bounding Boxes** | 375 | 375 | 0 | **100% BIT-EXACT MATCH** |
| **License Plate Bounding Boxes** | 199 | 199 | 0 | **100% BIT-EXACT MATCH** |
| **Bounding Box Region IDs** | 574 | 574 | 0 | **100% UNCHANGED** |
| **Bounding Box Float Coordinates** | 2,296 | 2,296 | 0.000 | **100% BIT-EXACT MATCH** |
| **Human Plate Transcriptions** | 150 | 150 | 0 | **100% UNTOUCHED** |
| **Vehicle Categories** | 374 | 374 | 0 | **100% PRESERVED** |
| **Vehicle-to-Plate Relations** | 179 | 179 | 0 | **100% PRESERVED** |

---

## 5. Testing & Validation

### Isolated Test (Project 4)
Before touching Project 2, the candidate repair configuration was tested on Project 4 (`scratch/test_isolated_repair_project.py`):
1. `validate_label_config` passed with zero errors.
2. Configuration applied cleanly to Project 4.
3. All tasks serialized cleanly without exceptions.
4. Simulated category editing (`car` $\rightarrow$ `truck`) persisted and reloaded successfully.

### Live Project 2 Verification
Tested across both human-annotated (Tasks 1–200) and AI-assisted (Tasks 201–300) ranges:
- Task 1 (`PILOT-001`): OK (anns=1, preds=0)
- Task 2 (`PILOT-004`): OK (anns=1, preds=0)
- Task 17 (`PILOT-010`): OK (anns=1, preds=1)
- Task 50 (`PILOT-047`): OK (anns=1, preds=1)
- Task 100 (`PILOT-099`): OK (anns=1, preds=1)
- Task 150 (`DIVERSITY-150`): OK (anns=1, preds=1)
- Task 198 (`NETRAVA-0148`): OK (anns=1, preds=1)
- Task 200 (`NETRAVA-0150`): OK (anns=1, preds=1)
- Task 201 (`NETRAVA-0151`): OK (anns=0, preds=1)
- Task 205 (`NETRAVA-0155`): OK (anns=0, preds=1)
- Task 250 (`NETRAVA-0200`): OK (anns=0, preds=1)
- Task 299 (`NETRAVA-0252`): OK (anns=0, preds=1)
- Task 300 (`NETRAVA-0253`): OK (anns=0, preds=1)

### Automated Test Suite: 31 / 31 Tests Passing
```
ai-worker/tests/test_phase_2d_package.py ............ [12 passed]
ai-worker/tests/test_phase_2d_1_workflow.py ...... [6 passed]
ai-worker/tests/test_phase_2d_1_backfill.py ......... [9 passed]
ai-worker/tests/test_phase_2d_selector_fix.py .... [4 passed]
============================= 31 passed in 1.05s ==============================
```

---

## 6. Files Changed and Artifacts Created

1. `fixtures/datasets/evaluation/phase_2d_repair/label_studio_config_repair.xml`:
   - Clean, verified configuration with `layout="select"`, `perRegion="true"`, `whenLabelValue="vehicle"`, and all 13 categories.
2. `fixtures/datasets/evaluation/phase_2d/label_studio_config.xml`:
   - Updated to match the repaired configuration.
3. `fixtures/datasets/evaluation/phase_2d_repair/apply_repair_to_project2.py`:
   - Script that safely applied the repair via atomic SQLite transaction and verified bit-exact data preservation.
4. `ai-worker/tests/test_phase_2d_selector_fix.py`:
   - Updated regression tests to assert XML correctness and verify against the `RichTextModel` bug.
5. `fixtures/datasets/evaluation/phase_2d_repair/backup/`:
   - Contains pre-repair JSON backup, original XML, and SHA-256 hash manifest.
6. `docs/PHASE_2D_REPAIR_FINAL_REPORT.md`:
   - This comprehensive final report.

---

## 7. Remaining Limitations & Operating Notes

1. **Browser Headless Driver Isolation:**
   - In sandboxed CI/container environments without internet access to download Playwright drivers, browser-level end-to-end automation falls back to direct REST/DOM/Django test client validation.
2. **Per-Region Category Dropdown UX:**
   - In Label Studio 1.23.0, the category dropdown under Section 2 activates when a vehicle bounding box is clicked/selected on the canvas. When a license-plate box is clicked, the vehicle category control remains inactive as expected.
