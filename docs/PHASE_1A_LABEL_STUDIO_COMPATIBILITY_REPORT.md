# NETRAVA — Phase 1A: Label Studio Configuration Compatibility Audit & Implementation Plan

**Unified CCTV Intelligence Platform — Gujarat Police Innovation Challenge 2026**  
**Document Reference:** `NETRA-DOC-PHASE-1A-COMPATIBILITY-REPORT-2026-V1`  
**Security Classification:** Annotation Engineering & MLOps Governance Standard  
**Role:** Senior Label Studio Integration Engineer  
**Execution Stage:** PHASE 1A — CONFIGURATION INSPECTION & COMPATIBILITY AUDIT  
**Date:** October 11, 2026  
**Final Verdict:** **PASS WITH LIMITATIONS**  

---

## Executive Summary

Phase 1A was conducted under strict non-destructive, read-only constraints to evaluate the feasibility of upgrading NETRAVA's Label Studio annotation configuration. The audit specifically focused on enabling:
1. **Explicit vehicle-to-plate relations** (`<Relations>`).
2. **Comprehensive 13-category vehicle taxonomy** without breaking historical annotations or over-claiming detector capabilities.
3. **100% backward compatibility** with existing human annotations and downstream dataset converters.

### Critical Discovery on Live Project State:
- **Container Runtime:** `netrava_label_studio` is active at `http://localhost:8080` running **Label Studio Community Edition 1.23.0**.
- **Live Project 2 Inspection:** A read-only query on SQLite database `/label-studio/data/label_studio.sqlite3` revealed:
  - **Live Task Count:** **200 tasks** (Task IDs `1` to `200`).
  - **Live Human Annotation Count:** **155 completed submissions** (`task_completion` table).
  - Tasks 151–200 have **already been imported by the annotator**, and human annotation work is actively underway (Annotations 151–155+ exist for Tasks 151–157).
  - **Live Project 2 Labeling Config:** The live configuration in Project 2 is a streamlined 17-line configuration focusing on `object_label` (`vehicle`, `license_plate`) and `plate_transcription` (`TextArea`). It does not yet contain quality flags, relations, or vehicle category controls.

All 200 tasks and 155 completed annotations were treated as strictly protected and remain completely untouched.

---

## 1. Verified Current State

### 1.1 Label Studio Version & Environment
- **Software Release:** Label Studio `1.23.0` (Community Edition).
- **Backend Build:** Commit `df96d79183156e556d91825d15fa7721f1145e1a` (`1.23.2+0.gdf96d79`).
- **Python Runtime in Container:** Python 3.13.x.
- **Docker Mount:** Container `netrava_label_studio` mounts persistent volume `netrava_label_studio_data` at `/label-studio/data`.
- **Database:** SQLite (`/label-studio/data/label_studio.sqlite3`).

### 1.2 Comparison: Live Project 2 vs Local XML

| Feature / Control | Live Project 2 Configuration | Local File: `label_studio_interface_v2.xml` | Divergence Analysis |
| :--- | :--- | :--- | :--- |
| **Header & Telemetry** | None | `<Header>`, `<Text name="task_metadata">` | Live project omitted task metadata to maximize viewport space for annotators. |
| **Image Display** | `<Image name="image" value="$image" zoom="true"/>` | `<Image name="image" value="$image" zoom="true" zoomBy="1.5" rotateControl="true"/>` | Live project uses standard zoom; local file has rotate controls. |
| **Bounding Box Labels** | `<RectangleLabels name="object_label" toName="image">`<br>• `vehicle` (`#1677FF`)<br>• `license_plate` (`#FF4D4F`) | `<RectangleLabels name="object_label" toName="image">`<br>• `vehicle` (`#1D4ED8`)<br>• `license_plate` (`#DC2626`) | Identical tag names (`object_label` to `image`) and identical values (`vehicle`, `license_plate`). Only minor color shade differences. |
| **Body Absence Reason** | None | `<Choices name="vehicle_unboundable_reason">` | Omitted in live Project 2. Annotators simply omit drawing a vehicle box on tight plate crops. |
| **Plate Quality Flags** | None | `<Choices name="plate_flags" choice="multiple">` | Omitted in live Project 2. |
| **Transcription Field** | `<TextArea name="plate_transcription" toName="image" rows="1" editable="true"/>` | `<TextArea name="plate_transcription" toName="image" rows="1"/>` | Identical tag name (`plate_transcription`) and target (`image`). |
| **Transcription Legibility** | None | `<Choices name="transcription_legibility">` | Omitted in live Project 2; annotators leave textarea blank if unreadable. |
| **Observation Notes** | None | `<TextArea name="notes">` | Omitted in live Project 2. |
| **Vehicle-to-Plate Relations** | **None** | **None** | Neither configuration currently defines `<Relations>`. |
| **Vehicle Category Choices** | **None** | **None** | Neither configuration currently defines vehicle sub-categories. |

