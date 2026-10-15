import requests
import json

BASE_URL = "http://localhost:8080"
JWT = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0b2tlbl90eXBlIjoiYWNjZXNzIiwiZXhwIjoxNzkxNjk4Mjg1LCJpYXQiOjE3OTE2OTc5ODUsImp0aSI6IjI1MTY0M2I3MWRjZTRkYzM5NWIzYjUyNmI5MzI4Mjc2IiwidXNlcl9pZCI6IjEifQ.5s7rFvHMukJ2P0Uo9IWBpRmZ3tCJ7doCCIq0VesKwxo"
HEADERS = {"Authorization": f"Bearer {JWT}", "Content-Type": "application/json"}

# 1. Create a task in Project 4
task_payload = {
    "project": 4,
    "data": {
        "image": "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==",
        "sample_id": "TEST-001"
    }
}
resp = requests.post(f"{BASE_URL}/api/tasks/", headers=HEADERS, json=task_payload)
print("Create task status:", resp.status_code)
task = resp.json()
task_id = task["id"]
print("Created Task ID:", task_id)

# 2. Create an annotation simulating manual user annotation:
# - vehicle box
# - vehicle category
# - license plate box
# - plate transcription
# - relation vehicle -> license_plate
ann_result = [
    {
        "id": "v_manual_1",
        "type": "rectanglelabels",
        "from_name": "object_label",
        "to_name": "image",
        "value": {
            "x": 10.0,
            "y": 15.0,
            "width": 60.0,
            "height": 50.0,
            "rectanglelabels": ["vehicle"]
        }
    },
    {
        "id": "v_manual_1",
        "type": "choices",
        "from_name": "vehicle_category",
        "to_name": "image",
        "value": {
            "choices": ["truck"]
        }
    },
    {
        "id": "p_manual_1",
        "type": "rectanglelabels",
        "from_name": "object_label",
        "to_name": "image",
        "value": {
            "x": 20.0,
            "y": 45.0,
            "width": 15.0,
            "height": 8.0,
            "rectanglelabels": ["license_plate"]
        }
    },
    {
        "id": "p_manual_1",
        "type": "textarea",
        "from_name": "plate_transcription",
        "to_name": "image",
        "value": {
            "text": ["GJ01CD5678"]
        }
    },
    {
        "from_id": "v_manual_1",
        "to_id": "p_manual_1",
        "type": "relation",
        "direction": "right",
        "labels": ["has_plate"]
    }
]

ann_payload = {
    "task": task_id,
    "result": ann_result,
    "lead_time": 12.5
}

resp_ann = requests.post(f"{BASE_URL}/api/tasks/{task_id}/annotations/", headers=HEADERS, json=ann_payload)
print("Save annotation status:", resp_ann.status_code)
ann = resp_ann.json()
ann_id = ann["id"]
print("Created Annotation ID:", ann_id)

# 3. Reopen / Fetch task and annotation to verify persistence
resp_get = requests.get(f"{BASE_URL}/api/annotations/{ann_id}/", headers=HEADERS)
print("Fetch annotation status:", resp_get.status_code)
fetched_ann = resp_get.json()
fetched_res = fetched_ann.get("result", [])
print(f"Fetched {len(fetched_res)} items in annotation:")

rel_found = False
cat_found = False
ocr_found = False

for item in fetched_res:
    itype = item.get("type")
    if itype == "relation":
        print(f"  RELATION: from={item.get('from_id')} -> to={item.get('to_id')}, direction={item.get('direction')}, labels={item.get('labels')}")
        if item.get("from_id") == "v_manual_1" and item.get("to_id") == "p_manual_1" and item.get("labels") == ["has_plate"]:
            rel_found = True
    elif item.get("from_name") == "vehicle_category":
        print(f"  CATEGORY: id={item.get('id')}, choices={item.get('value', {}).get('choices')}")
        if item.get("value", {}).get("choices") == ["truck"]:
            cat_found = True
    elif item.get("from_name") == "plate_transcription":
        print(f"  TRANSCRIPTION: id={item.get('id')}, text={item.get('value', {}).get('text')}")
        if item.get("value", {}).get("text") == ["GJ01CD5678"]:
            ocr_found = True

assert rel_found, "Relation did not persist!"
assert cat_found, "Vehicle category did not persist!"
assert ocr_found, "Plate transcription did not persist!"
print("PERSISTENCE VERIFICATION PASSED 100%!")
