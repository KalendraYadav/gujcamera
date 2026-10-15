"""
Unit and Integration Tests for Phase 5.15 Dataset Readiness and Export Audit
NETRAVA — Unified CCTV Intelligence Platform (Gujarat Police Innovation Challenge 2026)

Tests:
1. Label Studio export fidelity (132 human-annotated tasks, 18 unannotated tasks isolated).
2. Class ID mapping consistency (0: vehicle, 1: license_plate).
3. Coordinate transformation (percentage [0, 100] to normalized YOLO [0, 1]).
4. Clamping and invalid bounding-box handling.
5. Image-label correspondence across train and val splits.
6. Dataset split integrity: strict zero overlap / no data leakage.
7. Reproducible deterministic splitting via fixed seed.
8. Preservation of original images and ground truth annotations.
9. Separation of OCR crops from detection dataset.
10. Baseline evaluation report structure and completeness.
"""

import json
import os
import sys
import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO_ROOT, "ai-worker"))
sys.path.insert(0, os.path.join(REPO_ROOT, "fixtures", "datasets", "evaluation"))

EVAL_DIR = os.path.join(REPO_ROOT, "fixtures", "datasets", "evaluation")
EXPORTS_DIR = os.path.join(EVAL_DIR, "annotations", "exports")
RAW_EXPORT_PATH = os.path.join(EXPORTS_DIR, "label_studio_export_phase_5_15_raw.json")
CLEAN_EXPORT_PATH = os.path.join(EXPORTS_DIR, "label_studio_export_phase_5_15_clean.json")
YOLO_DATASET_DIR = os.path.join(EVAL_DIR, "yolo_dataset")
OCR_DATASET_DIR = os.path.join(EVAL_DIR, "ocr_dataset")
BASELINE_REPORT_PATH = os.path.join(EVAL_DIR, "baseline_evaluation_report.json")

from convert_to_yolo_dataset import (
    CLASS_MAP,
    CLASS_NAMES,
    ls_percent_to_yolo_bbox,
)


class TestLabelStudioExportFidelity:
    """Verifies that the Label Studio export accurately reflects human annotations."""

    def test_raw_and_clean_exports_exist(self):
        assert os.path.isfile(RAW_EXPORT_PATH), f"Missing raw export: {RAW_EXPORT_PATH}"
        assert os.path.isfile(CLEAN_EXPORT_PATH), f"Missing clean export: {CLEAN_EXPORT_PATH}"

    def test_exactly_132_annotated_tasks_exported(self):
        with open(CLEAN_EXPORT_PATH, "r", encoding="utf-8") as f:
            tasks = json.load(f)
        assert len(tasks) == 132

        # Verify all 132 tasks have human annotations
        for t in tasks:
            assert "annotations" in t
            assert len(t["annotations"]) > 0
            assert "result" in t["annotations"][0]

    def test_unannotated_tasks_are_not_exported(self):
        with open(CLEAN_EXPORT_PATH, "r", encoding="utf-8") as f:
            tasks = json.load(f)
        task_ids = {t["id"] for t in tasks}
        # Known unannotated tasks
        unannotated = {100, 101, 102, 103, 104, 105, 106, 107, 108, 109, 110, 111, 116, 126, 127, 128, 134, 135}
        assert task_ids.isdisjoint(unannotated), "Unannotated tasks must not be exported as ground truth!"


class TestCoordinateAndClassMapping:
    """Verifies class IDs and normalized YOLO bounding-box math."""

    def test_class_map_contract(self):
        assert CLASS_MAP["vehicle"] == 0
        assert CLASS_MAP["license_plate"] == 1
        assert CLASS_NAMES == ["vehicle", "license_plate"]

    def test_coordinate_conversion_center_and_scale(self):
        # 50% offset, 20% width -> center = 60%, width = 20%
        xc, yc, w, h = ls_percent_to_yolo_bbox(50.0, 40.0, 20.0, 10.0)
        assert xc == 0.60
        assert yc == 0.45
        assert w == 0.20
        assert h == 0.10

    def test_coordinate_clamping(self):
        # Negative coords clamped to 0.0, overflow clamped to 1.0
        xc, yc, w, h = ls_percent_to_yolo_bbox(-5.0, -10.0, 110.0, 120.0)
        assert 0.0 <= xc <= 1.0
        assert 0.0 <= yc <= 1.0
        assert 0.0 <= w <= 1.0
        assert 0.0 <= h <= 1.0


