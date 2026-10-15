import sys
sys.path.insert(0, '/label-studio/label_studio')
import django
django.setup()

from projects.models import Project
from data_export.models import DataExport
from data_export.serializers import ExportDataSerializer

p = Project.objects.get(id=2)
print("Project:", p.title)

# Check tasks with annotations
tasks_qs = p.tasks.filter(annotations__isnull=False).distinct().prefetch_related('annotations', 'predictions')
print(f"Tasks with annotations count: {tasks_qs.count()}")

# Test serializing one task
sample_task = tasks_qs.first()
serializer = ExportDataSerializer(sample_task)
data = serializer.data
print("Serialized sample task id:", data.get("id"))
print("Data keys:", list(data.get("data", {}).keys()))
print("Annotations count:", len(data.get("annotations", [])))
print("Predictions count:", len(data.get("predictions", [])))
