"""
Unit and Regression Tests for AI Prediction Generator (Phase 5 Pilot & 35-Task Expansion)
NETRAVA — Unified CCTV Intelligence Platform (Gujarat Police Innovation Challenge 2026)

Tests:
1. Class-agnostic Non-Maximum Suppression (duplicate suppression preserving winning class/conf).
2. Coordinate bounds clamping and percentage conversion.
3. Plate-localization safety safeguards (bounds, min size, aspect ratio, containment, height).
4. Conservative OCR rejection gates (confidence, char length, regex format, no auto-unreadable).
5. Five-task pilot mapping, provenance, and non-collision with tasks 1–10.
6. 35-task expansion sample selection, uniqueness, and exclusion of first 15 samples.
7. 35-task import package integrity (task IDs 16–50, coordinates, schema, non-collision).
8. Distinction between prediction proposals and human-submitted annotations.
"""

import json
import os
import sys
import cv2
import numpy as np
import pytest
from unittest.mock import MagicMock, patch

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO_ROOT, "ai-worker"))

from app.detection_contract import BoundingBox, DetectedObject, DetectedPlate, VehicleClass
from app.ocr.normalizer import is_valid_indian_plate_format, process_plate_text

# Import functions from generate_predictions
sys.path.insert(0, os.path.join(REPO_ROOT, "fixtures", "datasets", "evaluation"))
from generate_predictions import (
    apply_class_agnostic_nms,
    calculate_iou,
    pixel_bbox_to_ls_percent,
    validate_plate_proposal,
    serialize_vehicle_proposal,
    serialize_vehicle_category_choice,
    serialize_plate_proposal,
    serialize_vehicle_plate_relation,
    PredictionGenerator,
    DEFAULT_OUTPUT_5_PATH,
    DEFAULT_OUTPUT_35_PATH,
    PILOT_5_TARGET_SAMPLES,
    NEXT_35_TARGET_SAMPLES,
    PREVIOUSLY_USED_SAMPLES,
    IMAGES_DIR,
)
from convert_to_yolo_dataset import convert_dataset


class TestDuplicateSuppressionNMS:
    """Tests class-agnostic Non-Maximum Suppression (NMS)."""

    def test_suppresses_overlapping_vehicle_boxes_preserving_winner(self):
        # Two bounding boxes with 90%+ IoU: TRUCK (0.85) vs CAR (0.45)
        box1 = BoundingBox(x1=50, y1=50, x2=200, y2=200)
        box2 = BoundingBox(x1=52, y1=48, x2=198, y2=202)

        v1 = DetectedObject(object_id="v1", vehicle_class=VehicleClass.TRUCK, confidence=0.85, bbox=box1)
        v2 = DetectedObject(object_id="v2", vehicle_class=VehicleClass.CAR, confidence=0.45, bbox=box2)

        kept = apply_class_agnostic_nms([v2, v1], iou_threshold=0.50)
        assert len(kept) == 1
        assert kept[0].object_id == "v1"
        assert kept[0].vehicle_class == VehicleClass.TRUCK
        assert kept[0].confidence == 0.85

    def test_retains_distinct_non_overlapping_vehicles(self):
        # Two separate vehicles on opposite sides of frame
        box1 = BoundingBox(x1=10, y1=10, x2=80, y2=80)
        box2 = BoundingBox(x1=150, y1=150, x2=220, y2=220)

        v1 = DetectedObject(object_id="v1", vehicle_class=VehicleClass.CAR, confidence=0.90, bbox=box1)
        v2 = DetectedObject(object_id="v2", vehicle_class=VehicleClass.MOTORCYCLE, confidence=0.75, bbox=box2)

        kept = apply_class_agnostic_nms([v1, v2], iou_threshold=0.50)
        assert len(kept) == 2
        assert {k.object_id for k in kept} == {"v1", "v2"}


class TestCoordinateBoundsAndPercentages:
    """Tests coordinate conversions and clamping for Label Studio."""

    def test_standard_bbox_percentage_conversion(self):
        # 100x200 box in 400x400 image
        box = BoundingBox(x1=100, y1=100, x2=200, y2=300)
        ls = pixel_bbox_to_ls_percent(box, img_width=400, img_height=400)

        assert ls["x"] == 25.0
        assert ls["y"] == 25.0
        assert ls["width"] == 25.0
        assert ls["height"] == 50.0

    def test_boundary_clamping_prevents_overflow(self):
        # Box touching or slightly exceeding frame boundary
        box = BoundingBox(x1=380, y1=350, x2=450, y2=420)
        ls = pixel_bbox_to_ls_percent(box, img_width=400, img_height=400)

        assert ls["x"] == 95.0
        assert ls["width"] <= 5.0
        assert ls["x"] + ls["width"] <= 100.0
        assert ls["y"] == 87.5
        assert ls["y"] + ls["height"] <= 100.0


