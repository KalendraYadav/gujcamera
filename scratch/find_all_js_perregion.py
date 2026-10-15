import os

matches = []
for root, dirs, files in os.walk('/'):
    # skip proc, sys, dev
    if root.startswith('/proc') or root.startswith('/sys') or root.startswith('/dev'):
        continue
    for f in files:
        if f.endswith('.js'):
            p = os.path.join(root, f)
            try:
                content = open(p, 'r', encoding='utf-8', errors='ignore').read()
                if 'perRegion' in content or 'perregion' in content:
                    count = content.count('perRegion')
                    matches.append((p, count))
            except Exception:
                pass

print(f"Found {len(matches)} JS files with perRegion:")
for p, c in sorted(matches, key=lambda x: -x[1])[:20]:
    print(f"  {c:4d} matches: {p}")
