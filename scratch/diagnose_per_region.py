import re
import os

with open('/label-studio/web/dist/apps/labelstudio/main.js', 'r', encoding='utf-8', errors='ignore') as f:
    text = f.read()

# Search for ChoicesModel or perRegion in MST (mobx-state-tree) models
print("Searching for perRegion in JS:")
for m in re.finditer(r'perRegion', text):
    snippet = text[max(0, m.start()-100):min(len(text), m.end()+100)]
    print("-" * 50)
    print(snippet)
