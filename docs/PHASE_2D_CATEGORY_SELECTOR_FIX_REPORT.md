# NETRAVA — Unified CCTV Intelligence Platform
## Phase 2D.1: Fix Per-Region Vehicle Category Selection in Label Studio
### Comprehensive Engineering Diagnosis, Fix, and Integrity Report

**Project:** NETRAVA — Unified CCTV Intelligence Platform  
**Target:** Label Studio Project 2 (`NETRAVA — Vehicle & Number Plate Annotation Pilot`)  
**Scope:** All 300 Imported Tasks (Cohort 1: 1–200 Human-Reviewed; Cohort 2: 201–300 AI Predictions)  
**Database:** `/label-studio/data/label_studio.sqlite3`  
**Live Project 2 Status:** **UPGRADED AND 100% VERIFIED**  
**Data Integrity:** **ZERO COORDINATE OR TRANSCRIPTION DEVIATION**

---

### 1. Root-Cause Report: Why Category Options Were Missing

Detailed static analysis of the Label Studio Frontend (LSF) MobX-State-Tree bundle (`web/dist/apps/labelstudio/358.js`) and Project 2's labeling configuration revealed the exact root causes of why category options were not visible:

#### Root Cause 1: Static Heading Placed Outside Dynamic Conditional Views
In the previous configuration, the header was defined statically at the root:
```xml
<Header value="2. Vehicle Category (Per-Region)" size="5"/>
<Choices name="vehicle_category" toName="image" perRegion="true" showInline="true"> ... </Choices>
```
In Label Studio, `<Header>` is a static UI element that is permanently visible, whereas tags configured with `perRegion="true"` are dynamic and attached to individual regions.

#### Root Cause 2: Default Hidden State When No Region Is Highlighted
In LSF (`358.js`), the visibility of any `perRegion="true"` control is governed by:
```javascript
get perRegionArea() {
    return this.perregion ? this.annotation.highlightedNode : null;
}
perRegionVisible() {
    if (!this.perregion) return true;
    const t = this.perRegionArea;
    return !!t && (
        t.parent.name === this.toname &&
        (null === this.whenlabelvalue || void 0 === this.whenlabelvalue || t.hasLabel(this.whenlabelvalue))
    );
}
```
When an annotator initially opens an image task, **no bounding box is selected by default** (`highlightedNode == null`). Consequently, `perRegionVisible()` returns `false`, causing LSF to assign the CSS modifier `hidden: true` (`display: none`). 
Because the header was static while the choices were hidden, the annotator saw the heading `"2. Vehicle Category (Per-Region)"` with completely empty whitespace beneath it, giving the appearance of a broken control.

#### Root Cause 3: Missing Dropdown Component Attribute (`layout="select"`)
The previous tag declared `showInline="true"` instead of `layout="select"`. 
In LSF's Choices rendering pipeline:
```javascript
children: "select" === item.layout ? jsx(SelectDropdown, {item}) : renderChildren(item)
```
Without `layout="select"`, Label Studio attempts to render a flat row/grid of radio checkboxes rather than an interactive dropdown selector.

#### Root Cause 4: Lack of Region Label Filtering (`whenLabelValue="vehicle"`)
The control was not bound specifically to `vehicle` rectangles. If an annotator clicked on a `license_plate` bounding box, the vehicle classification choices would either display inappropriately on the plate region or cause UI ambiguity.

---

### 2. Corrected Label Studio XML Configuration

The upgraded labeling configuration implements context-sensitive view routing and an interactive `<select>` dropdown menu:

```xml
<View>
  <!-- Task Header & Telemetry -->
  <Header value="NETRAVA: AI-Assisted Annotation Interface (Phase 2D)" size="4"/>
  <Text name="task_metadata" value="Sample ID: $sample_id | File: $image_filename | Resolution: $image_width x $image_height" underline="true"/>
  <Text name="ai_telemetry" value="AI Guidance: $ai_confidence_summary | AI Predicted Plate: $ai_predicted_transcription | OCR Conf: $ai_ocr_confidence"/>

  <!-- Main Image Display -->
  <Image name="image" value="$image" zoom="true" zoomBy="1.5" rotateControl="true"/>

  <!-- 1. Bounding Box Localization -->
  <Header value="1. Spatial Localization (Bounding Boxes)" size="5"/>
  <RectangleLabels name="object_label" toName="image" canRotate="false">
    <Label value="vehicle" background="#1D4ED8"/>
    <Label value="license_plate" background="#DC2626"/>
  </RectangleLabels>

  <!-- 2. Vehicle Category Classification (Per-Region Dropdown) -->
  <View visibleWhen="region-selected" whenTagName="object_label" whenLabelValue="vehicle">
    <Header value="2. Vehicle Category (Selected Vehicle)" size="5"/>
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
  </View>

  <View visibleWhen="no-region-selected">
    <Header value="2. Vehicle Category (Per-Region)" size="5"/>
    <Text value="Select or click a vehicle bounding box above to view or change its category dropdown." style="color: #6B7280; font-style: italic;"/>
  </View>

  <View visibleWhen="region-selected" whenTagName="object_label" whenLabelValue="license_plate">
    <Header value="2. Selected Region: License Plate" size="5"/>
    <Text value="Selected box is a license plate. Vehicle category applies to vehicle bounding boxes." style="color: #6B7280; font-style: italic;"/>
  </View>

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

#### Why This Design Solves the Problem:
1. **Initial Unselected State**: Displays a clear, helpful guidance card informing the annotator to click a vehicle box on the canvas or in the Outliner.
2. **Vehicle Box Selected**: The section dynamically switches to `"2. Vehicle Category (Selected Vehicle)"` and displays an interactive dropdown (`layout="select"`) containing all 13 supported categories. The AI or existing category is preselected.
3. **Plate Box Selected**: Informs the annotator that the active box is a license plate, preventing misclassification.
4. **Multiple Vehicles**: Selecting Vehicle A shows Vehicle A's category; selecting Vehicle B shows Vehicle B's category. Each vehicle is classified independently without side effects.

---

### 3. Prediction-Generator & Schema Compatibility

We verified that the upgraded configuration uses the exact same field and result structure as the prediction generator and existing database entries:

| Property | Value in Configuration | Value in Predictions & Annotations | Compatibility Status |
| :--- | :--- | :--- | :---: |
| **Control Name** | `vehicle_category` | `"from_name": "vehicle_category"` | **100% Match** |
| **Target Name** | `image` | `"to_name": "image"` | **100% Match** |
| **Result Type** | `choices` | `"type": "choices"` | **100% Match** |
| **Region Linkage**| `id: <region_id>` | `"id": "<region_id>"` | **100% Match** |
| **Choice Payload**| `choices: ["<cat>"]` | `"value": {"choices": ["<cat>"]}` | **100% Match** |

No adjustments to the prediction format or stored results were necessary. All existing 375 backfilled categories and AI proposals bind seamlessly to the new dropdown selector.

---

### 4. Isolated-Project Test Results (Project 4)

Before touching live Project 2, the proposed configuration was deployed and tested in an isolated test environment (`Project 4: NETRAVA — Isolated Category Test Project`) using `scratch/setup_and_test_isolated_project.py`:

```
=== STEP 1: VALIDATING PROPOSED XML ===
XML successfully parsed by Label Studio config engine! All 13 category labels validated.

=== STEP 2: CONFIGURING ISOLATED TEST PROJECT (PROJECT 4) ===
Project 4 updated with new label_config. Verified saved length: 4771.

=== STEP 3: CREATING REPRESENTATIVE TEST TASKS IN PROJECT 4 ===
Created 4 representative test tasks in Project 4 successfully!

=== STEP 4: VERIFYING SERIALIZATION & INTEGRITY ===
Task 303 (TEST-01-SINGLE-VEHICLE): 1 annotations, 0 predictions. Serialized cleanly!
Task 304 (TEST-02-MULTI-VEHICLE): 1 annotations, 0 predictions. Serialized cleanly!
Task 305 (TEST-03-NO-PLATE-NO-CAT): 1 annotations, 0 predictions. Serialized cleanly!
Task 306 (TEST-04-AI-PROPOSAL-REVIEW): 0 annotations, 1 predictions. Serialized cleanly!

=== STEP 5: SIMULATING USER MANUAL CORRECTION & PERSISTENCE ON TASK 4 ===
Persistence verified: Task 4 manually corrected from 'bus' to 'van' and persisted correctly in SQLite!

=== STEP 6: VERIFYING INDEPENDENT MULTI-VEHICLE CLASSIFICATION (TASK 2) ===
Independent classification verified: Vehicle 'veh_truck' is 'truck' and Vehicle 'veh_moto' is 'motorcycle'!

=== STEP 7: VERIFYING RELATIONS & TRANSCRIPTIONS ===
Relation verified: veh_truck -> plt_truck with label has_plate!
Plate transcription verified: DL01CD5678 preserved intact!

