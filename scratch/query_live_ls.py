import sqlite3
import json

conn = sqlite3.connect('/label-studio/data/label_studio.sqlite3')
c = conn.cursor()

# Query project 2 completions
rows = c.execute("SELECT id, task_id, result, created_at, lead_time FROM task_completion WHERE project_id = 2").fetchall()
print(f"Total annotation rows: {len(rows)}")

task_to_results = {}
for aid, tid, res_str, created_at, lead_time in rows:
    task_to_results[tid] = json.loads(res_str) if res_str else []

print(f"Unique tasks with annotations: {len(task_to_results)}")
print(f"Min task id: {min(task_to_results.keys())}, Max task id: {max(task_to_results.keys())}")

# Let's check which tasks are missing annotations
all_tasks = [r[0] for r in c.execute("SELECT id FROM task WHERE project_id = 2 ORDER BY id").fetchall()]
print(f"Total tasks in project 2: {len(all_tasks)}")
missing = [t for t in all_tasks if t not in task_to_results]
print(f"Tasks missing annotations: {missing}")

# Check tasks 151-200 specifically
tasks_151_200 = [t for t in all_tasks if t >= 151]
annotated_151_200 = [t for t in tasks_151_200 if t in task_to_results]
print(f"Tasks 151-200: Total={len(tasks_151_200)}, Annotated={len(annotated_151_200)}")

# Count bounding boxes in all annotations
total_veh = 0
total_plt = 0
tasks_with_veh = 0
tasks_with_plt = 0
tasks_with_both = 0
tasks_with_relations = 0
tasks_with_choices = 0
plate_aspect_ratios = []

for tid, res in task_to_results.items():
    has_v = False
    has_p = False
    has_rel = False
    has_c = False
    for item in res:
        rtype = item.get("type")
        val = item.get("value", {})
        if rtype == "rectanglelabels":
            lbls = val.get("rectanglelabels", [])
            w = val.get("width", 0.0)
            h = val.get("height", 0.0)
            if "vehicle" in lbls:
                total_veh += 1
                has_v = True
            if "license_plate" in lbls:
                total_plt += 1
                has_p = True
                if h > 0:
                    plate_aspect_ratios.append(w / h)
        elif rtype == "relation":
            has_rel = True
        elif rtype == "choices":
            has_c = True
    if has_v: tasks_with_veh += 1
    if has_p: tasks_with_plt += 1
    if has_v and has_p: tasks_with_both += 1
    if has_rel: tasks_with_relations += 1
    if has_c: tasks_with_choices += 1

print(f"Live Annotation Summary across all {len(task_to_results)} tasks:")
print(f"  Total Vehicle Boxes: {total_veh} (across {tasks_with_veh} tasks)")
print(f"  Total License Plate Boxes: {total_plt} (across {tasks_with_plt} tasks)")
print(f"  Tasks with both: {tasks_with_both}")
print(f"  Tasks with relations: {tasks_with_relations}")
print(f"  Tasks with choices: {tasks_with_choices}")
if plate_aspect_ratios:
    ar_two_line = [ar for ar in plate_aspect_ratios if ar < 2.5]
    print(f"  Plate aspect ratio < 2.5 (likely 2-line): {len(ar_two_line)} / {len(plate_aspect_ratios)} ({len(ar_two_line)/len(plate_aspect_ratios)*100:.1f}%)")
