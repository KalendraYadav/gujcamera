"""
Test inference pipeline on sample Phase 2D images.
"""
import os
import sys
import json
import logging

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "fixtures", "datasets", "evaluation"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "ai-worker"))

from generate_predictions import PredictionGenerator

logging.basicConfig(level=logging.INFO)
gen = PredictionGenerator()

img_dir = os.path.join(os.path.dirname(__file__), "..", "fixtures", "datasets", "evaluation", "images")
test_samples = ["C180.png", "C181.png", "C182.png", "C183.png", "C184.png"]

for fn in test_samples:
    fp = os.path.join(img_dir, fn)
    pred = gen.generate_for_image(fp, fn)
    print(f"\nImage: {fn} (score={pred['score']:.4f})")
    for r in pred["result"]:
        rtype = r.get("type")
        val = r.get("value", {})
        score = r.get("score")
        if rtype == "rectanglelabels":
            lbl = val.get("rectanglelabels")
            print(f"  Box: {lbl} (id={r.get('id')}, score={score})")
        elif rtype == "choices":
            print(f"  Choice: {val.get('choices')} (id={r.get('id')})")
        elif rtype == "textarea":
            print(f"  Text: {val.get('text')} (id={r.get('id')}, score={score})")
        elif rtype == "relation":
            print(f"  Relation: {r.get('from_id')} -> {r.get('to_id')} ({r.get('labels')})")