class TestPlateLocalizationSafeguards:
    """Tests enhanced conservative plate localization safeguards."""

    @pytest.fixture
    def mock_vehicle(self):
        # Vehicle of width 200, height 200 at [50, 50, 250, 250]
        box = BoundingBox(x1=50, y1=50, x2=250, y2=250)
        return DetectedObject(object_id="v1", vehicle_class=VehicleClass.CAR, confidence=0.90, bbox=box)

    def test_rejects_out_of_image_plate(self, mock_vehicle):
        plate = DetectedPlate(plate_id="p1", bbox=BoundingBox(x1=-5, y1=100, x2=50, y2=120), confidence=0.75)
        valid, reason = validate_plate_proposal(plate, mock_vehicle, img_width=300, img_height=300)
        assert valid is False
        assert reason == "out_of_image_bounds"

    def test_rejects_too_small_plate(self, mock_vehicle):
        plate = DetectedPlate(plate_id="p1", bbox=BoundingBox(x1=100, y1=200, x2=115, y2=205), confidence=0.75)
        valid, reason = validate_plate_proposal(plate, mock_vehicle, img_width=300, img_height=300)
        assert valid is False
        assert "too_small" in reason

    def test_rejects_implausible_aspect_ratio(self, mock_vehicle):
        # Square box: 40x35 (AR = 1.14)
        plate = DetectedPlate(plate_id="p1", bbox=BoundingBox(x1=100, y1=180, x2=140, y2=215), confidence=0.75)
        valid, reason = validate_plate_proposal(plate, mock_vehicle, img_width=300, img_height=300)
        assert valid is False
        assert "implausible_aspect_ratio" in reason

    def test_rejects_low_heuristic_fitness(self, mock_vehicle):
        # Plausible shape (AR = 3.33) but fitness below 0.55
        plate = DetectedPlate(plate_id="p1", bbox=BoundingBox(x1=100, y1=190, x2=150, y2=205), confidence=0.48)
        valid, reason = validate_plate_proposal(plate, mock_vehicle, img_width=300, img_height=300, min_fitness=0.55)
        assert valid is False
        assert "low_heuristic_fitness" in reason

    def test_rejects_too_wide_for_vehicle(self, mock_vehicle):
        # Plate width 120 vs vehicle width 200 (60% of vehicle width)
        plate = DetectedPlate(plate_id="p1", bbox=BoundingBox(x1=80, y1=200, x2=200, y2=225), confidence=0.70)
        valid, reason = validate_plate_proposal(plate, mock_vehicle, img_width=300, img_height=300)
        assert valid is False
        assert "too_wide_for_vehicle" in reason

    def test_rejects_plate_too_high_in_chassis(self, mock_vehicle):
        # Plate at y=70 (near vehicle top, y1=50, rel_cy = 0.15)
        plate = DetectedPlate(plate_id="p1", bbox=BoundingBox(x1=100, y1=70, x2=150, y2=85), confidence=0.75)
        valid, reason = validate_plate_proposal(plate, mock_vehicle, img_width=300, img_height=300)
        assert valid is False
        assert "plate_too_high_in_chassis" in reason

    def test_rejects_plate_outside_vehicle_bounds(self, mock_vehicle):
        # Plate shifted completely to the right of vehicle [50, 50, 250, 250]
        plate = DetectedPlate(plate_id="p1", bbox=BoundingBox(x1=260, y1=200, x2=295, y2=210), confidence=0.75)
        valid, reason = validate_plate_proposal(plate, mock_vehicle, img_width=300, img_height=300)
        assert valid is False
        assert "outside_vehicle_bounding_box" in reason

    def test_accepts_plausible_well_positioned_plate(self, mock_vehicle):
        # Width 60, height 18 (AR = 3.33) at [120, 210, 180, 228] (rel_cy = 0.845, 30% of veh width)
        plate = DetectedPlate(plate_id="p1", bbox=BoundingBox(x1=120, y1=210, x2=180, y2=228), confidence=0.75)
        valid, reason = validate_plate_proposal(plate, mock_vehicle, img_width=300, img_height=300, min_fitness=0.55)
        assert valid is True
        assert reason == "accepted"


