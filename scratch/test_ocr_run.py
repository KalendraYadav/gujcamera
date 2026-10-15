import cv2
import numpy as np
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "fixtures", "datasets", "evaluation"))
from generate_predictions import execute_tesseract_ocr

# Create a small image with text
img = np.full((64, 250, 3), 255, dtype=np.uint8)
cv2.putText(img, "GJ01AB1234", (10, 45), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 0, 0), 2)

text, conf = execute_tesseract_ocr(img)
print(f"Test OCR output: text='{text}', conf={conf}")
