import sys
sys.path.insert(0, '/label-studio/label_studio')
import django
django.setup()

from projects.models import Project
from tasks.models import Task, Annotation, Prediction
from tasks.serializers import TaskSerializer, AnnotationSerializer
from label_studio.core.label_config import validate_label_config, parse_config

xml_candidate_repair = """<View>
  <Header value="NETRAVA: AI-Assisted Annotation Interface (Phase 2D)" size="4"/>
  <Text name="task_metadata" value="Sample ID: $sample_id | File: $image_filename | Resolution: $image_width x $image_height" underline="true"/>
  <Text name="ai_telemetry" value="AI Guidance: $ai_confidence_summary | AI Predicted Plate: $ai_predicted_transcription | OCR Conf: $ai_ocr_confidence"/>

  <Image name="image" value="$image" zoom="true" zoomBy="1.5" rotateControl="true"/>

  <Header value="1. Spatial Localization (Bounding Boxes)" size="5"/>
  <RectangleLabels name="object_label" toName="image" canRotate="false">
    <Label value="vehicle" background="#1D4ED8"/>
    <Label value="license_plate" background="#DC2626"/>
  </RectangleLabels>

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

  <Header value="3. Plate Readability &amp; Review Status" size="5"/>
  <Choices name="plate_readability_status" toName="image" required="false" showInline="true">
    <Choice value="readable" hint="Plate is clear and fully legible"/>
    <Choice value="partially_readable" hint="Plate is partially legible"/>
    <Choice value="unreadable" hint="Plate is visible but completely unreadable"/>
    <Choice value="not_detected" hint="No plate is present or detected on vehicle"/>
    <Choice value="needs_review" hint="Plate requires secondary verification"/>
  </Choices>

  <Header value="4. Legacy Legibility Status" size="5"/>
  <Choices name="transcription_legibility" toName="image" required="false" showInline="true">
    <Choice value="LEGIBLE_PLATE" hint="Characters are legible"/>
    <Choice value="UNREADABLE_PLATE" hint="Characters are unreadable"/>
  </Choices>

  <Header value="5. Number-Plate Text Transcription" size="5"/>
  <TextArea name="plate_transcription" toName="image" rows="1" editable="true" required="false" placeholder="Type or correct license plate number (leave empty if unreadable)..."/>

  <Header value="6. Vehicle-to-Plate Relations" size="5"/>
  <Relations>
    <Relation value="has_plate"/>
  </Relations>

  <Header value="7. Human Review Notes" size="5"/>
  <TextArea name="notes" toName="image" rows="2" required="false" placeholder="Optional observations, ambiguity notes, or second-review reasoning..."/>
</View>"""

def test_isolated_repair():
    print("=== TEST 1: VALIDATING SCHEMA WITH validate_label_config ===")
    validate_label_config(xml_candidate_repair)
    print("validate_label_config passed without errors!")

    print("\n=== TEST 2: APPLYING REPAIR XML TO PROJECT 4 ===")
    p4 = Project.objects.get(id=4)
    p4.label_config = xml_candidate_repair
    p4.save()
    p4.refresh_from_db()
    assert p4.label_config == xml_candidate_repair
    print("Project 4 label_config updated and reloaded cleanly!")

    print("\n=== TEST 3: VERIFYING ALL TASKS IN PROJECT 4 SERIALIZE CLEANLY ===")
    tasks = Task.objects.filter(project_id=4).order_by('id')
    for t in tasks:
        s = TaskSerializer(t)
        assert s.data is not None
        for ann in t.annotations.all():
            anns = AnnotationSerializer(ann)
            assert anns.data is not None
        print(f"Task {t.id} ({t.data.get('sample_id')}) serialized without errors!")

    print("\n=== TEST 4: SIMULATING CATEGORY PERSISTENCE & EDITABILITY ===")
    t = tasks.first()
    ann = t.annotations.first()
    res = list(ann.result)
    
    # Update category from car to truck
    for item in res:
        if item.get('from_name') == 'vehicle_category':
            item['value']['choices'] = ['truck']
    ann.result = res
    ann.save()

    # Reload from database
    ann.refresh_from_db()
    updated_cat = [item for item in ann.result if item.get('from_name') == 'vehicle_category'][0]
    assert updated_cat['value']['choices'] == ['truck']
    print("Category change to 'truck' persisted successfully!")

    print("\nALL ISOLATED REPAIR TESTS PASSED 100%!")

if __name__ == '__main__':
    test_isolated_repair()
