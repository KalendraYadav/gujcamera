"""
Unit tests verifying Phase F AI worker hardening:
- No silent MockOCREngine fallback unless OCR_ALLOW_MOCK=True
- Bounded inference queue backpressure & drop counter accounting
- Reused pooled Redis connection for periodic telemetry heartbeats
"""

import json
import sys
import types
from unittest.mock import MagicMock

import numpy as np


def _install_detector_stubs():
    """Avoid importing torch_python.dll in environments blocked by App Control."""
    if "app.detector" not in sys.modules:
        stub = types.ModuleType("app.detector")

        class _YoloVehicleDetector:
            def __init__(self, *args, **kwargs):
                pass

        class _PlateLocalizer:
            def __init__(self, *args, **kwargs):
                pass

        class _InferencePipeline:
            def __init__(self, *args, **kwargs):
                self.ocr_engine = kwargs.get("ocr_engine")

            def process_frame(self, payload):
                return payload

            def get_metrics(self):
                return {
                    "total_inferences": 0,
                    "total_vehicles_detected": 0,
                    "total_plates_localized": 0,
                    "plate_localizer_mode": "stub",
                    "avg_latency_ms": 0.0,
                    "min_latency_ms": 0.0,
                    "max_latency_ms": 0.0,
                    "ocr_engine": type(self.ocr_engine).__name__ if self.ocr_engine else "NONE",
                    "total_ocr_processed": 0,
                    "total_ocr_success": 0,
                    "avg_ocr_latency_ms": 0.0,
                    "min_ocr_latency_ms": 0.0,
                    "max_ocr_latency_ms": 0.0,
                    "total_consensus_evaluated": 0,
                    "total_consensus_accepted": 0,
                    "total_evidence_stored": 0,
                    "total_events_published": 0,
                    "total_event_publish_errors": 0,
                }

        stub.YoloVehicleDetector = _YoloVehicleDetector
        stub.PlateLocalizer = _PlateLocalizer
        stub.InferencePipeline = _InferencePipeline
        sys.modules["app.detector"] = stub


def test_no_silent_mock_ocr_fallback_without_opt_in(monkeypatch):
    _install_detector_stubs()
    from app.health import worker_health
    from app.ocr import TesseractOCREngine
    from app.events import RedisEventPublisher
    from app.evidence import MinioEvidenceVault
    import app.main as worker_main

    monkeypatch.setattr(worker_main.settings, "OCR_ENABLED", True)
    monkeypatch.setattr(worker_main.settings, "OCR_ENGINE", "TESSERACT")
    monkeypatch.setattr(worker_main.settings, "OCR_ALLOW_MOCK", False)
    monkeypatch.setattr(TesseractOCREngine, "is_ready", lambda self: False)
    monkeypatch.setattr(RedisEventPublisher, "_try_connect", lambda self: False)
    monkeypatch.setattr(MinioEvidenceVault, "__init__", lambda self, **kwargs: None)

    app = worker_main.WorkerApp()
    assert app.pipeline.ocr_engine is None
    assert worker_health.ocr_ready is False

    hb = worker_health.get_heartbeat_payload("test-worker")
    assert hb["status"] == "DEGRADED"
    assert hb["ocr_ready"] is False


def test_bounded_inference_queue_drops_oldest_on_backpressure(monkeypatch):
    _install_detector_stubs()
    from app.health import worker_health
    from app.events import RedisEventPublisher
    from app.evidence import MinioEvidenceVault
    import app.main as worker_main

    worker_health.queue_drops = 0
    worker_health.queue_depth = 0
    monkeypatch.setattr(worker_main.settings, "OCR_ENABLED", False)
    monkeypatch.setattr(worker_main.settings, "INFERENCE_QUEUE_MAXSIZE", 2)
    monkeypatch.setattr(RedisEventPublisher, "_try_connect", lambda self: False)
    monkeypatch.setattr(MinioEvidenceVault, "__init__", lambda self, **kwargs: None)

    app = worker_main.WorkerApp()
    frame = np.zeros((16, 16, 3), dtype=np.uint8)
    for i in range(4):
        app._enqueue_frame({"seq": i, "frame": frame})

    assert app._inference_queue.qsize() == 2
    assert worker_health.queue_drops == 2
    assert app._inference_queue.get_nowait()["seq"] == 2
    assert app._inference_queue.get_nowait()["seq"] == 3


def test_telemetry_reuses_pooled_redis_client(monkeypatch):
    _install_detector_stubs()
    from app.events import RedisEventPublisher
    from app.evidence import MinioEvidenceVault
    import app.main as worker_main
    import redis

    created_clients = []

    def fake_redis_factory(**kwargs):
        client = MagicMock()
        created_clients.append(client)
        return client

    monkeypatch.setattr(worker_main.settings, "OCR_ENABLED", False)
    monkeypatch.setattr(RedisEventPublisher, "_try_connect", lambda self: False)
    monkeypatch.setattr(MinioEvidenceVault, "__init__", lambda self, **kwargs: None)
    monkeypatch.setattr(redis, "Redis", fake_redis_factory)

    app = worker_main.WorkerApp()
    app._publish_health_telemetry()
    app._publish_health_telemetry()

    assert len(created_clients) == 1
    assert created_clients[0].set.call_count == 2
    key, payload_json = created_clients[0].set.call_args[0]
    assert key == "gujcamera:telemetry:ai-worker"
    parsed = json.loads(payload_json)
    assert "inference_queue" in parsed
