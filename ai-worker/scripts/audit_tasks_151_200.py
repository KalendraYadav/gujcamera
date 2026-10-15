import json
import os
import sys

def audit():
    import_path = 'fixtures/datasets/evaluation/annotations/tool_integration/label_studio_import_tasks_151_to_200_with_predictions.json'
    manifest_path = 'fixtures/datasets/evaluation/india_first_tasks_151_to_200_manifest.json'
    prov_path = 'fixtures/datasets/evaluation/india_first_tasks_151_to_200_provenance.json'
    quarantine_path = 'fixtures/datasets/evaluation/remaining_tasks_quarantine_report.json'
    summary_path = 'fixtures/datasets/evaluation/india_first_tasks_151_to_200_summary.csv'

    print("=== AUDITING TASKS 151-200 STAGED BATCH ===")
    
    # 1. Import JSON
    assert os.path.exists(import_path), f"Missing {import_path}"
    with open(import_path, 'r', encoding='utf-8') as f:
        tasks = json.load(f)
    print(f"1. Import package tasks count: {len(tasks)}")
    assert len(tasks) == 50, f"Expected 50 tasks, found {len(tasks)}"

    # Check task IDs
    task_ids = [t.get('id') for t in tasks]
    print(f"   Import Task ID range: {min(task_ids)} to {max(task_ids)}")
    assert task_ids == list(range(151, 201)), f"Task IDs do not match 151 to 200 sequentially: {task_ids[:5]}..."

    # Check annotations vs predictions
    has_annotations = any(len(t.get('annotations', [])) > 0 for t in tasks)
    print(f"   Tasks contain annotations (human ground truth): {has_annotations}")
    assert not has_annotations, "CRITICAL: Import package contains annotations! Only predictions should be present."

    # Check proposals & labels
    labels_found = set()
    total_predictions = 0
    total_results = 0
    pred_task_count = 0
    for t in tasks:
        preds = t.get('predictions', [])
        total_predictions += len(preds)
        if len(preds) > 0:
            pred_task_count += 1
        for p in preds:
            for r in p.get('result', []):
                total_results += 1
                val = r.get('value', {})
                if 'rectanglelabels' in val:
                    for l in val['rectanglelabels']:
                        labels_found.add(l)
    print(f"   Tasks with predictions: {pred_task_count} / {len(tasks)}")
    print(f"   Total predictions: {total_predictions}, Total prediction result items: {total_results}")
    print(f"   Labels used in proposals: {labels_found}")
    allowed_labels = {"vehicle", "license_plate"}
    assert labels_found.issubset(allowed_labels), f"Unexpected labels found: {labels_found - allowed_labels}"

    # 2. Manifest check
    assert os.path.exists(manifest_path), f"Missing {manifest_path}"
    with open(manifest_path, 'r', encoding='utf-8') as f:
        manifest = json.load(f)
    manifest_tasks = manifest.get('tasks', [])
    print(f"\n2. Manifest tasks count: {len(manifest_tasks)}")
    assert len(manifest_tasks) == 50, f"Expected 50 tasks in manifest, found {len(manifest_tasks)}"
    
    # Check resolution of image paths
    base_eval_dir = 'fixtures/datasets/evaluation'
    missing_files = []
    for mt in manifest_tasks:
        rel_path = mt.get('relative_file_path')
        full_path = os.path.normpath(os.path.join(base_eval_dir, rel_path))
        if not os.path.exists(full_path):
            missing_files.append((mt.get('task_id'), full_path))
    print(f"   Image files resolving on disk: {50 - len(missing_files)} / 50")
    if missing_files:
        print(f"   Missing files: {missing_files[:5]}")
    assert len(missing_files) == 0, "Some image paths in manifest do not exist on disk!"

    # Also check base64 data URI in import JSON
    b64_ok = all(t.get('data', {}).get('image', '').startswith('data:image/') for t in tasks)
    print(f"   All import tasks have valid base64 embedded data URI: {b64_ok}")
    assert b64_ok, "Some tasks do not have embedded base64 image data!"

    # 3. Provenance and licensing check
    assert os.path.exists(prov_path), f"Missing {prov_path}"
    with open(prov_path, 'r', encoding='utf-8') as f:
        provenance = json.load(f)
    prov_records = provenance.get('records', [])
    print(f"\n3. Provenance records count: {len(prov_records)}")
    assert len(prov_records) == 50, f"Expected 50 provenance records, found {len(prov_records)}"
    
    licensing_info = set()
    sources = set()
    for pr in prov_records:
        licensing_info.add(pr.get('license', 'UNKNOWN'))
        sources.add(pr.get('source_dataset', 'UNKNOWN'))
    print(f"   Source datasets: {sources}")
    print(f"   Licenses recorded: {licensing_info}")
    assert "UNKNOWN" not in licensing_info, "Missing license info in provenance records!"

    # 4. Quarantine check
    assert os.path.exists(quarantine_path), f"Missing {quarantine_path}"
    with open(quarantine_path, 'r', encoding='utf-8') as f:
        quarantine = json.load(f)
    quarantined = quarantine.get('quarantined_samples', [])
    print(f"\n4. Quarantined samples count: {len(quarantined)}")
    for q in quarantined:
        fname = q.get('file_name') or q.get('image_name') or q.get('filename')
        print(f"   - {fname}: {q.get('reason')}")

    # 5. Manifest totals check
    totals = manifest.get('totals', {})
    print(f"\n5. Manifest totals:")
    print(f"   Vehicles: {totals.get('total_vehicle_proposals')}")
    print(f"   Plates: {totals.get('total_plate_proposals')}")
    print(f"   OCR suggestions: {totals.get('total_ocr_suggestions')}")
    print(f"   Tasks with proposals: {totals.get('tasks_with_proposals')}")
    print(f"   Tasks without proposals (quarantined/manual-only): {totals.get('tasks_without_proposals')}")

    print("\n>>> ALL STEP 1 AUDIT CHECKS PASSED SUCCESSFULLY! <<<")

if __name__ == '__main__':
    audit()
