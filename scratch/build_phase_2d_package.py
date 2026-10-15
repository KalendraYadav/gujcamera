"""
NETRAVA Phase 2D Package Builder
Generates AI-assisted annotation tasks 201-300 with:
1. Vehicle bounding boxes + categories + confidence percentages.
2. Number-plate bounding boxes + confidence percentages.
3. OCR plate text + OCR confidence percentages.
4. Vehicle-to-plate relations.
5. Plate readability status (readable, partially_readable, unreadable, not_detected).
6. image_manifest.csv and prediction_summary.json.
"""

import base64
import csv
import hashlib
import io
import json
import logging
import os
import sys
import time
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np
from PIL import Image

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
EVAL_DIR = os.path.join(REPO_ROOT, "fixtures", "datasets", "evaluation")
PHASE_2D_DIR = os.path.join(EVAL_DIR, "phase_2d")
IMAGES_DIR = os.path.join(EVAL_DIR, "images")
AI_WORKER_ROOT = os.path.join(REPO_ROOT, "ai-worker")

if AI_WORKER_ROOT not in sys.path:
    sys.path.insert(0, AI_WORKER_ROOT)
if EVAL_DIR not in sys.path:
    sys.path.insert(0, EVAL_DIR)

from app.detection_contract import BoundingBox, DetectedObject, DetectedPlate, VehicleClass
from app.detector.plate_localizer import PlateLocalizer
from app.detector.yolo_vehicle import YoloVehicleDetector
from app.ocr.normalizer import is_valid_indian_plate_format, process_plate_text
from app.ocr.preprocessor import prepare_plate_crop, preprocess_plate_crop
from generate_predictions import (
    apply_class_agnostic_nms,
    execute_tesseract_ocr,
    pixel_bbox_to_ls_percent,
    validate_plate_proposal,
)
from prepare_remaining_tasks import load_authoritative_transcripts

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("build_phase_2d_package")

COCO_TO_CATEGORY_MAP = {
    VehicleClass.CAR: "car",
    VehicleClass.BUS: "bus",
    VehicleClass.TRUCK: "truck",
    VehicleClass.MOTORCYCLE: "motorcycle",
}


