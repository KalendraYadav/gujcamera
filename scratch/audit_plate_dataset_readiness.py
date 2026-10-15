"""
Audit script for Phase 2C-A: Plate-Localization Dataset Readiness Audit.
Inspects all manifests, annotation exports, YOLO datasets, OCR manifests,
and source provenance artifacts.
READ-ONLY inspection.
"""

import csv
import json
import os
import re
import sys
from collections import Counter, defaultdict
import cv2
import numpy as np

EVAL_DIR = r"d:\web project\gujcamera\fixtures\datasets\evaluation"
IMAGES_DIR = os.path.join(EVAL_DIR, "images")
YOLO_DIR = os.path.join(EVAL_DIR, "yolo_dataset")
OCR_DIR = os.path.join(EVAL_DIR, "ocr_dataset")
CLEAN_EXPORT = os.path.join(EVAL_DIR, "annotations", "exports", "label_studio_export_phase_5_15_clean.json")
RAW_EXPORT = os.path.join(EVAL_DIR, "annotations", "exports", "label_studio_export_phase_5_15_raw.json")
STAGED_151_200 = os.path.join(EVAL_DIR, "annotations", "tool_integration", "label_studio_import_tasks_151_to_200_with_predictions.json")
PROV_151_200 = os.path.join(EVAL_DIR, "india_first_tasks_151_to_200_provenance.json")

print("=" * 80)
print("PHASE 2C-A: PLATE-LOCALIZATION DATASET READINESS AUDIT")
print("=" * 80)

# 1. Inspect clean export (Tasks 1-150 with human annotations)
with open(CLEAN_EXPORT, "r", encoding="utf-8") as f:
    clean_tasks = json.load(f)

print(f"\n1. Human Annotated Tasks (Clean Export): {len(clean_tasks)}")

total_clean_vehicles = 0
total_clean_plates = 0
tasks_with_vehicle = 0
tasks_with_plate = 0
tasks_with_both = 0
tasks_with_relations = 0
tasks_with_categories = 0
category_counts = Counter()
plate_aspect_ratios = []
plate_height_pcts = []
plate_width_pcts = []
zero_area_boxes = 0
out_of_bounds_boxes = 0
plate_box_coords = [] # (w, h, x, y)
task_plate_counts = Counter()

# Per-task analysis
tasks_multi_plate = 0
tasks_multi_vehicle = 0

for t in clean_tasks:
    ann = t["annotations"][0]
    results = ann.get("result", [])
    v_count = 0
    p_count = 0
    has_rel = False
    has_cat = False
    
    for r in results:
        rtype = r.get("type")
        val = r.get("value", {})
        if rtype == "rectanglelabels":
            lbls = val.get("rectanglelabels", [])
            w = val.get("width", 0.0)
            h = val.get("height", 0.0)
            x = val.get("x", 0.0)
            y = val.get("y", 0.0)
            
            if w <= 0 or h <= 0:
                zero_area_boxes += 1
            if x < 0 or y < 0 or (x + w) > 100.01 or (y + h) > 100.01:
                out_of_bounds_boxes += 1
                
            if "vehicle" in lbls:
                total_clean_vehicles += 1
                v_count += 1
            if "license_plate" in lbls:
                total_clean_plates += 1
                p_count += 1
                if h > 0:
                    plate_aspect_ratios.append(w / h)
                plate_height_pcts.append(h)
                plate_width_pcts.append(w)
                plate_box_coords.append((w, h, x, y))
        elif rtype == "choices" and r.get("from_name") == "vehicle_category":
            has_cat = True
            choices = val.get("choices", [])
            if choices:
                category_counts[choices[0]] += 1
        elif rtype == "relation":
            has_rel = True

    if v_count > 0: tasks_with_vehicle += 1
    if p_count > 0: tasks_with_plate += 1
    if v_count > 0 and p_count > 0: tasks_with_both += 1
    if has_rel: tasks_with_relations += 1
    if has_cat: tasks_with_categories += 1
    if v_count > 1: tasks_multi_vehicle += 1
    if p_count > 1: tasks_multi_plate += 1
    task_plate_counts[p_count] += 1

print(f"  Total Vehicle Boxes: {total_clean_vehicles} across {tasks_with_vehicle} images")
print(f"  Total Plate Boxes: {total_clean_plates} across {tasks_with_plate} images")
print(f"  Images with Both Vehicle and Plate: {tasks_with_both}")
print(f"  Images with 0 Plates: {task_plate_counts[0]}")
print(f"  Images with 1 Plate: {task_plate_counts[1]}")
print(f"  Images with 2 Plates: {task_plate_counts[2]}")
print(f"  Images with >2 Plates: {sum(v for k, v in task_plate_counts.items() if k > 2)}")
print(f"  Images with Multi-Vehicle: {tasks_multi_vehicle}")
print(f"  Images with Explicit Relations in export: {tasks_with_relations}")
print(f"  Images with Category Choices in export: {tasks_with_categories}")
print(f"  Zero-area boxes: {zero_area_boxes}")
print(f"  Out-of-bounds boxes: {out_of_bounds_boxes}")