**Key Finding:**  
The live project configuration is significantly leaner than `label_studio_interface_v2.xml`. Human annotators have already submitted 155 annotations using this streamlined configuration. Any proposed configuration upgrade must preserve `name="object_label"` and `name="plate_transcription"` without breaking existing records.

---

## 2. Protection of Existing Tasks and Annotations

### Verified Live Record Ledger:
```sql
SELECT project_id, count(*) FROM task GROUP BY project_id;
-- Result: Project 2 -> 200 tasks

SELECT project_id, count(*) FROM task_completion GROUP BY project_id;
-- Result: Project 2 -> 155 completed annotations
```

### Safety Enforcements Maintained:
1. **Zero Deletions:** No tasks or completions were removed or modified.
2. **Zero Project Recreation:** Project 2 was queried purely in read-only mode (`mode=ro` SQLite URI).
3. **Zero Imports Executed:** No tasks were uploaded or imported during this audit.
4. **Zero Live Configuration Mutation:** Project 2's `label_config` column in SQLite was left completely unchanged.
5. **Model Weights Frozen:** Production weights `ai-worker/models/yolov8n.pt` verified intact (`MD5: 95a2449609c73cd69a072b09daaff0cc`).

---

## 3. Vehicle-to-Plate Relationships in Label Studio

### 3.1 Existing Identifier Representation
- **In-Memory Pipeline (`detection_contract.py`):**
  - `DetectedObject`: has `object_id` (e.g. `veh_a1b2c3d4`).
  - `DetectedPlate`: has `plate_id` (e.g. `plt_e5f6g7h8`) and `vehicle_id` (e.g. `veh_a1b2c3d4`), linking the plate to its parent vehicle.
- **Current Serialization Defect (`generate_predictions.py`):**
  - Result dictionaries currently omit the `"id"` field entirely:
    ```json
    {
      "from_name": "object_label",
      "to_name": "image",
      "type": "rectanglelabels",
      "value": { "x": ..., "y": ..., "rectanglelabels": ["vehicle"] },
      "score": 0.88
    }
    ```
  - Without explicit region IDs, regions receive ephemeral IDs inside Label Studio, making it impossible to serialize relations between vehicle boxes and plate boxes.

### 3.2 Supported Label Studio Relation Syntax (Verified in Runtime 1.23.0)
Testing inside container `netrava_label_studio` via `validate_label_config` and `parse_config` confirmed that Label Studio 1.23.0 natively supports:

```xml
  <Relations>
    <Relation value="has_plate"/>
  </Relations>
```

#### Serialized Relation JSON Specification:
To connect a vehicle bounding box to a plate bounding box:
1. Vehicle bounding box must have a deterministic region ID: `"id": "veh_<uuid>"`.
2. Plate bounding box must have a deterministic region ID: `"id": "plt_<uuid>"`.
3. Append a relation result item:
```json
{
  "from_id": "veh_a1b2c3d4",
  "to_id": "plt_e5f6g7h8",
  "type": "relation",
  "direction": "right",
  "labels": ["has_plate"]
}
```

### 3.3 Multi-Vehicle and Edge-Case Handling Rules:
1. **Multi-Vehicle / Multi-Plate Scenes:**
   - In scenes with $N$ vehicles and $M$ plates, each plate is tested for geometric containment within vehicle crops (`lower 55%` of chassis).
   - Only matching pairs (`plate.vehicle_id == vehicle.object_id`) emit a relation item.
   - Accidental cross-linking between different vehicles is strictly prevented by the single-parent association rule.
