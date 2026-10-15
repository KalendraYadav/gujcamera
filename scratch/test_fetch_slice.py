import json
import os
import sys
import time
import urllib.request
import zlib

EVAL_DIR = r"d:\web project\gujcamera\fixtures\datasets\evaluation"
sys.path.insert(0, EVAL_DIR)
from prepare_remaining_tasks import fetch_stream_slice_from_zenodo, extract_sample_from_buffer

state_path = os.path.join(EVAL_DIR, "remaining_tasks_pipeline_state.json")
with open(state_path, "r", encoding="utf-8") as f:
    state = json.load(f)

items = state["items"]
eligible = [it for it in items.values() if it.get("status") == "ELIGIBLE_QUEUED"]

def diversity_sort_key(item):
    fn = item["excel_filename"]
    prefix = "".join(ch for ch in fn if ch.isalpha())
    cat = item.get("vehicle_category", "")
    if cat == "LIGHT_COMMERCIAL" or prefix == "C": prio = 1
    elif prefix in {"GJ", "MH", "KA", "TN", "KL", "DL", "PB", "UP", "WB"}: prio = 2
    elif cat == "FOUR_WHEELER_PASSENGER" or prefix == "Y": prio = 3
    else: prio = 4
    return (prio, item.get("local_header_offset", 0))

eligible.sort(key=diversity_sort_key)
next_100 = eligible[:100]

print(f"Selected 100 eligible items:")
print(f"  First: {next_100[0]['sample_id']} ({next_100[0]['excel_filename']}) at offset {next_100[0]['local_header_offset']}")
print(f"  Last:  {next_100[-1]['sample_id']} ({next_100[-1]['excel_filename']}) at offset {next_100[-1]['local_header_offset']}")

# Sort by offset to verify contiguous range
sorted_by_offset = sorted(next_100, key=lambda x: x["local_header_offset"])
min_offset = sorted_by_offset[0]["local_header_offset"]
last_sample = sorted_by_offset[-1]
max_offset = last_sample["local_header_offset"] + last_sample["compressed_size_bytes"] + 500

req_len = max_offset - min_offset + 1
print(f"  Min offset: {min_offset}, Max offset: {max_offset}")
print(f"  Required slice size: {req_len / (1024 * 1024):.2f} MB")

# Test fetching the slice
t0 = time.time()
buf = fetch_stream_slice_from_zenodo(min_offset, max_offset)
print(f"Successfully fetched buffer of {len(buf)} bytes in {time.time() - t0:.2f}s")

# Test extracting the first and last sample
s0_uncomp = extract_sample_from_buffer(buf, min_offset, next_100[0])
print(f"Extracted first sample {next_100[0]['excel_filename']}: {len(s0_uncomp)} bytes (expected {next_100[0]['uncompressed_size_bytes']})")

s_last_uncomp = extract_sample_from_buffer(buf, min_offset, next_100[-1])
print(f"Extracted last sample {next_100[-1]['excel_filename']}: {len(s_last_uncomp)} bytes (expected {next_100[-1]['uncompressed_size_bytes']})")
