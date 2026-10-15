with open('/label-studio/web/dist/apps/labelstudio/358.js', 'r', encoding='utf-8', errors='ignore') as f:
    text = f.read()

idx = text.find('REGION_LIST')
while idx != -1:
    print("=== REGION_LIST occurrence ===")
    print(text[max(0, idx-100):min(len(text), idx+200)])
    idx = text.find('REGION_LIST', idx+1)
