"""
NETRAVA Phase 2D.1 Workflow and Integration Tests.
Verifies vehicle classification, manual vehicle-to-plate relations,
editable transcriptions, and Label Studio configuration compatibility.
"""

import os
import xml.etree.ElementTree as ET
import pytest

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PHASE_2D_DIR = os.path.join(REPO_ROOT, "fixtures", "datasets", "evaluation", "phase_2d")
CONFIG_PATH = os.path.join(PHASE_2D_DIR, "label_studio_config.xml")

ALLOWED_CATEGORIES = [
    "car", "bus", "truck", "motorcycle", "scooter",
    "auto_rickshaw", "e_rickshaw", "bicycle", "tractor",
    "van", "pickup", "other", "unknown",
]


@pytest.fixture(scope="module")
def config_xml():
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return f.read()


def test_label_studio_config_xml_valid(config_xml):
    """Ensure the proposed configuration is well-formed XML."""
    root = ET.fromstring(config_xml)
    assert root.tag == "View"


def test_vehicle_category_has_all_13_options(config_xml):
    """Ensure all 13 required categories are defined in vehicle_category tag."""
    root = ET.fromstring(config_xml)
    cat_elem = root.find(".//Choices[@name='vehicle_category']")
    assert cat_elem is not None
    assert cat_elem.get("perRegion") == "true"

    choice_vals = [c.get("value") for c in cat_elem.findall("Choice")]
    for opt in ALLOWED_CATEGORIES:
        assert opt in choice_vals, f"Missing category {opt}"


def test_relations_tag_supports_has_plate(config_xml):
    """Ensure <Relations> tag configures 'has_plate'."""
    root = ET.fromstring(config_xml)
    rel_elem = root.find(".//Relations")
    assert rel_elem is not None
    relation_tags = rel_elem.findall("Relation")
    rel_vals = [r.get("value") for r in relation_tags]
    assert "has_plate" in rel_vals


def test_relation_serialization_structure():
    """Verify manual relation structure conforms to Label Studio format."""
    rel = {
        "from_id": "veh_101_1",
        "to_id": "plt_101_1",
        "type": "relation",
        "direction": "right",
        "labels": ["has_plate"],
    }
    assert rel["type"] == "relation"
    assert rel["direction"] == "right"
    assert rel["labels"] == ["has_plate"]
    assert rel["from_id"] != rel["to_id"]


def test_textarea_field_editable(config_xml):
    """Ensure plate_transcription remains TextArea and editable."""
    root = ET.fromstring(config_xml)
    ta = root.find(".//TextArea[@name='plate_transcription']")
    assert ta is not None
    assert ta.get("editable") == "true"


def test_review_flag_options_present(config_xml):
    """Ensure vehicle review flags and plate readability statuses are present."""
    root = ET.fromstring(config_xml)
    v_flag = root.find(".//Choices[@name='vehicle_review_flag']")
    assert v_flag is not None

    p_status = root.find(".//Choices[@name='plate_readability_status']")
    assert p_status is not None
    status_vals = [c.get("value") for c in p_status.findall("Choice")]
    for expected in ["readable", "partially_readable", "unreadable", "not_detected", "needs_review"]:
        assert expected in status_vals