if plate_aspect_ratios:
    print(f"  Plate Aspect Ratio (w/h): min={min(plate_aspect_ratios):.2f}, mean={np.mean(plate_aspect_ratios):.2f}, max={max(plate_aspect_ratios):.2f}")
    # In India, single-line plates have aspect ratio ~4.0 to 5.0 (500mm x 120mm = 4.16).
    # Two-line / square plates (bikes, commercial, autorickshaws) have aspect ratio ~1.4 to 2.2 (200mm x 100mm = 2.0, or 340mm x 200mm = 1.7).
    likely_two_line = [ar for ar in plate_aspect_ratios if ar < 2.5]
    likely_single_line = [ar for ar in plate_aspect_ratios if ar >= 2.5]
    print(f"  Aspect ratio heuristic: aspect < 2.5 (likely square/two-line): {len(likely_two_line)} ({len(likely_two_line)/len(plate_aspect_ratios)*100:.1f}%)")
    print(f"  Aspect ratio heuristic: aspect >= 2.5 (likely single-line): {len(likely_single_line)} ({len(likely_single_line)/len(plate_aspect_ratios)*100:.1f}%)")

# 2. Check unreadable / occluded / difficult plates in OCR Manifest
ocr_manifest_path = os.path.join(OCR_DIR, "ocr_manifest.csv")
with open(ocr_manifest_path, "r", encoding="utf-8") as f:
    ocr_rows = list(csv.DictReader(f))

print(f"\n2. OCR Manifest & Difficulty Audit ({len(ocr_rows)} total extracted crops):")
has_auth_gt = [r for r in ocr_rows if r.get("has_authoritative_gt") == "True" and r.get("authoritative_transcript")]
no_auth_gt = [r for r in ocr_rows if r.get("has_authoritative_gt") != "True" or not r.get("authoritative_transcript")]
exact_match_crops = [r for r in ocr_rows if r.get("is_exact_match") == "True"]
mismatch_crops = [r for r in ocr_rows if r.get("is_exact_match") == "False"]

print(f"  Crops with verified authoritative ground truth: {len(has_auth_gt)}")
print(f"  Crops lacking authoritative ground truth: {len(no_auth_gt)}")
print(f"  Human-annotated exact match with authoritative GT: {len(exact_match_crops)}")
print(f"  Human-annotated mismatch with authoritative GT: {len(mismatch_crops)}")

# Check small crops (<24px height or <50px width)
small_crops = [r for r in ocr_rows if int(r.get("crop_height", 0)) < 24 or int(r.get("crop_width", 0)) < 60]
print(f"  Extremely low-resolution crops (<24px high or <60px wide): {len(small_crops)}")

# 3. Check Staged Tasks 151-200
with open(STAGED_151_200, "r", encoding="utf-8") as f:
    staged_tasks = json.load(f)

staged_pred_veh = 0
staged_pred_plt = 0
staged_has_annot = 0
staged_tasks_with_veh = 0
staged_tasks_with_plt = 0

for t in staged_tasks:
    if t.get("annotations"): staged_has_annot += 1
    has_v = False
    has_p = False
    for p in t.get("predictions", []):
        for r in p.get("result", []):
            if r.get("type") == "rectanglelabels":
                lbls = r.get("value", {}).get("rectanglelabels", [])
                if "vehicle" in lbls: 
                    staged_pred_veh += 1
                    has_v = True
                if "license_plate" in lbls: 
                    staged_pred_plt += 1
                    has_p = True
    if has_v: staged_tasks_with_veh += 1
    if has_p: staged_tasks_with_plt += 1

print(f"\n3. Staged Batch Tasks 151-200:")
print(f"  Total Staged Tasks: {len(staged_tasks)}")
print(f"  Human Annotations present: {staged_has_annot} (STRICTLY 0 - PENDING REVIEW)")
print(f"  AI Proposed Vehicles: {staged_pred_veh} across {staged_tasks_with_veh} tasks")
print(f"  AI Proposed Plates: {staged_pred_plt} across {staged_tasks_with_plt} tasks")

# 4. Check All 200 Images on Disk and Near-Duplicates
disk_images = sorted(os.listdir(IMAGES_DIR))
print(f"\n4. Image Inventory on Disk:")
print(f"  Total Images in images/ directory: {len(disk_images)}")

# Check perceptual hash / size / resolution duplicates
img_sizes = Counter()
img_dims = Counter()
hash_map = defaultdict(list)

