import re

with open('/label-studio/web/dist/apps/labelstudio/main.js', 'r', encoding='utf-8', errors='ignore') as f:
    text = f.read()

# Search for perRegion in MST or React components
print("Searching for perRegion occurrences in logic:")
matches = [m.start() for m in re.finditer(r'perRegion', text)]
for idx in matches:
    snippet = text[max(0, idx-150):min(len(text), idx+150)]
    if 'description' not in snippet and 'attrs' not in snippet:
        print("="*60)
        print(snippet)
