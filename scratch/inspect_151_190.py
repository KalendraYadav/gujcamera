import sqlite3
import json

conn = sqlite3.connect('/label-studio/data/label_studio.sqlite3')
c = conn.cursor()

# Query annotations for tasks 151 to 190
rows = c.execute("""
    SELECT tc.task_id, t.data, tc.result, tc.created_at, tc.completed_by_id 
    FROM task_completion tc 
    JOIN task t ON tc.task_id = t.id 
    WHERE tc.project_id = 2 AND tc.task_id >= 151 
    ORDER BY tc.task_id
""").fetchall()

print(f"Inspecting Tasks 151-200 live completions: {len(rows)} tasks annotated")

veh_boxes = 0
plt_boxes = 0
tasks_with_plt = 0

for tid, data_str, res_str, created_at, user_id in rows:
    data = json.loads(data_str)
    res = json.loads(res_str) if res_str else []
    img_name = data.get("image_filename", "unknown")
    v_cnt = 0
    p_cnt = 0
    for item in res:
        lbls = item.get("value", {}).get("rectanglelabels", [])
        if "vehicle" in lbls: v_cnt += 1
        if "license_plate" in lbls: p_cnt += 1
    veh_boxes += v_cnt
    plt_boxes += p_cnt
    if p_cnt > 0: tasks_with_plt += 1
    if tid in (151, 152, 153, 160, 170, 180, 190):
        print(f"  Task {tid} ({img_name}): {v_cnt} veh, {p_cnt} plates | Created: {created_at}")

print(f"\nTasks 151-190 Aggregate: {veh_boxes} vehicles, {plt_boxes} plates across {len(rows)} tasks ({tasks_with_plt} with plates)")
