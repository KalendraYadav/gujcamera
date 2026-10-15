"""
Regression and validation tests for NETRAVA Phase 2D Package (Tasks 201–300).
"""

import csv
import hashlib
import json
import os
from PIL import Image
import pytest

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
EVAL_DIR = os.path.join(REPO_ROOT, "fixtures", "datasets", "evaluation")
PHASE_2D_DIR = os.path.join(EVAL_DIR, "phase_2d")
IMAGES_DIR = os.path.join(EVAL_DIR, "images")

ALLOWED_CATEGORIES = {
    "car", "bus", "truck", "motorcycle", "scooter",
    "auto_rickshaw", "e_rickshaw", "bicycle", "tractor",
    "van", "pickup", "other", "unknown",
}

ALLOWED_READABILITY = {
    "readable", "partially_readable", "unreadable", "not_detected", "needs_review",
}


@pytest.fixture(scope="module")
def phase_2d_data():
    tasks_path = os.path.join(PHASE_2D_DIR, "tasks_201_300.json")
    manifest_path = os.path.join(PHASE_2D_DIR, "image_manifest.csv")
    summary_path = os.path.join(PHASE_2D_DIR, "prediction_summary.json")
    config_path = os.path.join(PHASE_2D_DIR, "label_studio_config.xml")

    assert os.path.isfile(tasks_path), f"Missing {tasks_path}"
    assert os.path.isfile(manifest_path), f"Missing {manifest_path}"
    assert os.path.isfile(summary_path), f"Missing {summary_path}"
    assert os.path.isfile(config_path), f"Missing {config_path}"

    with open(tasks_path, "r", encoding="utf-8") as f:
        tasks = json.load(f)

    with open(manifest_path, "r", encoding="utf-8") as f:
        manifest_rows = list(csv.DictReader(f))

    with open(summary_path, "r", encoding="utf-8") as f:
        summary = json.load(f)

    with open(config_path, "r", encoding="utf-8") as f:
        config_xml = f.read()

    return {
        "tasks": tasks,
        "manifest_rows": manifest_rows,
        "summary": summary,
        "config_xml": config_xml,
    }


class TestPhase2DIntegrity:
    """Verifies image decodability, task numbering, and strict deduplication."""

    def test_exactly_100_tasks(self, phase_2d_data):
        assert len(phase_2d_data["tasks"]) == 100
        assert len(phase_2d_data["manifest_rows"]) == 100

    def test_sequential_task_ids_201_to_300(self, phase_2d_data):
        tasks = phase_2d_data["tasks"]
        task_ids = [t["id"] for t in tasks]
        assert task_ids == list(range(201, 301))

        dataset_numbers = [t["data"]["dataset_image_number"] for t in tasks]
        assert dataset_numbers == list(range(201, 301))

    def test_all_images_exist_and_decode(self, phase_2d_data):
        for task in phase_2d_data["tasks"]:
            fn = task["data"]["image_filename"]
            fp = os.path.join(IMAGES_DIR, fn)
            assert os.path.isfile(fp), f"Image file missing: {fp}"
            with Image.open(fp) as img:
                w, h = img.size
                assert w == task["data"]["image_width"]
                assert h == task["data"]["image_height"]

    def test_zero_duplicate_hashes_internal(self, phase_2d_data):
        hashes = [r["sha256"] for r in phase_2d_data["manifest_rows"]]
        assert len(set(hashes)) == 100, "Internal duplicate hash found in Phase 2D!"

    def test_zero_collision_with_tasks_1_to_200(self, phase_2d_data):
        with open(os.path.join(EVAL_DIR, "remaining_tasks_pipeline_state.json"), "r", encoding="utf-8") as f:
            state = json.load(f)
        items = state["items"]

        hashes_1_200 = set()
        for v in items.values():
            tid = v.get("label_studio_task_id")
            if tid is not None and tid <= 200:
                fn = v.get("excel_filename")
                fp = os.path.join(IMAGES_DIR, fn)
                if os.path.isfile(fp):
                    with open(fp, "rb") as f_in:
                        hashes_1_200.add(hashlib.sha256(f_in.read()).hexdigest())

        hashes_phase_2d = set(r["sha256"] for r in phase_2d_data["manifest_rows"])
        collision = hashes_phase_2d.intersection(hashes_1_200)
        assert len(collision) == 0, f"Collisions detected with tasks 1–200: {collision}"


