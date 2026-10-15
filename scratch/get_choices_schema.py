import json
import re

with open('/label-studio/web/dist/apps/labelstudio/main.js', 'r', encoding='utf-8', errors='ignore') as f:
    text = f.read()

# Look for tag definition of Choices: "Choices":{"name":"Choices",...
idx = text.find('"Choices":{"name":"Choices"')
if idx != -1:
    snippet = text[idx:idx+5000]
    print(snippet)

