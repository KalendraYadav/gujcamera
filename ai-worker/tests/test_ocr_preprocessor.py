"""
Unit Tests for Plate Crop Preparation and Preprocessing (Phase 3D)
"""

import numpy as np
from app.detection_contract import BoundingBox
from app.ocr.preprocessor import prepare_plate_crop, preprocess_plate_crop


def test_prepare_plate_crop_valid_bounds():
    frame = np.zeros((480, 640, 3), dtype=np.uint8)
    frame[100:150, 200:350] = 255  # Draw mock white region

    bbox = BoundingBox(x1=200, y1=100, x2=350, y2=150)
    crop = prepare_plate_crop(frame, bbox)

    assert crop is not None
    assert crop.shape == (50, 150, 3)
    assert np.mean(crop) == 255


def test_prepare_plate_crop_out_of_bounds_clipping():
    frame = np.zeros((480, 640, 3), dtype=np.uint8)
    # Box extending outside right and bottom of frame
    bbox = BoundingBox(x1=500, y1=400, x2=700, y2=550)
    crop = prepare_plate_crop(frame, bbox)

    assert crop is not None
    # Clipped to (480-400, 640-500) = (80, 140)
    assert crop.shape == (80, 140, 3)


def test_prepare_plate_crop_too_small_returns_none():
    frame = np.zeros((480, 640, 3), dtype=np.uint8)
    tiny_box = BoundingBox(x1=10, y1=10, x2=20, y2=15)  # w=10 < 24, h=5 < 8
    crop = prepare_plate_crop(frame, tiny_box)
    assert crop is None


def test_prepare_plate_crop_invalid_inputs():
    assert prepare_plate_crop(None, BoundingBox(0, 0, 50, 20)) is None  # type: ignore
    assert prepare_plate_crop(np.zeros((0, 0, 3), dtype=np.uint8), BoundingBox(0, 0, 50, 20)) is None


def test_preprocess_plate_crop_output_matrix():
    raw_crop = np.full((25, 100, 3), fill_value=128, dtype=np.uint8)
    # Mock black character stroke in middle
    raw_crop[10:15, 40:60] = 0

    processed, variant = preprocess_plate_crop(raw_crop, target_height=64, variant="clahe_otsu")

    assert variant == "clahe_otsu"
    assert processed is not None
    assert len(processed.shape) == 2  # Single channel binarized
    assert processed.shape[0] == 64   # Rescaled to target height
    assert processed.dtype == np.uint8


def test_prepare_plate_crop_with_padding_pct():
    frame = np.zeros((480, 640, 3), dtype=np.uint8)
    # 100x50 box inside frame
    bbox = BoundingBox(x1=200, y1=100, x2=300, y2=150)

    # 10% padding: pad_x = 10, pad_y = 5 -> target box: (190, 95, 310, 155) -> size (60, 120, 3)
    crop = prepare_plate_crop(frame, bbox, padding_pct=0.10)
    assert crop is not None
    assert crop.shape == (60, 120, 3)


def test_prepare_plate_crop_padding_at_frame_boundaries():
    frame = np.zeros((480, 640, 3), dtype=np.uint8)
    # Box touching top-left (0, 0)
    bbox_top_left = BoundingBox(x1=0, y1=0, x2=100, y2=50)
    crop_tl = prepare_plate_crop(frame, bbox_top_left, padding_pct=0.10)
    assert crop_tl is not None
    # x1 stays 0, y1 stays 0; x2 expands to 110, y2 expands to 55
    assert crop_tl.shape == (55, 110, 3)

    # Box touching bottom-right
    bbox_br = BoundingBox(x1=540, y1=430, x2=640, y2=480)
    crop_br = prepare_plate_crop(frame, bbox_br, padding_pct=0.10)
    assert crop_br is not None
    # x2 clipped at 640, y2 clipped at 480; x1 expands to 530, y1 expands to 425
    assert crop_br.shape == (55, 110, 3)


def test_safe_border_handling_configurable_margin():
    raw_crop = np.full((30, 100, 3), fill_value=200, dtype=np.uint8)
    # Stroke on outer boundary pixel (0, 0)
    raw_crop[0:5, 0:5] = 0

    # With default margin=4, boundary stroke is wiped to 255 (background)
    proc_wiped, _ = preprocess_plate_crop(raw_crop, target_height=64, clear_border_margin=4)
    assert proc_wiped[0, 0] == 255

    # With clear_border_margin=0, outer character stroke is safely preserved
    proc_safe, _ = preprocess_plate_crop(raw_crop, target_height=64, clear_border_margin=0)
    assert proc_safe[0, 0] != 255  # Stroke preserved, not wiped to white background


def test_preprocess_plate_crop_variants():
    raw_crop = np.full((30, 100, 3), fill_value=128, dtype=np.uint8)
    raw_crop[10:20, 40:60] = 30

    # Grayscale variant
    gray, v_gray = preprocess_plate_crop(raw_crop, target_height=64, variant="grayscale")
    assert v_gray == "grayscale"
    assert gray.shape[0] == 64
    assert len(gray.shape) == 2

    # CLAHE variant
    clahe_img, v_clahe = preprocess_plate_crop(raw_crop, target_height=64, variant="clahe")
    assert v_clahe == "clahe"
    assert clahe_img.shape[0] == 64

    # Otsu variant
    otsu_img, v_otsu = preprocess_plate_crop(raw_crop, target_height=64, variant="otsu")
    assert v_otsu == "otsu"
    assert set(np.unique(otsu_img)).issubset({0, 255})

    # Adaptive threshold variant
    adapt_img, v_adapt = preprocess_plate_crop(raw_crop, target_height=64, variant="adaptive_thresh")
    assert v_adapt == "adaptive_thresh"
    assert set(np.unique(adapt_img)).issubset({0, 255})

    # Bilateral filter variant
    bilat_img, v_bilat = preprocess_plate_crop(raw_crop, target_height=64, variant="bilateral")
    assert v_bilat == "bilateral"
    assert set(np.unique(bilat_img)).issubset({0, 255})


def test_preprocess_plate_crop_empty_input():
    empty_crop = np.zeros((0, 0, 3), dtype=np.uint8)
    proc, v = preprocess_plate_crop(empty_crop)
    assert v == "empty"
    assert proc.size == 0

