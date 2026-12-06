#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-047 · quality_ledger 补登 sh.600006 一行（DS-DE-008 六步，写生产库）。

依据（全部有据，不伪造）：
  Q7 复核报告《复核报告-阶段1-复权验证Q7-测试质量.md》§2.6 / §六-4 ——
  sh.600006 2025-07-17 有 0.05 元分红事件；该票属 18 票 AD-016 旧基准保留、
  回填未计入该事件 -> 库内因子至今漏算；quality_ledger 无登记行（漏登缺陷）。
架构授权：口径补丁-DS-AR-015 §四 L769「授权数据工程向 quality_ledger 补登 sh.600006 一行，
  字段与既有行同构」。

字段（与既有 580 行 adjfactor_backfill 行同构）：
  code=sh.600006, trade_date=2025-07-17, issue_type=adjfactor_backfill,
  detail=COMPUTABILITY:dividend_event_missed_in_backfill@2025-07-17,
  resolved=0, level_tag=advice

六步：备份 -> 副本验证 -> 主库写入 -> 前后指纹 -> 差异核对 -> 新锚点。
边界：只碰 quality_ledger 一表一行；不重开 Q7 复核；不判 gate。

用法：python scripts/de047_load.py --stage backup|replica|main|anchor
"""
import argparse
import datetime
import hashlib
import json
import os
import shutil
import sqlite3
import sys
from pathlib import Path

import db_snapshot  # DS-DE-277：写库前快照统一助手

ROOT = Path(__file__).resolve().parent.parent
PROD_DB = ROOT / "data" / "fusiontrader.db"
BACKUP = ROOT / "data" / "backup_de047"
EVID = ROOT / "data" / "de047"
TARGET = "quality_ledger"
NEW_ROW = {
    "code": "sh.600006",
    "trade_date": "2025-07-17",
    "issue_type": "adjfactor_backfill",
    "detail": "COMPUTABILITY:dividend_event_missed_in_backfill@2025-07-17",
    "resolved": 0,
    "level_tag": "advice",
}


def _build_insert(con):
    """按 PRAGMA 实测列构造 INSERT。补齐 NOT NULL 无默认的 ts（=当前时间戳，登记时点）。

    返回 (sql, vals)。id 为 INTEGER PRIMARY KEY 自动分配，不显式插。
    """
    cols = [r[1] for r in con.execute("PRAGMA table_info(%s)" % TARGET)]
    notnull = {r[1]: r[3] for r in con.execute("PRAGMA table_info(%s)" % TARGET)}
    row = dict(NEW_ROW)
    # ts：既有行是登记时点 ISO 时间戳；本补登以执行时点为 ts（NOT NULL 无默认，必须给）
    if "ts" in cols and row.get("ts") is None:
        row["ts"] = datetime.datetime.now().isoformat(timespec="seconds")
    ins_cols = [c for c in cols if c != "id"]
    vals = [row.get(c) for c in ins_cols]
    sql = "INSERT INTO %s (%s) VALUES (%s)" % (
        TARGET, ",".join(ins_cols), ",".join("?" for _ in ins_cols))
    return sql, vals


def _now():
    return datetime.datetime.now().isoformat(timespec="seconds")


def _log(m):
    print("[%s] %s" % (_now(), m), flush=True)


def _table_md5(db, table):
    con = sqlite3.connect("file:%s?mode=ro" % Path(db).as_posix(), uri=True)
    con.execute("PRAGMA query_only=1")
    h = hashlib.md5()
    n = 0
    cur = con.execute("SELECT * FROM %s" % table)
    while True:
        rows = cur.fetchmany(50000)
        if not rows:
            break
        for r in rows:
            h.update(("\x1f".join("" if v is None else str(v) for v in r) + "\x1e")
                     .encode("utf-8", "replace"))
            n += 1
    con.close()
    return {"rows": n, "md5": h.hexdigest()}


def _rowcounts(db):
    con = sqlite3.connect("file:%s?mode=ro" % Path(db).as_posix(), uri=True)
    con.execute("PRAGMA query_only=1")
    tabs = sorted(r[0] for r in con.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"))
    out = {}
    for t in tabs:
        out[t] = con.execute("SELECT COUNT(*) FROM %s" % t).fetchone()[0]
    con.close()
    out["_target_md5"] = _table_md5(db, TARGET)["md5"]
    return out


def stage_backup():
    BACKUP.mkdir(parents=True, exist_ok=True)
    EVID.mkdir(parents=True, exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    dst = db_snapshot.snapshot(PROD_DB, BACKUP, "fusiontrader_before_de047", keep=2)
    _log("备份 %s -> %s" % (PROD_DB.name, dst.name))
    (BACKUP / "BACKUP_PATH.txt").write_text(str(dst), encoding="utf-8")
    _log("备份大小 %.2f GB" % (dst.stat().st_size / 1024 ** 3))


def stage_replica():
    src = Path((BACKUP / "BACKUP_PATH.txt").read_text(encoding="utf-8").strip())
    rep = BACKUP / "replica_verify_de047.db"
    _log("副本验证：%s -> %s" % (src.name, rep.name))
    db_snapshot.replica(src, rep)
    con = sqlite3.connect(str(rep))
    con.execute("PRAGMA busy_timeout=30000")
    before = con.execute("SELECT COUNT(*) FROM %s" % TARGET).fetchone()[0]
    dup = con.execute("SELECT COUNT(*) FROM %s WHERE code=? AND trade_date=?"
                      % TARGET, (NEW_ROW["code"], NEW_ROW["trade_date"])).fetchone()[0]
    if dup:
        _log("副本已存在同 code+trade_date 行 -> 幂等，主库不需补登")
        con.close()
        return
    sql, vals = _build_insert(con)
    con.execute(sql, vals)
    con.commit()
    after = con.execute("SELECT COUNT(*) FROM %s" % TARGET).fetchone()[0]
    con.close()
    _log("副本验证 before=%d after=%d（+1）" % (before, after))
    assert after == before + 1, "副本验证失败：行数未 +1"


def stage_main():
    EVID.mkdir(parents=True, exist_ok=True)
    before_fp = _rowcounts(PROD_DB)
    (EVID / "fingerprint_before.json").write_text(
        json.dumps(before_fp, ensure_ascii=False, indent=2), encoding="utf-8")
    con = sqlite3.connect(str(PROD_DB))
    con.execute("PRAGMA busy_timeout=30000")
    dup = con.execute("SELECT COUNT(*) FROM %s WHERE code=? AND trade_date=?"
                      % TARGET, (NEW_ROW["code"], NEW_ROW["trade_date"])).fetchone()[0]
    if dup:
        _log("主库已存在该行 -> 幂等跳过 INSERT")
        con.close()
        return
    sql, vals = _build_insert(con)
    con.execute(sql, vals)
    con.commit()
    con.close()
    _log("主库 INSERT 完成")
    after_fp = _rowcounts(PROD_DB)
    (EVID / "fingerprint_after.json").write_text(
        json.dumps(after_fp, ensure_ascii=False, indent=2), encoding="utf-8")
    changed = [t for t in before_fp if t != "_target_md5"
               and before_fp[t] != after_fp.get(t)]
    if before_fp["_target_md5"] != after_fp["_target_md5"] and TARGET not in changed:
        changed.append(TARGET)
    (EVID / "diff.json").write_text(
        json.dumps({"changed": changed, "target_before_rows": before_fp[TARGET],
                    "target_after_rows": after_fp[TARGET]},
                   ensure_ascii=False, indent=2), encoding="utf-8")
    ok = changed == [TARGET]
    _log("diff changed=%s -> %s" % (changed, "PASS" if ok else "FAIL"))
    if not ok:
        _log("差异核对未过（变化面超出 quality_ledger）-> 立即核查/回滚")
        sys.exit(3)


def stage_anchor():
    fp = _rowcounts(PROD_DB)
    anchor = {"as_of": _now(), "basis": "DS-DE-047 quality_ledger 补登 sh.600006 后",
              "note": "旧锚点 fingerprint_after_de008_v4.json 自本锚点起失效（AR-002）；"
                      "引用须带基准时点",
              "tables": {k: v for k, v in fp.items() if k != "_target_md5"},
              "n_tables": len([k for k in fp if k != "_target_md5"]),
              "target_detail": _table_md5(PROD_DB, TARGET)}
    out = ROOT / "data" / "fingerprint_after_de047.json"
    out.write_text(json.dumps(anchor, ensure_ascii=False, indent=2), encoding="utf-8")
    _log("新锚点 -> %s (as_of %s)" % (out.name, anchor["as_of"]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", required=True,
                    choices=["backup", "replica", "main", "anchor"])
    a = ap.parse_args()
    {"backup": stage_backup, "replica": stage_replica,
     "main": stage_main, "anchor": stage_anchor}[a.stage]()


if __name__ == "__main__":
    main()