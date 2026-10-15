import sqlite3
import json

conn = sqlite3.connect('/label-studio/data/label_studio.sqlite3')
c = conn.cursor()

def inspect_task(tid):
    t = c.execute("SELECT id, data FROM task WHERE id = ?", (tid,)).fetchone()
    data = json.loads(t[1]) if t else {}
    img_fname = data.get("image_filename", "N/A")
    preds = c.execute("SELECT result, score FROM prediction WHERE task_id = ?", (tid,)).fetchall()
    pred_items = []
    for pr, score in preds:
        res = json.loads(pr) if pr else []
        pred_items.extend(res)
    
    comps = c.execute("SELECT result, created_at, lead_time FROM task_completion WHERE task_id = ?", (tid,)).fetchall()
    return img_fname, pred_items, comps

print("=== INSPECTING TASKS 116 & 127 ===")
for tid in [116, 127]:
    fname, preds, comps = inspect_task(tid)
    print(f"Task {tid} ({fname}):")
    print(f"  Completions: {len(comps)}")
    print(f"  Predictions: {len(preds)} items")
    for p in preds:
        val = p.get("value", {})
        lbls = val.get("rectanglelabels", [])
        print(f"    - Label: {lbls}, Box: x={val.get('x'):.1f}, y={val.get('y'):.1f}, w={val.get('width'):.1f}, h={val.get('height'):.1f}")

print("\n=== INSPECTING TASKS 191 & 192 (RECENTLY COMPLETED) ===")
for tid in [191, 192]:
    fname, preds, comps = inspect_task(tid)
    print(f"Task {tid} ({fname}): Completed={len(comps) > 0}")
    if comps:
        res = json.loads(comps[0][0])
        print(f"  Completion Time: {comps[0][1]} | Lead time: {comps[0][2]}s | Items: {len(res)}")
        for item in res:
            lbls = item.get("value", {}).get("rectanglelabels", [])
            print(f"    - {lbls}")

print("\n=== INSPECTING UNANNOTATED TASKS 193-200 ===")
for tid in range(193, 201):
    fname, preds, comps = inspect_task(tid)
    print(f"Task {tid} ({fname}): Completed={len(comps) > 0} | Predictions={len(preds)}")
    for p in preds:
        lbls = p.get("value", {}).get("rectanglelabels", [])
        if lbls:
            print(f"    - Proposed: {lbls}")
