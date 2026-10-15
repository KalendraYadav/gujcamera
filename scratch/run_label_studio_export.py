import sys
sys.path.insert(0, '/label-studio/label_studio')
import os
import django
django.setup()

import json
from datetime import datetime, timezone
from projects.models import Project
from data_export.serializers import ExportDataSerializer

p = Project.objects.get(id=2)
tasks_all = p.tasks.all().order_by('id').prefetch_related('annotations', 'predictions')

raw_export = []
clean_export = []
manifest_rows = []

completed_count = 0
uncompleted_count = 0
total_veh_boxes = 0
total_plt_boxes = 0

for task in tasks_all:
    s_data = ExportDataSerializer(task).data
    has_annotations = len(s_data.get('annotations', [])) > 0
    img_fname = s_data.get('data', {}).get('image_filename', '')
    sample_id = s_data.get('data', {}).get('sample_id', f"TASK-{task.id}")
    
    veh_cnt = 0
    plt_cnt = 0
    if has_annotations:
        completed_count += 1
        for ann in s_data.get('annotations', []):
            for res in ann.get('result', []):
                if res.get('type') == 'rectanglelabels':
                    lbls = res.get('value', {}).get('rectanglelabels', [])
                    if 'vehicle' in lbls: veh_cnt += 1
                    if 'license_plate' in lbls: plt_cnt += 1
        total_veh_boxes += veh_cnt
        total_plt_boxes += plt_cnt
        
        # Prepare clean task
        c_task = dict(s_data)
        c_task['data'] = dict(s_data['data'])
        if 'image' in c_task['data'] and c_task['data']['image'].startswith('data:'):
            c_task['data']['image'] = f"images/{img_fname}"
        clean_export.append(c_task)
    else:
        uncompleted_count += 1

    raw_export.append(s_data)
    manifest_rows.append({
        'task_id': task.id,
        'image_filename': img_fname,
        'sample_id': sample_id,
        'is_completed': has_annotations,
        'vehicle_boxes': veh_cnt,
        'plate_boxes': plt_cnt,
    })

print(f"Export summary:")
print(f"  Total tasks processed: {len(raw_export)}")
print(f"  Human annotated tasks: {completed_count}")
print(f"  Unannotated tasks: {uncompleted_count}")
print(f"  Total Vehicle boxes: {total_veh_boxes}")
print(f"  Total License Plate boxes: {total_plt_boxes}")

# Output files inside container mapped or printed
out_dir = '/label-studio/data/export_phase_2c_b'
os.makedirs(out_dir, exist_ok=True)

with open(os.path.join(out_dir, 'label_studio_export_phase_2c_b_raw.json'), 'w', encoding='utf-8') as f:
    json.dump(raw_export, f)

with open(os.path.join(out_dir, 'label_studio_export_phase_2c_b_clean.json'), 'w', encoding='utf-8') as f:
    json.dump(clean_export, f, indent=2)

with open(os.path.join(out_dir, 'manifest_rows.json'), 'w', encoding='utf-8') as f:
    json.dump(manifest_rows, f, indent=2)

print("Export successfully written to container temp dir:", out_dir)
