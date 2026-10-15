with open('/label-studio/web/dist/apps/labelstudio/358.js', 'r', encoding='utf-8', errors='ignore') as f:
    text = f.read()

idx = text.find('children:"select"===e.layout')
print("=== Component around rh ===")
print(text[idx-400:idx+200])
