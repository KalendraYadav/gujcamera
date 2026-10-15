"""
Focused Unit and Regression Tests for Phase 2C-B:
Verified Annotation Export and Leakage-Safe Dataset Preparation.
"""

import json
import os
import pytest

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
EVAL_DIR = os.path.join(REPO_ROOT, "fixtures", "datasets", "evaluation")
EXPORT_DIR = os.path.join(EVAL_DIR, "exports", "phase_2c_b")
FROZEN_YOLO_DIR = os.path.join(EVAL_DIR, "yolo_dataset")
CANDIDATE_YOLO_DIR = os.path.join(EVAL_DIR, "yolo_dataset_phase_2c_b")
HISTORICAL_CLEAN_EXPORT = os.path.join(EVAL_DIR, "annotations", "exports", "label_studio_export_phase_5_15_clean.json")


def test_phase_2c_b_export_artifacts_exist():
    raw_path = os.path.join(EXPORT_DIR, "label_studio_export_phase_2c_b_raw.json")
    clean_path = os.path.join(EXPORT_DIR, "label_studio_export_phase_2c_b_clean.json")
    meta_path = os.path.join(EXPORT_DIR, "export_metadata.json")
    manifest_csv = os.path.join(EXPORT_DIR, "image_task_manifest.csv")
    checksums_path = os.path.join(EXPORT_DIR, "sha256_checksums.json")

    assert os.path.isfile(raw_path), "Raw export missing"
    assert os.path.isfile(clean_path), "Clean export missing"
    assert os.path.isfile(meta_path), "Metadata missing"
    assert os.path.isfile(manifest_csv), "Manifest CSV missing"
    assert os.path.isfile(checksums_path), "Checksums missing"

    with open(raw_path, "r", encoding="utf-8") as f:
        raw_data = json.load(f)
    assert len(raw_data) == 200, "Raw export should contain all 200 project tasks"

    with open(clean_path, "r", encoding="utf-8") as f:
        clean_data = json.load(f)
    assert len(clean_data) == 192, "Clean export should contain 192 human-annotated tasks"


def test_historical_export_compatibility_preserved():
    with open(HISTORICAL_CLEAN_EXPORT, "r", encoding="utf-8") as f:
        hist_data = json.load(f)
    hist_task_ids = {t["id"] for t in hist_data}
    assert len(hist_task_ids) == 132, "Historical export should have exactly 132 tasks"

    clean_path = os.path.join(EXPORT_DIR, "label_studio_export_phase_2c_b_clean.json")
    with open(clean_path, "r", encoding="utf-8") as f:
        cand_data = json.load(f)
    cand_task_ids = {t["id"] for t in cand_data}

    # All 132 historical tasks must be preserved in the candidate export
    assert hist_task_ids.issubset(cand_task_ids), "Historical task IDs missing from Phase 2C-B export"


def test_frozen_dataset_remains_untouched():
    frozen_summary_path = os.path.join(FROZEN_YOLO_DIR, "dataset_summary.json")
    with open(frozen_summary_path, "r", encoding="utf-8") as f:
        frozen_summary = json.load(f)
    assert frozen_summary["total_human_annotated_images"] == 132, "Frozen dataset was modified!"
    assert frozen_summary["split_counts"]["train"]["image_count"] == 105
    assert frozen_summary["split_counts"]["val"]["image_count"] == 27


def test_candidate_yolo_dataset_structure_and_yaml():
    yaml_path = os.path.join(CANDIDATE_YOLO_DIR, "dataset.yaml")
    summary_path = os.path.join(CANDIDATE_YOLO_DIR, "dataset_summary.json")

    assert os.path.isfile(yaml_path), "dataset.yaml missing"
    assert os.path.isfile(summary_path), "dataset_summary.json missing"

    with open(summary_path, "r", encoding="utf-8") as f:
        summary = json.load(f)

    assert summary["total_human_annotated_images"] == 192
    assert summary["split_counts"]["train"]["image_count"] == 153
    assert summary["split_counts"]["val"]["image_count"] == 39
    assert summary["split_counts"]["train"]["plate_box_count"] == 151
    assert summary["split_counts"]["val"]["plate_box_count"] == 41


def test_candidate_yolo_dataset_zero_leakage():
    train_dir = os.path.join(CANDIDATE_YOLO_DIR, "train", "images")
    val_dir = os.path.join(CANDIDATE_YOLO_DIR, "val", "images")

    train_imgs = set(os.listdir(train_dir))
    val_imgs = set(os.listdir(val_dir))

    assert len(train_imgs) == 153
    assert len(val_imgs) == 39
    # Strict disjointness: zero image overlap
    assert train_imgs.isdisjoint(val_imgs), "Data leakage detected between candidate train and val splits!"

    # Original 27 validation images MUST be in candidate validation set
    orig_val_dir = os.path.join(FROZEN_YOLO_DIR, "val", "images")
    orig_val_imgs = set(os.listdir(orig_val_dir))
    assert len(orig_val_imgs) == 27
    assert orig_val_imgs.issubset(val_imgs), "Original validation image missing from candidate val set"
    assert orig_val_imgs.isdisjoint(train_imgs), "Original validation image leaked into training set!"


def test_yolo_label_coordinate_bounds_and_classes():
    for split in ["train", "val"]:
        lbl_dir = os.path.join(CANDIDATE_YOLO_DIR, split, "labels")
        lbl_files = os.listdir(lbl_dir)
        assert len(lbl_files) > 0

        for f in lbl_files:
            fpath = os.path.join(lbl_dir, f)
            with open(fpath, "r", encoding="utf-8") as lf:
                for line in lf:
                    parts = line.strip().split()
                    if not parts:
                        continue
                    cls_id = int(parts[0])
                    xc, yc, w, h = map(float, parts[1:])

                    assert cls_id in (0, 1), f"Invalid class ID {cls_id} in {f}"
                    assert 0.0 <= xc <= 1.0, f"xc out of bounds in {f}: {xc}"
                    assert 0.0 <= yc <= 1.0, f"yc out of bounds in {f}: {yc}"
                    assert 0.0 < w <= 1.0, f"w out of bounds in {f}: {w}"
                    assert 0.0 < h <= 1.0, f"h out of bounds in {f}: {h}"
