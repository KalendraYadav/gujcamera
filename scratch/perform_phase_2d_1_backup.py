"""
Phase Zero: Backup and Read-Only Audit of Label Studio Project 2
Exports:
1. Full tasks, annotations, and predictions backup (project_2_full_backup.json).
2. Active labeling configuration backup (project_2_label_config_backup.xml).
3. Explicit dataset-to-task ID mapping (task_id_to_dataset_mapping.json).
4. Backup manifest with SHA-256 hashes and telemetry (backup_manifest.json).
5. Read-only audit report (read_only_audit_report.json).
"""

import hashlib
import json
import os
import sqlite3
import time

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
EVAL_DIR = os.path.join(REPO_ROOT, "fixtures", "datasets", "evaluation")
BACKUP_DIR = os.path.join(EVAL_DIR, "phase_2d_1", "backup")
os.makedirs(BACKUP_DIR, exist_ok=True)

DB_PATH = "C:\\Users\\KALENDRA\\.gemini\\antigravity-ide\\scratch\\dummy" # We will run via docker or direct sqlite copy

# We can query sqlite via docker exec or read directly from the container
def export_from_sqlite():
    import subprocess
    # Run export inside container
    script = """
import sqlite3, json, hashlib, time

conn = sqlite3.connect('/label-studio/data/label_studio.sqlite3')
c = conn.cursor()

# 1. Project info and config
proj = c.execute('SELECT id, title, label_config, created_at, updated_at FROM project WHERE id = 2').fetchone()
project_info = {
    'id': proj[0],
    'title': proj[1],
    'label_config': proj[2],
    'created_at': proj[3],
    'updated_at': proj[4]
}

# 2. All 300 tasks
tasks = []
task_rows = c.execute('SELECT id, data, project_id, created_at, updated_at, is_labeled FROM task WHERE project_id = 2 ORDER BY id').fetchall()
for tid, dstr, pid, cat, uat, isl in task_rows:
    tasks.append({
        'id': tid,
        'data': json.loads(dstr),
        'project_id': pid,
        'created_at': cat,
        'updated_at': uat,
        'is_labeled': isl
    })

# 3. Annotations
annotations = []
ann_rows = c.execute('SELECT id, task_id, result, created_at, updated_at, lead_time, completed_by_id, was_cancelled, ground_truth FROM task_completion WHERE project_id = 2 ORDER BY id').fetchall()
for aid, tid, res_str, cat, uat, lt, uid, wc, gt in ann_rows:
    annotations.append({
        'id': aid,
        'task_id': tid,
        'result': json.loads(res_str) if res_str else [],
        'created_at': cat,
        'updated_at': uat,
        'lead_time': lt,
        'completed_by_id': uid,
        'was_cancelled': wc,
        'ground_truth': gt
    })

# 4. Predictions
predictions = []
pred_rows = c.execute('SELECT id, task_id, result, score, model_version, created_at, updated_at FROM prediction WHERE task_id IN (SELECT id FROM task WHERE project_id = 2) ORDER BY id').fetchall()
for pid, tid, res_str, sc, mv, cat, uat in pred_rows:
    predictions.append({
        'id': pid,
        'task_id': tid,
        'result': json.loads(res_str) if res_str else [],
        'score': sc,
        'model_version': mv,
        'created_at': cat,
        'updated_at': uat
    })

full_export = {
    'export_timestamp': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
    'project': project_info,
    'task_count': len(tasks),
    'annotation_count': len(annotations),
    'prediction_count': len(predictions),
    'tasks': tasks,
    'annotations': annotations,
    'predictions': predictions
}

with open('/tmp/project_2_full_backup.json', 'w', encoding='utf-8') as f:
    json.dump(full_export, f, indent=2)

with open('/tmp/project_2_label_config_backup.xml', 'w', encoding='utf-8') as f:
    f.write(proj[2])

print('Export complete in container!')
"""
    cmd = ["docker", "exec", "netrava_label_studio", "python3", "-c", script]
    subprocess.run(cmd, check=True)

    # Copy files from container to BACKUP_DIR
    subprocess.run(["docker", "cp", "netrava_label_studio:/tmp/project_2_full_backup.json", os.path.join(BACKUP_DIR, "project_2_full_backup.json")], check=True)
    subprocess.run(["docker", "cp", "netrava_label_studio:/tmp/project_2_label_config_backup.xml", os.path.join(BACKUP_DIR, "project_2_label_config_backup.xml")], check=True)

