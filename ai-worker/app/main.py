"""
AI Vision Worker Entrypoint (Phase 3B: Container Scaffold & RTSP Frame Consumer)
Unified CCTV Intelligence Platform — Gujarat Police Innovation Challenge 2026
"""

import logging
import queue
import signal
import sys
import threading
import time
from typing import List, Optional

from app.config import settings
from app.consensus import MultiFrameConsensusAggregator
from app.detector import InferencePipeline, PlateLocalizer, YoloVehicleDetector
from app.domain import InMemoryDomainRepository
from app.events import RedisEventPublisher
from app.evidence import EvidenceSnapshotGenerator, MinioEvidenceVault
from app.health import worker_health
from app.logging_config import setup_logging
from app.ocr import TesseractOCREngine
from app.stream_consumer import StreamConsumer
from app.stream_dispatcher import DynamicStreamDispatcher

logger = logging.getLogger("ai_worker.main")


class WorkerApp:
    """Orchestrates stream consumers, computer vision pipeline, and telemetry reporting"""

    def __init__(self):
        self.settings = settings
        self._is_running = False
        self._stop_event = threading.Event()
        self._telemetry_redis = None
        self._inference_queue: queue.Queue = queue.Queue(maxsize=self.settings.INFERENCE_QUEUE_MAXSIZE)
        self._inference_thread: Optional[threading.Thread] = None

        # Initialize Phase 3C Detection Pipeline
        vehicle_detector = YoloVehicleDetector(
            model_path=self.settings.VEHICLE_MODEL_PATH,
            confidence_threshold=self.settings.VEHICLE_CONFIDENCE_THRESHOLD,
            device=self.settings.INFERENCE_DEVICE,
        )
        plate_detector = PlateLocalizer(
            model_path=self.settings.PLATE_MODEL_PATH if self.settings.PLATE_MODEL_PATH else None,
            confidence_threshold=self.settings.PLATE_CONFIDENCE_THRESHOLD,
            device=self.settings.INFERENCE_DEVICE,
        )

        # Initialize Phase 3D OCR Engine (never fall back silently to synthetic plates unless explicitly enabled)
        ocr_engine = None
        if self.settings.OCR_ENABLED:
            if self.settings.OCR_ENGINE.upper() == "MOCK":
                if not self.settings.OCR_ALLOW_MOCK:
                    logger.error(
                        "OCR_ENGINE=MOCK blocked because OCR_ALLOW_MOCK is False. Marking OCR degraded."
                    )
                    worker_health.ocr_ready = False
                else:
                    from app.ocr.mock_engine import MockOCREngine
                    ocr_engine = MockOCREngine(default_text="GJ01AB1234", default_confidence=0.96)
                    worker_health.ocr_ready = True
            else:
                ocr_engine = TesseractOCREngine(
                    tesseract_cmd=self.settings.OCR_TESSERACT_CMD if self.settings.OCR_TESSERACT_CMD else None
                )
                if not ocr_engine.is_ready():
                    if self.settings.OCR_ALLOW_MOCK:
                        logger.warning(
                            "Tesseract binary unavailable; using MockOCREngine because OCR_ALLOW_MOCK=true."
                        )
                        from app.ocr.mock_engine import MockOCREngine
                        ocr_engine = MockOCREngine(default_text="GJ01AB1234", default_confidence=0.96)
                        worker_health.ocr_ready = True
                    else:
                        logger.error(
                            "Tesseract binary not found on host and OCR_ALLOW_MOCK is False. Marking AI worker DEGRADED without synthetic plate emission."
                        )
                        ocr_engine = None
                        worker_health.ocr_ready = False
                else:
                    worker_health.ocr_ready = True

        # Initialize Phase 3E Consensus, Evidence Vault, and Domain Repository
        consensus_aggregator = None
        if self.settings.CONSENSUS_ENABLED:
            consensus_aggregator = MultiFrameConsensusAggregator(
                window_size=self.settings.CONSENSUS_WINDOW_SIZE,
                min_observations=self.settings.CONSENSUS_MIN_OBSERVATIONS,
                min_confidence=self.settings.CONSENSUS_MIN_CONFIDENCE,
                min_agreement_ratio=self.settings.CONSENSUS_MIN_AGREEMENT_RATIO,
                max_window_seconds=self.settings.CONSENSUS_MAX_WINDOW_SECONDS,
            )

        snapshot_generator = None
        if self.settings.EVIDENCE_CAPTURE_ENABLED:
            snapshot_generator = EvidenceSnapshotGenerator(
                jpeg_quality=self.settings.EVIDENCE_JPEG_QUALITY
            )

        evidence_vault = MinioEvidenceVault(
            endpoint=self.settings.MINIO_ENDPOINT,
            access_key=self.settings.MINIO_ROOT_USER,
            secret_key=self.settings.MINIO_ROOT_PASSWORD,
            bucket_name=self.settings.MINIO_BUCKET_NAME,
            secure=self.settings.MINIO_SECURE,
        )

        domain_repository = InMemoryDomainRepository()

        # Initialize Phase 3F Redis Streams Event Publisher
        event_publisher = RedisEventPublisher(
            host=self.settings.REDIS_HOST,
            port=self.settings.REDIS_PORT,
            password=self.settings.REDIS_PASSWORD,
            stream_name=self.settings.REDIS_STREAM_VEHICLE_SIGHTINGS,
            enabled=self.settings.REDIS_PUBLISH_ENABLED,
            connect_timeout=self.settings.REDIS_CONNECT_TIMEOUT_SECONDS,
        )
        self.event_publisher = event_publisher

        self.pipeline = InferencePipeline(
            vehicle_detector=vehicle_detector,
            plate_detector=plate_detector,
            ocr_engine=ocr_engine,
            ocr_min_confidence=self.settings.OCR_MIN_CONFIDENCE,
            ocr_accept_confidence=self.settings.OCR_ACCEPT_CONFIDENCE,
            consensus_aggregator=consensus_aggregator,
            snapshot_generator=snapshot_generator,
            evidence_vault=evidence_vault,
            domain_repository=domain_repository,
            event_publisher=event_publisher,
        )

        # Initialize Dynamic Stream Dispatcher for runtime stream activation/deactivation
        self.stream_dispatcher = DynamicStreamDispatcher(
            sample_fps=self.settings.SAMPLE_FPS,
            base_reconnect_delay=self.settings.BASE_RECONNECT_DELAY,
            max_reconnect_delay=self.settings.MAX_RECONNECT_DELAY,
            decode_failure_threshold=self.settings.DECODE_FAILURE_THRESHOLD,
            frame_callback=self._enqueue_frame,
            redis_host=self.settings.REDIS_HOST,
            redis_port=self.settings.REDIS_PORT,
            redis_password=self.settings.REDIS_PASSWORD,
            reconcile_interval=self.settings.STREAM_RECONCILE_INTERVAL,
            enabled=True,
        )

    def _enqueue_frame(self, payload) -> None:
        """Non-blocking bounded enqueue so RTSP capture never stalls behind inference."""
        try:
            self._inference_queue.put_nowait(payload)
        except queue.Full:
            try:
                self._inference_queue.get_nowait()
            except queue.Empty:
                pass
            worker_health.queue_drops += 1
            try:
                self._inference_queue.put_nowait(payload)
            except queue.Full:
                pass
        worker_health.queue_depth = self._inference_queue.qsize()

    def _run_inference_loop(self) -> None:
        """Dedicated worker thread draining the bounded frame queue."""
        while not self._stop_event.is_set() or not self._inference_queue.empty():
            try:
                payload = self._inference_queue.get(timeout=0.5)
            except queue.Empty:
                worker_health.queue_depth = 0
                continue

            worker_health.queue_depth = self._inference_queue.qsize()
            try:
                self.pipeline.process_frame(payload)
            except Exception as ex:
                logger.error("Inference pipeline error on frame: %s", str(ex), exc_info=True)
            finally:
                self._inference_queue.task_done()

    @property
    def consumers(self) -> List[StreamConsumer]:
        """Backward-compatible access to managed stream consumers"""
        return list(self.stream_dispatcher.consumers.values())

    def setup_signals(self) -> None:
        """Register signal handlers for SIGINT and SIGTERM if running in main thread"""
        import threading
        if threading.current_thread() is not threading.main_thread():
            return

        def _signal_handler(signum, frame):
            sig_name = signal.Signals(signum).name
            logger.info("Received termination signal %s (%d). Initiating graceful shutdown...", sig_name, signum)
            self.stop()

        signal.signal(signal.SIGINT, _signal_handler)
        signal.signal(signal.SIGTERM, _signal_handler)

    def start(self) -> None:
        """Initialize and start camera stream consumers and dynamic event listener"""
        self.setup_signals()
        self._is_running = True

        logger.info("==================================================")
        logger.info("  GUJARAT POLICE AI VISION WORKER (Phase 3C)      ")
        logger.info("==================================================")
        logger.info("Worker Name       : %s", self.settings.WORKER_NAME)
        logger.info("Vehicle Model Path: %s", self.settings.VEHICLE_MODEL_PATH)
        logger.info("Vehicle Conf Gate : %.2f", self.settings.VEHICLE_CONFIDENCE_THRESHOLD)
        logger.info("Plate Conf Gate   : %.2f", self.settings.PLATE_CONFIDENCE_THRESHOLD)
        logger.info("Inference Device  : %s", self.settings.INFERENCE_DEVICE)
        logger.info("Target Sampling   : %.1f FPS", self.settings.SAMPLE_FPS)
        logger.info("Metrics Interval  : %.1f s", self.settings.METRICS_INTERVAL)
        logger.info("Base Backoff Delay: %.1f s", self.settings.BASE_RECONNECT_DELAY)
        logger.info("Max Backoff Delay : %.1f s", self.settings.MAX_RECONNECT_DELAY)
        logger.info("==================================================")

        camera_configs = self.settings.get_camera_configs()
        logger.info("Discovered %d boot camera stream configurations:", len(camera_configs))
        for cfg in camera_configs:
            logger.info("  - [%s] -> %s", cfg.id, cfg.sanitized_url())
            self.stream_dispatcher.add_camera(cfg.id, cfg.url)

        # Start dedicated inference consumer thread before stream ingestion
        self._stop_event.clear()
        self._inference_thread = threading.Thread(
            target=self._run_inference_loop,
            name="InferenceWorker",
            daemon=True,
        )
        self._inference_thread.start()

        # Start dynamic Redis listener for runtime stream lifecycle events
        self.stream_dispatcher.start_listener()

        # Run periodic health and telemetry reporting loop
        self._run_metrics_loop()

    def _run_metrics_loop(self) -> None:
        """Periodically output structured telemetry summaries"""
        last_metrics_time = time.time()

        while self._is_running:
            try:
                time.sleep(1.0)
                now = time.time()
                if now - last_metrics_time >= self.settings.METRICS_INTERVAL:
                    last_metrics_time = now
                    self._log_health_summary()
                    self._publish_health_telemetry()
            except KeyboardInterrupt:
                logger.info("KeyboardInterrupt caught in main metrics loop")
                self.stop()
                break

    def _log_health_summary(self) -> None:
        """Print structured health report distinguishing worker vs stream status"""
        summary = worker_health.get_summary()
        w = summary["worker"]
        logger.info(
            "[HEARTBEAT] Worker: %s | Uptime: %.1fs | Streams: %d total (Connected: %d, Degraded: %d, Offline: %d)",
            w["status"],
            w["uptime_seconds"],
            w["total_managed_streams"],
            w["connected_streams"],
            w["degraded_streams"],
            w["offline_streams"],
        )

        for cam_id, metrics in summary["streams"].items():
            logger.info(
                "  -> [%s] Status: %-9s | Rx: %6d frames | Sampled: %5d frames | Failures: %3d | Reconnects: %2d | Rate: %4.1f FPS",
                cam_id,
                metrics["status"],
                metrics["frames_received"],
                metrics["frames_sampled"],
                metrics["decode_failures"],
                metrics["reconnect_count"],
                metrics["fps_actual"],
            )

        inf = self.pipeline.get_metrics()
        logger.info(
            "  -> [INFERENCE] Total: %d processed | Vehicles: %d | Plates: %d | Mode: %s | Latency: %.1fms avg (min: %.1f, max: %.1f)",
            inf["total_inferences"],
            inf["total_vehicles_detected"],
            inf["total_plates_localized"],
            inf["plate_localizer_mode"],
            inf["avg_latency_ms"],
            inf["min_latency_ms"],
            inf["max_latency_ms"],
        )
        logger.info(
            "  -> [OCR] Engine: %s | Processed: %d | Success: %d | Latency: %.1fms avg (min: %.1f, max: %.1f)",
            inf["ocr_engine"],
            inf["total_ocr_processed"],
            inf["total_ocr_success"],
            inf["avg_ocr_latency_ms"],
            inf["min_ocr_latency_ms"],
            inf["max_ocr_latency_ms"],
        )
        logger.info(
            "  -> [CONSENSUS] Evaluated: %d | Accepted: %d | Evidence Vault Stored: %d",
            inf.get("total_consensus_evaluated", 0),
            inf.get("total_consensus_accepted", 0),
            inf.get("total_evidence_stored", 0),
        )
        logger.info(
            "  -> [EVENTS] Stream: %s | Published: %d | Errors: %d | Connected: %s",
            self.settings.REDIS_STREAM_VEHICLE_SIGHTINGS,
            inf.get("total_events_published", 0),
            inf.get("total_event_publish_errors", 0),
            self.event_publisher.is_connected(),
        )

    def _get_telemetry_redis(self):
        """Lazily initialize and reuse pooled Redis client for periodic telemetry."""
        if self._telemetry_redis is None:
            import redis
            self._telemetry_redis = redis.Redis(
                host=self.settings.REDIS_HOST,
                port=self.settings.REDIS_PORT,
                password=self.settings.REDIS_PASSWORD if self.settings.REDIS_PASSWORD else None,
                socket_connect_timeout=2.0,
                socket_timeout=2.0,
            )
        return self._telemetry_redis

    def _publish_health_telemetry(self, override_status: Optional[str] = None) -> None:
        """Publish structured telemetry heartbeat to Redis key gujcamera:telemetry:ai-worker with bounded TTL"""
        try:
            import json
            pipeline_metrics = self.pipeline.get_metrics()
            publisher_metrics = self.event_publisher.get_metrics() if self.event_publisher else {}
            payload = worker_health.get_heartbeat_payload(
                worker_name=self.settings.WORKER_NAME,
                pipeline_metrics=pipeline_metrics,
                publisher_metrics=publisher_metrics,
            )
            if override_status:
                payload["status"] = override_status
                payload["worker_lifecycle"] = override_status

            r = self._get_telemetry_redis()
            ttl_seconds = 10 if override_status == "STOPPED" else max(30, int(self.settings.METRICS_INTERVAL * 3))
            r.set("gujcamera:telemetry:ai-worker", json.dumps(payload), ex=ttl_seconds)
            logger.debug("[HEARTBEAT] Telemetry heartbeat published to Redis (TTL: %ds, Status: %s)", ttl_seconds, payload["status"])
        except Exception as ex:
            logger.debug("Failed to publish AI worker telemetry to Redis: %s", str(ex))
            if self._telemetry_redis is not None:
                try:
                    self._telemetry_redis.close()
                except Exception:
                    pass
                self._telemetry_redis = None

    def stop(self) -> None:
        """Stop all stream consumers and terminate cleanly"""
        if not self._is_running:
            return

        self._is_running = False
        self._stop_event.set()
        logger.info("Stopping stream dispatcher and %d consumers...", len(self.consumers))

        if hasattr(self, "stream_dispatcher") and self.stream_dispatcher is not None:
            self.stream_dispatcher.stop()

        if self._inference_thread is not None and self._inference_thread.is_alive():
            self._inference_thread.join(timeout=3.0)

        if hasattr(self, "event_publisher") and self.event_publisher is not None:
            self.event_publisher.close()

        worker_health.worker_status = "STOPPED"
        self._publish_health_telemetry(override_status="STOPPED")

        if self._telemetry_redis is not None:
            try:
                self._telemetry_redis.close()
            except Exception:
                pass
            self._telemetry_redis = None
        logger.info("Final Health Summary before shutdown:")
        self._log_health_summary()
        logger.info("AI Vision Worker shutdown complete.")


def main():
    setup_logging(settings.LOG_LEVEL)
    app = WorkerApp()
    app.start()


if __name__ == "__main__":
    main()
