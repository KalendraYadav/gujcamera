"""
Test atomic non-destructive backfill using Django ORM inside container.
"""
import sys
sys.path.insert(0, '/label-studio/label_studio')
import django
django.setup()
from django.db import transaction
from tasks.models import Task, Annotation
import json

# Check task 301
t = Task.objects.get(id=301)
ann = t.annotations.first()
print(f"Task 301 Annotation ID={ann.id}, result items before: {len(ann.result)}")

# Simulate non-destructive metadata addition
with transaction.atomic():
    orig_res = list(ann.result)
    # Check if category already exists
    if not any(r.get("from_name") == "vehicle_category" for r in orig_res):
        orig_res.append({
            "id": "v_manual_1",
            "type": "choices",
            "from_name": "vehicle_category",
            "to_name": "image",
            "value": {"choices": ["truck"]}
        })
    ann.result = orig_res
    ann.save(update_fields=["result", "updated_at"])

# Reload from DB
ann.refresh_from_db()
print(f"Task 301 Annotation updated successfully! Result items after: {len(ann.result)}")
for r in ann.result:
    print(" ", r.get("type"), r.get("from_name"), r.get("id"), r.get("value"))
