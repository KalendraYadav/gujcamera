import re

with open('/label-studio/web/dist/apps/labelstudio/358.js', 'r', encoding='utf-8', errors='ignore') as f:
    text = f.read()

print("File size of 358.js:", len(text))

matches = list(re.finditer(r'perRegion', text))
print("Total matches in 358.js:", len(matches))

for i, m in enumerate(matches):
    start = max(0, m.start() - 120)
    end = min(len(text), m.end() + 120)
    snippet = text[start:end]
    print(f"\n--- Match {i+1} ---")
    print(snippet)
