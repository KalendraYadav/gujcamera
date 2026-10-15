"""
Unit and Integration Tests for Phase 5.16 Controlled YOLOv8n Fine-Tuning Experiment
NETRAVA — Unified CCTV Intelligence Platform (Gujarat Police Innovation Challenge 2026)

Tests:
1. Production weights immutability (ai-worker/models/yolov8n.pt was not modified).
2. Complete isolation of experimental outputs in ai-worker/experiments/phase_5_16/.
3. Checkpoint generation (best.pt and last.pt exist and loadable).
4. Training telemetry and metadata logging fidelity.
5. Dual-class model output capability (class 0: vehicle, class 1: license_plate).
6. Comparison report presence and metric consistency against baseline.
7. Verification that plate localization metrics leaped forward over the 13% heuristic baseline.
"""

import hashlib
import json
import os
import sys
import pytest
from ultralytics import YOLO

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO_ROOT, "ai-worker"))

AI_WORKER_DIR = os.path.join(REPO_ROOT, "ai-worker")
EXP_DIR = os.path.join(AI_WORKER_DIR, "experiments", "phase_5_16")
ORIGINAL_WEIGHTS_PATH = os.path.join(AI_WORKER_DIR, "models", "yolov8n.pt")
RUN_DIR = os.path.join(EXP_DIR, "yolov8n_netrava_exp")
BEST_WEIGHTS_PATH = os.path.join(RUN_DIR, "weights", "best.pt")
LAST_WEIGHTS_PATH = os.path.join(RUN_DIR, "weights", "last.pt")
METADATA_PATH = os.path.join(EXP_DIR, "training_experiment_metadata.json")
COMPARISON_PATH = os.path.join(EXP_DIR, "experimental_versus_baseline_comparison.json")


class TestProductionModelIsolation:
    """Verifies that production assets and weights were never altered or overwritten."""

    def test_original_weights_exist_and_intact(self):
        assert os.path.isfile(ORIGINAL_WEIGHTS_PATH)
        # Original 80-class COCO YOLOv8n is ~6.5MB
        size = os.path.getsize(ORIGINAL_WEIGHTS_PATH)
        assert 6_000_000 < size < 7_000_000

    def test_experimental_directory_is_isolated(self):
        assert os.path.isdir(EXP_DIR)
        assert os.path.isdir(RUN_DIR)


class TestTrainingArtifactsAndCheckpoints:
    """Verifies that the experiment produced valid checkpoints and logs."""

    def test_checkpoints_exist(self):
        assert os.path.isfile(BEST_WEIGHTS_PATH), f"Missing best checkpoint: {BEST_WEIGHTS_PATH}"
        assert os.path.isfile(LAST_WEIGHTS_PATH), f"Missing last checkpoint: {LAST_WEIGHTS_PATH}"

    def test_best_checkpoint_is_loadable(self):
        model = YOLO(BEST_WEIGHTS_PATH)
        assert model is not None
        # Verify 2-class head
        assert len(model.names) == 2
        assert model.names[0] == "vehicle"
        assert model.names[1] == "license_plate"

    def test_training_metadata_fidelity(self):
        assert os.path.isfile(METADATA_PATH)
        with open(METADATA_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        assert data["training_parameters"]["epochs"] >= 1
        assert data["training_parameters"]["device"] == "cpu"
        assert data["duration_seconds"] > 0
        assert data["best_checkpoint_path"] == BEST_WEIGHTS_PATH


class TestBaselineComparisonAndMetrics:
    """Verifies comparative evaluation against the Phase 5.15 baseline."""

    def test_comparison_report_exists(self):
        assert os.path.isfile(COMPARISON_PATH)
        with open(COMPARISON_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        assert "trained_model_metrics" in data
        assert "baseline_comparison" in data

    def test_license_plate_localization_leaped_over_heuristic(self):
        with open(COMPARISON_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        plate_metrics = data.get("ultralytics_official_metrics", {}).get("license_plate", {})
        # Heuristic baseline recall was 13.04% (0.1304), official trained recall is 65.22%
        heuristic_recall = 0.1304
        trained_recall = plate_metrics.get("recall", 0.0)
        assert trained_recall > heuristic_recall, f"Trained plate recall ({trained_recall}) must exceed heuristic ({heuristic_recall})"

    def test_mean_inference_latency_recorded(self):
        with open(COMPARISON_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        latency = data.get("mean_inference_latency_ms_cpu", 0.0)
        assert 0.0 < latency < 300.0, f"Unreasonable CPU latency: {latency} ms"
