"""
Download and extract 100 Indian vehicle images for Phase 2D (Tasks 201-300).
Source: Zenodo Record 10.5281/zenodo.13954136 (CC-BY-4.0).
"""

import hashlib
import io
import json
import logging
import os
import sys
import time
import urllib.request
import zlib
from PIL import Image

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("extract_phase_2d_images")

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
EVAL_DIR = os.path.join(REPO_ROOT, "fixtures", "datasets", "evaluation")
IMAGES_DIR = os.path.join(EVAL_DIR, "images")
PIPELINE_STATE_PATH = os.path.join(EVAL_DIR, "remaining_tasks_pipeline_state.json")
ZENODO_DOWNLOAD_URL = "https://zenodo.org/api/records/13954136/files/number_plate.zip/content"

def main():
    with open(PIPELINE_STATE_PATH, "r", encoding="utf-8") as f:
        state = json.load(f)

    items = state["items"]
    eligible_items = [
        it for it in items.values()
        if it.get("status") == "ELIGIBLE_QUEUED"
    ]

    def diversity_sort_key(item):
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

    eligible_items.sort(key=diversity_sort_key)
    selected_100 = eligible_items[:100]
    logger.info("Selected %d candidate items for Tasks 201-300", len(selected_100))
    logger.info("First item: %s (%s, offset=%d)", selected_100[0]["sample_id"], selected_100[0]["excel_filename"], selected_100[0]["local_header_offset"])
    logger.info("Last item:  %s (%s, offset=%d)", selected_100[-1]["sample_id"], selected_100[-1]["excel_filename"], selected_100[-1]["local_header_offset"])

    # Sort by local_header_offset to fetch minimal contiguous slice
    selected_100_by_offset = sorted(selected_100, key=lambda x: x["local_header_offset"])
    min_offset = selected_100_by_offset[0]["local_header_offset"]
    last_item = selected_100_by_offset[-1]
    max_offset = last_item["local_header_offset"] + last_item["compressed_size_bytes"] + 500

    slice_size_mb = (max_offset - min_offset + 1) / (1024 * 1024)
    logger.info("Requesting range bytes=%d-%d (%.2f MB)...", min_offset, max_offset, slice_size_mb)

    headers = {
        "Range": f"bytes={min_offset}-{max_offset}",
        "User-Agent": "NETRAVA-Phase2D-Extractor/1.0",
    }
    req = urllib.request.Request(ZENODO_DOWNLOAD_URL, headers=headers)

    t0 = time.time()
    with urllib.request.urlopen(req, timeout=180) as resp:
        buf = resp.read()
    dt = time.time() - t0
    logger.info("Downloaded %d bytes in %.2fs (%.2f MB/s)", len(buf), dt, (len(buf) / (1024 * 1024)) / max(dt, 0.001))

    os.makedirs(IMAGES_DIR, exist_ok=True)

    extracted_records = []
    # Extract each sample
    for idx, sample_info in enumerate(selected_100):
        task_id = 201 + idx
        sid = sample_info["sample_id"]
        fname = sample_info["excel_filename"]

        loc_offset = sample_info["local_header_offset"]
        rel_offset = loc_offset - min_offset
        expected_crc = sample_info["crc32"]
        expected_uncomp_size = sample_info["uncompressed_size_bytes"]
        expected_comp_size = sample_info["compressed_size_bytes"]

        if rel_offset < 0 or rel_offset + 30 > len(buf):
            raise ValueError(f"Offset {loc_offset} out of buffer bounds for {sid}")

        magic = buf[rel_offset:rel_offset + 4]
        if magic != b"PK\x03\x04":
            raise ValueError(f"Invalid ZIP header magic at {loc_offset} for {sid}")

        name_len = int.from_bytes(buf[rel_offset + 26:rel_offset + 28], "little")
        extra_len = int.from_bytes(buf[rel_offset + 28:rel_offset + 30], "little")
        data_start = rel_offset + 30 + name_len + extra_len
        data_end = data_start + expected_comp_size

        comp_slice = buf[data_start:data_end]
        try:
            uncomp = zlib.decompress(comp_slice, -15)
        except Exception:
            if len(comp_slice) == expected_uncomp_size:
                uncomp = comp_slice
            else:
                raise

        actual_crc = zlib.crc32(uncomp)
        if actual_crc != expected_crc:
            raise ValueError(f"CRC mismatch for {sid}: expected {expected_crc}, got {actual_crc}")
        if len(uncomp) != expected_uncomp_size:
            raise ValueError(f"Size mismatch for {sid}: expected {expected_uncomp_size}, got {len(uncomp)}")

        sha256_hash = hashlib.sha256(uncomp).hexdigest()

        # Save to images dir
        out_img_path = os.path.join(IMAGES_DIR, fname)
        with open(out_img_path, "wb") as f_img:
            f_img.write(uncomp)

        # Decode image to verify validity
        with Image.open(io.BytesIO(uncomp)) as img:
            w, h = img.size
            fmt = img.format

        extracted_records.append({
            "task_id": task_id,
            "sample_id": sid,
            "filename": fname,
            "sha256": sha256_hash,
            "width": w,
            "height": h,
            "format": fmt,
            "uncompressed_bytes": len(uncomp),
        })

    logger.info("Successfully extracted and verified all %d images!", len(extracted_records))
    print(f"EXTRACTED_COUNT={len(extracted_records)}")

if __name__ == "__main__":
    main()
