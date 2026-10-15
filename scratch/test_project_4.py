import requests

BASE_URL = "http://localhost:8080"
JWT = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0b2tlbl90eXBlIjoiYWNjZXNzIiwiZXhwIjoxNzkxNjk4Mjg1LCJpYXQiOjE3OTE2OTc5ODUsImp0aSI6IjI1MTY0M2I3MWRjZTRkYzM5NWIzYjUyNmI5MzI4Mjc2IiwidXNlcl9pZCI6IjEifQ.5s7rFvHMukJ2P0Uo9IWBpRmZ3tCJ7doCCIq0VesKwxo"
HEADERS = {"Authorization": f"Bearer {JWT}", "Content-Type": "application/json"}

cfg = """<View>
  <Image name="image" value="$image" zoom="true"/>

  <Header value="1. Bounding Boxes" size="5"/>
  <RectangleLabels name="object_label" toName="image">
    <Label value="vehicle" background="#1D4ED8"/>
    <Label value="license_plate" background="#DC2626"/>
  </RectangleLabels>

  <Header value="2. Vehicle Category" size="5"/>
  <Choices name="vehicle_category" toName="image" perRegion="true">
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
    <Choice value="pickup"/>
    <Choice value="other"/>
    <Choice value="unknown"/>
  </Choices>

  <Header value="3. Plate Transcription" size="5"/>
  <TextArea name="plate_transcription" toName="image" rows="1" editable="true"/>

  <Header value="4. Relations" size="5"/>
  <Relations>
    <Relation value="has_plate"/>
  </Relations>
</View>"""

resp = requests.patch(f"{BASE_URL}/api/projects/4/", headers=HEADERS, json={"label_config": cfg})
print("Config update status:", resp.status_code)
if resp.status_code != 200:
    print("Error:", resp.text)
else:
    print("Config updated successfully on Project 4!")
