# QA DS-AR-007 A2 probe: independent fingerprint recompute vs registry_refresh_fingerprint_after.json (read-only)
import hashlib, json, sqlite3

BASE = "data/registry_refresh_fingerprint_after.json"
DB = "file:data/fusiontrader.db?mode=ro"

with open(BASE, encoding="utf-8") as f:
    ref = json.load(f)

con = sqlite3.connect(DB, uri=True)
con.execute("PRAGMA query_only=ON")
cur = con.cursor()

tables = [r[0] for r in cur.execute(
    "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]

ref_names = set(ref.keys())
db_names = set(tables)
print(f"db_user_tables={len(tables)} ref_tables={len(ref_names)}")
print(f"only_in_db={sorted(db_names - ref_names)} only_in_ref={sorted(ref_names - db_names)}")

match, differ = [], []
for t in sorted(db_names & ref_names):
    h = hashlib.md5()
    nrows = 0
    for row in cur.execute(f'SELECT * FROM "{t}"'):
        h.update(repr(row).encode("utf-8", errors="replace"))
        h.update(b"\n")
        nrows += 1
    md5now = h.hexdigest()
    rmd5 = ref[t]["md5"].lower()
    rrows = ref[t]["rows"]
    if rmd5 == md5now and rrows == nrows:
        match.append(t)
    else:
        differ.append((t, nrows, md5now, rrows, rmd5))

print(f"match={len(match)} differ={len(differ)}")
for t, n, m, rn, rm in differ:
    print(f"DIFFER {t}: rows_now={n} md5_now={m} | rows_ref={rn} md5_ref={rm}")
con.close()