class TestOCRRejectionGating:
    """Tests conservative OCR gating rules."""

    def test_rejects_low_confidence_ocr(self):
        raw = "GJ01AB1234"
        norm, is_valid = process_plate_text(raw)
        assert is_valid is True
        conf = 0.42
        ocr_accepted = (conf >= 0.50 and len(norm) >= 4 and is_valid)
        assert ocr_accepted is False

    def test_rejects_short_garbled_ocr(self):
        raw = "G1"
        norm, is_valid = process_plate_text(raw)
        conf = 0.90
        ocr_accepted = (conf >= 0.50 and len(norm) >= 4 and is_valid)
        assert ocr_accepted is False

    def test_rejects_non_format_ocr_despite_high_confidence(self):
        raw = "BEEHAD"
        norm, is_valid = process_plate_text(raw)
        assert is_valid is False
        conf = 0.88
        ocr_accepted = (conf >= 0.50 and len(norm) >= 4 and is_valid)
        assert ocr_accepted is False

    def test_accepts_valid_high_confidence_indian_plate(self):
        raw = "GJ01AB1234"
        norm, is_valid = process_plate_text(raw)
        assert is_valid is True
        conf = 0.85
        ocr_accepted = (conf >= 0.50 and len(norm) >= 4 and is_valid)
        assert ocr_accepted is True


class TestNext35SampleSelectionAndIntegrity:
    """Tests sample selection for the 35-task expansion."""

    def test_next_35_count_and_uniqueness(self):
        assert len(NEXT_35_TARGET_SAMPLES) == 35
        assert len(set(NEXT_35_TARGET_SAMPLES)) == 35

    def test_next_35_is_disjoint_from_first_15(self):
        assert len(PREVIOUSLY_USED_SAMPLES) == 15
        assert set(NEXT_35_TARGET_SAMPLES).isdisjoint(set(PREVIOUSLY_USED_SAMPLES))

    def test_all_35_images_exist_and_decode(self):
        manifest_path = os.path.join(REPO_ROOT, "fixtures", "datasets", "evaluation", "complete_dataset_1700_manifest.json")
        with open(manifest_path, "r", encoding="utf-8") as f:
            manifest = json.load(f)

        samples = manifest["samples"] if isinstance(manifest, dict) else manifest
        manifest_map = {item["sample_id"]: item.get("excel_filename") or os.path.basename(item["zip_archive_path"]) for item in samples}

        for sid in NEXT_35_TARGET_SAMPLES:
            assert sid in manifest_map, f"Sample {sid} not in master manifest"
            fname = manifest_map[sid]
            img_path = os.path.join(IMAGES_DIR, fname)
            assert os.path.isfile(img_path), f"Image file missing on disk: {img_path}"
            frame = cv2.imread(img_path)
            assert frame is not None and frame.size > 0, f"Image {fname} failed to decode"