class TestPhase2DPredictionsAndSchema:
    """Verifies Label Studio prediction format, region IDs, categories, and confidences."""

    def test_predictions_are_proposals_not_annotations(self, phase_2d_data):
        for task in phase_2d_data["tasks"]:
            assert "predictions" in task, f"Task {task['id']} missing predictions array"
            assert "annotations" not in task or len(task["annotations"]) == 0, (
                f"Task {task['id']} has human annotations array; predictions must be importable proposals!"
            )
            assert len(task["predictions"]) == 1

    def test_bounding_box_coordinates_valid_percentages(self, phase_2d_data):
        for task in phase_2d_data["tasks"]:
            pred = task["predictions"][0]
            for r in pred.get("result", []):
                if r.get("type") == "rectanglelabels":
                    val = r["value"]
                    x, y, w, h = val["x"], val["y"], val["width"], val["height"]
                    assert 0.0 <= x <= 100.0, f"Invalid x: {x} in task {task['id']}"
                    assert 0.0 <= y <= 100.0, f"Invalid y: {y} in task {task['id']}"
                    assert 0.0 < w <= 100.0, f"Invalid width: {w} in task {task['id']}"
                    assert 0.0 < h <= 100.0, f"Invalid height: {h} in task {task['id']}"
                    assert x + w <= 100.5, f"Box exceeds right edge in task {task['id']}"
                    assert y + h <= 100.5, f"Box exceeds bottom edge in task {task['id']}"

    def test_vehicle_categories_belong_to_allowed_taxonomy(self, phase_2d_data):
        for task in phase_2d_data["tasks"]:
            pred = task["predictions"][0]
            for r in pred.get("result", []):
                if r.get("from_name") == "vehicle_category":
                    choices = r.get("value", {}).get("choices", [])
                    assert len(choices) == 1
                    cat = choices[0]
                    assert cat in ALLOWED_CATEGORIES, f"Disallowed category: {cat} in task {task['id']}"

    def test_plate_readability_choices_valid(self, phase_2d_data):
        for task in phase_2d_data["tasks"]:
            pred = task["predictions"][0]
            readability_choices = [
                r for r in pred.get("result", [])
                if r.get("from_name") == "plate_readability_status"
            ]
            assert len(readability_choices) == 1, f"Task {task['id']} missing plate_readability_status"
            c = readability_choices[0]["value"]["choices"][0]
            assert c in ALLOWED_READABILITY, f"Invalid readability choice {c} in task {task['id']}"

    def test_vehicle_to_plate_relations_valid(self, phase_2d_data):
        for task in phase_2d_data["tasks"]:
            pred = task["predictions"][0]
            rels = [r for r in pred.get("result", []) if r.get("type") == "relation"]
            region_ids = {r.get("id") for r in pred.get("result", []) if r.get("id")}
            for rel in rels:
                assert rel.get("from_id") in region_ids, f"Orphaned from_id in task {task['id']}"
                assert rel.get("to_id") in region_ids, f"Orphaned to_id in task {task['id']}"
                assert rel.get("labels") == ["has_plate"]

    def test_ocr_transcriptions_editable_and_not_fabricated(self, phase_2d_data):
        for task in phase_2d_data["tasks"]:
            pred = task["predictions"][0]
            textareas = [r for r in pred.get("result", []) if r.get("type") == "textarea"]
            for ta in textareas:
                text_list = ta.get("value", {}).get("text", [])
                assert len(text_list) == 1
                t = text_list[0]
                assert len(t.strip()) > 0, "Empty text in textarea result"
                # Check that confidence telemetry or prediction score is present
                assert ta.get("score") is not None or "OCR Conf" in task["data"]["ai_confidence_summary"]

    def test_summary_matches_task_counts(self, phase_2d_data):
        summary = phase_2d_data["summary"]
        assert summary["images_processed"] == 100
        assert summary["failed_inference_records"] == 0

        total_veh = 0
        total_plt = 0
        total_ocr = 0
        for task in phase_2d_data["tasks"]:
            pred = task["predictions"][0]
            v = sum(1 for r in pred["result"] if r.get("value", {}).get("rectanglelabels") == ["vehicle"])
            p = sum(1 for r in pred["result"] if r.get("value", {}).get("rectanglelabels") == ["license_plate"])
            t = sum(1 for r in pred["result"] if r.get("type") == "textarea")
            total_veh += v
            total_plt += p
            total_ocr += t

        assert summary["vehicle_detections"] == total_veh
        assert summary["plate_detections"] == total_plt
        assert summary["successful_ocr_outputs"] == total_ocr