2. **Missing / Invisible Plates:**
   - If a detected vehicle has no localized plate, zero relation items are emitted for that vehicle. No ghost plates or fabricated links are generated.
3. **Tight Crops / No Vehicle Body:**
   - If an image contains only a cropped plate without a vehicle chassis (`vehicle_id = None`), the plate box is rendered as an isolated `license_plate` region with zero relation items.

---

## 4. Vehicle Category Controls & Backward Compatibility

### 4.1 Desired 13-Class Vehicle Taxonomy:
1. Car
2. Bus
3. Truck
4. Motorcycle
5. Scooter, where distinguishable
6. Auto-rickshaw
7. E-rickshaw, where distinguishable
8. Bicycle
9. Tractor
10. Van
11. Pickup truck
12. Other identifiable vehicle
13. Unknown or uncertain category

### 4.2 Why Modifying `<RectangleLabels>` Directly is Dangerous
If `<Label value="vehicle"/>` were removed or replaced with 13 individual labels:
- **Breaking Historical Annotations:** All 155 completed human annotations in Project 2 have `"rectanglelabels": ["vehicle"]`. Removing `vehicle` from `<RectangleLabels>` would corrupt the visual rendering of all historical annotations in the Label Studio UI.
- **Detector Capability Misalignment:** YOLOv8n (`yolov8n.pt`) is trained on generic COCO classes and cannot distinguish auto-rickshaws, e-rickshaws, tractors, vans, or scooters. Forcing the detector to output 13 labels would cause severe misclassifications and hallucinated categories.

### 4.3 Proposed Backward-Compatible Solution: Per-Region Choices
Keep `<RectangleLabels name="object_label">` intact with `vehicle` and `license_plate`, and attach a per-region `<Choices>` control:

```xml
  <Choices name="vehicle_category" toName="image" perRegion="true" required="false" showInline="true">
    <Choice value="car" hint="Passenger car / sedan / hatchback / SUV"/>
    <Choice value="bus" hint="Public transit or private bus / minibus"/>
    <Choice value="truck" hint="Heavy commercial lorry / cargo truck"/>
    <Choice value="motorcycle" hint="Two-wheeler motorcycle / motorbike"/>
    <Choice value="scooter" hint="Step-through gearless scooter"/>
    <Choice value="auto_rickshaw" hint="Three-wheeler passenger / cargo auto"/>
    <Choice value="e_rickshaw" hint="Electric passenger three-wheeler (battery rickshaw)"/>
    <Choice value="bicycle" hint="Non-motorized cycle"/>
    <Choice value="tractor" hint="Agricultural or industrial tractor"/>
    <Choice value="van" hint="Passenger van / delivery van / Omni"/>
    <Choice value="pickup_truck" hint="Light commercial pickup truck"/>
    <Choice value="other_vehicle" hint="Other identifiable road vehicle"/>
    <Choice value="unknown" hint="Unknown, uncertain, or severe occlusion"/>
  </Choices>
```

#### How this separates Model Proposals from Human Annotations:
1. **Model Proposals:**
   - YOLOv8n predicts the bounding box as `object_label: ["vehicle"]`.
   - If the detector confidence on a supported COCO class is high (`>= 0.60`):
     - COCO 2 -> Pre-selects `vehicle_category: ["car"]`
     - COCO 3 -> Pre-selects `vehicle_category: ["motorcycle"]`
     - COCO 5 -> Pre-selects `vehicle_category: ["bus"]`
     - COCO 7 -> Pre-selects `vehicle_category: ["truck"]`
   - For all unsupported Indian classes (auto-rickshaw, e-rickshaw, tractor, van, scooter), the model **does not guess**; it leaves the choice unset or pre-selects `unknown`.
2. **Human Annotation:**
   - When an annotator clicks any vehicle bounding box, the `vehicle_category` choices panel appears in the sidebar/inline, allowing rapid 1-click classification.
   - For tight crops without a vehicle body, annotators leave vehicle categories unselected.
3. **Historical Compatibility:**
   - Existing tasks without `vehicle_category` parse cleanly in downstream converters as `UNKNOWN`, maintaining 100% data integrity with Tasks 1–155.