ALL ISOLATED TESTS PASSED 100%!
```

---

### 5. Before-and-After Immutability Verification (Project 2)

Prior to updating Project 2, a cryptographic backup was created at `fixtures/datasets/evaluation/phase_2d_selector_fix/backup/` (SHA-256: `e270d50c3dacc3284c70c15093035cbf5c8c5f06910a9df43748580b80467e90`).

The database was verified immediately before and after the update:

| Item / Field | Pre-Update Baseline | Post-Update Verified | Deviation | Status |
| :--- | :---: | :---: | :---: | :---: |
| **Total Tasks in Project 2** | 300 | 300 | 0 | **100% INTACT** |
| **Completed Annotations** | 198 | 198 | 0 | **100% INTACT** |
| **Vehicle Bounding Boxes** | 375 | 375 | 0.000000 | **100% BIT-EXACT MATCH** |
| **License-Plate Bounding Boxes**| 199 (incl. Task 17 annotator box) | 199 | 0.000000 | **100% BIT-EXACT MATCH** |
| **Bounding Box Region IDs** | 574 | 574 | 0 | **100% PRESERVED** |
| **Bounding Box Coordinates** | 2,296 floats | 2,296 floats | 0.000000 | **100% BIT-EXACT MATCH** |
| **Human Plate Transcriptions** | 150 | 150 | 0 | **100% UNTOUCHED** |
| **Vehicle Categories** | 375 | 375 | 0 | **100% PRESERVED** |
| **Vehicle-to-Plate Relations** | 180 | 180 | 0 | **100% PRESERVED** |
| **Tasks 201–300 AI Predictions** | 100 | 100 | 0 | **100% INTACT** |

All human annotator additions made during manual review (including Tasks 2, 17, and 32) were strictly preserved.

---

### 6. Automated Test Suite Results (31/31 Passing)

```
pytest ai-worker/tests/test_phase_2d_package.py ai-worker/tests/test_phase_2d_1_workflow.py ai-worker/tests/test_phase_2d_1_backfill.py ai-worker/tests/test_phase_2d_selector_fix.py -v
============================= 31 passed in 1.33s ==============================
```

- `test_config_v3_structure`: PASSED (`vehicle_category` has `perRegion="true"`, `layout="select"`, `whenLabelValue="vehicle"`, and all 13 categories).
- `test_config_v3_conditional_views`: PASSED (verified `visibleWhen="region-selected"` and `visibleWhen="no-region-selected"` views).
- `test_live_project2_config_in_db`: PASSED (verified live Project 2 in SQLite contains upgraded XML).
- `test_live_project2_tasks_and_annotations_integrity`: PASSED (verified bit-exact match on all tasks, boxes, and transcriptions).

---

### 7. Step-by-Step Instructions for Using the Category Selector

When annotating in Label Studio Project 2:

1. **Open Any Task**:
   Navigate to Project 2 and click on any image task (Tasks 1–300).
2. **Initial View**:
   Under Section 2, the interface displays:
   > *2. Vehicle Category (Per-Region)*  
   > *Select or click a vehicle bounding box above to view or change its category dropdown.*
3. **Select a Vehicle**:
   Click on any vehicle bounding box directly on the image canvas (or click its entry in the Outliner panel on the right).
4. **View & Change Category**:
   Section 2 dynamically transforms into:
   > *2. Vehicle Category (Selected Vehicle)*  
   > Dropdown showing the currently assigned/predicted category (e.g., `Car`, `Truck`, `Motorcycle`).
   - Click the dropdown to view all 13 categories.
   - Select the correct category if the AI proposal or default is incorrect.
   - (Optional) Check `needs_category_review` if the category is specialized or occluded.
5. **Multiple Vehicles in One Image**:
   Click Vehicle A → select its category. Click Vehicle B → select its category. Each vehicle retains its own category independently.
6. **Save**:
   Click **Update** (or **Submit**) in the top right corner. The selection persists in SQLite.

---

### 8. Confirmation of Live Deployment & Limitations

- **Live Project 2 Status**: **CONFIRMED APPLIED**. The active configuration for Project 2 in `/label-studio/data/label_studio.sqlite3` has been upgraded to `label_studio_config_v3.xml`.
- **Model Limitation Transparency**: The native YOLOv8n COCO model detects only 4 vehicle classes natively (`car`, `bus`, `truck`, `motorcycle`). Indian-specific classes (`auto_rickshaw`, `e_rickshaw`, `tractor`, `van`, `pickup`, `scooter`) in Tasks 201–300 are flagged for human review or inferred conservatively, and should be verified using the new dropdown selector.
- **Outliner vs Form Dropdown**: In Label Studio, dropdown choices for per-region classification appear in the dynamic form view when a region is clicked, not as text tags inside the canvas.
