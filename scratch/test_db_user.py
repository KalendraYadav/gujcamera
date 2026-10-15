import sqlite3

conn = sqlite3.connect('/label-studio/data/label_studio.sqlite3')
c = conn.cursor()
tables = [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE '%user%'").fetchall()]
print("User tables:", tables)
for t in tables:
    rows = c.execute(f"SELECT * FROM {t}").fetchall()
    print(t, len(rows), "rows")
    if rows:
        print(" ", rows[0])
