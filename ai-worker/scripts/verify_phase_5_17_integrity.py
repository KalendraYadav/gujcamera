import json
import os

def verify_dataset_integrity():
    print("=== DATASET INTEGRITY & SPLIT VERIFICATION ===")
    
    # 1. Verify train/val splits in Phase 5.15 dataset
    yolo_dir = 'fixtures/datasets/evaluation/yolo_dataset'
    train_dir = os.path.join(yolo_dir, 'train', 'images')
    val_dir = os.path.join(yolo_dir, 'val', 'images')
    train_imgs = os.listdir(train_dir) if os.path.exists(train_dir) else []
    val_imgs = os.listdir(val_dir) if os.path.exists(val_dir) else []
    
    print(f"Phase 5.15 Frozen Ground Truth:")
    print(f"  Training images: {len(train_imgs)}")
    print(f"  Validation images: {len(val_imgs)}")
    print(f"  Total ground truth images: {len(train_imgs) + len(val_imgs)}")
    assert len(train_imgs) == 105, f"Expected 105 train images, found {len(train_imgs)}"
    assert len(val_imgs) == 27, f"Expected 27 val images, found {len(val_imgs)}"
    
    # Check overlap between train and val
    train_set = set(train_imgs)
    val_set = set(val_imgs)
    overlap = train_set.intersection(val_set)
    print(f"  Train/Val overlap: {len(overlap)} (Must be 0)")
    assert len(overlap) == 0, f"Overlap detected: {overlap}"
    
    # 2. Check Tasks 151-200 isolation
    manifest_path = 'fixtures/datasets/evaluation/india_first_tasks_151_to_200_manifest.json'
    with open(manifest_path, 'r', encoding='utf-8') as f:
        manifest = json.load(f)
    
    task_151_200_images = {t['image_filename'] for t in manifest.get('tasks', [])}
    print(f"\nTasks 151-200 Staged Images: {len(task_151_200_images)}")
    assert len(task_151_200_images) == 50, f"Expected 50 staged images, found {len(task_151_200_images)}"
    
    # Verify no Task 151-200 images are in train or val ground truth
    leak_train = task_151_200_images.intersection(train_set)
    leak_val = task_151_200_images.intersection(val_set)
    print(f"  Leakage into training set: {len(leak_train)} (Must be 0)")
    print(f"  Leakage into validation set: {len(leak_val)} (Must be 0)")
    assert len(leak_train) == 0, f"Task 151-200 images found in train: {leak_train}"
    assert len(leak_val) == 0, f"Task 151-200 images found in val: {leak_val}"
    
    # 3. Check Proposals vs Ground Truth in Tasks 151-200 import JSON
    import_path = 'fixtures/datasets/evaluation/annotations/tool_integration/label_studio_import_tasks_151_to_200_with_predictions.json'
    with open(import_path, 'r', encoding='utf-8') as f:
        import_tasks = json.load(f)
        
    rect_count = 0
    ocr_count = 0
    choices_count = 0
    
    for task in import_tasks:
        assert len(task.get('annotations', [])) == 0, f"Task {task.get('id')} has premature annotations!"
        for p in task.get('predictions', []):
            for r in p.get('result', []):
                r_type = r.get('type')
                val = r.get('value', {})
                if r_type == 'rectanglelabels':
                    rect_count += 1
                    x = val.get('x', 0)
                    y = val.get('y', 0)
                    w = val.get('width', 0)
                    h = val.get('height', 0)
                    assert 0.0 <= x <= 100.0, f"Coordinate x out of bounds: {x}"
                    assert 0.0 <= y <= 100.0, f"Coordinate y out of bounds: {y}"
                    assert 0.0 < w <= 100.0, f"Dimension width out of bounds: {w}"
                    assert 0.0 < h <= 100.0, f"Dimension height out of bounds: {h}"
                    assert x + w <= 100.001, f"Bounding box exceeds image width: {x + w}"
                    assert y + h <= 100.001, f"Bounding box exceeds image height: {y + h}"
                elif r_type == 'textarea':
                    ocr_count += 1
                    text = val.get('text', [])
                    print(f"  OCR suggestion found in Task {task.get('id')}: {text}")
                elif r_type == 'choices':
                    choices_count += 1
                    
    print(f"\nProposal Breakdown in Import Package:")
    print(f"  Rectangle proposals: {rect_count} (73 vehicle + 9 license_plate)")
    print(f"  OCR text suggestions: {ocr_count}")
    print(f"  Legibility choice suggestions: {choices_count}")
    print(f"  Total prediction items: {rect_count + ocr_count + choices_count}")
    assert rect_count == 82, f"Expected 82 bounding box proposals, found {rect_count}"
    assert ocr_count == 1, f"Expected 1 OCR suggestion, found {ocr_count}"
    assert choices_count == 1, f"Expected 1 choice suggestion, found {choices_count}"
    
    print("\n>>> DATASET INTEGRITY AUDIT PASSED: ZERO LEAKAGE, ZERO PREMATURE LABELS. <<<")

if __name__ == '__main__':
    verify_dataset_integrity()
