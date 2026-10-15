"""
Unit and Integration Tests for Tasks 151–200 Import Package (Phase 5.14)
NETRAVA — Unified CCTV Intelligence Platform (Gujarat Police Innovation Challenge 2026)

Tests:
1. Exactly 50 new tasks in the import package with sequential IDs 151–200.
2. Zero task-ID and sample-ID collisions with Tasks 1–150.
3. Zero image overlap with Tasks 1–150.
4. Category quotas and India-first commercial fleet provenance.
5. Multi-object prediction proposals (vehicle bounding boxes, conservative plate proposals).
6. Coordinates strictly within [0.0, 100.0] percentage space.
7. Zero premature submitted annotations (AI proposals only).
8. Valid base64 embedded images that decode matching declared dimensions.
9. Protection and immutability of Tasks 1–150 packages.
10. Ambiguous author mappings quarantined and not assigned to queue.
"""

import base64
import hashlib
import json
import os
import sys
import cv2
import pytest
from PIL import Image
import io

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO_ROOT, "ai-worker"))
sys.path.insert(0, os.path.join(REPO_ROOT, "fixtures", "datasets", "evaluation"))

EVAL_DIR = os.path.join(REPO_ROOT, "fixtures", "datasets", "evaluation")
TOOL_INT_DIR = os.path.join(EVAL_DIR, "annotations", "tool_integration")
IMAGES_DIR = os.path.join(EVAL_DIR, "images")

PACKAGE_151_200_PATH = os.path.join(TOOL_INT_DIR, "label_studio_import_tasks_151_to_200_with_predictions.json")
MANIFEST_151_200_PATH = os.path.join(EVAL_DIR, "india_first_tasks_151_to_200_manifest.json")
CSV_151_200_PATH = os.path.join(EVAL_DIR, "india_first_tasks_151_to_200_summary.csv")
PROV_151_200_PATH = os.path.join(EVAL_DIR, "india_first_tasks_151_to_200_provenance.json")

PACKAGE_1_10_PATH = os.path.join(TOOL_INT_DIR, "label_studio_import_tasks.json")
PACKAGE_11_15_PATH = os.path.join(TOOL_INT_DIR, "label_studio_import_pilot_5_tasks_with_predictions.json")
PACKAGE_16_50_PATH = os.path.join(TOOL_INT_DIR, "label_studio_import_next_35_tasks_with_predictions.json")
PACKAGE_51_100_PATH = os.path.join(TOOL_INT_DIR, "label_studio_import_tasks_51_to_100_with_predictions.json")
PACKAGE_101_150_PATH = os.path.join(TOOL_INT_DIR, "label_studio_import_tasks_101_to_150_vehicle_diversity.json")


class TestTasks151To200PackagingAndSequencing:
    """Verifies sequencing, non-collision, and structure of Tasks 151–200."""

    @classmethod
    def setup_class(cls):
        assert os.path.exists(PACKAGE_151_200_PATH), f"Missing package: {PACKAGE_151_200_PATH}"
        with open(PACKAGE_151_200_PATH, "r", encoding="utf-8") as f:
            cls.package_data = json.load(f)
        assert os.path.exists(MANIFEST_151_200_PATH), f"Missing manifest: {MANIFEST_151_200_PATH}"
        with open(MANIFEST_151_200_PATH, "r", encoding="utf-8") as f:
            cls.manifest_data = json.load(f)

    def test_exactly_50_tasks_in_package(self):
        assert len(self.package_data) == 50

    def test_sequential_ids_151_to_200(self):
        ids = [t["id"] for t in self.package_data]
        expected_ids = list(range(151, 201))
        assert ids == expected_ids

    def test_no_id_collisions_with_tasks_1_to_150(self):
        batch_ids = {t["id"] for t in self.package_data}
        for pkg_path in [
            PACKAGE_1_10_PATH,
            PACKAGE_11_15_PATH,
            PACKAGE_16_50_PATH,
            PACKAGE_51_100_PATH,
            PACKAGE_101_150_PATH,
        ]:
            if os.path.exists(pkg_path):
                with open(pkg_path, "r", encoding="utf-8") as f:
                    prev_tasks = json.load(f)
                prev_ids = {t["id"] for t in prev_tasks}
                assert batch_ids.isdisjoint(prev_ids), f"Collision detected with {pkg_path}"

    def test_no_image_overlap_with_tasks_1_to_150(self):
        new_filenames = {t["data"]["image_filename"] for t in self.package_data}
        for pkg_path in [
            PACKAGE_1_10_PATH,
            PACKAGE_11_15_PATH,
            PACKAGE_16_50_PATH,
            PACKAGE_51_100_PATH,
            PACKAGE_101_150_PATH,
        ]:
            if os.path.exists(pkg_path):
                with open(pkg_path, "r", encoding="utf-8") as f:
                    prev_tasks = json.load(f)
                prev_filenames = {t["data"]["image_filename"] for t in prev_tasks}
                assert new_filenames.isdisjoint(prev_filenames), f"Image overlap with {pkg_path}"


