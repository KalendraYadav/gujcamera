with open('/label-studio/web/dist/apps/labelstudio/358.js', 'r', encoding='utf-8', errors='ignore') as f:
    text = f.read()

idx = text.find('whenlabelvalue')
while idx != -1:
    print("=== whenlabelvalue occurrence ===")
    print(text[max(0, idx-100):min(len(text), idx+200)])
    idx = text.find('whenlabelvalue', idx+1)
