import re

with open('/label-studio/web/dist/apps/labelstudio/main.js', 'r', encoding='utf-8', errors='ignore') as f:
    text = f.read()

# Let's search for whenTagName, whenLabelValue, visibleWhen, perRegion
print("=== whenTagName occurrences ===")
for m in re.finditer(r'whenTagName', text):
    snippet = text[max(0, m.start()-100):min(len(text), m.end()+100)]
    print("-" * 40)
    print(snippet)

print("\n=== visibleWhen occurrences ===")
for m in re.finditer(r'visibleWhen', text):
    snippet = text[max(0, m.start()-100):min(len(text), m.end()+100)]
    print("-" * 40)
    print(snippet)

print("\n=== perRegion model logic ===")
# Look for perRegion being checked in code (not just schema docs)
for m in re.finditer(r'\.perRegion\b', text):
    snippet = text[max(0, m.start()-100):min(len(text), m.end()+100)]
    print("-" * 40)
    print(snippet)
