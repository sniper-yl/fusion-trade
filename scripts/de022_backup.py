# -*- coding: utf-8 -*-
"""DS-DE-022 写库安全 §4.1/§4.2：在线一致性备份 + 副本验证库。

用 sqlite3.Connection.backup() 生成一致性快照（避免 WAL 未落盘导致备份不一致）。
产出：
  data/backup_de022/fusiontrader_before_de022_<ts>.db
  data/backup_de022/BACKUP_PATH.txt
  data/backup_de022/verify_copy.db
  data/backup_de022/backup_check.json
"""
import datetime
import hashlib
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "data" / "fusiontrader.db"
BK = ROOT / "data" / "backup_de022"
BK.mkdir(parents=True, exist_ok=True)
TS = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
DEST = BK / f"fusiontrader_before_de022_{TS}.db"
VERIFY = BK / "verify_copy.db"


def snapshot(src, dst):
    s = sqlite3.connect(f"file:{src.as_posix()}?mode=ro", uri=True)
    d = sqlite3.connect(str(dst))
    with d:
        s.backup(d)
    s.close()
    d.close()


def describe(p):
    c = sqlite3.connect(f"file:{p.as_posix()}?mode=ro", uri=True)
    check = c.execute("PRAGMA quick_check").fetchone()[0]
    tables = c.execute(
        "SELECT name FROM sqlite_master WHERE type='table' "
        "AND name NOT LIKE 'sqlite_%' ORDER BY name").fetchall()
    n_st = c.execute("SELECT COUNT(*) FROM stock_st_period").fetchone()[0]
    c.close()
    return {"path": str(p), "bytes": p.stat().st_size, "quick_check": check,
            "tables": len(tables), "stock_st_period_rows": n_st}


print(f"[1/3] backup {SRC.name} -> {DEST.name}", flush=True)
snapshot(SRC, DEST)
print(f"[2/3] verify copy -> {VERIFY.name}", flush=True)
snapshot(SRC, VERIFY)

(BK / "BACKUP_PATH.txt").write_text(str(DEST) + "\n", encoding="utf-8")

info = {
    "at": datetime.datetime.now().isoformat(timespec="seconds"),
    "method": "sqlite3.Connection.backup() online consistent snapshot",
    "source": describe(SRC), "backup": describe(DEST), "verify_copy": describe(VERIFY),
}
(BK / "backup_check.json").write_text(
    json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
print("[3/3] " + json.dumps(info, ensure_ascii=False, indent=2), flush=True)

ok = (info["source"]["quick_check"] == "ok"
      and info["backup"]["quick_check"] == "ok"
      and info["verify_copy"]["quick_check"] == "ok"
      and info["source"]["stock_st_period_rows"] == info["backup"]["stock_st_period_rows"]
      == info["verify_copy"]["stock_st_period_rows"]
      and info["source"]["bytes"] == info["backup"]["bytes"])
print("BACKUP_VERDICT:", "PASS" if ok else "FAIL", flush=True)
sys.exit(0 if ok else 1)