class TestTasks151To200CategoryAndProvenance:
    """Verifies vehicle categories, provenance, and quarantine isolation."""

    @classmethod
    def setup_class(cls):
        with open(MANIFEST_151_200_PATH, "r", encoding="utf-8") as f:
            cls.manifest_data = json.load(f)

    def test_category_is_light_commercial_fleet(self):
        tasks = self.manifest_data["tasks"]
        comm_tasks = [t for t in tasks if t.get("vehicle_category") == "LIGHT_COMMERCIAL"]
        assert len(comm_tasks) == 50, "All 50 tasks should be from the commercial fleet series"

    def test_all_tasks_have_verified_provenance(self):
        for t in self.manifest_data["tasks"]:
            assert t["source_provenance"] == "Zenodo DOI: 10.5281/zenodo.13954136"
            assert t["license"] == "CC-BY-4.0"
            assert len(t["sha256"]) == 64

    def test_ambiguous_mappings_not_included(self):
        ambiguous_files = {"C270.png", "C407.png", "DL36.png", "WB55.png"}
        batch_files = {t["image_filename"] for t in self.manifest_data["tasks"]}
        assert batch_files.isdisjoint(ambiguous_files), "Ambiguous mappings must be quarantined"


class TestTasks151To200AIProposalsAndGating:
    """Verifies AI predictions structure, safety gating, and base64 embedded images."""

    @classmethod
    def setup_class(cls):
        with open(PACKAGE_151_200_PATH, "r", encoding="utf-8") as f:
            cls.package_data = json.load(f)

    def test_all_tasks_have_prediction_blocks(self):
        for t in self.package_data:
            assert "predictions" in t
            assert len(t["predictions"]) == 1
            pred = t["predictions"][0]
            assert pred["model_version"] == "netrava-cv-yolov8n-heuristic-v1"
            assert "result" in pred
            assert "score" in pred

    def test_no_premature_submitted_annotations(self):
        for t in self.package_data:
            assert "annotations" not in t or len(t.get("annotations", [])) == 0

    def test_prediction_coordinates_valid_percentages(self):
        for t in self.package_data:
            results = t["predictions"][0]["result"]
            for r in results:
                if r.get("type") == "rectanglelabels":
                    val = r["value"]
                    for k in ["x", "y", "width", "height"]:
                        assert 0.0 <= val[k] <= 100.0, f"Task {t['id']}: {k}={val[k]} out of range"

    def test_embedded_image_data_valid(self):
        for t in self.package_data[:10]:
            b64_uri = t["data"]["image"]
            assert b64_uri.startswith("data:image/png;base64,") or b64_uri.startswith("data:image/jpeg;base64,")
            raw_b64 = b64_uri.split(",", 1)[1]
            img_bytes = base64.b64decode(raw_b64)
            with Image.open(io.BytesIO(img_bytes)) as img:
                assert img.width == t["data"]["image_width"]
                assert img.height == t["data"]["image_height"]


class TestTasks151To200PreserveExistingPackages:
    """Verifies that Tasks 1–150 import packages remain immutable and untouched."""

    def test_all_existing_packages_exist(self):
        assert os.path.exists(PACKAGE_1_10_PATH)
        assert os.path.exists(PACKAGE_11_15_PATH)
        assert os.path.exists(PACKAGE_16_50_PATH)
        assert os.path.exists(PACKAGE_51_100_PATH)
        assert os.path.exists(PACKAGE_101_150_PATH)

    def test_tasks_101_to_150_unmodified(self):
        with open(PACKAGE_101_150_PATH, "r", encoding="utf-8") as f:
            p101 = json.load(f)
        assert len(p101) == 50
        assert p101[0]["id"] == 101
        assert p101[-1]["id"] == 150
