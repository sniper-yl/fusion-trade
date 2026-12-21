#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SL-DEV-036 · 通道 A 步骤④ 升格登记（171@h5 registry 写一行）。

依据：
  - SL-AR-034 方案甲（#5025 结案，AR-091/AR-092）：IS gate1 六门为准，不设 OOS 单因子硬闸
  - SL-AR-009 裁决③：171 绑定 h5 通道升 active；裁决⑤注记：holding_period 落库实现
  - SL-DE-127 §八.3：registry 留 0 行，"升 active 时写入 registry 行（含 holding_period）
    归 SL-DEV-035/036 步骤④升格登记"
  - 派单-SL-DEV-036 §三①：④ 升格登记 = "registry 写 171 active + holding_period: h5"
  - ③ 配额核对 PASS（AR-093）

写入内容：custom_factor_registry 一行
  name='gtja191_171'  expr=<gtja191_source_map.json 公式>  ts=<写库时刻>  holding_period='h5'

六步留痕：
  1. 写前指纹（--fp-before，全库逐表 md5）
  2. 写前快照（--backup，走统一助手 scripts/db_snapshot.py，keep=2 轮转 + quick_check）
  3. 写库（--apply，单行 INSERT；幂等：行已存在则跳过）
  4. 写后指纹（--fp-after）
  5. 指纹 diff（--diff，仅 custom_factor_registry 变化、unexpected=[]）
  6. 自证（--verify，只读复跑）

红线：只写 custom_factor_registry 一行；不动 factor_validation_results；不触 OOS 封存；
      不改 LOCKED_CONFIG；不放宽门槛；不判 gate/admission（③ 已 PASS、⑤ R11 归 QA）。
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "fusiontrader.db"
EV = ROOT / "data" / "sldev036"
SRC_MAP = ROOT / "src" / "factors" / "gtja191_source_map.json"

FACTOR = "gtja191_171"
HOLDING_PERIOD = "h5"


def _formula() -> str:
    """公式取自 gtja191_source_map.json（admitted 证据链同源，不另写一份）。"""
    d = json.loads(SRC_MAP.read_text(encoding="utf-8"))
    return d[FACTOR]["formula"]


def _ts_now() -> str:
    import datetime as dt
    return dt.datetime.now().strftime("%Y-%m-%dT%H:%M:%S")


def fingerprint(db_path: Path = DB) -> dict:
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    tables = [r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' "
        "AND name NOT LIKE 'sqlite_%' ORDER BY name").fetchall()]
    out = {}
    for t in tables:
        h = hashlib.md5()
        n = 0
        for row in conn.execute(f'SELECT * FROM "{t}"'):
            h.update(repr(row).encode("utf-8", errors="replace"))
            h.update(b"\n")
            n += 1
        out[t] = {"rows": n, "md5": h.hexdigest()}
    conn.close()
    return out


def backup() -> Path:
    """写前快照走统一助手 scripts/db_snapshot.py（硬规矩 3）。"""
    sys.path.insert(0, str(ROOT / "scripts"))
    import db_snapshot
    return db_snapshot.snapshot(DB, EV, prefix="backup_sldev036", keep=2)


def apply_row() -> None:
    expr = _formula()
    ts = _ts_now()
    conn = sqlite3.connect(str(DB))
    cur = conn.cursor()
    exists = cur.execute(
        "SELECT name, holding_period, ts FROM custom_factor_registry WHERE name=?",
        (FACTOR,)).fetchone()
    if exists:
        print(f"[apply] {FACTOR} 已存在 {exists} — 幂等跳过")
        conn.close()
        return
    cur.execute(
        "INSERT INTO custom_factor_registry (name, expr, ts, holding_period) "
        "VALUES (?,?,?,?)", (FACTOR, expr, ts, HOLDING_PERIOD))
    conn.commit()
    print(f"[apply] INSERT custom_factor_registry name={FACTOR} holding_period={HOLDING_PERIOD} ts={ts}")
    print(f"[apply] expr={expr}")
    conn.close()


def diff(before: dict, after: dict) -> dict:
    only = [t for t in after if before.get(t) != after[t]]
    unexpected = [t for t in only if t != "custom_factor_registry"]
    return {"changed_tables": only, "unexpected": unexpected,
            "target_changed": sorted(set(only) & {"custom_factor_registry"})}


def verify() -> None:
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    conn.execute("PRAGMA query_only=ON")
    cur = conn.cursor()
    cols = [r[1] for r in cur.execute("PRAGMA table_info(custom_factor_registry)")]
    print("[verify] custom_factor_registry 列:", cols)
    print("[verify] registry 行数:", cur.execute("SELECT COUNT(*) FROM custom_factor_registry").fetchone()[0])
    for r in cur.execute("SELECT name, substr(expr,1,60), ts, holding_period FROM custom_factor_registry"):
        print("  ", r)
    print("[verify] fv 总行数:", cur.execute("SELECT COUNT(*) FROM factor_validation_results").fetchone()[0])
    for r in cur.execute(
            "SELECT id, ts, factor, icir, passed, holding_period, is_latest "
            "FROM factor_validation_results WHERE factor=? AND holding_period=? AND passed=1",
            (FACTOR, HOLDING_PERIOD)):
        print("  fv171:", r)
    conn.close()


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "verify"
    EV.mkdir(parents=True, exist_ok=True)
    if cmd == "--fp-before":
        fp = fingerprint()
        (EV / "fp_before.json").write_text(json.dumps(fp, indent=1, sort_keys=True))
        print("[fp-before] tables:", len(fp), "| target:",
              {t: fp.get(t) for t in ("custom_factor_registry", "factor_validation_results")})
    elif cmd == "--backup":
        p = backup()
        print("[backup]", p, p.stat().st_size, "bytes")
    elif cmd == "--apply":
        apply_row()
    elif cmd == "--fp-after":
        fp = fingerprint()
        (EV / "fp_after.json").write_text(json.dumps(fp, indent=1, sort_keys=True))
        print("[fp-after] tables:", len(fp), "| target:",
              {t: fp.get(t) for t in ("custom_factor_registry", "factor_validation_results")})
    elif cmd == "--diff":
        b = json.loads((EV / "fp_before.json").read_text())
        a = json.loads((EV / "fp_after.json").read_text())
        d = diff(b, a)
        (EV / "fp_diff.json").write_text(json.dumps(d, indent=1))
        print(json.dumps(d, indent=1))
    elif cmd == "--verify":
        verify()
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