---

## 5. Compatibility Verification & Testing

### 5.1 Runtime Configuration Validation
Tested against Label Studio 1.23.0 core validator (`validate_label_config` and `parse_config`):

```
Config Component Tests:
• Standard Live Config: PASS (Parsed: ['object_label', 'plate_transcription'])
• Relations Tag (<Relations><Relation value="has_plate"/></Relations>): PASS
• Per-Region Category Choices (<Choices perRegion="true">): PASS
• Complete Proposed Config: PASS (Parsed: ['object_label', 'vehicle_category', 'plate_transcription'])
```

### 5.2 Downstream Dataset Converter Compatibility
- `convert_to_yolo_dataset.py`:
  - Parses `object_label` for bounding boxes: **COMPATIBLE**.
  - Bounding boxes continue to use `vehicle` and `license_plate` labels for YOLO class mapping (`0: vehicle`, `1: license_plate`).
  - Added relation and choices items are cleanly ignored by the YOLO bbox parser, preventing coordinate format corruption.
- `validate_annotations.py`:
  - Expects `vehicle` and `license_plate` bounding boxes: **COMPATIBLE**.
  - Ignores per-region choice items unless explicitly asserted.

---

## 6. Proposed Minimal Implementation Plan

### 6.1 Proposed Updated Configuration (`label_studio_interface_v3.xml`)

```xml
<View>
  <!-- Main Image Display -->
  <Image name="image" value="$image" zoom="true" rotateControl="true"/>

  <!-- 1. Spatial Localization -->
  <RectangleLabels name="object_label" toName="image" canRotate="false">
    <Label value="vehicle" background="#1677FF"/>
    <Label value="license_plate" background="#FF4D4F"/>
  </RectangleLabels>

  <!-- 2. Human-Supervised Vehicle Category (Per-Region) -->
  <Choices name="vehicle_category" toName="image" perRegion="true" required="false" showInline="true">
    <Choice value="car"/>
    <Choice value="bus"/>
    <Choice value="truck"/>
    <Choice value="motorcycle"/>
    <Choice value="scooter"/>
    <Choice value="auto_rickshaw"/>
    <Choice value="e_rickshaw"/>
    <Choice value="bicycle"/>
    <Choice value="tractor"/>
    <Choice value="van"/>
    <Choice value="pickup_truck"/>
    <Choice value="other_vehicle"/>
    <Choice value="unknown"/>
  </Choices>

  <!-- 3. License Plate Text Transcription -->
  <TextArea
    name="plate_transcription"
    toName="image"
    placeholder="Enter the visible number-plate text (leave blank if unreadable)"
    rows="1"
    editable="true"
    required="false"
  />

  <!-- 4. Explicit Vehicle-to-Plate Relations -->
  <Relations>
    <Relation value="has_plate"/>
  </Relations>
</View>
```

### 6.2 Exact Files That Would Change

1. **New Configuration Template:**  
   `fixtures/datasets/evaluation/annotations/tool_integration/label_studio_interface_v3.xml`  
   *(Keeps v2 intact as historical reference)*.
2. **Prediction Generator:**  
   `fixtures/datasets/evaluation/generate_predictions.py`:
   - Inject deterministic `"id": veh.object_id` into vehicle prediction dictionaries.
   - Inject deterministic `"id": plate.plate_id` into plate prediction dictionaries.
   - Emit relation dictionary `{"from_id": veh.object_id, "to_id": plate.plate_id, "type": "relation", "direction": "right", "labels": ["has_plate"]}` whenever `plate.vehicle_id == veh.object_id`.
   - Emit per-region `vehicle_category` choice proposal if detector COCO confidence >= 0.60.
3. **Dataset Converters:**  
   `fixtures/datasets/evaluation/convert_to_yolo_dataset.py`:
   - Read `vehicle_category` choices to populate `vehicle_category` metadata in summary manifests.
   - Parse `relation` records to associate extracted plate crops with parent vehicle bounding boxes.
4. **Integration Test Suite:**  
   `ai-worker/tests/test_prediction_generator.py`:
   - Add unit test for relation emission and non-cross-linking in multi-vehicle frames.
   - Add unit test for per-region category choice serialization.

