"""
Stage B & C: Generate Proposals & Dry Run Change Manifest
Computes all proposed metadata additions for Project 2 tasks without touching live data.
Performs Stage D Protection Check.
"""

import hashlib
import json
import os
import re
import cv2
import numpy as np

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
EVAL_DIR = os.path.join(REPO_ROOT, "fixtures", "datasets", "evaluation")
PHASE_2D_1_DIR = os.path.join(EVAL_DIR, "phase_2d_1")
BACKUP_DIR = os.path.join(PHASE_2D_1_DIR, "backup")
IMAGES_DIR = os.path.join(EVAL_DIR, "images")
AI_WORKER_ROOT = os.path.join(REPO_ROOT, "ai-worker")

# Regex for standard Indian plate format
INDIAN_PLATE_PATTERN = re.compile(r"^[A-Z]{2}[0-9]{1,2}[A-Z]{0,3}[0-9]{4}$")

# Load backup
with open(os.path.join(BACKUP_DIR, "project_2_full_backup.json"), "r", encoding="utf-8") as f:
    backup_data = json.load(f)

# Load metadata sources
with open(os.path.join(EVAL_DIR, "remaining_tasks_pipeline_state.json"), "r", encoding="utf-8") as f:
    state_data = json.load(f)
state_items = state_data["items"]

with open(os.path.join(EVAL_DIR, "india_first_tasks_101_to_150_manifest.json"), "r", encoding="utf-8") as f:
    manifest_101_150 = json.load(f)
manifest_101_150_by_id = {t["task_id"]: t for t in manifest_101_150["tasks"]}

# Mapping for 101-150 subcategories
DIVERSITY_CAT_MAP = {
    "PASSENGER_AUTO_RICKSHAW": "auto_rickshaw",
    "CARGO_THREE_WHEELER": "auto_rickshaw",
    "COMMUTER_MOTORCYCLE": "motorcycle",
    "GEARLESS_SCOOTER": "scooter",
    "AGRICULTURAL_TRACTOR": "tractor",
    "STATE_TRANSPORT_BUS": "bus",
    "CITY_TRANSIT_BUS": "bus",
    "HEAVY_GOODS_TRUCK": "truck",
    "MULTI_AXLE_TRUCK": "truck",
    "MULTI_AXLE_ARTICULATED_TRUCK": "truck",
    "TANKER_TRUCK": "truck",
    "MULTI_AXLE_TIPPER_TRUCK": "truck",
    "MUNICIPAL_DUMP_TRUCK": "truck",
    "CONTAINER_TRAILER_TRUCK": "truck",
    "DECORATED_GOODS_CARRIER": "truck",
    "MOUNTAIN_HAULAGE_TRUCK": "truck",
    "MOUNTAIN_FREIGHT_TRUCK": "truck",
}

# Mapping for pilot 1-100 categories
PILOT_CAT_MAP = {
    "FOUR_WHEELER_PASSENGER": "car",
    "HEAVY_COMMERCIAL": "truck",
    "BUS": "bus",
    "TWO_WHEELER": "motorcycle",
    "UNKNOWN_VEHICLE_TYPE": "unknown",
}

def load_yolo_detector():
    import sys
    if AI_WORKER_ROOT not in sys.path:
        sys.path.insert(0, AI_WORKER_ROOT)
    from app.detector.yolo_vehicle import YoloVehicleDetector
    from app.detection_contract import VehicleClass
    detector = YoloVehicleDetector(
        model_path=os.path.join(AI_WORKER_ROOT, "models", "yolov8n.pt"),
        confidence_threshold=0.30,
        device="cpu",
    )
    return detector

