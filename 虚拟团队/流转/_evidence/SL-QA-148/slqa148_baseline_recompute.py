import sqlite3, hashlib, json

DB = "/home/super/workbuddy/fusion-trade/data/fusiontrader.db"
con = sqlite3.connect(f"file:{DB}?mode=ro&immutable=1", uri=True)
con.execute("PRAGMA query_only=ON")

def table_fp(con, table):
    cols = [r[1] for r in con.execute(f"PRAGMA table_info({table})")]
    expr = " || '|' || ".join(f"coalesce(cast({c} as text),'')" for c in cols)
    rows, shape, head = con.execute(
        f"SELECT count(*), coalesce(sum(length({expr})),0), coalesce(max({expr}),'') FROM {table}"
    ).fetchone()
    return {"rows": rows, "cols": len(cols), "shape": shape,
            "sample_md5": hashlib.md5(head.encode()).hexdigest()}

out = {}
for t in ("stock_lhb_seat", "stock_lhb_seat_alias", "stock_lhb_detail"):
    out[t] = table_fp(con, t)

print(json.dumps(out, ensure_ascii=False, indent=2))

# Compare with baseline_live_tables.json claimed values
baseline = json.load(open("/home/super/workbuddy/fusion-trade/虚拟团队/流转/_queue/outbox/SL-DE-145.10/evidence/baseline_live_tables.json"))
print("=== MATCH CHECK vs baseline_live_tables.json ===")
for t in baseline:
    same = all(baseline[t][k] == out[t][k] for k in ("rows","cols","shape","sample_md5"))
    print(f"{t}: {'MATCH' if same else 'DIFF'}")
    if not same:
        for k in ("rows","cols","shape","sample_md5"):
            if baseline[t][k] != out[t][k]:
                print(f"   {k}: baseline={baseline[t][k]}  now={out[t][k]}")
