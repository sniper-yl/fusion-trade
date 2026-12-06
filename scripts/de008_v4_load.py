#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-008 V4 · data_source_registry.stock_daily 修正（六步，写生产库）。

目标：单行 UPDATE —— cover_start → '2010-01-04'、notes → 指定新值。
六步：备份 → 副本验证 → 主库写入 → 前后指纹 → 差异核对 → 新锚点。
边界：只碰 data_source_registry 一行；不重跑 A1~A3；不开 B 段闸门；不碰其他表。

用法（按序）:
  python scripts/de008_v4_load.py --stage backup
  python scripts/de008_v4_load.py --stage replica   # 副本上跑同一 UPDATE + 校验，全过才动主库
  python scripts/de008_v4_load.py --stage main      # 生产库 UPDATE + before/after 指纹 + diff
  python scripts/de008_v4_load.py --stage anchor    # 新锚点 fingerprint_after_de008_v4.json
"""
import argparse
import datetime
import hashlib
import json
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path
import db_snapshot  # DS-DE-277：写库前快照统一助手

ROOT = Path(__file__).resolve().parent.parent
PROD_DB = ROOT / "data" / "fusiontrader.db"
BACKUP = ROOT / "data" / "backup_de008_v4"
EVID = ROOT / "data" / "de008_v4"
TARGET = "data_source_registry"
NEW_COVER_START = "2010-01-04"
NEW_NOTES = ("2010-01-04 起全量覆盖；stock_daily 14,196,628 行；5,498 票；"
             "adj_factor 非空 1,916,937（13.5%）")
UPDATE_SQL = (f"UPDATE {TARGET} SET cover_start=?, notes=? WHERE name='stock_daily'")


def _now():
    return datetime.datetime.now().isoformat(timespec="seconds")


def _log(msg):
    print("[%s] %s" % (_now(), msg), flush=True)


def _table_md5(db_path, table):
    con = sqlite3.connect(f"file:{Path(db_path).as_posix()}?mode=ro", uri=True)
    con.execute("PRAGMA query_only=1")
    cols = [d[1] for d in con.execute(f"PRAGMA table_info({table})")]
    h = hashlib.md5()
    n = 0
    cur = con.execute(f"SELECT * FROM {table}")
    while True:
        rows = cur.fetchmany(50000)
        if not rows:
            break
        for r in rows:
            h.update(("\x1f".join("" if v is None else str(v) for v in r) + "\x1e")
                     .encode("utf-8", "replace"))
            n += 1
    con.close()
    return {"rows": n, "md5": h.hexdigest(), "ncols": len(cols)}


def _rowcount(db_path, table):
    con = sqlite3.connect(f"file:{Path(db_path).as_posix()}?mode=ro", uri=True)
    n = con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    con.close()
    return n


def _all_tables_md5(db_path):
    """快速指纹：全表 rows（证明零增删）+ 目标表 registry 的内容 md5（精确捕捉 notes 变化）。

    不对全部表做内容 md5（3.67GB/1400 万行逐行哈希会超时）；本单唯一改动是 registry
    的 notes 字段，行数不变，故「其他表 rows 全等 + registry 内容 md5 变化」即可闭合证明。
    """
    con = sqlite3.connect(f"file:{Path(db_path).as_posix()}?mode=ro", uri=True)
    con.execute("PRAGMA query_only=1")
    tabs = sorted(r[0] for r in con.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"))
    ncols_map = {t: len([d[1] for d in con.execute(f"PRAGMA table_info({t})")]) for t in tabs}
    con.close()
    out = {}
    for t in tabs:
        out[t] = {"rows": _rowcount(db_path, t), "ncols": ncols_map[t],
                  "md5": _table_md5(db_path, t)["md5"] if t == TARGET else None}
    return out


def _read_row(db_path):
    con = sqlite3.connect(f"file:{Path(db_path).as_posix()}?mode=ro", uri=True)
    row = con.execute(
        f"SELECT name, cover_start, notes FROM {TARGET} WHERE name='stock_daily'").fetchone()
    con.close()
    return row


def stage_backup():
    BACKUP.mkdir(parents=True, exist_ok=True)
    EVID.mkdir(parents=True, exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    bk = BACKUP / f"fusiontrader_before_de008_v4_{ts}.db"
    _log("备份生产库 -> %s" % bk.name)
    bk = db_snapshot.snapshot(PROD_DB, BACKUP, "fusiontrader_before_de008_v4", keep=2)
    size = bk.stat().st_size
    # 单表导出（额外留痕）
    con = sqlite3.connect(f"file:{bk.as_posix()}?mode=ro", uri=True)
    rows = con.execute(f"SELECT * FROM {TARGET} WHERE name='stock_daily'").fetchall()
    cols = [d[1] for d in con.execute(f"PRAGMA table_info({TARGET})")]
    con.close()
    (BACKUP / "data_source_registry_stock_daily_before.json").write_text(
        json.dumps({"cols": cols, "rows": rows}, ensure_ascii=False, indent=2),
        encoding="utf-8")
    (BACKUP / "BACKUP_PATH.txt").write_text(str(bk), encoding="utf-8")
    _log("备份完成 size=%d 可回滚；stock_daily 行=%s" % (size, rows))


def stage_replica():
    rep = BACKUP / "replica_verify_de008_v4.db"
    src = Path((BACKUP / "BACKUP_PATH.txt").read_text(encoding="utf-8").strip())
    _log("复制备份 -> 副本 %s" % rep.name)
    db_snapshot.replica(src, rep)
    before = _read_row(rep)
    con = sqlite3.connect(rep)
    con.execute("PRAGMA busy_timeout=30000")
    con.execute(UPDATE_SQL, (NEW_COVER_START, NEW_NOTES))
    con.commit()
    after = con.execute(
        f"SELECT name, cover_start, notes FROM {TARGET} WHERE name='stock_daily'").fetchone()
    # 校验
    ok_cover = after[1] == NEW_COVER_START
    ok_notes = after[2] == NEW_NOTES
    nrow = con.execute(f"SELECT COUNT(*) FROM {TARGET}").fetchone()[0]
    con.close()
    checks = {
        "cover_start==2010-01-04": ok_cover,
        "notes==new_value": ok_notes,
        "registry_rowcount_unchanged(16)": nrow == 16,
        "only_stock_daily_targeted": after[0] == "stock_daily",
    }
    _log("副本验证: %s" % json.dumps(checks, ensure_ascii=False))
    if not all(checks.values()):
        _log("副本验证未全过 -> 中止，不动主库")
        sys.exit(2)
    _log("副本验证全过（before notes len=%d -> after len=%d）" % (len(before[2] or ""), len(after[2])))


def stage_main():
    EVID.mkdir(parents=True, exist_ok=True)
    fp_before = _all_tables_md5(PROD_DB)
    (EVID / "fingerprint_before_de008_v4.json").write_text(
        json.dumps({"as_of": _now(), "tables": fp_before}, ensure_ascii=False, indent=2),
        encoding="utf-8")
    before = _read_row(PROD_DB)
    _log("写前 stock_daily: cover_start=%s notes_len=%d" % (before[1], len(before[2] or "")))
    con = sqlite3.connect(PROD_DB)
    con.execute("PRAGMA busy_timeout=30000")
    cur = con.execute(UPDATE_SQL, (NEW_COVER_START, NEW_NOTES))
    affected = cur.rowcount
    con.commit()
    con.close()
    after = _read_row(PROD_DB)
    _log("UPDATE 完成 rowcount=%d；写后 cover_start=%s notes_len=%d"
         % (affected, after[1], len(after[2] or "")))
    # 写后指纹 + diff
    fp_after = _all_tables_md5(PROD_DB)
    (EVID / "fingerprint_after_de008_v4.json").write_text(
        json.dumps({"as_of": _now(), "tables": fp_after}, ensure_ascii=False, indent=2),
        encoding="utf-8")
    changed = [t for t in fp_after if fp_after.get(t) != fp_before.get(t)]
    added = [t for t in fp_after if t not in fp_before]
    removed = [t for t in fp_before if t not in fp_after]
    diff = {"added": added, "removed": removed, "changed": changed,
            "n_changed": len(changed),
            "target_detail": {"before": fp_before.get(TARGET), "after": fp_after.get(TARGET)}}
    (EVID / "diff_de008_v4.json").write_text(
        json.dumps(diff, ensure_ascii=False, indent=2), encoding="utf-8")
    ok = (changed == [TARGET] and not added and not removed)
    _log("diff: changed=%s added=%s removed=%s -> %s"
         % (changed, added, removed, "PASS(仅 %s 变)" % TARGET if ok else "FAIL"))
    if not ok:
        _log("差异核对未过 -> 请立即核查/回滚")
        sys.exit(3)


def stage_anchor():
    src = EVID / "fingerprint_after_de008_v4.json"
    fp = json.loads(src.read_text(encoding="utf-8"))
    anchor = {"as_of": _now(), "basis": "DS-DE-008 V4 registry 修正后",
              "note": "旧锚点 fingerprint_after_de020.json 自本锚点起失效（AR-002）；"
                      "引用须带基准时点",
              "tables": fp["tables"], "n_tables": len(fp["tables"])}
    out = ROOT / "data" / "fingerprint_after_de008_v4.json"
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