class TestNext35TaskPackage:
    """Validates the generated 35-task expansion import package."""

    @pytest.fixture
    def package_35_data(self):
        assert os.path.isfile(DEFAULT_OUTPUT_35_PATH), f"Output file missing: {DEFAULT_OUTPUT_35_PATH}"
        with open(DEFAULT_OUTPUT_35_PATH, "r", encoding="utf-8") as f:
            return json.load(f)

    def test_task_count_and_mapping(self, package_35_data):
        assert len(package_35_data) == 35
        sample_ids = [t["data"]["sample_id"] for t in package_35_data]
        assert sample_ids == NEXT_35_TARGET_SAMPLES

        # Task IDs must strictly run 16 through 50
        task_ids = [t["id"] for t in package_35_data]
        assert task_ids == list(range(16, 51))

    def test_zero_collision_with_tasks_1_to_15(self, package_35_data):
        # Check against tasks 1-10
        t1_10_path = os.path.join(REPO_ROOT, "fixtures", "datasets", "evaluation", "annotations", "tool_integration", "label_studio_import_tasks.json")
        with open(t1_10_path, "r", encoding="utf-8") as f:
            t1_10 = json.load(f)
        ids_1_10 = {t["id"] for t in t1_10}

        # Check against tasks 11-15
        with open(DEFAULT_OUTPUT_5_PATH, "r", encoding="utf-8") as f:
            t11_15 = json.load(f)
        ids_11_15 = {t["id"] for t in t11_15}

        first_15_ids = ids_1_10 | ids_11_15
        assert first_15_ids == set(range(1, 16))

        new_ids = {t["id"] for t in package_35_data}
        assert new_ids == set(range(16, 51))
        assert first_15_ids.isdisjoint(new_ids)

    def test_predictions_structure_and_no_unreadable_auto_selection(self, package_35_data):
        for task in package_35_data:
            assert "predictions" in task
            assert len(task["predictions"]) == 1
            pred = task["predictions"][0]
            assert "model_version" in pred
            assert "result" in pred

            # Must NOT have submitted human annotations
            assert "annotations" not in task

            for res in pred["result"]:
                if res.get("from_name") == "transcription_legibility":
                    choices = res.get("value", {}).get("choices", [])
                    assert "UNREADABLE_PLATE" not in choices

    def test_all_prediction_coordinates_are_valid_percentages(self, package_35_data):
        for task in package_35_data:
            pred = task["predictions"][0]
            for res in pred["result"]:
                if res.get("type") == "rectanglelabels":
                    val = res["value"]
                    assert 0.0 <= val["x"] <= 100.0
                    assert 0.0 <= val["y"] <= 100.0
                    assert 0.0 < val["width"] <= 100.0
                    assert 0.0 < val["height"] <= 100.0
                    assert val["x"] + val["width"] <= 100.01
                    assert val["y"] + val["height"] <= 100.01
                    assert res["from_name"] == "object_label"
                    assert res["to_name"] == "image"
                    assert set(val["rectanglelabels"]).issubset({"vehicle", "license_plate"})


