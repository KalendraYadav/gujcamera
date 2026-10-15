import sqlite3
import json
from collections import Counter

conn = sqlite3.connect('/label-studio/data/label_studio.sqlite3')
c = conn.cursor()

# Get all 300 tasks
tasks = c.execute('SELECT id, data, project_id, created_at FROM task WHERE project_id = 2 ORDER BY id').fetchall()
print(f"Total tasks in Project 2: {len(tasks)}")

# Get all annotations
ann_rows = c.execute('SELECT id, task_id, result, created_at, updated_at, lead_time, completed_by_id FROM task_completion WHERE project_id = 2 ORDER BY task_id').fetchall()
print(f"Total annotation records: {len(ann_rows)}")

# Get all predictions
pred_rows = c.execute('SELECT id, task_id, result, score, model_version, created_at FROM prediction WHERE task_id IN (SELECT id FROM task WHERE project_id = 2) ORDER BY task_id').fetchall()
print(f"Total prediction records: {len(pred_rows)}")

task_to_ann = {}
for aid, tid, res_str, created_at, updated_at, lead_time, uid in ann_rows:
    res = json.loads(res_str) if res_str else []
    task_to_ann[tid] = {
        "annotation_id": aid,
        "result": res,
        "created_at": created_at,
        "updated_at": updated_at,
        "lead_time": lead_time,
        "completed_by_id": uid
    }

task_to_pred = {}
for pid, tid, res_str, score, model_ver, created_at in pred_rows:
    res = json.loads(res_str) if res_str else []
    task_to_pred[tid] = {
        "prediction_id": pid,
        "result": res,
        "score": score,
        "model_version": model_ver,
        "created_at": created_at
    }

print("\n--- TASK BREAKDOWN ---")
print(f"Tasks 1-200 with human annotation: {len([t for t in range(1, 201) if t in task_to_ann])}")
print(f"Tasks 1-200 missing human annotation: {[t for t in range(1, 201) if t not in task_to_ann]}")
print(f"Tasks 201-300 with human annotation: {len([t for t in range(201, 301) if t in task_to_ann])}")
print(f"Tasks 201-300 with prediction: {len([t for t in range(201, 301) if t in task_to_pred])}")
print(f"Tasks 1-200 with prediction: {len([t for t in range(1, 201) if t in task_to_pred])}")

# Analyze Annotations in Tasks 1-200
veh_box_count = 0
plt_box_count = 0
cat_count = 0
transcription_count = 0
rel_count = 0
readability_count = 0
legibility_count = 0
notes_count = 0

tasks_with_transcription = 0

for tid in range(1, 201):
    if tid not in task_to_ann:
        continue
    res = task_to_ann[tid]["result"]
    has_text = False
    for item in res:
        itype = item.get("type")
        fn = item.get("from_name")
        val = item.get("value", {})
        if itype == "rectanglelabels":
            labels = val.get("rectanglelabels", [])
            if "vehicle" in labels:
                veh_box_count += 1
            if "license_plate" in labels:
                plt_box_count += 1
        elif fn == "vehicle_category":
            cat_count += 1
        elif fn == "plate_transcription":
            text = val.get("text", [])
            if text and text[0].strip():
                transcription_count += 1
                has_text = True
        elif itype == "relation":
            rel_count += 1
        elif fn == "plate_readability_status":
            readability_count += 1
        elif fn == "transcription_legibility":
            legibility_count += 1
        elif fn == "notes":
            notes_count += 1
    if has_text:
        tasks_with_transcription += 1

print("\n--- ANNOTATIONS AUDIT (Tasks 1-200) ---")
print(f"Total vehicle bounding boxes: {veh_box_count}")
print(f"Total plate bounding boxes  : {plt_box_count}")
print(f"Existing vehicle category choices: {cat_count}")
print(f"Existing plate transcriptions    : {transcription_count} across {tasks_with_transcription} tasks")
print(f"Existing relations               : {rel_count}")
print(f"Existing plate_readability_status: {readability_count}")
print(f"Existing transcription_legibility: {legibility_count}")
print(f"Existing notes                   : {notes_count}")

# Check tasks 201-300 predictions
pred_veh = 0
pred_plt = 0
pred_cat = 0
pred_text = 0
pred_rel = 0
pred_readability = 0

for tid in range(201, 301):
    if tid not in task_to_pred:
        continue
    res = task_to_pred[tid]["result"]
    for item in res:
        itype = item.get("type")
        fn = item.get("from_name")
        val = item.get("value", {})
        if itype == "rectanglelabels":
            labels = val.get("rectanglelabels", [])
            if "vehicle" in labels:
                pred_veh += 1
            if "license_plate" in labels:
                pred_plt += 1
        elif fn == "vehicle_category":
            pred_cat += 1
        elif fn == "plate_transcription":
            pred_text += 1
        elif itype == "relation":
            pred_rel += 1
        elif fn == "plate_readability_status":
            pred_readability += 1

print("\n--- PREDICTIONS AUDIT (Tasks 201-300) ---")
print(f"Predicted vehicle boxes: {pred_veh}")
print(f"Predicted plate boxes  : {pred_plt}")
print(f"Predicted categories   : {pred_cat}")
print(f"Predicted text         : {pred_text}")
print(f"Predicted relations    : {pred_rel}")
print(f"Predicted readability  : {pred_readability}")