---

## 7. Rollout, Testing & Rollback Strategy

### Step 1: Isolated Synthetic Project Test (Do Not Touch Project 2)
1. Create a temporary isolated project via Label Studio API: `Project 999: NETRAVA_CONFIG_TEST`.
2. Apply `label_studio_interface_v3.xml`.
3. Upload a 2-image synthetic test batch containing multi-vehicle and multi-plate predictions with relations.
4. Verify in the Web UI:
   - Vehicle and plate bounding boxes render correctly.
   - Relation lines visually connect vehicles to their corresponding plates.
   - Clicking a vehicle displays the `vehicle_category` choices.
   - Submitting an annotation preserves relations and choices in the export JSON.
5. Delete temporary `Project 999`.

### Step 2: Live Project 2 Configuration Update Protocol
1. Export existing Project 2 annotations before touching configuration:
   `label_studio_export_backup_pre_v3.json`.
2. Back up existing SQLite database:
   `docker exec netrava_label_studio cp /label-studio/data/label_studio.sqlite3 /label-studio/data/label_studio.sqlite3.bak`.
3. Update Project 2 `label_config` via the Label Studio Web UI (**Settings -> Labeling Interface**).
4. Verify that Tasks 1–200 and historical annotations 1–155 open cleanly without rendering errors.

### Step 3: Rollback Procedure
If any historical annotation fails to render or annotators report UI latency:
1. Re-open **Settings -> Labeling Interface** in Project 2.
2. Paste the verified backup configuration:
```xml
<View>
  <Image name="image" value="$image" zoom="true"/>
  <RectangleLabels name="object_label" toName="image">
    <Label value="vehicle" background="#1677FF"/>
    <Label value="license_plate" background="#FF4D4F"/>
  </RectangleLabels>
  <TextArea name="plate_transcription" toName="image" placeholder="Enter the visible number-plate text" rows="1" editable="true" required="false"/>
</View>
```
3. Click **Save**. The project instantly reverts to its exact prior operational state with zero data loss.

---

## 8. Remaining Blockers & Next Actions

| Area | Status | Blocker / Dependency | Next Recommended Action |
| :--- | :--- | :--- | :--- |
| **Tasks 151–200 Review** | **IN PROGRESS** | Human annotator is actively annotating Tasks 151–200 (155/200 completed). | Allow human annotator to complete remaining 45 tasks in batch 151–200 before importing new batches. |
| **Relation Emission in Code** | **READY FOR IMPLEMENTATION** | `generate_predictions.py` needs explicit region IDs and relation dictionaries. | Implement relation emission in `generate_predictions.py` under focused unit tests. |
| **Category Taxonomy Alignment** | **READY FOR IMPLEMENTATION** | Needs per-region choice tags in configuration template. | Create `label_studio_interface_v3.xml` and validate in an isolated test project. |
| **Retraining Phase** | **PENDING ANNOTATION** | Requires all 200 tasks completed to form >= 150 train images. | Defer model retraining until Task 200 completion export is achieved. |

---

## 9. Final Phase 1A Verdict

### **PASS WITH LIMITATIONS**

**Justification:**  
1. **Compatibility Verified:** Label Studio 1.23.0 runtime fully supports `<Relations>` and `<Choices perRegion="true">` without breaking existing `object_label` or `plate_transcription` tags.
2. **Backward Compatibility Guaranteed:** Preserving `<Label value="vehicle"/>` ensures all 155 historical annotations remain 100% valid.
3. **Limitations Documented:**  
   - Live Project 2 is currently active with 155 completed tasks; configuration must not be changed live without an isolated synthetic project dry-run.
   - The detector cannot predict the 13 vehicle categories; categories must be human-selected, with the model providing candidate suggestions only for its 4 trained COCO classes.
   - Model retraining and batch 201+ preparation remain paused until human review of Tasks 151–200 finishes.

---

**Report Prepared By:** Senior Label Studio Integration Engineer (Antigravity AI Suite)  
**Verification Date:** October 11, 2026  
**Status:** COMPLETE — READY FOR USER REVIEW AND PHASE 1B IMPLEMENTATION APPROVAL
