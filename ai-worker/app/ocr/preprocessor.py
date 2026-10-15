"""
Plate Crop Preparation and Image Preprocessor for OCR (Phase 3D)
Prepares transient in-memory crops from full video frames using bounding boxes.
Applies deterministic contrast normalization and binarization suitable for CCTV plate crops.
Image crops exist purely in transient memory and are never persisted to disk or domain contracts.
"""

from typing import Optional, Tuple
import cv2
import numpy as np

from app.detection_contract import BoundingBox


def prepare_plate_crop(
    frame: np.ndarray,
    bbox: BoundingBox,
    min_width: int = 24,
    min_height: int = 8,
    padding_pct: float = 0.0,
) -> Optional[np.ndarray]:
    """
    Extract safely bounded submatrix from decoded full video frame.

    Args:
        frame: Decoded full frame BGR image matrix
        bbox: BoundingBox of localized plate
        min_width: Minimum allowable width in pixels
        min_height: Minimum allowable height in pixels
        padding_pct: Configurable margin expansion as a percentage of box dimensions (e.g. 0.05 for 5%)

    Returns:
        Cropped BGR numpy array, or None if invalid or out of bounds.
    """
    if frame is None or not isinstance(frame, np.ndarray) or frame.size == 0:
        return None

    frame_h, frame_w = frame.shape[:2]
    if frame_w <= 0 or frame_h <= 0:
        return None

    # Apply padding expansion if requested
    if padding_pct > 0.0:
        box_w = max(0, bbox.x2 - bbox.x1)
        box_h = max(0, bbox.y2 - bbox.y1)
        pad_x = int(round(box_w * padding_pct))
        pad_y = int(round(box_h * padding_pct))
        target_x1 = max(0, bbox.x1 - pad_x)
        target_y1 = max(0, bbox.y1 - pad_y)
        target_x2 = min(frame_w, bbox.x2 + pad_x)
        target_y2 = min(frame_h, bbox.y2 + pad_y)
        expanded_box = BoundingBox(target_x1, target_y1, target_x2, target_y2)
        clipped = expanded_box.clip(frame_w, frame_h)
    else:
        clipped = bbox.clip(frame_w, frame_h)

    if clipped.width < min_width or clipped.height < min_height:
        return None

    crop = frame[clipped.y1:clipped.y2, clipped.x1:clipped.x2]
    if crop is None or crop.size == 0:
        return None

    return crop


def preprocess_plate_crop(
    crop: np.ndarray,
    target_height: int = 64,
    variant: str = "clahe_otsu",
    clear_border_margin: int = 4,
) -> Tuple[np.ndarray, str]:
    """
    Apply deterministic preprocessing pipeline tailored for license plate OCR.

    Variants:
    - clahe_otsu (baseline): Grayscale -> Upscale -> CLAHE -> Gaussian blur -> Otsu -> Polarity check -> Border clearance
    - grayscale: Grayscale -> Upscale
    - clahe: Grayscale -> Upscale -> CLAHE
    - otsu: Grayscale -> Upscale -> Gaussian blur -> Otsu -> Polarity check -> Border clearance
    - adaptive_thresh: Grayscale -> Upscale -> Gaussian blur -> Adaptive threshold -> Polarity check -> Border clearance
    - bilateral: Grayscale -> Upscale -> CLAHE -> Bilateral filter -> Otsu -> Polarity check -> Border clearance

    Args:
        crop: In-memory BGR crop of plate
        target_height: Desired height for stroke definition
        variant: Preprocessing variant name
        clear_border_margin: Margin in pixels to clear to background (0 to disable)

    Returns:
        Tuple of (preprocessed single-channel image matrix, variant name applied).
    """
    if crop is None or crop.size == 0:
        return np.zeros((0, 0), dtype=np.uint8), "empty"

    h, w = crop.shape[:2]

    # 1. Grayscale
    if len(crop.shape) == 3 and crop.shape[2] == 3:
        gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    else:
        gray = crop.copy()

    # 2. Rescale up if necessary for neural LSTM character recognition
    if h < target_height:
        scale = float(target_height) / float(h)
        new_w = max(1, int(w * scale))
        gray = cv2.resize(gray, (new_w, target_height), interpolation=cv2.INTER_CUBIC)

    # Variant: direct grayscale
    if variant == "grayscale":
        return gray, variant

    # 3. Contrast Normalization via CLAHE
    if variant in ("clahe_otsu", "clahe", "bilateral"):
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(4, 4))
        enhanced = clahe.apply(gray)
    else:
        enhanced = gray

    if variant == "clahe":
        return enhanced, variant

    # 4. Smoothing / Filtering
    if variant == "bilateral":
        filtered = cv2.bilateralFilter(enhanced, d=5, sigmaColor=50, sigmaSpace=50)
    else:
        filtered = cv2.GaussianBlur(enhanced, (3, 3), 0)

    # 5. Thresholding / Binarization
    if variant == "adaptive_thresh":
        binarized = cv2.adaptiveThreshold(
            filtered, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 2
        )
    else:
        _, binarized = cv2.threshold(filtered, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

    # 6. Polarity normalization:
    # Tesseract performs best with dark text on a light background.
    # If the border/edges are predominantly dark, the plate is likely dark background.
    border_pixels = np.concatenate([
        binarized[0, :],
        binarized[-1, :],
        binarized[:, 0],
        binarized[:, -1],
    ])
    if np.mean(border_pixels) < 127:
        # Invert so background is light and characters are dark
        binarized = cv2.bitwise_not(binarized)

    # 7. Border rim clearing:
    # Outer license plate rims or mounting frames frequently trigger false 'I' or '1' OCR artifacts.
    # Clear outer border margin to pure background (white = 255) to eliminate edge noise.
    if clear_border_margin > 0 and binarized.shape[0] > (2 * clear_border_margin) and binarized.shape[1] > (2 * clear_border_margin):
        binarized[:clear_border_margin, :] = 255
        binarized[-clear_border_margin:, :] = 255
        binarized[:, :clear_border_margin] = 255
        binarized[:, -clear_border_margin:] = 255

    return binarized, variant