def process_backup_and_audit():
    backup_file = os.path.join(BACKUP_DIR, "project_2_full_backup.json")
    with open(backup_file, "r", encoding="utf-8") as f:
        data = json.load(f)

    # Compute SHA-256 of backup
    with open(backup_file, "rb") as f:
        backup_sha256 = hashlib.sha256(f.read()).hexdigest()

    config_file = os.path.join(BACKUP_DIR, "project_2_label_config_backup.xml")
    with open(config_file, "rb") as f:
        config_sha256 = hashlib.sha256(f.read()).hexdigest()

    tasks = data["tasks"]
    annotations = data["annotations"]
    predictions = data["predictions"]

    assert len(tasks) == 300, f"Expected 300 tasks, got {len(tasks)}"
    assert len(annotations) == 198, f"Expected 198 annotations, got {len(annotations)}"
    assert len(predictions) == 290, f"Expected 290 predictions, got {len(predictions)}"

    # Build explicit mapping between dataset image numbers and task IDs
    mapping = []
    for t in tasks:
        tid = t["id"]
        d = t["data"]
        sid = d.get("sample_id")
        fname = d.get("image_filename")
        if tid <= 100:
            dataset_num = tid
            batch_name = "Pilot 1–100"
        elif tid <= 150:
            dataset_num = tid
            batch_name = "Vehicle Diversity 101–150"
        elif tid <= 200:
            dataset_num = tid
            batch_name = "India-First 151–200"
        else:
            dataset_num = d.get("dataset_image_number") or tid
            batch_name = "Phase 2D 201–300"

        mapping.append({
            "task_id": tid,
            "dataset_image_number": dataset_num,
            "sample_id": sid,
            "image_filename": fname,
            "batch_name": batch_name,
            "has_human_annotation": any(a["task_id"] == tid for a in annotations),
            "has_ai_prediction": any(p["task_id"] == tid for p in predictions),
        })

    mapping_file = os.path.join(BACKUP_DIR, "task_id_to_dataset_mapping.json")
    with open(mapping_file, "w", encoding="utf-8") as f:
        json.dump(mapping, f, indent=2)

    with open(mapping_file, "rb") as f:
        mapping_sha256 = hashlib.sha256(f.read()).hexdigest()

    # Detailed Audit of Annotations and Predictions
    tasks_with_ann = {a["task_id"] for a in annotations}
    tasks_with_pred = {p["task_id"] for p in predictions}

    ann_stats = {
        "vehicle_boxes": 0,
        "plate_boxes": 0,
        "plate_transcriptions": 0,
        "vehicle_categories": 0,
        "relations": 0,
        "plate_readability_status": 0,
        "transcription_legibility": 0,
        "notes": 0,
    }

    region_inventory = []

    for a in annotations:
        tid = a["task_id"]
        res = a["result"]
        t_vehs = 0
        t_plts = 0
        t_trans = None
        for item in res:
            itype = item.get("type")
            fn = item.get("from_name")
            val = item.get("value", {})
            r_id = item.get("id")
            if itype == "rectanglelabels":
                lbls = val.get("rectanglelabels", [])
                if "vehicle" in lbls:
                    ann_stats["vehicle_boxes"] += 1
                    t_vehs += 1
                    region_inventory.append({
                        "task_id": tid,
                        "region_id": r_id,
                        "label": "vehicle",
                        "bbox": {k: val[k] for k in ["x", "y", "width", "height"]},
                    })
                if "license_plate" in lbls:
                    ann_stats["plate_boxes"] += 1
                    t_plts += 1
                    region_inventory.append({
                        "task_id": tid,
                        "region_id": r_id,
                        "label": "license_plate",
                        "bbox": {k: val[k] for k in ["x", "y", "width", "height"]},
                    })
            elif fn == "plate_transcription":
                txt = val.get("text", [])
                if txt and txt[0].strip():
                    ann_stats["plate_transcriptions"] += 1
                    t_trans = txt[0].strip()
            elif fn == "vehicle_category":
                ann_stats["vehicle_categories"] += 1
            elif itype == "relation":
                ann_stats["relations"] += 1
            elif fn == "plate_readability_status":
                ann_stats["plate_readability_status"] += 1
            elif fn == "transcription_legibility":
                ann_stats["transcription_legibility"] += 1
            elif fn == "notes":
                ann_stats["notes"] += 1

    audit_summary = {
        "audit_timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "project_id": 2,
        "project_title": data["project"]["title"],
        "total_tasks": len(tasks),
        "total_human_annotations": len(annotations),
        "total_ai_predictions": len(predictions),
        "tasks_1_to_200": {
            "total": 200,
            "annotated_count": len([t for t in range(1, 201) if t in tasks_with_ann]),
            "unannotated_task_ids": [t for t in range(1, 201) if t not in tasks_with_ann],
            "vehicle_bounding_boxes": ann_stats["vehicle_boxes"],
            "plate_bounding_boxes": ann_stats["plate_boxes"],
            "existing_transcriptions": ann_stats["plate_transcriptions"],
            "missing_vehicle_categories": ann_stats["vehicle_boxes"] - ann_stats["vehicle_categories"],
            "missing_relations": ann_stats["plate_boxes"] - ann_stats["relations"],
            "missing_readability_status": len([t for t in range(1, 201) if t in tasks_with_ann]) - ann_stats["plate_readability_status"],
        },
        "tasks_201_to_300": {
            "total": 100,
            "annotated_count": len([t for t in range(201, 301) if t in tasks_with_ann]),
            "predicted_count": len([t for t in range(201, 301) if t in tasks_with_pred]),
            "predicted_vehicle_boxes": sum(1 for p in predictions if p["task_id"] >= 201 for r in p["result"] if r.get("value", {}).get("rectanglelabels") == ["vehicle"]),
            "predicted_plate_boxes": sum(1 for p in predictions if p["task_id"] >= 201 for r in p["result"] if r.get("value", {}).get("rectanglelabels") == ["license_plate"]),
            "predicted_transcriptions": sum(1 for p in predictions if p["task_id"] >= 201 for r in p["result"] if r.get("from_name") == "plate_transcription"),
            "predicted_relations": sum(1 for p in predictions if p["task_id"] >= 201 for r in p["result"] if r.get("type") == "relation"),
            "predicted_readability": sum(1 for p in predictions if p["task_id"] >= 201 for r in p["result"] if r.get("from_name") == "plate_readability_status"),
        },
        "controls_in_active_config": [
            "object_label (RectangleLabels: vehicle, license_plate)",
            "vehicle_category (Choices perRegion: 13 categories)",
            "vehicle_review_flag (Choices perRegion: needs_category_review)",
            "plate_readability_status (Choices: readable, partially_readable, unreadable, not_detected, needs_review)",
            "transcription_legibility (Choices: LEGIBLE_PLATE, UNREADABLE_PLATE)",
            "plate_transcription (TextArea: editable)",
            "has_plate (Relations: has_plate)",
            "notes (TextArea: optional annotator notes)"
        ]
    }

    audit_file = os.path.join(BACKUP_DIR, "read_only_audit_report.json")
    with open(audit_file, "w", encoding="utf-8") as f:
        json.dump(audit_summary, f, indent=2)

    with open(audit_file, "rb") as f:
        audit_sha256 = hashlib.sha256(f.read()).hexdigest()

    # Save backup manifest
    manifest_data = {
        "manifest_version": "1.0",
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "project_id": 2,
        "total_tasks_verified": 300,
        "backup_files": {
            "project_2_full_backup.json": {
                "sha256": backup_sha256,
                "bytes": os.path.getsize(backup_file),
                "description": "Complete database export of all 300 tasks, 198 annotations, and 290 predictions"
            },
            "project_2_label_config_backup.xml": {
                "sha256": config_sha256,
                "bytes": os.path.getsize(config_file),
                "description": "Active Project 2 labeling interface configuration"
            },
            "task_id_to_dataset_mapping.json": {
                "sha256": mapping_sha256,
                "bytes": os.path.getsize(mapping_file),
                "description": "Explicit dataset image number to task ID mapping ledger"
            },
            "read_only_audit_report.json": {
                "sha256": audit_sha256,
                "bytes": os.path.getsize(audit_file),
                "description": "Read-only inventory and missing metadata audit summary"
            }
        }
    }

    manifest_path = os.path.join(BACKUP_DIR, "backup_manifest.json")
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest_data, f, indent=2)

    print("\n=== PHASE ZERO BACKUP & AUDIT COMPLETE ===")
    print(f"Verified Tasks       : {len(tasks)}")
    print(f"Verified Annotations : {len(annotations)}")
    print(f"Verified Predictions : {len(predictions)}")
    print(f"Full Backup SHA-256  : {backup_sha256[:16]}...")
    print(f"Config Backup SHA-256: {config_sha256[:16]}...")
    print(f"Saved all files to   : {BACKUP_DIR}")

if __name__ == "__main__":
    export_from_sqlite()
    process_backup_and_audit()
