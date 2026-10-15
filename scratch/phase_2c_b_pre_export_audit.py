import hashlib
import json
import sqlite3

conn = sqlite3.connect('/label-studio/data/label_studio.sqlite3')
c = conn.cursor()

# Project details
p = c.execute("SELECT id, title, label_config, created_at FROM project WHERE id = 2").fetchone()
pid, title, lconfig, created_at = p
config_sha256 = hashlib.sha256(lconfig.encode("utf-8")).hexdigest()

print(f"Project ID: {pid}")
print(f"Title: {title}")
print(f"Created: {created_at}")
print(f"Label Config SHA-256: {config_sha256}")
print(f"Label Config Length: {len(lconfig)} characters")

# Task count
total_tasks = c.execute("SELECT count(*) FROM task WHERE project_id = 2").fetchone()[0]
all_task_ids = sorted([r[0] for r in c.execute("SELECT id FROM task WHERE project_id = 2").fetchall()])

# Completions
comp_rows = c.execute("""
    SELECT tc.id, tc.task_id, tc.result, tc.created_at, tc.completed_by_id, tc.was_cancelled
    FROM task_completion tc
    WHERE tc.project_id = 2
    ORDER BY tc.task_id
""").fetchall()

completed_task_ids = sorted(list(set(r[1] for r in comp_rows)))
uncompleted_task_ids = sorted([tid for tid in all_task_ids if tid not in completed_task_ids])

print(f"\nTask Accounting:")
print(f"  Total Tasks: {total_tasks} (ID range: {min(all_task_ids)} to {max(all_task_ids)})")
print(f"  Completed Tasks: {len(completed_task_ids)}")
print(f"  Uncompleted Tasks: {len(uncompleted_task_ids)} -> {uncompleted_task_ids}")

# Analyze completions content
veh_boxes = 0
plt_boxes = 0
tasks_with_veh = 0
tasks_with_plt = 0
tasks_with_both = 0
tasks_with_rel = 0
tasks_with_choice = 0
cancelled_count = 0

for cid, tid, res_str, cat, uid, was_canc in comp_rows:
    if was_canc:
        cancelled_count += 1
    res = json.loads(res_str) if res_str else []
    has_v = False
    has_p = False
    has_r = False
    has_ch = False
    for item in res:
        rtype = item.get("type")
        val = item.get("value", {})
        if rtype == "rectanglelabels":
            lbls = val.get("rectanglelabels", [])
            if "vehicle" in lbls:
                veh_boxes += 1
                has_v = True
            if "license_plate" in lbls:
                plt_boxes += 1
                has_p = True
        elif rtype == "relation":
            has_r = True
        elif rtype == "choices":
            has_ch = True
    if has_v: tasks_with_veh += 1
    if has_p: tasks_with_plt += 1
    if has_v and has_p: tasks_with_both += 1
    if has_r: tasks_with_rel += 1
    if has_ch: tasks_with_choice += 1

print(f"\nAnnotation Content across {len(comp_rows)} completion records:")
print(f"  Cancelled completions: {cancelled_count}")
print(f"  Total Vehicle Boxes: {veh_boxes} across {tasks_with_veh} tasks")
print(f"  Total License Plate Boxes: {plt_boxes} across {tasks_with_plt} tasks")
print(f"  Tasks with both: {tasks_with_both}")
print(f"  Tasks with relations: {tasks_with_rel}")
print(f"  Tasks with choices: {tasks_with_choice}")

# Inspect uncompleted tasks (116, 127, 191-200)
print(f"\nInspect Uncompleted Tasks:")
for tid in uncompleted_task_ids:
    t_row = c.execute("SELECT id, data FROM task WHERE id = ?", (tid,)).fetchone()
    if t_row:
        t_data = json.loads(t_row[1])
        img_name = t_data.get("image_filename", "N/A")
        # Check predictions
        preds = c.execute("SELECT result FROM prediction WHERE task_id = ?", (tid,)).fetchall()
        pred_veh = 0
        pred_plt = 0
        for pr in preds:
            p_res = json.loads(pr[0]) if pr[0] else []
            for item in p_res:
                lbls = item.get("value", {}).get("rectanglelabels", [])
                if "vehicle" in lbls: pred_veh += 1
                if "license_plate" in lbls: pred_plt += 1
        print(f"  Task {tid} ({img_name}): Predictions: {pred_veh} veh, {pred_plt} plt")
