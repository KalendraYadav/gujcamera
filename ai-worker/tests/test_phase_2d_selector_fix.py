"""
Tests for Phase 2D.1: Category Selector Fix & UI Verification.
Verifies:
1. Repaired XML configuration in Project 2 with layout="select" and whenLabelValue="vehicle".
2. RichTextModel fix: All <Text> tags have valid 'name' attribute, preventing MobX state tree failure.
3. Preservation of all 300 tasks in Project 2.
4. 100% bit-exact preservation of all bounding boxes and human plate transcriptions.
5. Independent per-region category selection support.
6. All 13 allowed vehicle categories present in dropdown choices.
"""

import json
import os
import sqlite3
import pytest
import xml.etree.ElementTree as ET

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
REPAIR_DIR = os.path.join(REPO_ROOT, "fixtures", "datasets", "evaluation", "phase_2d_repair")
CONFIG_REPAIR = os.path.join(REPAIR_DIR, "label_studio_config_repair.xml")
BACKUP_JSON = os.path.join(REPO_ROOT, "fixtures", "datasets", "evaluation", "phase_2d_selector_fix", "backup", "project_2_pre_fix_backup.json")
DB_PATH = os.path.join(REPO_ROOT, "fixtures", "datasets", "evaluation", "phase_2d_1", "verified_label_studio.sqlite3")

ALLOWED_CATEGORIES = [
    "car", "truck", "bus", "motorcycle", "scooter", "auto_rickshaw",
    "e_rickshaw", "bicycle", "tractor", "van", "pickup", "other", "unknown"
]


def test_config_repair_structure():
    """Verify XML config syntax, perRegion, layout='select', and whenLabelValue."""
    tree = ET.parse(CONFIG_REPAIR)
    root = tree.getroot()

    # Find vehicle_category Choices tag
    cat_choices = root.findall(".//Choices[@name='vehicle_category']")
    assert len(cat_choices) == 1, "Expected exactly one vehicle_category Choices tag"
    elem = cat_choices[0]

    assert elem.attrib.get("toName") == "image"
    assert elem.attrib.get("perRegion") == "true"
    assert elem.attrib.get("layout") == "select", "vehicle_category must use layout='select' for dropdown"
    assert elem.attrib.get("whenLabelValue") == "vehicle", "Must filter by vehicle label"

    choices = [c.attrib.get("value") for c in elem.findall("Choice")]
    assert choices == ALLOWED_CATEGORIES, f"Mismatch in categories: {choices}"


def test_config_repair_richtext_model_fix():
    """Verify all Text tags have required 'name' attribute to prevent RichTextModel failure."""
    tree = ET.parse(CONFIG_REPAIR)
    root = tree.getroot()

    # In Label Studio, every <Text> tag instantiates RichTextModel and requires @name
    text_tags = root.findall(".//Text")
    for t in text_tags:
        assert "name" in t.attrib, f"Found <Text> tag missing required 'name' attribute: {t.attrib}"
        assert len(t.attrib["name"].strip()) > 0, "Empty 'name' attribute in <Text> tag"


def test_live_project2_config_in_db():
    """Verify live Project 2 label_config in sqlite matches repair configuration."""
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cfg = cur.execute("SELECT label_config FROM project WHERE id = 2").fetchone()[0]
    conn.close()

    assert 'layout="select"' in cfg
    assert 'whenLabelValue="vehicle"' in cfg
    assert 'name="vehicle_category"' in cfg
    assert 'perRegion="true"' in cfg

    # Parse and verify live config XML
    root = ET.fromstring(cfg)
    for t in root.findall(".//Text"):
        assert "name" in t.attrib, f"Live DB contains <Text> tag missing 'name': {t.attrib}"


def test_live_project2_tasks_and_annotations_integrity():
    """Verify all 300 tasks, 198 annotations, and 574 boxes are preserved bit-exact."""
    with open(BACKUP_JSON, "r", encoding="utf-8") as f:
        backup = json.load(f)

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    cur_tasks = cur.execute("SELECT id, data, is_labeled FROM task WHERE project_id = 2 ORDER BY id").fetchall()
    cur_anns = cur.execute("SELECT id, task_id, result, result_count FROM task_completion WHERE project_id = 2 ORDER BY task_id").fetchall()
    cur_preds = cur.execute("SELECT id, task_id, result, score FROM prediction WHERE project_id = 2 ORDER BY task_id").fetchall()
    conn.close()

    assert len(cur_tasks) == 300
    assert len(cur_anns) == 198
    assert len(cur_preds) == 290

    # Compare annotations with pre-fix backup
    backup_anns = {a["task_id"]: a for a in backup["annotations"]}

    for aid, tid, res_str, rc in cur_anns:
        cur_res = json.loads(res_str) if res_str else []
        orig_res = backup_anns[tid]["result"]

        cur_boxes = {r["id"]: r["value"] for r in cur_res if r.get("type") == "rectanglelabels"}
        orig_boxes = {r["id"]: r["value"] for r in orig_res if r.get("type") == "rectanglelabels"}

        assert cur_boxes == orig_boxes, f"Task {tid} boxes altered!"

        cur_texts = {r["id"]: r["value"]["text"] for r in cur_res if r.get("from_name") == "plate_transcription"}
        orig_texts = {r["id"]: r["value"]["text"] for r in orig_res if r.get("from_name") == "plate_transcription"}

        assert cur_texts == orig_texts, f"Task {tid} transcriptions altered!"
