# -*- coding: utf-8 -*-
"""退回补充-DS-DE-039 V3/V4/V5 自检（只读，不写任何库与文档）。"""
import re
import sqlite3
import difflib
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DICT = ROOT / "虚拟团队" / "数据字典.md"
DELIV = ROOT / "虚拟团队" / "流转" / "交付-DS-DE-039-数据字典剩余字段落库-数据工程.md"
BEFORE = ROOT / "data" / "de039" / "交付-DS-DE-039-_before_T3T4.md"
DB = ROOT / "data" / "fusiontrader.db"

print("=== V3 · §六 文档列 vs PRAGMA 逐表比对 ===")
lines = DICT.read_text(encoding="utf-8").splitlines()
in_table = False
doc = {}
for l in lines:
    if l.startswith("## 六"):
        in_table = True
        continue
    if in_table and l.startswith("## "):
        break
    if in_table and l.strip().startswith("|") and "`" in l:
        if "实测列" in l or l.strip().startswith("|---"):
            continue
        # 去掉行尾注记（括号说明），只取列清单
        m = re.match(r"^\|\s*`([a-z_]+)`\s*\|\s*(.+?)\s*\|", l)
        if not m:
            continue
        t = m.group(1)
        body = m.group(2)
        # 说明性注记用全角（包裹，剔除
        body = re.sub(r"（[^）]*）\s*$", "", body).strip()
        cols = [c.strip().strip("`") for c in body.split(",") if c.strip()]
        doc[t] = cols

con = sqlite3.connect(f"file:{DB.as_posix()}?mode=ro", uri=True)
con.execute("PRAGMA query_only=1")
allok = True
for t, dc in doc.items():
    pr = [r[1] for r in con.execute(f"PRAGMA table_info({t})")]
    ok = dc == pr
    allok = allok and ok
    tag = "OK" if ok else "MISMATCH"
    print(f"  {t}: doc={len(dc)} PRAGMA={len(pr)} {tag}")
    if not ok:
        print("    doc   :", dc)
        print("    pragma:", pr)
con.close()
print("V3 全一致:", allok, f"(共比对 {len(doc)} 表)")

print()
print("=== V4 · 交付件只增不删 ===")
old = BEFORE.read_text(encoding="utf-8").splitlines()
new = DELIV.read_text(encoding="utf-8").splitlines()
diff = list(difflib.unified_diff(old, new, lineterm="", n=0))
dels = [d for d in diff if d.startswith("-") and not d.startswith("---")]
adds = [d for d in diff if d.startswith("+") and not d.startswith("+++")]
print(f"  新增行数: {len(adds)}  删除行数: {len(dels)}")
for d in dels:
    print("  DELETE:", d[:120])
# 三处注记 + 补记四要素
txt = "\n".join(new)
checks = {
    "trade_log 注记": "实测为 25→26；原写 26→27" in txt,
    "quality_ledger 注记": "实测为 7→8；原写 6→7" in txt,
    "factor_validation_results 注记": "实测为 25→26；原写 24→25" in txt,
    "step5 注记(changed=8)": "changed`=8 张" in txt or "changed=8 张" in txt,
    "补记·错在哪": "错在哪" in txt,
    "补记·为什么错": "为什么错" in txt,
    "补记·谁的责任": "谁的责任" in txt,
    "补记·当前真实状态": "当前真实状态" in txt,
}
for k, v in checks.items():
    print(f"  {k}: {'OK' if v else 'MISSING'}")
v4_ok = (len(dels) == 0) and all(checks.values())
print("V4 通过:", v4_ok)

print()
print("=== V5 · 边界 ===")
h = hashlib.md5()
with open(DB, "rb") as f:
    for chunk in iter(lambda: f.read(1 << 22), b""):
        h.update(chunk)
cur = h.hexdigest()
anchor = json.loads((ROOT / "data" / "fingerprint_after_de040.json").read_text(encoding="utf-8"))
print(f"  生产库 md5: {cur[:8]}…{cur[-4:]}  锚点(DE-040): {anchor['md5'][:8]}…{anchor['md5'][-4:]}  一致: {cur == anchor['md5']}")
# 备份与历史文件仍在
keep = [
    "data/de039/snapshot_de039.json",
    "data/de039/fingerprint_before_de039.json",
    "data/de039/fingerprint_after_de039.json",
    "data/de039/fingerprint_diff_de039.json",
    "data/de039/replica_fingerprint_de039.json",
    "data/backup_de039",
    "data/de039/数据字典.md.bak",
    "data/backup_de039/数据字典.md",
]
for p in keep:
    fp = ROOT / p
    print(f"  保留 {p}: {'存在' if fp.exists() else 'MISSING!'}")
q7 = list((ROOT / "虚拟团队" / "流转").glob("*Q7*"))
q7_new = [f for f in q7 if "复核报告-阶段1-复权验证Q7-测试质量" in f.name]
print(f"  Q7 报告未被重开: {len(q7_new)} 份既有文件（未新增）")
