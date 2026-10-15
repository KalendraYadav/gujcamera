"""
Validation and YOLO Dataset Converter for Phase 2C-B.
Operates on Phase 2C-B clean export and generates yolo_dataset_phase_2c_b/.
Preserves existing frozen yolo_dataset/ completely untouched.
Preserves existing 27 validation images strictly in validation.
"""

import csv
import hashlib
import json
import logging
import os
import random
import re
import shutil
import cv2
import numpy as np

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("phase_2c_b.converter")

EVAL_DIR = r"d:\web project\gujcamera\fixtures\datasets\evaluation"
IMAGES_DIR = os.path.join(EVAL_DIR, "images")
EXPORT_DIR = os.path.join(EVAL_DIR, "exports", "phase_2c_b")
CLEAN_EXPORT_PATH = os.path.join(EXPORT_DIR, "label_studio_export_phase_2c_b_clean.json")
EXISTING_YOLO_DIR = os.path.join(EVAL_DIR, "yolo_dataset")
TARGET_YOLO_DIR = os.path.join(EVAL_DIR, "yolo_dataset_phase_2c_b")
REPORTS_DIR = os.path.join(TARGET_YOLO_DIR, "reports")

CLASS_MAP = {
    "vehicle": 0,
    "license_plate": 1,
}
CLASS_NAMES = ["vehicle", "license_plate"]

# 1. Load existing validation images to ensure 100% preservation
existing_val_images = set(os.listdir(os.path.join(EXISTING_YOLO_DIR, "val", "images")))
existing_train_images = set(os.listdir(os.path.join(EXISTING_YOLO_DIR, "train", "images")))
logger.info("Existing Frozen Dataset: %d train images, %d val images", len(existing_train_images), len(existing_val_images))

# 2. Load Phase 2C-B clean export
with open(CLEAN_EXPORT_PATH, "r", encoding="utf-8") as f:
    clean_tasks = json.load(f)

logger.info("Loaded Clean Export: %d annotated tasks", len(clean_tasks))

# 3. Validate each task
valid_samples = []
rejected_ambiguous_records = []

total_validated_vehicles = 0
total_validated_plates = 0

for task in clean_tasks:
    tid = task["id"]
    data = task["data"]
    img_fname = data["image_filename"]
    sample_id = data.get("sample_id", f"TASK-{tid}")
    src_img_path = os.path.join(IMAGES_DIR, img_fname)
    
    # Image check
    if not os.path.isfile(src_img_path):
        rejected_ambiguous_records.append({
            "task_id": tid,
            "sample_id": sample_id,
            "image_filename": img_fname,
            "reason": "IMAGE_FILE_NOT_FOUND_ON_DISK",
            "details": src_img_path,
        })
        continue

    img = cv2.imread(src_img_path)
    if img is None or img.size == 0:
        rejected_ambiguous_records.append({
            "task_id": tid,
            "sample_id": sample_id,
            "image_filename": img_fname,
            "reason": "IMAGE_CORRUPT_OR_UNREADABLE",
            "details": src_img_path,
        })
        continue

    img_h, img_w = img.shape[:2]
    
    annotations = task.get("annotations", [])
    if not annotations:
        rejected_ambiguous_records.append({
            "task_id": tid,
            "sample_id": sample_id,
            "image_filename": img_fname,
            "reason": "NO_ANNOTATIONS_PRESENT",
            "details": "",
        })
        continue

    ann = annotations[0]
    results = ann.get("result", [])
    
    yolo_lines = []
    task_veh_cnt = 0
    task_plt_cnt = 0
    
    for r in results:
        rtype = r.get("type")
        rid = r.get("id", "")
        val = r.get("value", {})
        
        if rtype == "rectanglelabels":
            lbls = val.get("rectanglelabels", [])
            if not lbls:
                rejected_ambiguous_records.append({
                    "task_id": tid,
                    "region_id": rid,
                    "reason": "EMPTY_RECTANGLE_LABEL",
                    "details": val,
                })
                continue
                
            lbl = lbls[0]
            if lbl not in CLASS_MAP:
                rejected_ambiguous_records.append({
                    "task_id": tid,
                    "region_id": rid,
                    "reason": f"UNSUPPORTED_LABEL_{lbl}",
                    "details": val,
                })
                continue

            x_pct = float(val.get("x", 0.0))
            y_pct = float(val.get("y", 0.0))
            w_pct = float(val.get("width", 0.0))
            h_pct = float(val.get("height", 0.0))

            # Quality checks
            if w_pct <= 0.0 or h_pct <= 0.0:
                rejected_ambiguous_records.append({
                    "task_id": tid,
                    "region_id": rid,
                    "reason": "ZERO_OR_NEGATIVE_AREA_BOX",
                    "details": {"x": x_pct, "y": y_pct, "w": w_pct, "h": h_pct},
                })
                continue

            # Bounds clamping
            clamped_x = max(0.0, min(100.0, x_pct))
            clamped_y = max(0.0, min(100.0, y_pct))
            clamped_w = max(0.0, min(100.0 - clamped_x, w_pct))
            clamped_h = max(0.0, min(100.0 - clamped_y, h_pct))

            if clamped_w <= 0.0 or clamped_h <= 0.0:
                rejected_ambiguous_records.append({
                    "task_id": tid,
                    "region_id": rid,
                    "reason": "BOX_COLLAPSED_AFTER_BOUNDARY_CLAMP",
                    "details": {"orig": [x_pct, y_pct, w_pct, h_pct], "clamped": [clamped_x, clamped_y, clamped_w, clamped_h]},
                })
                continue

            cls_id = CLASS_MAP[lbl]
            xc = (clamped_x + clamped_w / 2.0) / 100.0
            yc = (clamped_y + clamped_h / 2.0) / 100.0
            norm_w = clamped_w / 100.0
            norm_h = clamped_h / 100.0

            yolo_lines.append(f"{cls_id} {xc:.6f} {yc:.6f} {norm_w:.6f} {norm_h:.6f}")
            if lbl == "vehicle":
                task_veh_cnt += 1
            elif lbl == "license_plate":
                task_plt_cnt += 1

    total_validated_vehicles += task_veh_cnt
    total_validated_plates += task_plt_cnt

    valid_samples.append({
        "task_id": tid,
        "sample_id": sample_id,
        "image_filename": img_fname,
        "source_path": src_img_path,
        "image_width": img_w,
        "image_height": img_h,
        "vehicle_boxes": task_veh_cnt,
        "plate_boxes": task_plt_cnt,
        "yolo_lines": yolo_lines,
        "vehicle_category": data.get("vehicle_category", "UNKNOWN"),
    })

