import sqlite3
import json
import re

conn = sqlite3.connect('/label-studio/data/label_studio.sqlite3')
c = conn.cursor()

rows = c.execute('SELECT id, task_id, result FROM task_completion WHERE project_id = 2 ORDER BY task_id').fetchall()

# Regex for standard Indian plate format
INDIAN_PLATE_PATTERN = re.compile(r"^[A-Z]{2}[0-9]{1,2}[A-Z]{0,3}[0-9]{4}$")

readable_count = 0
partial_count = 0
unreadable_count = 0
not_detected_count = 0

for aid, tid, res_str in rows:
    if tid > 200:
        continue
    res = json.loads(res_str) if res_str else []
    plts = [it for it in res if it.get("type") == "rectanglelabels" and "license_plate" in it.get("value", {}).get("rectanglelabels", [])]
    texts = [it for it in res if it.get("from_name") == "plate_transcription"]
    
    if len(plts) == 0:
        not_detected_count += 1
    else:
        text_val = ""
        if texts:
            t_list = texts[0].get("value", {}).get("text", [])
            if t_list:
                text_val = t_list[0].strip().replace(" ", "").upper()
        
        if text_val and INDIAN_PLATE_PATTERN.match(text_val):
            readable_count += 1
        elif text_val and len(text_val) >= 4:
            partial_count += 1
        else:
            unreadable_count += 1

print(f"Tasks 1-200 Plate Readability breakdown:")
print(f"  not_detected     : {not_detected_count}")
print(f"  readable (valid) : {readable_count}")
print(f"  partially_readable: {partial_count}")
print(f"  unreadable       : {unreadable_count}")
print(f"  Total tasks      : {not_detected_count + readable_count + partial_count + unreadable_count}")
