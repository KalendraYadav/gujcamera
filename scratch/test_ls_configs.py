import os
from label_studio.core.label_config import validate_label_config, parse_config

test_configs = [
    ("basic_per_region", """<View>
      <Image name="image" value="$image"/>
      <RectangleLabels name="object_label" toName="image">
        <Label value="vehicle" background="#1677FF"/>
        <Label value="license_plate" background="#FF4D4F"/>
      </RectangleLabels>
      <Choices name="vehicle_category" toName="image" perRegion="true">
        <Choice value="car"/>
        <Choice value="bus"/>
      </Choices>
    </View>"""),
    ("layout_select", """<View>
      <Image name="image" value="$image"/>
      <RectangleLabels name="object_label" toName="image">
        <Label value="vehicle" background="#1677FF"/>
        <Label value="license_plate" background="#FF4D4F"/>
      </RectangleLabels>
      <Choices name="vehicle_category" toName="image" perRegion="true" layout="select">
        <Choice value="car"/>
        <Choice value="bus"/>
      </Choices>
    </View>"""),
    ("relations_basic", """<View>
      <Image name="image" value="$image"/>
      <RectangleLabels name="object_label" toName="image">
        <Label value="vehicle" background="#1677FF"/>
        <Label value="license_plate" background="#FF4D4F"/>
      </RectangleLabels>
      <Relations>
        <Relation value="has_plate"/>
      </Relations>
    </View>"""),
    ("relations_show_labels", """<View>
      <Image name="image" value="$image"/>
      <RectangleLabels name="object_label" toName="image">
        <Label value="vehicle" background="#1677FF"/>
        <Label value="license_plate" background="#FF4D4F"/>
      </RectangleLabels>
      <Relations showLabels="true">
        <Relation value="has_plate"/>
      </Relations>
    </View>"""),
    ("direction_relations", """<View>
      <Image name="image" value="$image"/>
      <RectangleLabels name="object_label" toName="image">
        <Label value="vehicle" background="#1677FF"/>
        <Label value="license_plate" background="#FF4D4F"/>
      </RectangleLabels>
      <Relations>
        <Relation value="has_plate"/>
      </Relations>
    </View>"""),
]

for name, cfg in test_configs:
    try:
        validate_label_config(cfg)
        parsed = parse_config(cfg)
        print(f"Config '{name}': VALID! Tags: {list(parsed.keys())}")
    except Exception as e:
        print(f"Config '{name}': INVALID! Reason: {e}")