logger.info("Validation complete: %d valid samples, %d rejected/ambiguous issues", len(valid_samples), len(rejected_ambiguous_records))
logger.info("Total Validated Boxes: Vehicles=%d, Plates=%d", total_validated_vehicles, total_validated_plates)

# 4. Partitioning Strategy
# - Preserve existing validation images (27) strictly in validation.
# - Preserve existing training images (105) in training.
# - Partition newly available samples (valid_samples not in existing) deterministically: 80% train / 20% val (seed=42).

train_samples = []
val_samples = []
newly_eligible = []

for s in valid_samples:
    fname = s["image_filename"]
    if fname in existing_val_images:
        val_samples.append(s)
    elif fname in existing_train_images:
        train_samples.append(s)
    else:
        newly_eligible.append(s)

logger.info("Existing Partitions Preserved: %d train, %d val | Newly Eligible: %d", len(train_samples), len(val_samples), len(newly_eligible))

# Deterministic split of newly eligible samples
random.seed(42)
newly_eligible.sort(key=lambda x: x["task_id"])
random.shuffle(newly_eligible)

n_new_train = int(round(len(newly_eligible) * 0.80))
new_train = newly_eligible[:n_new_train]
new_val = newly_eligible[n_new_train:]

train_samples.extend(new_train)
val_samples.extend(new_val)

logger.info("Final Partitions: Train=%d images | Val=%d images (Total=%d)", len(train_samples), len(val_samples), len(valid_samples))

# Verify zero leakage
train_files = {s["image_filename"] for s in train_samples}
val_files = {s["image_filename"] for s in val_samples}
assert train_files.isdisjoint(val_files), "FATAL: Image leakage between train and val!"
assert existing_val_images.issubset(val_files), "FATAL: Original validation image was moved out of val!"
assert existing_val_images.isdisjoint(train_files), "FATAL: Original validation image leaked into train!"

# 5. Materialize files in TARGET_YOLO_DIR
if os.path.exists(TARGET_YOLO_DIR):
    shutil.rmtree(TARGET_YOLO_DIR)

for split in ["train", "val"]:
    os.makedirs(os.path.join(TARGET_YOLO_DIR, split, "images"), exist_ok=True)
    os.makedirs(os.path.join(TARGET_YOLO_DIR, split, "labels"), exist_ok=True)

os.makedirs(REPORTS_DIR, exist_ok=True)

