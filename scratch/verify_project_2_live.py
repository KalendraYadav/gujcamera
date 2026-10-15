import os
import sys

sys.path.insert(0, '/label-studio/label_studio')
import django
django.setup()

from projects.models import Project
from tasks.models import Task, Annotation, Prediction
from tasks.serializers import TaskSerializer, AnnotationSerializer
from label_studio.core.label_config import validate_label_config, parse_config

def verify_live_project2():
    print("=== LIVE PROJECT 2 VERIFICATION ===")
    p2 = Project.objects.get(id=2)
    print(f"Project Title: {p2.title}")
    
    # 1. Validate label config
    validate_label_config(p2.label_config)
    print("Label config successfully passed validate_label_config!")
    parsed = parse_config(p2.label_config)
    print("Parsed controls:", list(parsed.keys()))
    
    # Ensure vehicle_category is properly configured
    vc = parsed.get("vehicle_category")
    assert vc is not None, "vehicle_category control missing!"
    assert vc.get("type") == "Choices"
    assert vc.get("conditionals") == {'type': 'label', 'name': 'vehicle'}
    assert len(vc.get("labels", [])) == 13
    print(f"vehicle_category correctly configured with 13 labels and conditional binding: {vc.get('conditionals')}")

    # 2. Check counts
    tasks = Task.objects.filter(project_id=2).order_by('id')
    total_tasks = tasks.count()
    print(f"Total tasks: {total_tasks} (Expected: 300)")
    assert total_tasks == 300, f"Task count mismatch: {total_tasks}"

    total_anns = Annotation.objects.filter(project_id=2).count()
    print(f"Total annotations: {total_anns} (Expected: 198)")
    assert total_anns == 198, f"Annotation count mismatch: {total_anns}"

    total_preds = Prediction.objects.filter(project_id=2).count()
    print(f"Total predictions: {total_preds} (Expected: 290)")
    assert total_preds == 290, f"Prediction count mismatch: {total_preds}"

    # 3. Test serialization across both human-annotated (1-200) and AI-assisted (201-300) ranges
    sample_task_ids = [1, 2, 17, 50, 100, 150, 198, 200, 201, 205, 250, 299, 300]
    print(f"\nVerifying serialization for sample tasks: {sample_task_ids}")
    for tid in sample_task_ids:
        t = tasks.get(id=tid)
        s = TaskSerializer(t)
        data = s.data
        anns = t.annotations.all()
        for a in anns:
            aserial = AnnotationSerializer(a)
            adata = aserial.data
            assert adata is not None
        preds = t.predictions.all()
        print(f"  Task {tid} (sample_id={t.data.get('sample_id')}): OK (anns={anns.count()}, preds={preds.count()})")

    print("\nALL TASKS TESTED SERIALIZE 100% CLEANLY WITHOUT EXCEPTIONS!")

if __name__ == "__main__":
    verify_live_project2()