def main():
    detector = load_yolo_detector()
    from app.detection_contract import VehicleClass
    COCO_MAP = {
        VehicleClass.CAR: "car",
        VehicleClass.BUS: "bus",
        VehicleClass.TRUCK: "truck",
        VehicleClass.MOTORCYCLE: "motorcycle",
    }

    tasks = backup_data["tasks"]
    annotations = backup_data["annotations"]
    predictions = backup_data["predictions"]

    task_map = {t["id"]: t for t in tasks}
    ann_map = {a["task_id"]: a for a in annotations}

    proposed_changes = []
    skipped_records = []
    protection_violations = []

    # Process Tasks 1-200
    for tid in range(1, 201):
        if tid not in ann_map:
            skipped_records.append({
                "task_id": tid,
                "reason": "Task has no human annotation (unannotated/skipped task)"
            })
            continue

        ann = ann_map[tid]
        res = ann["result"]
        t_data = task_map[tid]["data"]
        fname = t_data.get("image_filename")
        sid = t_data.get("sample_id")

        # Load image if available for visual inference
        img_path = os.path.join(IMAGES_DIR, fname) if fname else None
        frame = cv2.imread(img_path) if (img_path and os.path.isfile(img_path)) else None
        img_h, img_w = frame.shape[:2] if frame is not None else (0, 0)

        # Inventory existing items
        existing_vehs = []
        existing_plts = []
        existing_texts = []
        existing_cats = {}
        existing_rels = []

        for item in res:
            itype = item.get("type")
            fn = item.get("from_name")
            val = item.get("value", {})
            r_id = item.get("id")

            if itype == "rectanglelabels":
                lbls = val.get("rectanglelabels", [])
                if "vehicle" in lbls:
                    existing_vehs.append((r_id, val))
                if "license_plate" in lbls:
                    existing_plts.append((r_id, val))
            elif fn == "plate_transcription":
                existing_texts.append((r_id, val.get("text", [])))
            elif fn == "vehicle_category":
                existing_cats[r_id] = val.get("choices", [])
            elif itype == "relation":
                existing_rels.append(item)

        # ----------------------------------------------------
        # 1. VEHICLE CATEGORIES PROPOSALS
        # ----------------------------------------------------
        for v_id, v_val in existing_vehs:
            # Check if category already selected by human
            if v_id in existing_cats and existing_cats[v_id]:
                continue # Preserve human selection!

            proposed_cat = None
            evidence = None
            conf_str = "Unavailable"
            needs_review = False

            # Infer category using available evidence
            if tid <= 100:
                # Pilot batch: check pilot state item
                p_item = state_items.get(sid, {})
                pilot_cat_raw = p_item.get("vehicle_category", "")
                mapped_cat = PILOT_CAT_MAP.get(pilot_cat_raw)

                # Crop vehicle and test YOLO
                yolo_cat = None
                yolo_conf = None
                if frame is not None and img_w > 0 and img_h > 0:
                    vx1 = int(round((v_val["x"] / 100.0) * img_w))
                    vy1 = int(round((v_val["y"] / 100.0) * img_h))
                    vx2 = int(round(((v_val["x"] + v_val["width"]) / 100.0) * img_w))
                    vy2 = int(round(((v_val["y"] + v_val["height"]) / 100.0) * img_h))
                    vx1, vy1 = max(0, vx1), max(0, vy1)
                    vx2, vy2 = min(img_w, vx2), min(img_h, vy2)
                    if (vx2 - vx1) > 16 and (vy2 - vy1) > 16:
                        crop = frame[vy1:vy2, vx1:vx2]
                        dets = detector.detect(crop)
                        if dets:
                            best_d = max(dets, key=lambda d: d.confidence)
                            yolo_cat = COCO_MAP.get(best_d.vehicle_class)
                            yolo_conf = best_d.confidence

                if mapped_cat and mapped_cat != "unknown":
                    proposed_cat = mapped_cat
                    evidence = f"Ground truth pilot manifest category ({pilot_cat_raw})"
                    if yolo_conf is not None and yolo_cat == mapped_cat:
                        evidence += f" supported by YOLOv8n crop detection ({int(round(yolo_conf * 100))}%)"
                        conf_str = f"{int(round(yolo_conf * 100))}%"
                elif yolo_cat:
                    proposed_cat = yolo_cat
                    evidence = f"YOLOv8n crop inference on vehicle body ({int(round(yolo_conf * 100))}%)"
                    conf_str = f"{int(round(yolo_conf * 100))}%"
                else:
                    proposed_cat = "unknown"
                    evidence = "Ambiguous vehicle class; requires annotator inspection"
                    needs_review = True

            elif 101 <= tid <= 150:
                # Diversity batch: use verified diversity manifest
                m_item = manifest_101_150_by_id.get(tid, {})
                sub_c = m_item.get("sub_category", "")
                mapped_cat = DIVERSITY_CAT_MAP.get(sub_c)
                if len(existing_vehs) == 1 and mapped_cat:
                    proposed_cat = mapped_cat
                    evidence = f"Verified vehicle diversity provenance ({sub_c})"
                else:
                    # In multi-vehicle traffic scenes, use crop YOLO detection
                    yolo_cat = None
                    yolo_conf = None
                    if frame is not None and img_w > 0 and img_h > 0:
                        vx1 = int(round((v_val["x"] / 100.0) * img_w))
                        vy1 = int(round((v_val["y"] / 100.0) * img_h))
                        vx2 = int(round(((v_val["x"] + v_val["width"]) / 100.0) * img_w))
                        vy2 = int(round(((v_val["y"] + v_val["height"]) / 100.0) * img_h))
                        crop = frame[max(0, vy1):min(img_h, vy2), max(0, vx1):min(img_w, vx2)]
                        if crop.size > 0:
                            dets = detector.detect(crop)
                            if dets:
                                best_d = max(dets, key=lambda d: d.confidence)
                                yolo_cat = COCO_MAP.get(best_d.vehicle_class)
                                yolo_conf = best_d.confidence
                    if yolo_cat:
                        proposed_cat = yolo_cat
                        evidence = f"YOLOv8n crop detection ({int(round(yolo_conf * 100))}%) in multi-vehicle scene"
                        conf_str = f"{int(round(yolo_conf * 100))}%"
                    elif mapped_cat:
                        proposed_cat = mapped_cat
                        evidence = f"Dominant diversity batch vehicle ({sub_c})"
                        needs_review = True
                    else:
                        proposed_cat = "unknown"
                        evidence = "Ambiguous vehicle in multi-vehicle traffic scene"
                        needs_review = True

            else:
                # 151-200: C-fleet commercial batch
                # Run YOLO on crop
                yolo_cat = None
                yolo_conf = None
                if frame is not None and img_w > 0 and img_h > 0:
                    vx1 = int(round((v_val["x"] / 100.0) * img_w))
                    vy1 = int(round((v_val["y"] / 100.0) * img_h))
                    vx2 = int(round(((v_val["x"] + v_val["width"]) / 100.0) * img_w))
                    vy2 = int(round(((v_val["y"] + v_val["height"]) / 100.0) * img_h))
                    crop = frame[max(0, vy1):min(img_h, vy2), max(0, vx1):min(img_w, vx2)]
                    if crop.size > 0:
                        dets = detector.detect(crop)
                        if dets:
                            best_d = max(dets, key=lambda d: d.confidence)
                            yolo_cat = COCO_MAP.get(best_d.vehicle_class)
                            yolo_conf = best_d.confidence
                if yolo_cat and yolo_conf >= 0.40:
                    proposed_cat = yolo_cat
                    evidence = f"YOLOv8n commercial vehicle crop detection ({int(round(yolo_conf * 100))}%)"
                    conf_str = f"{int(round(yolo_conf * 100))}%"
                else:
                    proposed_cat = "truck" # C-fleet commercial vehicle default proposal
                    evidence = "C-fleet commercial goods carrier candidate; needs human verification"
                    needs_review = True

            proposed_changes.append({
                "task_id": tid,
                "dataset_image_number": tid,
                "region_id": v_id,
                "field_name": "vehicle_category",
                "existing_value": None,
                "proposed_value": proposed_cat,
                "evidence_source": evidence,
                "confidence": conf_str,
                "human_review_required": needs_review or (proposed_cat == "unknown")
            })

            if needs_review:
                proposed_changes.append({
                    "task_id": tid,
                    "dataset_image_number": tid,
                    "region_id": v_id,
                    "field_name": "vehicle_review_flag",
                    "existing_value": None,
                    "proposed_value": "needs_category_review",
                    "evidence_source": "Uncertain model classification flagged for senior review",
                    "confidence": "Unavailable",
                    "human_review_required": True
                })

        # ----------------------------------------------------
        # 2. VEHICLE-TO-PLATE RELATIONSHIPS
        # ----------------------------------------------------
        existing_rel_pairs = {(r.get("from_id"), r.get("to_id")) for r in existing_rels}

        for p_id, p_val in existing_plts:
            px_c = p_val["x"] + p_val["width"] / 2.0
            py_c = p_val["y"] + p_val["height"] / 2.0
            
            matching_vehs = []
            for v_id, v_val in existing_vehs:
                vx1, vy1 = v_val["x"], v_val["y"]
                vx2, vy2 = v_val["x"] + v_val["width"], v_val["y"] + v_val["height"]
                margin = 2.0 # tolerance
                if (vx1 - margin) <= px_c <= (vx2 + margin) and (vy1 - margin) <= py_c <= (vy2 + margin):
                    # Check vertical placement: plate should be in lower 70% of vehicle chassis
                    vh = v_val["height"]
                    rel_y = (py_c - vy1) / float(vh) if vh > 0 else 0.5
                    if rel_y >= 0.30:
                        matching_vehs.append(v_id)

            if len(matching_vehs) == 1:
                v_matched = matching_vehs[0]
                if (v_matched, p_id) not in existing_rel_pairs:
                    proposed_changes.append({
                        "task_id": tid,
                        "dataset_image_number": tid,
                        "region_id": f"{v_matched}->{p_id}",
                        "field_name": "has_plate_relation",
                        "existing_value": None,
                        "proposed_value": {
                            "from_id": v_matched,
                            "to_id": p_id,
                            "type": "relation",
                            "direction": "right",
                            "labels": ["has_plate"]
                        },
                        "evidence_source": "Geometric containment: license plate center located in lower chassis of vehicle",
                        "confidence": "High (Deterministic Spatial Enclosure)",
                        "human_review_required": False
                    })
            else:
                # Ambiguous
                proposed_changes.append({
                    "task_id": tid,
                    "dataset_image_number": tid,
                    "region_id": p_id,
                    "field_name": "unresolved_relation_flag",
                    "existing_value": None,
                    "proposed_value": "UNRESOLVED_AMBIGUOUS_VEHICLE_RELATION",
                    "evidence_source": f"Plate matched {len(matching_vehs)} vehicles; manual association required",
                    "confidence": "Unavailable",
                    "human_review_required": True
                })

        # ----------------------------------------------------
        # 3. PLATE READABILITY & LEGIBILITY STATUS
        # ----------------------------------------------------
        has_readability = any(item.get("from_name") == "plate_readability_status" for item in res)
        if not has_readability:
            if len(existing_plts) == 0:
                proposed_readability = "not_detected"
                proposed_legibility = None
                evidence = "No license plate bounding box present in human annotation"
            else:
                human_text = ""
                if existing_texts:
                    t_list = existing_texts[0][1]
                    if t_list and t_list[0].strip():
                        human_text = t_list[0].strip().replace(" ", "").upper()

                if human_text and INDIAN_PLATE_PATTERN.match(human_text):
                    proposed_readability = "readable"
                    proposed_legibility = "LEGIBLE_PLATE"
                    evidence = f"Human verified complete standard Indian registration ({human_text})"
                elif human_text and len(human_text) >= 4:
                    proposed_readability = "partially_readable"
                    proposed_legibility = "LEGIBLE_PLATE"
                    evidence = f"Human entered partial/non-standard plate text ({human_text})"
                else:
                    proposed_readability = "unreadable"
                    proposed_legibility = "UNREADABLE_PLATE"
                    evidence = "Plate region marked by annotator but transcription left empty (illegible)"

            proposed_changes.append({
                "task_id": tid,
                "dataset_image_number": tid,
                "region_id": "task_level",
                "field_name": "plate_readability_status",
                "existing_value": None,
                "proposed_value": proposed_readability,
                "evidence_source": evidence,
                "confidence": "Authoritative Human Annotation State",
                "human_review_required": False
            })

            if proposed_legibility:
                proposed_changes.append({
                    "task_id": tid,
                    "dataset_image_number": tid,
                    "region_id": "task_level",
                    "field_name": "transcription_legibility",
                    "existing_value": None,
                    "proposed_value": proposed_legibility,
                    "evidence_source": evidence,
                    "confidence": "Authoritative Human Annotation State",
                    "human_review_required": False
                })

    # ----------------------------------------------------
    # STAGE D: PROTECTION CHECK
    # ----------------------------------------------------
    print("\n--- STAGE D: PROTECTION CHECK ---")
    for change in proposed_changes:
        fn = change["field_name"]
        # Ensure field is ONLY one of the permitted additions
        assert fn in {"vehicle_category", "vehicle_review_flag", "has_plate_relation", "unresolved_relation_flag", "plate_readability_status", "transcription_legibility"}, (
            f"FORBIDDEN CHANGE DETECTED: {fn} in Task {change['task_id']}"
        )
        assert fn != "object_label", f"VIOLATION: Attempted modification of bounding box in Task {change['task_id']}"
        assert fn != "plate_transcription", f"VIOLATION: Attempted modification of human transcription in Task {change['task_id']}"

    print("STAGE D PROTECTION CHECK PASSED: 0 bounding boxes modified, 0 transcriptions modified!")

    # Save Dry Run Manifest
    manifest_out = os.path.join(PHASE_2D_1_DIR, "dry_run_change_manifest.json")
    with open(manifest_out, "w", encoding="utf-8") as f:
        json.dump({
            "dry_run_version": "1.0",
            "total_proposed_changes": len(proposed_changes),
            "protection_check_status": "PASSED_STRICT_ZERO_DEVIATION",
            "changes": proposed_changes
        }, f, indent=2)

    # Save summary
    counts_by_field = {}
    for c in proposed_changes:
        fn = c["field_name"]
        counts_by_field[fn] = counts_by_field.get(fn, 0) + 1

    summary_out = os.path.join(PHASE_2D_1_DIR, "dry_run_summary.json")
    with open(summary_out, "w", encoding="utf-8") as f:
        json.dump({
            "total_changes": len(proposed_changes),
            "counts_by_field": counts_by_field,
            "tasks_covered": len(set(c["task_id"] for c in proposed_changes)),
            "human_review_flags": sum(1 for c in proposed_changes if c["human_review_required"])
        }, f, indent=2)

    print(f"\nDry Run Complete: Generated {len(proposed_changes)} proposed additions across {len(set(c['task_id'] for c in proposed_changes))} tasks.")
    print("Breakdown by field:")
    for k, v in counts_by_field.items():
        print(f"  {k:26s}: {v}")

if __name__ == "__main__":
    main()