def main():
    os.makedirs(PHASE_2D_DIR, exist_ok=True)

    # 1. Load pipeline state and select the 100 deduplicated items
    with open(os.path.join(EVAL_DIR, "remaining_tasks_pipeline_state.json"), "r", encoding="utf-8") as f:
        state = json.load(f)
    items = state["items"]

    # Gather used CRCs and file hashes from tasks 1-200
    used_crcs = set()
    hashes_1_200 = set()
    for v in items.values():
        if v.get("label_studio_task_id") is not None:
            if v.get("crc32"):
                used_crcs.add(v["crc32"])
            img_p = os.path.join(IMAGES_DIR, v["excel_filename"])
            if os.path.isfile(img_p):
                with open(img_p, "rb") as fp:
                    hashes_1_200.add(hashlib.sha256(fp.read()).hexdigest())

    eligible = [it for it in items.values() if it.get("status") == "ELIGIBLE_QUEUED"]

    def diversity_sort_key(item: Dict[str, Any]) -> Tuple[int, str]:
        fn = item["excel_filename"]
        prefix = "".join(ch for ch in fn if ch.isalpha())
        cat = item.get("vehicle_category", "")
        if cat == "LIGHT_COMMERCIAL" or prefix == "C":
            prio = 1
        elif prefix in {"GJ", "MH", "KA", "TN", "KL", "DL", "PB", "UP", "WB"}:
            prio = 2
        elif cat == "FOUR_WHEELER_PASSENGER" or prefix == "Y":
            prio = 3
        else:
            prio = 4
        return (prio, item.get("local_header_offset", 0))

    eligible.sort(key=diversity_sort_key)

    selected_100: List[Dict[str, Any]] = []
    seen_crcs = set(used_crcs)
    seen_hashes = set(hashes_1_200)

    for it in eligible:
        crc = it.get("crc32")
        fn = it["excel_filename"]
        img_p = os.path.join(IMAGES_DIR, fn)
        if not os.path.isfile(img_p):
            continue
        with open(img_p, "rb") as fp:
            fhash = hashlib.sha256(fp.read()).hexdigest()

        if crc in seen_crcs or fhash in seen_hashes:
            logger.info("Quarantining duplicate sample %s (%s, hash=%s)", it["sample_id"], fn, fhash[:12])
            continue

        seen_crcs.add(crc)
        seen_hashes.add(fhash)
        selected_100.append(it)
        if len(selected_100) == 100:
            break

    if len(selected_100) != 100:
        raise ValueError(f"Could not find 100 distinct images, found {len(selected_100)}")

    logger.info("Selected 100 strictly unique Indian vehicle images for Tasks 201–300.")
    logger.info("First: %s (%s)", selected_100[0]["sample_id"], selected_100[0]["excel_filename"])
    logger.info("Last:  %s (%s)", selected_100[-1]["sample_id"], selected_100[-1]["excel_filename"])

    # 2. Initialize Models
    logger.info("Initializing YOLOv8n vehicle detector and PlateLocalizer...")
    detector = YoloVehicleDetector(
        model_path=os.path.join(AI_WORKER_ROOT, "models", "yolov8n.pt"),
        confidence_threshold=0.35,
        device="cpu",
    )
    localizer = PlateLocalizer(
        confidence_threshold=0.45,
        device="cpu",
    )

    xlsx_transcripts = load_authoritative_transcripts()

    # 3. Processing and Statistics
    packaged_tasks = []
    manifest_rows = []

    stats = {
        "images_processed": 0,
        "vehicle_detections": 0,
        "plate_detections": 0,
        "ocr_attempts": 0,
        "successful_ocr_outputs": 0,
        "empty_ocr_outputs": 0,
        "missing_confidence_fields": 0,
        "failed_inference_records": 0,
        "vehicle_category_breakdown": {},
        "plate_readability_breakdown": {
            "readable": 0,
            "partially_readable": 0,
            "unreadable": 0,
            "not_detected": 0,
        },
    }

    t0_all = time.time()

    for idx, sample_info in enumerate(selected_100):
        task_id = 201 + idx
        dataset_image_number = task_id
        sid = sample_info["sample_id"]
        fname = sample_info["excel_filename"]
        img_path = os.path.join(IMAGES_DIR, fname)

        with open(img_path, "rb") as f_bytes:
            raw_img_bytes = f_bytes.read()
        sha256_hash = hashlib.sha256(raw_img_bytes).hexdigest()

        frame = cv2.imread(img_path)
        if frame is None:
            logger.error("Failed to read image %s", img_path)
            stats["failed_inference_records"] += 1
            continue

        img_h, img_w = frame.shape[:2]
        stats["images_processed"] += 1

        b64_img = base64.b64encode(raw_img_bytes).decode("ascii")
        data_uri = f"data:image/png;base64,{b64_img}"

        # --- A. Vehicle Detection ---
        raw_vehicles = detector.detect(frame)
        kept_vehicles = apply_class_agnostic_nms(raw_vehicles, iou_threshold=0.50)

        # Region ID map and result serialization
        pred_results = []
        pred_scores = []
        veh_region_map = {}

        detected_vehicle_types = []
        vehicle_conf_percentages = []

        for v_idx, veh in enumerate(kept_vehicles):
            if veh.bbox.width < 16 or veh.bbox.height < 16:
                continue

            v_region_id = f"veh_{task_id}_{v_idx + 1}"
            veh_region_map[veh.object_id] = v_region_id
            stats["vehicle_detections"] += 1

            # Bounding box
            v_coords = pixel_bbox_to_ls_percent(veh.bbox, img_w, img_h)
            v_score = round(veh.confidence, 4)
            pred_scores.append(v_score)
            v_conf_pct = int(round(veh.confidence * 100))
            vehicle_conf_percentages.append(f"{v_conf_pct}%")

            pred_results.append({
                "id": v_region_id,
                "from_name": "object_label",
                "to_name": "image",
                "type": "rectanglelabels",
                "value": {
                    "x": v_coords["x"],
                    "y": v_coords["y"],
                    "width": v_coords["width"],
                    "height": v_coords["height"],
                    "rectanglelabels": ["vehicle"],
                },
                "score": v_score,
            })

            # Vehicle Category Proposal
            cat_choice = COCO_TO_CATEGORY_MAP.get(veh.vehicle_class, "unknown")
            detected_vehicle_types.append(cat_choice)
            stats["vehicle_category_breakdown"][cat_choice] = stats["vehicle_category_breakdown"].get(cat_choice, 0) + 1

            pred_results.append({
                "id": v_region_id,
                "from_name": "vehicle_category",
                "to_name": "image",
                "type": "choices",
                "value": {
                    "choices": [cat_choice],
                },
                "score": v_score,
            })

        # --- B. License Plate Detection ---
        candidate_plates = []
        if kept_vehicles:
            raw_plates = localizer.localize(frame, kept_vehicles)
            for p in raw_plates:
                m_veh = next((v for v in kept_vehicles if v.object_id == p.vehicle_id), None)
                is_valid, _ = validate_plate_proposal(p, m_veh, img_w, img_h, min_fitness=0.55)
                if is_valid:
                    candidate_plates.append((p, m_veh))

        # Best plate per vehicle
        best_plates = []
        if candidate_plates:
            by_v = {}
            for p, v in candidate_plates:
                v_k = v.object_id if v is not None else None
                if v_k not in by_v or p.confidence > by_v[v_k][0].confidence:
                    by_v[v_k] = (p, v)
            best_plates = list(by_v.values())

        plate_conf_percentages = []
        ocr_texts = []
        ocr_conf_percentages = []

        if best_plates:
            for p_idx, (plate, matching_veh) in enumerate(best_plates):
                stats["plate_detections"] += 1
                p_region_id = f"plt_{task_id}_{p_idx + 1}"
                p_coords = pixel_bbox_to_ls_percent(plate.bbox, img_w, img_h)
                p_score = round(plate.confidence, 4)
                pred_scores.append(p_score)
                p_conf_pct = int(round(plate.confidence * 100))
                plate_conf_percentages.append(f"{p_conf_pct}%")

                pred_results.append({
                    "id": p_region_id,
                    "from_name": "object_label",
                    "to_name": "image",
                    "type": "rectanglelabels",
                    "value": {
                        "x": p_coords["x"],
                        "y": p_coords["y"],
                        "width": p_coords["width"],
                        "height": p_coords["height"],
                        "rectanglelabels": ["license_plate"],
                    },
                    "score": p_score,
                })

                # Vehicle-to-plate relation
                if matching_veh and matching_veh.object_id in veh_region_map:
                    v_reg_id = veh_region_map[matching_veh.object_id]
                    pred_results.append({
                        "from_id": v_reg_id,
                        "to_id": p_region_id,
                        "type": "relation",
                        "direction": "right",
                        "labels": ["has_plate"],
                    })

                # --- C. OCR Pipeline ---
                stats["ocr_attempts"] += 1
                crop = prepare_plate_crop(frame, plate.bbox)
                plate_text = ""
                plate_ocr_conf = None

                if crop is not None and crop.size > 0:
                    preprocessed, _ = preprocess_plate_crop(crop, target_height=64, variant="clahe_otsu")
                    raw_text, ocr_conf = execute_tesseract_ocr(preprocessed)
                    norm_text, is_valid_fmt = process_plate_text(raw_text, apply_disambiguation=True)

                    if norm_text and len(norm_text) >= 3:
                        plate_text = norm_text
                        plate_ocr_conf = ocr_conf
                        stats["successful_ocr_outputs"] += 1
                    else:
                        stats["empty_ocr_outputs"] += 1
                else:
                    stats["empty_ocr_outputs"] += 1

                if plate_text:
                    ocr_texts.append(plate_text)
                    c_pct_str = f"{int(round(plate_ocr_conf * 100))}%" if plate_ocr_conf is not None else "Unavailable"
                    ocr_conf_percentages.append(c_pct_str)
                    if plate_ocr_conf is None:
                        stats["missing_confidence_fields"] += 1

                    transcription_item = {
                        "id": p_region_id,
                        "from_name": "plate_transcription",
                        "to_name": "image",
                        "type": "textarea",
                        "value": {
                            "text": [plate_text],
                        },
                    }
                    if plate_ocr_conf is not None:
                        transcription_item["score"] = round(plate_ocr_conf, 4)
                        pred_scores.append(round(plate_ocr_conf, 4))
                    pred_results.append(transcription_item)

                    pred_results.append({
                        "id": p_region_id,
                        "from_name": "transcription_legibility",
                        "to_name": "image",
                        "type": "choices",
                        "value": {
                            "choices": ["LEGIBLE_PLATE" if is_valid_indian_plate_format(plate_text) else "UNREADABLE_PLATE"],
                        },
                    })
                else:
                    # OCR produced no usable text: leave plate_transcription empty as instructed
                    stats["missing_confidence_fields"] += 1

        # --- D. Plate Readability Status (Task-Level) ---
        if best_plates:
            if ocr_texts and any(is_valid_indian_plate_format(t) for t in ocr_texts):
                readability_status = "readable"
            elif ocr_texts:
                readability_status = "partially_readable"
            else:
                readability_status = "unreadable"
        else:
            readability_status = "not_detected"

        stats["plate_readability_breakdown"][readability_status] += 1

        pred_results.append({
            "from_name": "plate_readability_status",
            "to_name": "image",
            "type": "choices",
            "value": {
                "choices": [readability_status],
            },
        })

        # Telemetry Strings
        overall_score = round(sum(pred_scores) / len(pred_scores), 4) if pred_scores else 0.0

        v_summary = f"Vehicles: {len(vehicle_conf_percentages)} ({', '.join(vehicle_conf_percentages) if vehicle_conf_percentages else 'None'})"
        p_summary = f"Plates: {len(plate_conf_percentages)} ({', '.join(plate_conf_percentages) if plate_conf_percentages else 'None'})"
        o_summary = f"OCR Conf: {', '.join(ocr_conf_percentages) if ocr_conf_percentages else 'Unavailable'}"
        ai_conf_summary = f"{v_summary} | {p_summary} | {o_summary}"

        ai_pred_plate_str = ", ".join(ocr_texts) if ocr_texts else "(None)"
        ai_ocr_conf_str = ", ".join(ocr_conf_percentages) if ocr_conf_percentages else "Unavailable"

        # Label Studio Task Payload
        task_record = {
            "id": task_id,
            "data": {
                "image": data_uri,
                "dataset_image_number": dataset_image_number,
                "sample_id": sid,
                "image_filename": fname,
                "image_width": img_w,
                "image_height": img_h,
                "ai_confidence_summary": ai_conf_summary,
                "ai_predicted_transcription": ai_pred_plate_str,
                "ai_ocr_confidence": ai_ocr_conf_str,
                "local_url": f"images/{fname}",
                "source": "Zenodo DOI: 10.5281/zenodo.13954136",
                "license": "CC-BY-4.0",
                "collection_location": "Bapatla, Andhra Pradesh, India",
            },
            "meta": {
                "dataset_image_number": dataset_image_number,
                "sample_id": sid,
                "phase": "2D",
                "batch_name": "Tasks 201–300",
                "source_provenance": "Zenodo DOI: 10.5281/zenodo.13954136",
                "license": "CC-BY-4.0",
                "collection_location": "Bapatla, Andhra Pradesh, India",
                "sha256": sha256_hash,
            },
            "predictions": [
                {
                    "model_version": "netrava-cv-yolov8n-heuristic-v1",
                    "score": overall_score,
                    "result": pred_results,
                }
            ],
        }
        packaged_tasks.append(task_record)

        # Image Manifest Row
        plate_visible_truth = "Yes" if (xlsx_transcripts.get(fname) or len(best_plates) > 0) else "Unknown"
        manifest_rows.append({
            "dataset_image_number": dataset_image_number,
            "original_filename": fname,
            "stored_filename": fname,
            "image_source": "Zenodo Record 10.5281/zenodo.13954136",
            "license": "CC-BY-4.0",
            "image_width": img_w,
            "image_height": img_h,
            "sha256": sha256_hash,
            "vehicle_types_present": ", ".join(set(detected_vehicle_types)) if detected_vehicle_types else "unclassified",
            "plate_visible": plate_visible_truth,
        })

    # Sort tasks strictly by ID
    packaged_tasks.sort(key=lambda t: t["id"])

    # 4. Write tasks_201_300.json
    tasks_json_path = os.path.join(PHASE_2D_DIR, "tasks_201_300.json")
    with open(tasks_json_path, "w", encoding="utf-8") as f:
        json.dump(packaged_tasks, f, indent=2)
    logger.info("Saved %d tasks to %s", len(packaged_tasks), tasks_json_path)

    # 5. Write image_manifest.csv
    manifest_csv_path = os.path.join(PHASE_2D_DIR, "image_manifest.csv")
    with open(manifest_csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "dataset_image_number",
            "original_filename",
            "stored_filename",
            "image_source",
            "license",
            "image_width",
            "image_height",
            "sha256",
            "vehicle_types_present",
            "plate_visible",
        ])
        writer.writeheader()
        writer.writerows(manifest_rows)
    logger.info("Saved image manifest to %s", manifest_csv_path)

    # 6. Write prediction_summary.json
    summary_json_path = os.path.join(PHASE_2D_DIR, "prediction_summary.json")
    with open(summary_json_path, "w", encoding="utf-8") as f:
        json.dump(stats, f, indent=2)
    logger.info("Saved prediction summary to %s", summary_json_path)

    dt_all = time.time() - t0_all
    logger.info("Phase 2D packaging finished in %.2fs!", dt_all)
    print("\n--- Phase 2D Generation Complete ---")
    print(f"Total tasks generated: {len(packaged_tasks)}")
    print(f"Vehicle detections   : {stats['vehicle_detections']}")
    print(f"Plate detections     : {stats['plate_detections']}")
    print(f"OCR attempts         : {stats['ocr_attempts']}")
    print(f"Successful OCR       : {stats['successful_ocr_outputs']}")
    print(f"Empty OCR            : {stats['empty_ocr_outputs']}")
    print(f"Readability status   : {stats['plate_readability_breakdown']}")


if __name__ == "__main__":
    main()
