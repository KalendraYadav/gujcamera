import csv
import hashlib
import json
import os
from datetime import datetime, timezone

EXPORT_DIR = r"d:\web project\gujcamera\fixtures\datasets\evaluation\exports\phase_2c_b"
RAW_PATH = os.path.join(EXPORT_DIR, "label_studio_export_phase_2c_b_raw.json")
CLEAN_PATH = os.path.join(EXPORT_DIR, "label_studio_export_phase_2c_b_clean.json")
MANIFEST_JSON_PATH = os.path.join(EXPORT_DIR, "manifest_rows.json")
MANIFEST_CSV_PATH = os.path.join(EXPORT_DIR, "image_task_manifest.csv")
METADATA_PATH = os.path.join(EXPORT_DIR, "export_metadata.json")
CHECKSUMS_PATH = os.path.join(EXPORT_DIR, "sha256_checksums.json")

# Convert manifest_rows.json to CSV
with open(MANIFEST_JSON_PATH, "r", encoding="utf-8") as f:
    manifest_rows = json.load(f)

with open(MANIFEST_CSV_PATH, "w", encoding="utf-8", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=["task_id", "image_filename", "sample_id", "is_completed", "vehicle_boxes", "plate_boxes"])
    writer.writeheader()
    for row in manifest_rows:
        writer.writerow(row)

# Compute SHA-256 for all export artifacts
checksums = {}
for fname in sorted(os.listdir(EXPORT_DIR)):
    fpath = os.path.join(EXPORT_DIR, fname)
    if os.path.isfile(fpath) and fname not in ("export_metadata.json", "sha256_checksums.json"):
        with open(fpath, "rb") as bf:
            h = hashlib.sha256()
            while chunk := bf.read(65536):
                h.update(chunk)
            checksums[fname] = h.hexdigest()

with open(CHECKSUMS_PATH, "w", encoding="utf-8") as f:
    json.dump(checksums, f, indent=2)

# Uncompleted task IDs
uncompleted_tasks = [r["task_id"] for r in manifest_rows if not r["is_completed"]]
completed_tasks = [r["task_id"] for r in manifest_rows if r["is_completed"]]

metadata = {
    "export_phase": "Phase 2C-B",
    "export_timestamp_utc": datetime.now(timezone.utc).isoformat(),
    "source_system": "Label Studio Community Edition 1.23.0",
    "project_id": 2,
    "project_title": "NETRAVA — Vehicle & Number Plate Annotation Pilot",
    "total_tasks_in_project": len(manifest_rows),
    "completed_annotated_tasks": len(completed_tasks),
    "uncompleted_tasks_count": len(uncompleted_tasks),
    "uncompleted_task_ids": uncompleted_tasks,
    "vehicle_boxes_total": sum(r["vehicle_boxes"] for r in manifest_rows),
    "plate_boxes_total": sum(r["plate_boxes"] for r in manifest_rows),
    "raw_export_file": "label_studio_export_phase_2c_b_raw.json",
    "clean_export_file": "label_studio_export_phase_2c_b_clean.json",
    "manifest_csv_file": "image_task_manifest.csv",
    "checksums": checksums,
}

with open(METADATA_PATH, "w", encoding="utf-8") as f:
    json.dump(metadata, f, indent=2)

print("Export metadata and checksums created successfully:")
print(f"  Completed Tasks: {len(completed_tasks)}")
print(f"  Uncompleted Tasks: {len(uncompleted_tasks)} -> {uncompleted_tasks}")
print(f"  Vehicles: {metadata['vehicle_boxes_total']}, Plates: {metadata['plate_boxes_total']}")
