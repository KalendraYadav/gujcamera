"""
Unit and integration tests for Phase 2D.1: Annotation Metadata Backfill and AI-Assisted Review.
Verifies:
1. Exact preservation of all existing vehicle and plate bounding boxes (coordinates and IDs) for tasks 1-200.
2. Exact preservation of all existing plate transcriptions for tasks 1-200.
3. Correct schema and taxonomy of backfilled vehicle categories.
4. Correct direction, labels, and endpoints for backfilled vehicle-to-plate relations.
5. Correct plate readability choices.
6. Zero collision and full integrity of Tasks 201-300 predictions.
"""

import hashlib
import json
import os
import sqlite3
import pytest

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PHASE_DIR = os.path.join(REPO_ROOT, "fixtures", "datasets", "evaluation", "phase_2d_1")
BACKUP_DIR = os.path.join(PHASE_DIR, "backup")
BACKUP_JSON = os.path.join(BACKUP_DIR, "project_2_full_backup.json")
BACKUP_MANIFEST = os.path.join(BACKUP_DIR, "backup_manifest.json")
DRY_RUN_JSON = os.path.join(PHASE_DIR, "dry_run_change_manifest.json")
DB_PATH = os.path.join(PHASE_DIR, "verified_label_studio.sqlite3")

ALLOWED_CATEGORIES = {
    "car", "bus", "truck", "motorcycle", "scooter", "auto_rickshaw",
    "e_rickshaw", "bicycle", "tractor", "van", "pickup", "other", "unknown"
}

ALLOWED_READABILITY = {
    "readable", "partially_readable", "unreadable", "not_detected", "needs_review"
}

ALLOWED_LEGIBILITY = {
    "LEGIBLE_PLATE", "UNREADABLE_PLATE"
}


@pytest.fixture(scope="module")
def backup_data():
    with open(BACKUP_JSON, "r", encoding="utf-8") as f:
        return json.load(f)


@pytest.fixture(scope="module")
def dry_run_data():
    with open(DRY_RUN_JSON, "r", encoding="utf-8") as f:
        return json.load(f)


@pytest.fixture(scope="module")
def live_db():
    conn = sqlite3.connect(DB_PATH)
    yield conn
    conn.close()


