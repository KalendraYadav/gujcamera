import sqlite3
import json

conn = sqlite3.connect('/label-studio/data/label_studio.sqlite3')
c = conn.cursor()

rows = c.execute('SELECT id, task_id, result FROM task_completion WHERE project_id = 2 ORDER BY task_id').fetchall()

single_veh_single_plt = 0
multi_veh = 0
contained_pairs = 0
ambiguous_plates = 0
no_plate = 0
no_vehicle = 0

for aid, tid, res_str in rows:
    if tid > 200:
        continue
    res = json.loads(res_str) if res_str else []
    vehs = []
    plts = []
    for it in res:
        if it.get("type") == "rectanglelabels":
            val = it.get("value", {})
            lbls = val.get("rectanglelabels", [])
            r_id = it.get("id")
            if "vehicle" in lbls:
                vehs.append((r_id, val))
            if "license_plate" in lbls:
                plts.append((r_id, val))
    
    if len(vehs) == 1 and len(plts) == 1:
        single_veh_single_plt += 1
        # Check containment
        vb = vehs[0][1]
        pb = plts[0][1]
        vx1, vy1, vx2, vy2 = vb["x"], vb["y"], vb["x"] + vb["width"], vb["y"] + vb["height"]
        px1, py1, px2, py2 = pb["x"], pb["y"], pb["x"] + pb["width"], pb["y"] + pb["height"]
        # Allow small margin tolerance (e.g. 2% frame)
        margin = 2.0
        if px1 >= vx1 - margin and py1 >= vy1 - margin and px2 <= vx2 + margin and py2 <= vy2 + margin:
            contained_pairs += 1
        else:
            ambiguous_plates += 1
    elif len(plts) == 0:
        no_plate += 1
    elif len(vehs) == 0:
        no_vehicle += 1
    else:
        multi_veh += 1
        # Check containment for each plate
        for p_id, pb in plts:
            px1, py1, px2, py2 = pb["x"], pb["y"], pb["x"] + pb["width"], pb["y"] + pb["height"]
            matching_vehs = []
            for v_id, vb in vehs:
                vx1, vy1, vx2, vy2 = vb["x"], vb["y"], vb["x"] + vb["width"], vb["y"] + vb["height"]
                margin = 2.0
                if px1 >= vx1 - margin and py1 >= vy1 - margin and px2 <= vx2 + margin and py2 <= vy2 + margin:
                    matching_vehs.append(v_id)
            if len(matching_vehs) == 1:
                contained_pairs += 1
            else:
                ambiguous_plates += 1

print(f"Tasks 1-200 breakdown across {len(rows)} annotations:")
print(f"  Single vehicle + single plate tasks: {single_veh_single_plt}")
print(f"  Multiple vehicle tasks             : {multi_veh}")
print(f"  Tasks with 0 plates                : {no_plate}")
print(f"  Tasks with 0 vehicles              : {no_vehicle}")
print(f"  Total defensible vehicle->plate pairs: {contained_pairs}")
print(f"  Ambiguous / uncontained plates       : {ambiguous_plates}")
