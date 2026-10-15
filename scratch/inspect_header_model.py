import re

text = open('/label-studio/web/dist/apps/labelstudio/358.js', errors='ignore').read()
matches = list(re.finditer(r'HeaderModel', text))
print('HeaderModel matches:', len(matches))
for m in matches:
    print('-'*50)
    print(text[max(0, m.start()-100):min(len(text), m.end()+250)])
