import sys
sys.path.insert(0, '/label-studio/label_studio')
import django
django.setup()

from label_studio.core.label_config import parse_config

xml_candidate_1 = """<View>
  <Header value="NETRAVA: AI-Assisted Annotation Interface (Phase 2D)" size="4"/>
  <Text name="task_metadata" value="Sample ID: $sample_id | File: $image_filename | Resolution: $image_width x $image_height" underline="true"/>
  <Text name="ai_telemetry" value="AI Guidance: $ai_confidence_summary | AI Predicted Plate: $ai_predicted_transcription | OCR Conf: $ai_ocr_confidence"/>

  <Image name="image" value="$image" zoom="true" zoomBy="1.5" rotateControl="true"/>

  <Header value="1. Spatial Localization (Bounding Boxes)" size="5"/>
  <RectangleLabels name="object_label" toName="image" canRotate="false">
    <Label value="vehicle" background="#1D4ED8"/>
    <Label value="license_plate" background="#DC2626"/>
  </RectangleLabels>

  <View visibleWhen="no-region-selected">
    <Header value="2. Vehicle Category (Per-Region)" size="5"/>
    <Text value="Click or select any vehicle bounding box on the image to view or change its category." style="color: #6B7280; font-style: italic;"/>
  </View>

  <View visibleWhen="region-selected" whenTagName="object_label" whenLabelValue="vehicle">
    <Header value="2. Vehicle Category (Selected Vehicle)" size="5"/>
    <Choices name="vehicle_category" toName="image" perRegion="true" layout="select" required="false">
      <Choice value="car" hint="Passenger car / sedan / hatchback / SUV"/>
      <Choice value="bus" hint="Public transit or private bus / minibus"/>
      <Choice value="truck" hint="Heavy commercial lorry / cargo truck"/>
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
    <Choices name="vehicle_review_flag" toName="image" perRegion="true" required="false" showInline="true">
      <Choice value="needs_category_review" hint="Flag vehicle category for senior review"/>
    </Choices>
  </View>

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
</View>
"""

try:
    parsed = parse_config(xml_candidate_1)
    print("Candidate 1 parsed successfully!")
    print("Tags in parsed config:", list(parsed.keys()))
except Exception as e:
    print("Error parsing candidate 1:", e)
