with open('/label-studio/web/dist/apps/labelstudio/358.js', 'r', encoding='utf-8', errors='ignore') as f:
    text = f.read()

# Match 12, 13, 14 area
idx = text.find('get perRegionArea()')
print("=== perRegionArea & perRegionVisible logic ===")
print(text[idx-50:idx+600])

# Match 31 area
idx2 = text.find('className:(0,Pn.cn)("choices").mod({hidden:!e.isVisible||!e.perRegionVisible()')
print("\n=== Choices Component Rendering ===")
print(text[idx2-50:idx2+400])