# Copy images and write label files
split_stats = {}
for split_name, samples in [("train", train_samples), ("val", val_samples)]:
    s_veh = 0
    s_plt = 0
    manifest_rows = []
    for s in samples:
        fname = s["image_filename"]
        base_name = os.path.splitext(fname)[0]
        label_fname = f"{base_name}.txt"
        
        # Copy image
        dst_img = os.path.join(TARGET_YOLO_DIR, split_name, "images", fname)
        shutil.copy2(s["source_path"], dst_img)
        
        # Write YOLO label TXT
        dst_lbl = os.path.join(TARGET_YOLO_DIR, split_name, "labels", label_fname)
        with open(dst_lbl, "w", encoding="utf-8") as lf:
            for line in s["yolo_lines"]:
                lf.write(line + "\n")
                parts = line.split()
                if parts[0] == "0": s_veh += 1
                elif parts[0] == "1": s_plt += 1
                
        manifest_rows.append({
            "split": split_name,
            "task_id": s["task_id"],
            "sample_id": s["sample_id"],
            "image_filename": fname,
            "vehicle_boxes": s["vehicle_boxes"],
            "plate_boxes": s["plate_boxes"],
            "vehicle_category": s["vehicle_category"],
        })
        
    split_stats[split_name] = {
        "image_count": len(samples),
        "vehicle_box_count": s_veh,
        "plate_box_count": s_plt,
        "total_box_count": s_veh + s_plt,
    }
    
    # Save split manifest CSV
    manifest_csv_path = os.path.join(REPORTS_DIR, f"{split_name}_manifest.csv")
    with open(manifest_csv_path, "w", encoding="utf-8", newline="") as mf:
        writer = csv.DictWriter(mf, fieldnames=["split", "task_id", "sample_id", "image_filename", "vehicle_boxes", "plate_boxes", "vehicle_category"])
        writer.writeheader()
        writer.writerows(manifest_rows)

# 6. Write dataset.yaml
yaml_content = f"""path: {os.path.abspath(TARGET_YOLO_DIR)}
train: train/images
val: val/images

nc: 2
names:
  0: vehicle
  1: license_plate
"""
with open(os.path.join(TARGET_YOLO_DIR, "dataset.yaml"), "w", encoding="utf-8") as yf:
    yf.write(yaml_content)

# 7. Write dataset_summary.json
summary_data = {
    "dataset_name": "NETRAVA Vehicle & License Plate Detection Benchmark (Phase 2C-B)",
    "phase": "Phase 2C-B",
    "total_human_annotated_images": len(valid_samples),
    "classes": CLASS_NAMES,
    "class_id_mapping": CLASS_MAP,
    "split_counts": split_stats,
    "preserved_original_val_images_count": len(existing_val_images),
    "newly_eligible_images_count": len(newly_eligible),
    "newly_added_train_images": len(new_train),
    "newly_added_val_images": len(new_val),
    "random_seed": 42,
    "train_ratio_for_new": 0.80,
    "yaml_config_path": os.path.join(TARGET_YOLO_DIR, "dataset.yaml"),
}
with open(os.path.join(TARGET_YOLO_DIR, "dataset_summary.json"), "w", encoding="utf-8") as sf:
    json.dump(summary_data, sf, indent=2)

# 8. Write rejected/ambiguous report
with open(os.path.join(REPORTS_DIR, "rejected_ambiguous_manifest.json"), "w", encoding="utf-8") as rf:
    json.dump(rejected_ambiguous_records, rf, indent=2)

# 9. Write checksum manifest for all generated images and labels
checksums = {}
for root, _, files in os.walk(TARGET_YOLO_DIR):
    for f in sorted(files):
        rel_p = os.path.relpath(os.path.join(root, f), TARGET_YOLO_DIR)
        f_full = os.path.join(root, f)
        if not rel_p.startswith("reports"):
            with open(f_full, "rb") as bf:
                checksums[rel_p.replace("\\", "/")] = hashlib.sha256(bf.read()).hexdigest()

with open(os.path.join(REPORTS_DIR, "sha256_checksums.json"), "w", encoding="utf-8") as cf:
    json.dump(checksums, cf, indent=2)

print("\n" + "=" * 80)
print("PHASE 2C-B DATASET CONVERSION & VALIDATION COMPLETE")
print("=" * 80)
print(f"Target Directory: {TARGET_YOLO_DIR}")
print(f"Total Validated Images: {len(valid_samples)}")
print(f"Train Split: {split_stats['train']['image_count']} images, {split_stats['train']['vehicle_box_count']} vehicles, {split_stats['train']['plate_box_count']} plates")
print(f"Val Split: {split_stats['val']['image_count']} images, {split_stats['val']['vehicle_box_count']} vehicles, {split_stats['val']['plate_box_count']} plates")
print(f"Total Plates in Dataset: {split_stats['train']['plate_box_count'] + split_stats['val']['plate_box_count']} (up from 126 in Phase 5.15!)")
print(f"Rejected / Ambiguous Issues: {len(rejected_ambiguous_records)}")