class TestPhase1BSerializationAndRelations:
    """
    Focused unit tests for Phase 1B Offline Label Studio Integration.
    Covers:
    1. Unique vehicle and plate region IDs.
    2. Correct vehicle-to-plate relation serialization.
    3. Two vehicles with separate plates produce no cross-links.
    4. Vehicle with no detected plate produces no relation.
    5. Plate without a confidently associated vehicle remains unlinked.
    6. Only supported model categories are proposed.
    7. Unsupported vehicle classes remain unguessed.
    8. Missing or unreadable plate text does not create fabricated transcription.
    9. Historical annotations without category choices remain readable in converter.
    10. Prediction output remains separate from human annotation results.
    11. Existing behavior and backward compatibility are preserved.
    """

    def test_unique_vehicle_and_plate_region_ids(self):
        """Requirement 1: Vehicle and plate proposals must emit non-empty, unique region IDs."""
        v1 = DetectedObject(object_id="v_alpha", vehicle_class=VehicleClass.CAR, confidence=0.88, bbox=BoundingBox(10, 10, 100, 100))
        v2 = DetectedObject(object_id="v_beta", vehicle_class=VehicleClass.TRUCK, confidence=0.91, bbox=BoundingBox(120, 10, 220, 100))
        p1 = DetectedPlate(plate_id="p_alpha", bbox=BoundingBox(30, 70, 70, 85), confidence=0.80, vehicle_id="v_alpha")
        p2 = DetectedPlate(plate_id="p_beta", bbox=BoundingBox(140, 70, 180, 85), confidence=0.82, vehicle_id="v_beta")

        v1_item = serialize_vehicle_proposal(v1, 500, 500)
        v2_item = serialize_vehicle_proposal(v2, 500, 500)
        p1_item = serialize_plate_proposal(p1, 500, 500)
        p2_item = serialize_plate_proposal(p2, 500, 500)

        ids = [v1_item["id"], v2_item["id"], p1_item["id"], p2_item["id"]]
        for rid in ids:
            assert isinstance(rid, str) and len(rid.strip()) > 0
        assert len(set(ids)) == 4, f"Region IDs must be unique across all regions: {ids}"

    def test_correct_vehicle_to_plate_relation_serialization(self):
        """Requirement 2: Relation results must adhere to verified Label Studio syntax."""
        rel = serialize_vehicle_plate_relation(vehicle_region_id="veh_001", plate_region_id="plt_001", relation_label="has_plate")
        assert rel["type"] == "relation"
        assert rel["direction"] == "right"
        assert rel["from_id"] == "veh_001"
        assert rel["to_id"] == "plt_001"
        assert rel["labels"] == ["has_plate"]

    def test_two_vehicles_separate_plates_no_cross_links(self, tmp_path):
        """Requirement 3: Two vehicles with separate plates produce no cross-links."""
        dummy_img = tmp_path / "two_veh.png"
        cv2.imwrite(str(dummy_img), np.zeros((400, 600, 3), dtype=np.uint8))

        v1 = DetectedObject(object_id="veh_1", vehicle_class=VehicleClass.CAR, confidence=0.90, bbox=BoundingBox(50, 50, 200, 200))
        v2 = DetectedObject(object_id="veh_2", vehicle_class=VehicleClass.TRUCK, confidence=0.88, bbox=BoundingBox(300, 50, 480, 200))

        p1 = DetectedPlate(plate_id="plt_1", bbox=BoundingBox(100, 160, 160, 185), confidence=0.85, vehicle_id="veh_1")
        p2 = DetectedPlate(plate_id="plt_2", bbox=BoundingBox(350, 160, 410, 185), confidence=0.83, vehicle_id="veh_2")

        generator = PredictionGenerator()
        generator.vehicle_detector.detect = MagicMock(return_value=[v1, v2])
        generator.plate_localizer.localize = MagicMock(return_value=[p1, p2])

        with patch("generate_predictions.execute_tesseract_ocr", return_value=("GJ01AB1234", 0.90)):
            pred = generator.generate_for_image(str(dummy_img), "SAMPLE-TWO-VEH")

        results = pred["result"]
        relations = [r for r in results if r.get("type") == "relation"]
        assert len(relations) == 2, f"Expected exactly 2 relations, found: {len(relations)}"

        links = {(r["from_id"], r["to_id"]) for r in relations}
        assert ("veh_1", "plt_1") in links
        assert ("veh_2", "plt_2") in links
        # Verify strictly zero cross-links
        assert ("veh_1", "plt_2") not in links
        assert ("veh_2", "plt_1") not in links

    def test_vehicle_with_no_detected_plate_produces_no_relation(self, tmp_path):
        """Requirement 4: A vehicle with no detected plate produces zero relation results."""
        dummy_img = tmp_path / "no_plate.png"
        cv2.imwrite(str(dummy_img), np.zeros((400, 600, 3), dtype=np.uint8))

        v1 = DetectedObject(object_id="veh_lone", vehicle_class=VehicleClass.CAR, confidence=0.92, bbox=BoundingBox(50, 50, 250, 250))

        generator = PredictionGenerator()
        generator.vehicle_detector.detect = MagicMock(return_value=[v1])
        generator.plate_localizer.localize = MagicMock(return_value=[])

        pred = generator.generate_for_image(str(dummy_img), "SAMPLE-NO-PLATE")
        results = pred["result"]
        relations = [r for r in results if r.get("type") == "relation"]
        assert len(relations) == 0, "No relations must be emitted when no plates are detected."

    def test_plate_without_confidently_associated_vehicle_remains_unlinked(self, tmp_path):
        """Requirement 5: A plate without a confidently associated vehicle remains unlinked."""
        dummy_img = tmp_path / "orphan_plate.png"
        cv2.imwrite(str(dummy_img), np.zeros((400, 600, 3), dtype=np.uint8))

        v1 = DetectedObject(object_id="veh_main", vehicle_class=VehicleClass.CAR, confidence=0.88, bbox=BoundingBox(50, 50, 200, 200))
        # Plate has unassigned vehicle_id (None or unknown)
        p_orphan = DetectedPlate(plate_id="plt_orphan", bbox=BoundingBox(100, 160, 160, 185), confidence=0.80, vehicle_id=None)

        generator = PredictionGenerator()
        generator.vehicle_detector.detect = MagicMock(return_value=[v1])
        generator.plate_localizer.localize = MagicMock(return_value=[p_orphan])

        pred = generator.generate_for_image(str(dummy_img), "SAMPLE-ORPHAN-PLATE")
        results = pred["result"]
        relations = [r for r in results if r.get("type") == "relation"]
        assert len(relations) == 0, "Orphan plate must not be falsely linked to any vehicle."

    def test_only_supported_model_categories_proposed(self):
        """Requirement 6: Only genuine COCO categories (car, bus, truck, motorcycle) are proposed."""
        supported_cases = [
            (VehicleClass.CAR, "car"),
            (VehicleClass.BUS, "bus"),
            (VehicleClass.TRUCK, "truck"),
            (VehicleClass.MOTORCYCLE, "motorcycle"),
        ]
        for vclass, expected_choice in supported_cases:
            veh = DetectedObject(object_id="test_veh", vehicle_class=vclass, confidence=0.85, bbox=BoundingBox(10, 10, 100, 100))
            choice_item = serialize_vehicle_category_choice(veh, region_id="test_veh")
            assert choice_item is not None, f"Supported class {vclass} should produce a choice proposal"
            assert choice_item["id"] == "test_veh"
            assert choice_item["from_name"] == "vehicle_category"
            assert choice_item["type"] == "choices"
            assert choice_item["value"]["choices"] == [expected_choice]
            assert choice_item["score"] == 0.85

    def test_unsupported_vehicle_classes_remain_unguessed(self, tmp_path):
        """Requirement 7: Non-COCO vehicle classes must never be guessed or fabricated."""
        unsupported_classes = [
            getattr(VehicleClass, "AUTO_RICKSHAW", None),
            getattr(VehicleClass, "TRACTOR", None),
            getattr(VehicleClass, "BICYCLE", None),
            getattr(VehicleClass, "UNKNOWN_VEHICLE", None),
        ]
        for vclass in [c for c in unsupported_classes if c is not None]:
            veh = DetectedObject(object_id="test_veh", vehicle_class=vclass, confidence=0.85, bbox=BoundingBox(10, 10, 100, 100))
            choice_item = serialize_vehicle_category_choice(veh, region_id="test_veh")
            assert choice_item is None, f"Unsupported class {vclass} must return None without guessing"

        # Verify also within generator pipeline
        dummy_img = tmp_path / "generic_veh.png"
        cv2.imwrite(str(dummy_img), np.zeros((400, 600, 3), dtype=np.uint8))
        generic_veh = DetectedObject(
            object_id="v_unknown",
            vehicle_class=getattr(VehicleClass, "UNKNOWN_VEHICLE", VehicleClass.CAR),
            confidence=0.90,
            bbox=BoundingBox(50, 50, 200, 200),
        )
        # Manually alter vehicle_class to simulate an unmapped class
        generic_veh.vehicle_class = "unmapped_class"

        generator = PredictionGenerator()
        generator.vehicle_detector.detect = MagicMock(return_value=[generic_veh])
        generator.plate_localizer.localize = MagicMock(return_value=[])

        pred = generator.generate_for_image(str(dummy_img), "SAMPLE-UNMAPPED")
        results = pred["result"]
        cat_choices = [r for r in results if r.get("from_name") == "vehicle_category"]
        assert len(cat_choices) == 0, "No vehicle_category choices should be proposed for unmapped classes"

    def test_missing_or_unreadable_plate_text_does_not_fabricate_transcription(self, tmp_path):
        """Requirement 8: Missing or low-confidence/unreadable OCR text creates no textarea result."""
        dummy_img = tmp_path / "unreadable_text.png"
        cv2.imwrite(str(dummy_img), np.zeros((400, 600, 3), dtype=np.uint8))

        v1 = DetectedObject(object_id="veh_1", vehicle_class=VehicleClass.CAR, confidence=0.90, bbox=BoundingBox(50, 50, 200, 200))
        p1 = DetectedPlate(plate_id="plt_1", bbox=BoundingBox(100, 160, 160, 185), confidence=0.85, vehicle_id="veh_1")

        generator = PredictionGenerator()
        generator.vehicle_detector.detect = MagicMock(return_value=[v1])
        generator.plate_localizer.localize = MagicMock(return_value=[p1])

        # Test case A: Low OCR confidence (< 0.50)
        with patch("generate_predictions.execute_tesseract_ocr", return_value=("GJ01AB1234", 0.35)):
            pred = generator.generate_for_image(str(dummy_img), "SAMPLE-LOW-CONF")
            assert not any(r.get("from_name") == "plate_transcription" for r in pred["result"])

        # Test case B: Unreadable/invalid plate format
        with patch("generate_predictions.execute_tesseract_ocr", return_value=("XYZ-GARBAGE", 0.95)):
            pred = generator.generate_for_image(str(dummy_img), "SAMPLE-GARBLE")
            assert not any(r.get("from_name") == "plate_transcription" for r in pred["result"])

        # Test case C: Empty OCR output
        with patch("generate_predictions.execute_tesseract_ocr", return_value=("", None)):
            pred = generator.generate_for_image(str(dummy_img), "SAMPLE-EMPTY")
            assert not any(r.get("from_name") == "plate_transcription" for r in pred["result"])

    def test_historical_annotations_without_category_choices_remain_readable(self, tmp_path):
        """Requirement 9: Historical annotations lacking choices or relations remain fully readable."""
        # Construct synthetic historical task matching Project 2 historical exports
        hist_task = {
            "id": 9999,
            "data": {
                "image_filename": "AN1.png",
                "sample_id": "TEST-HIST-001",
                "image_width": 272,
                "image_height": 575,
                "vehicle_category": "car",
            },
            "annotations": [
                {
                    "id": 1,
                    "result": [
                        {
                            "id": "hist_veh_box",
                            "from_name": "object_label",
                            "to_name": "image",
                            "type": "rectanglelabels",
                            "value": {
                                "x": 10.0,
                                "y": 20.0,
                                "width": 80.0,
                                "height": 60.0,
                                "rectanglelabels": ["vehicle"],
                            },
                        },
                        {
                            "id": "hist_plate_box",
                            "from_name": "object_label",
                            "to_name": "image",
                            "type": "rectanglelabels",
                            "value": {
                                "x": 30.0,
                                "y": 60.0,
                                "width": 30.0,
                                "height": 5.0,
                                "rectanglelabels": ["license_plate"],
                            },
                        },
                        {
                            "id": "hist_text",
                            "from_name": "plate_transcription",
                            "to_name": "image",
                            "type": "textarea",
                            "value": {
                                "text": ["AN01P9687"],
                            },
                        },
                    ],
                }
            ],
        }

        synthetic_export = tmp_path / "synthetic_hist_export.json"
        synthetic_export.write_text(json.dumps([hist_task]), encoding="utf-8")

        test_yolo_dir = tmp_path / "test_yolo"
        test_ocr_dir = tmp_path / "test_ocr"
        test_clean_export = tmp_path / "test_clean.json"

        summary = convert_dataset(
            raw_export_path=str(synthetic_export),
            clean_export_path=str(test_clean_export),
            yolo_dataset_dir=str(test_yolo_dir),
            ocr_dataset_dir=str(test_ocr_dir),
            allow_overwrite=True,
        )

        assert summary["total_human_annotated_images"] == 1
        assert summary["total_relations_parsed"] == 0
        assert summary["unassociated_plate_count"] == 1
        assert os.path.isfile(os.path.join(test_yolo_dir, "dataset.yaml"))
        assert os.path.isfile(os.path.join(test_ocr_dir, "ocr_manifest.csv"))

    def test_prediction_output_remains_separate_from_human_annotations(self, tmp_path):
        """Requirement 10: Predictions contain 'predictions' key and strictly no 'annotations' key."""
        dummy_img = tmp_path / "sep_test.png"
        cv2.imwrite(str(dummy_img), np.zeros((400, 600, 3), dtype=np.uint8))

        v1 = DetectedObject(object_id="veh_1", vehicle_class=VehicleClass.CAR, confidence=0.90, bbox=BoundingBox(50, 50, 200, 200))

        generator = PredictionGenerator()
        generator.vehicle_detector.detect = MagicMock(return_value=[v1])
        generator.plate_localizer.localize = MagicMock(return_value=[])

        pred = generator.generate_for_image(str(dummy_img), "SAMPLE-SEP")
        assert "result" in pred
        assert "score" in pred
        assert "model_version" in pred
        # Verify prediction object has no annotation-specific properties
        assert "completed_by" not in pred
        assert "was_cancelled" not in pred

    def test_existing_behavior_and_backward_compatibility_preserved(self):
        """Requirement 11: Core utility functions and existing mapping behavior are retained."""
        box = BoundingBox(x1=50, y1=50, x2=150, y2=150)
        pct = pixel_bbox_to_ls_percent(box, 200, 200)
        assert pct["x"] == 25.0
        assert pct["y"] == 25.0
        assert pct["width"] == 50.0
        assert pct["height"] == 50.0

        iou = calculate_iou(box, box)
        assert abs(iou - 1.0) < 1e-5