for img_name in disk_images:
    ipath = os.path.join(IMAGES_DIR, img_name)
    sz = os.path.getsize(ipath)
    img = cv2.imread(ipath)
    if img is not None:
        h, w = img.shape[:2]
        img_dims[(w, h)] += 1
        # Downscale for quick dHash near-duplicate check
        small = cv2.resize(img, (9, 8), interpolation=cv2.INTER_AREA)
        gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
        diff = gray[:, 1:] > gray[:, :-1]
        dhash = sum([2 ** i for (i, v) in enumerate(diff.flatten()) if v])
        hash_map[dhash].append(img_name)

exact_hash_dups = {k: v for k, v in hash_map.items() if len(v) > 1}
print(f"  Unique image resolutions: {len(img_dims)}")
print(f"  Potential perceptual duplicate clusters: {len(exact_hash_dups)}")
for k, v in exact_hash_dups.items():
    print(f"    Duplicate cluster: {v}")

# 5. Check Leakage between YOLO Train (105) and Val (27)
train_img_dir = os.path.join(YOLO_DIR, "train", "images")
val_img_dir = os.path.join(YOLO_DIR, "val", "images")
train_imgs = set(os.listdir(train_img_dir))
val_imgs = set(os.listdir(val_img_dir))

print(f"\n5. Train/Val Split Audit (Phase 5.15 Partitions):")
print(f"  Train: {len(train_imgs)} images | Val: {len(val_imgs)} images")
print(f"  Exact image overlap: {len(train_imgs.intersection(val_imgs))}")

# Check if any perceptual duplicate spans train and val
cross_partition_dups = []
for k, v in exact_hash_dups.items():
    has_train = any(img in train_imgs for img in v)
    has_val = any(img in val_imgs for img in v)
    if has_train and has_val:
        cross_partition_dups.append(v)

print(f"  Cross-partition near-duplicate leakage: {len(cross_partition_dups)}")
if cross_partition_dups:
    print(f"    Leaked clusters: {cross_partition_dups}")

# 6. Check Provenance & Source Metadata
with open(os.path.join(EVAL_DIR, "pilot_manifest_100.json"), "r", encoding="utf-8") as f:
    pilot_mf = json.load(f)

print(f"\n6. Provenance & Source Metadata:")
print(f"  Pilot Manifest (1-100) DOI: {pilot_mf.get('dataset_doi')}")
print(f"  Pilot Samples Count: {len(pilot_mf.get('samples', []))}")

# Check tasks 101-150 manifest
mf_101_150 = os.path.join(EVAL_DIR, "india_first_tasks_101_to_150_manifest.json")
if os.path.exists(mf_101_150):
    with open(mf_101_150, "r", encoding="utf-8") as f:
        mf_data_101 = json.load(f)
    print(f"  Tasks 101-150 Manifest samples: {len(mf_data_101.get('samples', []))}")

# Check tasks 151-200 provenance
if os.path.exists(PROV_151_200):
    with open(PROV_151_200, "r", encoding="utf-8") as f:
        prov_data_151 = json.load(f)
    print(f"  Tasks 151-200 Provenance records: {len(prov_data_151.get('records', []))}")
    if prov_data_151.get('records'):
        sample_rec = prov_data_151['records'][0]
        print(f"  Sample record keys in 151-200: {list(sample_rec.keys())}")
        print(f"  Sample source: {sample_rec.get('dataset_doi')}, license: {sample_rec.get('license')}")

# 7. Check Plate Localizer Implementation
print(f"\n7. Plate Localizer Implementation Check:")
sys.path.insert(0, r"d:\web project\gujcamera\ai-worker")
from app.detector.plate_localizer import PlateLocalizer
localizer = PlateLocalizer()
print(f"  PlateLocalizer class: {localizer.__class__.__name__}")
print(f"  Confidence threshold: {localizer.confidence_threshold}")
print(f"  Device: {localizer.device}")

# Check baseline evaluation report
report_path = os.path.join(EVAL_DIR, "baseline_evaluation_report.json")
with open(report_path, "r", encoding="utf-8") as f:
    base_report = json.load(f)

print(f"  Baseline plate localization report metrics:")
print(f"    Precision: {base_report['detection_evaluation']['license_plate_localization']['precision']}")
print(f"    Recall: {base_report['detection_evaluation']['license_plate_localization']['recall']}")
print(f"    F1 Score: {base_report['detection_evaluation']['license_plate_localization']['f1_score']}")
print(f"    Ground Truth Plates in Val: {base_report['detection_evaluation']['license_plate_localization']['ground_truth_plates']}")
print(f"    Predicted Plates in Val: {base_report['detection_evaluation']['license_plate_localization']['predicted_plates']}")
print(f"    True Positives: {base_report['detection_evaluation']['license_plate_localization']['true_positives']}")
print(f"    False Positives: {base_report['detection_evaluation']['license_plate_localization']['false_positives']}")
print(f"    False Negatives: {base_report['detection_evaluation']['license_plate_localization']['false_negatives']}")

