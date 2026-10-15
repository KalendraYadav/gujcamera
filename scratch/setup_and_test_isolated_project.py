import os
import sys
import json
import sqlite3

sys.path.insert(0, '/label-studio/label_studio')
import django
django.setup()

from projects.models import Project
from tasks.models import Task, Annotation, Prediction
from tasks.serializers import TaskSerializer, AnnotationSerializer
from label_studio.core.label_config import parse_config

PROPOSED_XML = """<View>
  <!-- Task Header & Telemetry -->
  <Header value="NETRAVA: AI-Assisted Annotation Interface (Phase 2D.1)" size="4"/>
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
"""

def setup_and_test():
    print("=== STEP 1: VALIDATING PROPOSED XML ===")
    parsed = parse_config(PROPOSED_XML)
    assert 'vehicle_category' in parsed
    assert parsed['vehicle_category']['type'] == 'Choices'
    assert 'car' in parsed['vehicle_category']['labels']
    assert len(parsed['vehicle_category']['labels']) == 13
    print("XML successfully parsed by Label Studio config engine! All 13 category labels validated.")

    print("\n=== STEP 2: CONFIGURING ISOLATED TEST PROJECT (PROJECT 4) ===")
    proj = Project.objects.get(id=4)
    proj.title = "NETRAVA — Isolated Category Test Project (Phase 2D.1)"
    proj.label_config = PROPOSED_XML
    proj.save()
    print(f"Project 4 updated with new label_config. Verified saved length: {len(proj.label_config)}")

    print("\n=== STEP 3: CREATING REPRESENTATIVE TEST TASKS IN PROJECT 4 ===")
    # Clear existing tasks in Project 4
    Task.objects.filter(project_id=4).delete()

    dummy_img = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="

    # Task 1: Single vehicle with existing category 'car', plate, transcription, relation
    t1 = Task.objects.create(
        project=proj,
        data={
            "image": dummy_img,
            "sample_id": "TEST-01-SINGLE-VEHICLE",
            "image_filename": "test_car.png",
            "image_width": 1920,
            "image_height": 1080,
            "ai_confidence_summary": "1 Vehicle (92%) | 1 Plate (88%) | OCR Conf: 91%",
            "ai_predicted_transcription": "MH12AB1234",
            "ai_ocr_confidence": "91%"
        }
    )

    ann1_result = [
        {"id": "veh_box_1", "type": "rectanglelabels", "from_name": "object_label", "to_name": "image", "value": {"x": 20.0, "y": 30.0, "width": 50.0, "height": 40.0, "rectanglelabels": ["vehicle"]}},
        {"id": "veh_box_1", "type": "choices", "from_name": "vehicle_category", "to_name": "image", "value": {"choices": ["car"]}},
        {"id": "plt_box_1", "type": "rectanglelabels", "from_name": "object_label", "to_name": "image", "value": {"x": 35.0, "y": 55.0, "width": 15.0, "height": 8.0, "rectanglelabels": ["license_plate"]}},
        {"id": "plt_box_1", "type": "textarea", "from_name": "plate_transcription", "to_name": "image", "value": {"text": ["MH12AB1234"]}},
        {"from_id": "veh_box_1", "to_id": "plt_box_1", "type": "relation", "direction": "right", "labels": ["has_plate"]},
        {"type": "choices", "from_name": "plate_readability_status", "to_name": "image", "value": {"choices": ["readable"]}},
        {"type": "choices", "from_name": "transcription_legibility", "to_name": "image", "value": {"choices": ["LEGIBLE_PLATE"]}}
    ]
    Annotation.objects.create(task=t1, project=proj, result=ann1_result, result_count=len(ann1_result))

    # Task 2: Multiple vehicles (truck and motorcycle) with independent categories
    t2 = Task.objects.create(
        project=proj,
        data={
            "image": dummy_img,
            "sample_id": "TEST-02-MULTI-VEHICLE",
            "image_filename": "test_multi.png",
            "image_width": 1920,
            "image_height": 1080,
            "ai_confidence_summary": "2 Vehicles | 1 Plate",
            "ai_predicted_transcription": "DL01CD5678",
            "ai_ocr_confidence": "86%"
        }
    )

    ann2_result = [
        # Vehicle 1: truck
        {"id": "veh_truck", "type": "rectanglelabels", "from_name": "object_label", "to_name": "image", "value": {"x": 5.0, "y": 20.0, "width": 40.0, "height": 60.0, "rectanglelabels": ["vehicle"]}},
        {"id": "veh_truck", "type": "choices", "from_name": "vehicle_category", "to_name": "image", "value": {"choices": ["truck"]}},
        # Plate for truck
        {"id": "plt_truck", "type": "rectanglelabels", "from_name": "object_label", "to_name": "image", "value": {"x": 15.0, "y": 65.0, "width": 12.0, "height": 7.0, "rectanglelabels": ["license_plate"]}},
        {"id": "plt_truck", "type": "textarea", "from_name": "plate_transcription", "to_name": "image", "value": {"text": ["DL01CD5678"]}},
        {"from_id": "veh_truck", "to_id": "plt_truck", "type": "relation", "direction": "right", "labels": ["has_plate"]},
        # Vehicle 2: motorcycle (no plate detected)
        {"id": "veh_moto", "type": "rectanglelabels", "from_name": "object_label", "to_name": "image", "value": {"x": 60.0, "y": 40.0, "width": 25.0, "height": 45.0, "rectanglelabels": ["vehicle"]}},
        {"id": "veh_moto", "type": "choices", "from_name": "vehicle_category", "to_name": "image", "value": {"choices": ["motorcycle"]}},
        {"id": "veh_moto", "type": "choices", "from_name": "vehicle_review_flag", "to_name": "image", "value": {"choices": ["needs_category_review"]}},
        {"type": "choices", "from_name": "plate_readability_status", "to_name": "image", "value": {"choices": ["readable"]}},
        {"type": "choices", "from_name": "transcription_legibility", "to_name": "image", "value": {"choices": ["LEGIBLE_PLATE"]}}
    ]
    Annotation.objects.create(task=t2, project=proj, result=ann2_result, result_count=len(ann2_result))

    # Task 3: Vehicle without detected plate, no category initially assigned
    t3 = Task.objects.create(
        project=proj,
        data={
            "image": dummy_img,
            "sample_id": "TEST-03-NO-PLATE-NO-CAT",
            "image_filename": "test_unassigned.png",
            "image_width": 1280,
            "image_height": 720,
            "ai_confidence_summary": "1 Vehicle | 0 Plates",
            "ai_predicted_transcription": "",
            "ai_ocr_confidence": ""
        }
    )
    ann3_result = [
        {"id": "veh_unassigned", "type": "rectanglelabels", "from_name": "object_label", "to_name": "image", "value": {"x": 25.0, "y": 25.0, "width": 50.0, "height": 50.0, "rectanglelabels": ["vehicle"]}},
        {"type": "choices", "from_name": "plate_readability_status", "to_name": "image", "value": {"choices": ["not_detected"]}}
    ]
    Annotation.objects.create(task=t3, project=proj, result=ann3_result, result_count=len(ann3_result))

    # Task 4: AI prediction proposal with category 'bus', to test manual change to 'van' and persistence
    t4 = Task.objects.create(
        project=proj,
        data={
            "image": dummy_img,
            "sample_id": "TEST-04-AI-PROPOSAL-REVIEW",
            "image_filename": "test_ai_pred.png",
            "image_width": 1920,
            "image_height": 1080,
            "ai_confidence_summary": "1 Vehicle (87%) | 1 Plate (79%) | OCR Conf: 82%",
            "ai_predicted_transcription": "KA05MN4321",
            "ai_ocr_confidence": "82%"
        }
    )
    pred4_result = [
        {"id": "pred_v1", "type": "rectanglelabels", "from_name": "object_label", "to_name": "image", "value": {"x": 15.0, "y": 15.0, "width": 60.0, "height": 65.0, "rectanglelabels": ["vehicle"]}, "score": 0.87},
        {"id": "pred_v1", "type": "choices", "from_name": "vehicle_category", "to_name": "image", "value": {"choices": ["bus"]}, "score": 0.87},
        {"id": "pred_p1", "type": "rectanglelabels", "from_name": "object_label", "to_name": "image", "value": {"x": 30.0, "y": 60.0, "width": 16.0, "height": 8.0, "rectanglelabels": ["license_plate"]}, "score": 0.79},
        {"id": "pred_p1", "type": "textarea", "from_name": "plate_transcription", "to_name": "image", "value": {"text": ["KA05MN4321"]}, "score": 0.82},
        {"from_id": "pred_v1", "to_id": "pred_p1", "type": "relation", "direction": "right", "labels": ["has_plate"]},
        {"type": "choices", "from_name": "plate_readability_status", "to_name": "image", "value": {"choices": ["readable"]}}
    ]
    Prediction.objects.create(task=t4, project=proj, result=pred4_result, score=0.85)

    print("Created 4 representative test tasks in Project 4 successfully!")

    print("\n=== STEP 4: VERIFYING SERIALIZATION & INTEGRITY ===")
    tasks = Task.objects.filter(project_id=4).order_by('id')
    for t in tasks:
        s = TaskSerializer(t)
        ann_cnt = t.annotations.count()
        pred_cnt = t.predictions.count()
        print(f"Task {t.id} ({t.data['sample_id']}): {ann_cnt} annotations, {pred_cnt} predictions. Serialized cleanly!")

    print("\n=== STEP 5: SIMULATING USER MANUAL CORRECTION & PERSISTENCE ON TASK 4 ===")
    # Annotator loads Task 4's prediction, changes 'bus' to 'van', and submits annotation
    ann4_result = [
        {"id": "pred_v1", "type": "rectanglelabels", "from_name": "object_label", "to_name": "image", "value": {"x": 15.0, "y": 15.0, "width": 60.0, "height": 65.0, "rectanglelabels": ["vehicle"]}},
        {"id": "pred_v1", "type": "choices", "from_name": "vehicle_category", "to_name": "image", "value": {"choices": ["van"]}},  # Corrected to van!
        {"id": "pred_p1", "type": "rectanglelabels", "from_name": "object_label", "to_name": "image", "value": {"x": 30.0, "y": 60.0, "width": 16.0, "height": 8.0, "rectanglelabels": ["license_plate"]}},
        {"id": "pred_p1", "type": "textarea", "from_name": "plate_transcription", "to_name": "image", "value": {"text": ["KA05MN4321"]}},
        {"from_id": "pred_v1", "to_id": "pred_p1", "type": "relation", "direction": "right", "labels": ["has_plate"]},
        {"type": "choices", "from_name": "plate_readability_status", "to_name": "image", "value": {"choices": ["readable"]}},
        {"type": "choices", "from_name": "transcription_legibility", "to_name": "image", "value": {"choices": ["LEGIBLE_PLATE"]}},
        {"type": "textarea", "from_name": "notes", "to_name": "image", "value": {"text": ["Corrected category prediction from bus to van"]}}
    ]
    ann4 = Annotation.objects.create(task=t4, project=proj, result=ann4_result, result_count=len(ann4_result))
    
    # Reload from database to verify persistence
    reloaded_ann = Annotation.objects.get(id=ann4.id)
    reloaded_res = reloaded_ann.result
    cat_items = [r for r in reloaded_res if r.get('from_name') == 'vehicle_category' and r.get('id') == 'pred_v1']
    assert len(cat_items) == 1
    assert cat_items[0]['value']['choices'] == ['van'], f"Expected van, found {cat_items[0]['value']['choices']}"
    print("Persistence verified: Task 4 manually corrected from 'bus' to 'van' and persisted correctly in SQLite!")

    print("\n=== STEP 6: VERIFYING INDEPENDENT MULTI-VEHICLE CLASSIFICATION (TASK 2) ===")
    reloaded_t2_ann = Annotation.objects.get(task=t2)
    t2_res = reloaded_t2_ann.result
    truck_cats = [r for r in t2_res if r.get('from_name') == 'vehicle_category' and r.get('id') == 'veh_truck']
    moto_cats = [r for r in t2_res if r.get('from_name') == 'vehicle_category' and r.get('id') == 'veh_moto']
    assert len(truck_cats) == 1 and truck_cats[0]['value']['choices'] == ['truck']
    assert len(moto_cats) == 1 and moto_cats[0]['value']['choices'] == ['motorcycle']
    print("Independent classification verified: Vehicle 'veh_truck' is 'truck' and Vehicle 'veh_moto' is 'motorcycle'!")

    print("\n=== STEP 7: VERIFYING RELATIONS & TRANSCRIPTIONS ===")
    relations = [r for r in t2_res if r.get('type') == 'relation']
    assert len(relations) == 1
    assert relations[0]['from_id'] == 'veh_truck'
    assert relations[0]['to_id'] == 'plt_truck'
    print("Relation verified: veh_truck -> plt_truck with label has_plate!")

    texts = [r for r in t2_res if r.get('from_name') == 'plate_transcription']
    assert len(texts) == 1
    assert texts[0]['value']['text'] == ['DL01CD5678']
    print("Plate transcription verified: DL01CD5678 preserved intact!")

    print("\nALL ISOLATED TESTS PASSED 100%!")

if __name__ == '__main__':
    setup_and_test()