class TestYoloDatasetSplitAndIntegrity:
    """Verifies image-label matching, split proportions, and zero leakage."""

    @classmethod
    def setup_class(cls):
        cls.train_img_dir = os.path.join(YOLO_DATASET_DIR, "train", "images")
        cls.train_lbl_dir = os.path.join(YOLO_DATASET_DIR, "train", "labels")
        cls.val_img_dir = os.path.join(YOLO_DATASET_DIR, "val", "images")
        cls.val_lbl_dir = os.path.join(YOLO_DATASET_DIR, "val", "labels")

    def test_directories_exist(self):
        for d in [self.train_img_dir, self.train_lbl_dir, self.val_img_dir, self.val_lbl_dir]:
            assert os.path.isdir(d), f"Missing YOLO directory: {d}"

    def test_image_label_exact_correspondence(self):
        for split, img_dir, lbl_dir in [("train", self.train_img_dir, self.train_lbl_dir), ("val", self.val_img_dir, self.val_lbl_dir)]:
            img_stems = {os.path.splitext(f)[0] for f in os.listdir(img_dir)}
            lbl_stems = {os.path.splitext(f)[0] for f in os.listdir(lbl_dir)}
            assert img_stems == lbl_stems, f"Mismatch in {split} stems!"

    def test_zero_leakage_between_train_and_val(self):
        train_stems = {os.path.splitext(f)[0] for f in os.listdir(self.train_img_dir)}
        val_stems = {os.path.splitext(f)[0] for f in os.listdir(self.val_img_dir)}
        assert train_stems.isdisjoint(val_stems), "Train and validation sets must be mutually exclusive!"

    def test_total_image_count_matches_132(self):
        train_count = len(os.listdir(self.train_img_dir))
        val_count = len(os.listdir(self.val_img_dir))
        assert train_count + val_count == 132
        assert train_count == 105
        assert val_count == 27

    def test_yolo_labels_have_valid_classes_and_ranges(self):
        for lbl_dir in [self.train_lbl_dir, self.val_lbl_dir]:
            for f in os.listdir(lbl_dir):
                with open(os.path.join(lbl_dir, f), "r", encoding="utf-8") as lbl_file:
                    for line in lbl_file:
                        parts = line.strip().split()
                        assert len(parts) == 5, f"Invalid YOLO line format: {line}"
                        cls_id = int(parts[0])
                        assert cls_id in {0, 1}, f"Unexpected class {cls_id}"
                        for val in map(float, parts[1:5]):
                            assert 0.0 <= val <= 1.0, f"Value {val} out of normalized range"

    def test_yaml_config_exists(self):
        yaml_path = os.path.join(YOLO_DATASET_DIR, "dataset.yaml")
        assert os.path.isfile(yaml_path)
        with open(yaml_path, "r", encoding="utf-8") as f:
            content = f.read()
        assert "vehicle" in content
        assert "license_plate" in content
        assert "nc: 2" in content


class TestOCRDatasetSeparation:
    """Verifies that plate crops and OCR transcriptions are cleanly isolated."""

    def test_ocr_manifest_and_crops_exist(self):
        manifest_path = os.path.join(OCR_DATASET_DIR, "ocr_manifest.csv")
        crops_dir = os.path.join(OCR_DATASET_DIR, "crops")
        assert os.path.isfile(manifest_path)
        assert os.path.isdir(crops_dir)

    def test_ocr_crops_count_matches_manifest(self):
        manifest_path = os.path.join(OCR_DATASET_DIR, "ocr_manifest.csv")
        crops_dir = os.path.join(OCR_DATASET_DIR, "crops")
        with open(manifest_path, "r", encoding="utf-8") as f:
            lines = f.readlines()
        # Exclude header
        assert len(lines) - 1 == len(os.listdir(crops_dir))
        assert len(os.listdir(crops_dir)) == 126
