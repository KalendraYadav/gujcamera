"""
Test appending missing metadata to an existing annotation in isolated Project 4.
"""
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
        "sample_id": "TEST-STAGE-E"
    }
}
resp = requests.post(f"{BASE_URL}/api/tasks/", headers=HEADERS, json=task_payload)
task_id = resp.json()["id"]

# 2. Save an initial "human" annotation with only boxes and text (simulating Tasks 1-200)
initial_result = [
    {
        "id": "human_box_veh",
        "type": "rectanglelabels",
        "from_name": "object_label",
        "to_name": "image",
        "value": {"x": 5.123456, "y": 10.654321, "width": 80.987654, "height": 70.123456, "rectanglelabels": ["vehicle"]}
    },
    {
        "id": "human_box_plt",
        "type": "rectanglelabels",
        "from_name": "object_label",
        "to_name": "image",
        "value": {"x": 25.111111, "y": 60.222222, "width": 20.333333, "height": 8.444444, "rectanglelabels": ["license_plate"]}
    },
    {
        "id": "human_txt",
        "type": "textarea",
        "from_name": "plate_transcription",
        "to_name": "image",
        "value": {"text": ["GJ01XX9999"]}
    }
]

resp_ann = requests.post(f"{BASE_URL}/api/tasks/{task_id}/annotations/", headers=HEADERS, json={"task": task_id, "result": initial_result})
ann_id = resp_ann.json()["id"]
print(f"Created initial annotation {ann_id} on task {task_id}")

# 3. Fetch annotation back and append ONLY missing metadata
fetched = requests.get(f"{BASE_URL}/api/annotations/{ann_id}/", headers=HEADERS).json()
current_res = fetched["result"]

# Append missing metadata
new_res = list(current_res)
new_res.append({
    "id": "human_box_veh",
    "type": "choices",
    "from_name": "vehicle_category",
    "to_name": "image",
    "value": {"choices": ["car"]}
})
new_res.append({
    "from_id": "human_box_veh",
    "to_id": "human_box_plt",
    "type": "relation",
    "direction": "right",
    "labels": ["has_plate"]
})
new_res.append({
    "from_name": "plate_readability_status",
    "to_name": "image",
    "type": "choices",
    "value": {"choices": ["readable"]}
})

# Update annotation via PATCH
resp_patch = requests.patch(f"{BASE_URL}/api/annotations/{ann_id}/", headers=HEADERS, json={"result": new_res})
print(f"PATCH status: {resp_patch.status_code}")
assert resp_patch.status_code == 200

# 4. Verify updated annotation
updated = requests.get(f"{BASE_URL}/api/annotations/{ann_id}/", headers=HEADERS).json()
up_res = updated["result"]
print(f"Updated result items count: {len(up_res)}")

# Check coordinate preservation
orig_v = next(r for r in up_res if r["id"] == "human_box_veh" and r["type"] == "rectanglelabels")
assert orig_v["value"]["x"] == 5.123456
assert orig_v["value"]["y"] == 10.654321
assert orig_v["value"]["width"] == 80.987654
assert orig_v["value"]["height"] == 70.123456
print("  -> Vehicle box coordinates preserved with exact float precision!")

orig_t = next(r for r in up_res if r["from_name"] == "plate_transcription")
assert orig_t["value"]["text"] == ["GJ01XX9999"]
print("  -> Plate transcription preserved exactly!")

cat_item = next(r for r in up_res if r["id"] == "human_box_veh" and r["from_name"] == "vehicle_category")
assert cat_item["value"]["choices"] == ["car"]
print("  -> Vehicle category backfilled successfully!")

rel_item = next(r for r in up_res if r["type"] == "relation")
assert rel_item["from_id"] == "human_box_veh" and rel_item["to_id"] == "human_box_plt"
assert rel_item["labels"] == ["has_plate"]
print("  -> Relation backfilled successfully!")

print("TEST PASSED: Safe non-destructive metadata backfill verified on Label Studio API!")