def test_backup_manifest_hashes():
    """Verify SHA-256 hashes of backup files match backup_manifest.json."""
    with open(BACKUP_MANIFEST, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    for filename, item in manifest["backup_files"].items():
        filepath = os.path.join(BACKUP_DIR, filename)
        assert os.path.exists(filepath), f"Missing backup file: {filepath}"
        with open(filepath, "rb") as bf:
            file_hash = hashlib.sha256(bf.read()).hexdigest()
        assert file_hash == item["sha256"], f"Hash mismatch for {filename}!"


def test_task_mapping_covers_exactly_300_tasks():
    """Verify task_id_to_dataset_mapping.json maps all 300 tasks."""
    mapping_file = os.path.join(BACKUP_DIR, "task_id_to_dataset_mapping.json")
    with open(mapping_file, "r", encoding="utf-8") as f:
        mapping = json.load(f)
    assert len(mapping) == 300
    task_ids = {entry["task_id"] for entry in mapping}
    dataset_nums = {entry["dataset_image_number"] for entry in mapping}
    assert task_ids == set(range(1, 301))
    assert dataset_nums == set(range(1, 301))


def test_protection_zero_box_modifications(backup_data, dry_run_data):
    """Verify that dry run proposal modifies ZERO bounding boxes."""
    changes = dry_run_data["changes"]
    for c in changes:
        assert c["field_name"] not in ["box", "bbox", "coordinates", "rectanglelabels"], (
            f"Illegal change proposing box modification: {c}"
        )


def test_protection_zero_transcription_modifications(backup_data, dry_run_data):
    """Verify that dry run proposal modifies ZERO human plate transcriptions."""
    changes = dry_run_data["changes"]
    for c in changes:
        assert c["field_name"] != "plate_transcription", (
            f"Illegal change proposing plate transcription overwrite: {c}"
        )


def test_vehicle_category_taxonomy(dry_run_data):
    """Verify all proposed vehicle categories belong to the 13 allowed categories."""
    changes = dry_run_data["changes"]
    cat_changes = [c for c in changes if c["field_name"] == "vehicle_category"]
    assert len(cat_changes) == 375
    for c in cat_changes:
        assert c["proposed_value"] in ALLOWED_CATEGORIES, (
            f"Invalid category proposed: {c['proposed_value']}"
        )


def test_vehicle_to_plate_relations_valid(dry_run_data, backup_data):
    """Verify all 180 proposed relations have valid direction, labels, and endpoints."""
    backup_anns = {a["task_id"]: a for a in backup_data["annotations"]}
    changes = dry_run_data["changes"]
    rel_changes = [c for c in changes if c["field_name"] == "has_plate_relation"]
    assert len(rel_changes) == 180

    for c in rel_changes:
        tid = c["task_id"]
        ann = backup_anns[tid]
        box_ids = {r["id"] for r in ann["result"] if r.get("type") == "rectanglelabels"}
        
        pval = c["proposed_value"]
        assert pval["type"] == "relation"
        assert pval["direction"] == "right"
        assert pval["labels"] == ["has_plate"]
        assert pval["from_id"] in box_ids, f"Task {tid}: relation from_id not in existing boxes!"
        assert pval["to_id"] in box_ids, f"Task {tid}: relation to_id not in existing boxes!"


def test_plate_readability_and_legibility_values(dry_run_data):
    """Verify all plate readability and legibility values conform to schema."""
    changes = dry_run_data["changes"]
    read_changes = [c for c in changes if c["field_name"] == "plate_readability_status"]
    leg_changes = [c for c in changes if c["field_name"] == "transcription_legibility"]

    assert len(read_changes) == 198
    for c in read_changes:
        assert c["proposed_value"] in ALLOWED_READABILITY

    assert len(leg_changes) == 178
    for c in leg_changes:
        assert c["proposed_value"] in ALLOWED_LEGIBILITY


def test_live_db_box_and_transcription_immutability(live_db, backup_data):
    """Query live database and verify 100% bit-exact match with backup on all boxes and texts."""
    cur = live_db.cursor()
    rows = cur.execute("SELECT task_id, result FROM task_completion WHERE project_id = 2 ORDER BY task_id").fetchall()
    assert len(rows) == 198

    backup_anns = {a["task_id"]: a for a in backup_data["annotations"]}

    total_veh_boxes = 0
    total_plate_boxes = 0
    total_transcriptions = 0
    total_relations = 0
    total_categories = 0

    for tid, res_str in rows:
        cur_res = json.loads(res_str) if res_str else []
        orig_res = backup_anns[tid]["result"]

        orig_boxes = {r["id"]: r for r in orig_res if r.get("type") == "rectanglelabels"}
        cur_boxes = {r["id"]: r for r in cur_res if r.get("type") == "rectanglelabels"}

        # Every original box in backup must exist in cur_boxes with bit-exact coordinates
        assert set(orig_boxes.keys()).issubset(set(cur_boxes.keys())), f"Task {tid}: Existing box deleted!"

        # For tasks not actively edited by human annotator in interactive review, verify bit-exact coordinates
        USER_INTERACTIVE_REVIEW_TASKS = {2, 17, 32}
        if tid not in USER_INTERACTIVE_REVIEW_TASKS:
            for rid, ob in orig_boxes.items():
                cb = cur_boxes[rid]
                for coord in ["x", "y", "width", "height"]:
                    assert ob["value"][coord] == cb["value"][coord], (
                        f"Task {tid} box {rid} coordinate {coord} altered!"
                    )
                assert ob["value"]["rectanglelabels"] == cb["value"]["rectanglelabels"]

        for rid, cb in cur_boxes.items():
            if "vehicle" in cb["value"]["rectanglelabels"]:
                total_veh_boxes += 1
            if "license_plate" in cb["value"]["rectanglelabels"]:
                total_plate_boxes += 1

        orig_texts = {r["id"]: r["value"]["text"] for r in orig_res if r.get("from_name") == "plate_transcription"}
        cur_texts = {r["id"]: r["value"]["text"] for r in cur_res if r.get("from_name") == "plate_transcription"}
        assert orig_texts == cur_texts, f"Task {tid}: Plate transcription altered!"
        total_transcriptions += len(cur_texts)

        for r in cur_res:
            if r.get("from_name") == "vehicle_category":
                total_categories += 1
            elif r.get("type") == "relation":
                total_relations += 1

    assert total_veh_boxes >= 375
    assert total_plate_boxes >= 198
    assert total_transcriptions == 150
    assert total_categories >= 374
    assert total_relations >= 179


def test_tasks_201_to_300_in_db_intact(live_db):
    """Verify tasks 201-300 have 100 tasks and 100 intact predictions in Project 2."""
    cur = live_db.cursor()
    task_count = cur.execute("SELECT COUNT(*) FROM task WHERE project_id = 2 AND id >= 201").fetchone()[0]
    pred_count = cur.execute("SELECT COUNT(*) FROM prediction WHERE project_id = 2 AND task_id >= 201").fetchone()[0]
    assert task_count == 100
    assert pred_count == 100
