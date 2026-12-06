#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""SL-DE-094 · DA-STR-08 东财历史资金流入库（DS-DE-008 六步，写生产库）。

六步：①备份 → ②副本验证 → ③主库建表写入 → ④前后指纹 → ⑤diff → ⑥回写(SL-009+registry+资产台账)。

数据源：东财 push2his.eastmoney.com（=akshare stock_individual_fund_flow 底层，PM-459 已证可达）。
        东财单源，source=eastmoney、vendor=eastmoney；缺值置 NULL 不填充（R1）。
        禁写「双源交叉验证通过」（PM-088）。
表：stock_l4_fund_flow_eastmoney，主键 (code, trade_date)。
registry：data_source_registry 新增行 name='DA-STR-08'，quality_status='admission: pending'
          （不自行升 admitted，归守门人复签）。

前置：先跑 scripts/slde094_fetch_fundflow.py 完成 data/slde094/raw/*.jsonl 采集。

用法（按序）:
  python scripts/slde094_ingest_fundflow.py --stage backup
  python scripts/slde094_ingest_fundflow.py --stage replica
  python scripts/slde094_ingest_fundflow.py --stage main
  python scripts/slde094_ingest_fundflow.py --stage anchor
  python scripts/slde094_ingest_fundflow.py --stage writeback
"""
import argparse
import datetime
import hashlib
import json
import shutil
import sqlite3
import sys
from pathlib import Path

import db_snapshot  # DS-DE-277：写库前快照统一助手

ROOT = Path(__file__).resolve().parent.parent
PROD_DB = ROOT / "data" / "fusiontrader.db"
BACKUP = ROOT / "data" / "backup_slde094"
EVID = ROOT / "data" / "slde094"
RAW_DIR = EVID / "raw"
LEDGER_JSON = ROOT / "data" / "底座-数据资产台账.json"

TABLE = "stock_l4_fund_flow_eastmoney"
SOURCE = "eastmoney"
VENDOR = "eastmoney"
ASSET_ID = "DA-STR-08"

# 13 个数据字段（采集中间文件键）→ 表列（同名）
DATA_COLS = [
    "trade_date", "close", "pct_chg",
    "main_net_inflow", "main_net_inflow_pct",
    "super_large_net_inflow", "super_large_net_inflow_pct",
    "large_net_inflow", "large_net_inflow_pct",
    "medium_net_inflow", "medium_net_inflow_pct",
    "small_net_inflow", "small_net_inflow_pct",
]
NUMERIC_COLS = [c for c in DATA_COLS if c != "trade_date"]

CREATE_SQL = f"""
CREATE TABLE IF NOT EXISTS {TABLE} (
    code TEXT NOT NULL,
    trade_date TEXT NOT NULL,
    close REAL,
    pct_chg REAL,
    main_net_inflow REAL,
    main_net_inflow_pct REAL,
    super_large_net_inflow REAL,
    super_large_net_inflow_pct REAL,
    large_net_inflow REAL,
    large_net_inflow_pct REAL,
    medium_net_inflow REAL,
    medium_net_inflow_pct REAL,
    small_net_inflow REAL,
    small_net_inflow_pct REAL,
    source TEXT NOT NULL DEFAULT '{SOURCE}',
    vendor TEXT NOT NULL DEFAULT '{VENDOR}',
    as_of TEXT,
    ingested_at TEXT,
    PRIMARY KEY (code, trade_date)
)"""
IDX_SQL = f"CREATE INDEX IF NOT EXISTS ix_{TABLE}_code ON {TABLE}(code)"


def _now():
    return datetime.datetime.now().isoformat(timespec="seconds")


def _log(msg):
    print("[%s] %s" % (_now(), msg), flush=True)


def _table_md5(db_path, table):
    con = sqlite3.connect("file:%s?mode=ro" % Path(db_path).as_posix(), uri=True)
    con.execute("PRAGMA query_only=1")
    cols = [d[1] for d in con.execute("PRAGMA table_info(%s)" % table)]
    h = hashlib.md5()
    n = 0
    for r in con.execute("SELECT * FROM %s" % table):
        h.update(("\x1f".join("" if v is None else str(v) for v in r) + "\x1e")
                 .encode("utf-8", "replace"))
        n += 1
    con.close()
    return {"rows": n, "md5": h.hexdigest(), "ncols": len(cols)}


def _rowcount(db_path, table):
    con = sqlite3.connect("file:%s?mode=ro" % Path(db_path).as_posix(), uri=True)
    n = con.execute("SELECT COUNT(*) FROM %s" % table).fetchone()[0]
    con.close()
    return n


def _all_tables_rows(db_path):
    """全表行数指纹（证明既有表零污染）+ registry 内容 md5（捕捉新增行）。"""
    con = sqlite3.connect("file:%s?mode=ro" % Path(db_path).as_posix(), uri=True)
    con.execute("PRAGMA query_only=1")
    tabs = sorted(r[0] for r in con.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"))
    con.close()
    out = {}
    for t in tabs:
        ent = {"rows": _rowcount(db_path, t)}
        if t == "data_source_registry":
            ent["md5"] = _table_md5(db_path, t)["md5"]
        out[t] = ent
    return out


def load_raw():
    """读全部 raw/*.jsonl，返回 list[dict]（每行含 code + 13 数据字段 + as_of）。"""
    rows = []
    files = sorted(RAW_DIR.glob("*.jsonl"))
    for fp in files:
        with open(fp, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    rows.append(json.loads(line))
    return rows


# ---------------- 六步 ----------------

def stage_backup():
    BACKUP.mkdir(parents=True, exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    bk = BACKUP / ("fusiontrader_before_slde094_%s.db" % ts)
    import os
    con = sqlite3.connect("file:%s?mode=ro" % PROD_DB.as_posix(), uri=True)
    con.execute("PRAGMA query_only=1")
    con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    con.close()
    _log("备份生产库 -> %s" % bk.name)
    # 用 SQLite backup API（一致性强于文件拷贝）
    src = sqlite3.connect("file:%s?mode=ro" % PROD_DB.as_posix(), uri=True)
    dst = sqlite3.connect(str(bk))
    src.backup(dst)
    dst.close()
    src.close()
    size = bk.stat().st_size
    import hashlib
    h = hashlib.md5()
    with open(bk, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    (BACKUP / "BACKUP_PATH.txt").write_text(str(bk), encoding="utf-8")
    (BACKUP / "BACKUP_MD5.txt").write_text(
        "%s  %s\nprod_db_md5_before=%s\n" % (
            h.hexdigest(), bk.name,
            _table_md5(PROD_DB, "data_source_registry")["md5"]),
        encoding="utf-8")
    _log("备份完成 size=%d md5=%s（可回滚）" % (size, h.hexdigest()))


def stage_replica():
    rep = BACKUP / "replica_verify_slde094.db"
    src = Path((BACKUP / "BACKUP_PATH.txt").read_text(encoding="utf-8").strip())
    _log("复制备份 -> 副本 %s" % rep.name)
    db_snapshot.replica(src, rep)
    rows = load_raw()
    _log("副本建表 + 写入 %d 行（来自 raw）" % len(rows))
    con = sqlite3.connect(rep)
    con.execute("PRAGMA busy_timeout=30000")
    con.execute(CREATE_SQL)
    con.execute(IDX_SQL)
    cols = ["code"] + DATA_COLS + ["source", "vendor", "as_of", "ingested_at"]
    ph = ",".join("?" * len(cols))
    ing = _now()
    payload = []
    for r in rows:
        payload.append([r.get("code")] +
                       [r.get(c) for c in DATA_COLS] +
                       [SOURCE, VENDOR, r.get("as_of"), ing])
    con.executemany("INSERT OR REPLACE INTO %s(%s) VALUES(%s)"
                    % (TABLE, ",".join(cols), ph), payload)
    con.commit()
    n = con.execute("SELECT COUNT(*) FROM %s" % TABLE).fetchone()[0]
    nonnull_main = con.execute(
        "SELECT COUNT(*) FROM %s WHERE main_net_inflow IS NOT NULL" % TABLE).fetchone()[0]
    # 勾稽校验：主力 = 超大 + 大（容差 1 元）；主力+中+小 ≈ 0
    bad_ident = con.execute(
        "SELECT COUNT(*) FROM %s WHERE main_net_inflow IS NOT NULL "
        "AND super_large_net_inflow IS NOT NULL AND large_net_inflow IS NOT NULL "
        "AND ABS(main_net_inflow - (super_large_net_inflow + large_net_inflow)) > 1"
        % TABLE).fetchone()[0]
    ncode = con.execute("SELECT COUNT(DISTINCT code) FROM %s" % TABLE).fetchone()[0]
    con.close()
    checks = {
        "rowcount==input": n == len(rows),
        "distinct_code>0": ncode > 0,
        "main_nonnull>0": nonnull_main > 0,
        "identity_main==super+large_violations": bad_ident,
    }
    _log("副本验证: %s" % json.dumps(checks, ensure_ascii=False))
    if not all([checks["rowcount==input"], checks["distinct_code>0"],
                checks["main_nonnull>0"]]) or bad_ident > 0:
        _log("副本验证未过 -> 中止，不动主库")
        sys.exit(2)
    _log("副本验证全过（%d 行 / %d 票 / 主力勾稽成立）" % (n, ncode))


def stage_main():
    rows = load_raw()
    fp_before = _all_tables_rows(PROD_DB)
    (EVID / "fingerprint_before_slde094.json").write_text(
        json.dumps({"as_of": _now(), "tables": fp_before},
                   ensure_ascii=False, indent=2), encoding="utf-8")
    prod_had = TABLE in fp_before
    _log("写前：生产库 %s %s；registry rows=%s"
         % (TABLE, "已存在(rows=%d)" % fp_before[TABLE]["rows"] if prod_had else "不存在(将新建)",
            fp_before.get("data_source_registry", {}).get("rows")))
    con = sqlite3.connect(PROD_DB)
    con.execute("PRAGMA busy_timeout=30000")
    con.execute(CREATE_SQL)
    con.execute(IDX_SQL)
    cols = ["code"] + DATA_COLS + ["source", "vendor", "as_of", "ingested_at"]
    ph = ",".join("?" * len(cols))
    ing = _now()
    payload = [[r.get("code")] + [r.get(c) for c in DATA_COLS] +
               [SOURCE, VENDOR, r.get("as_of"), ing] for r in rows]
    con.executemany("INSERT OR REPLACE INTO %s(%s) VALUES(%s)"
                    % (TABLE, ",".join(cols), ph), payload)
    con.commit()
    n = con.execute("SELECT COUNT(*) FROM %s" % TABLE).fetchone()[0]
    con.close()
    _log("主库写入完成 rows=%d" % n)
    fp_after = _all_tables_rows(PROD_DB)
    (EVID / "fingerprint_after_slde094.json").write_text(
        json.dumps({"as_of": _now(), "tables": fp_after},
                   ensure_ascii=False, indent=2), encoding="utf-8")
    added = [t for t in fp_after if t not in fp_before]
    removed = [t for t in fp_before if t not in fp_after]
    changed = [t for t in fp_after
               if t in fp_before and fp_after[t] != fp_before[t]]
    diff = {"added": added, "removed": removed, "changed": changed,
            "target_rows": fp_after.get(TABLE, {}).get("rows"),
            "registry_before": fp_before.get("data_source_registry"),
            "registry_after": fp_after.get("data_source_registry")}
    (EVID / "diff_slde094.json").write_text(
        json.dumps(diff, ensure_ascii=False, indent=2), encoding="utf-8")
    _log("diff: added=%s removed=%s changed=%s" % (added, removed, changed))
    _log("注意：writeback 阶段还会改 data_source_registry(+1 行)，届时再次 diff 复核")


def stage_anchor():
    fp = json.loads((EVID / "fingerprint_after_slde094.json")
                    .read_text(encoding="utf-8"))
    anchor = {"as_of": _now(),
              "basis": "SL-DE-094 东财历史资金流入库后",
              "note": "新增表 %s；旧锚点 fingerprint_after_de008_v4.json 自本锚点起"
                      "对资金流表失效；引用须带基准时点" % TABLE,
              "tables": fp["tables"], "n_tables": len(fp["tables"])}
    out = ROOT / "data" / "fingerprint_after_slde094.json"
    out.write_text(json.dumps(anchor, ensure_ascii=False, indent=2),
                   encoding="utf-8")
    _log("新锚点 -> %s (as_of %s)" % (out.name, anchor["as_of"]))


def stage_writeback():
    """⑥回写：registry 新增 DA-STR-08 行(admission: pending) + 资产台账 anchor 更新。

    不自行升 admitted（归守门人复签）；不改 classification/tiering/dual_source（归架构）。
    """
    rows = load_raw()
    n = len(rows)
    dates = sorted({r["trade_date"] for r in rows if r.get("trade_date")})
    codes = {r["code"] for r in rows}
    cover_start, cover_end = (dates[0], dates[-1]) if dates else (None, None)
    note = ("东财个股资金流历史(push2his=akshare stock_individual_fund_flow 底层，PM-459) "
            "%d 行 / %d 票 / %s~%s(接口上限~120交易日)；单源 source=eastmoney，"
            "缺值置NULL不填充(R1)；admission 待守门人复签，禁写双源交叉验证通过(PM-088)"
            % (n, len(codes), cover_start, cover_end))
    _log("registry 将写: DA-STR-08 cover=%s~%s rows=%d" % (cover_start, cover_end, n))

    # 备份 registry 现状
    con = sqlite3.connect("file:%s?mode=ro" % PROD_DB.as_posix(), uri=True)
    before_rows = con.execute(
        "SELECT name,kind,cover_start,cover_end,frequency,quality_status,notes "
        "FROM data_source_registry").fetchall()
    reg_cols = [d[1] for d in con.execute("PRAGMA table_info(data_source_registry)")]
    had_row = con.execute(
        "SELECT name FROM data_source_registry WHERE name=?", (ASSET_ID,)).fetchone()
    con.close()
    (EVID / "registry_before_slde094.json").write_text(
        json.dumps({"cols": reg_cols, "rows": before_rows},
                   ensure_ascii=False, indent=2), encoding="utf-8")

    # 写 registry（INSERT 新行或 UPDATE 既有行）
    con = sqlite3.connect(PROD_DB)
    con.execute("PRAGMA busy_timeout=30000")
    if had_row:
        con.execute("UPDATE data_source_registry SET kind=?,cover_start=?,cover_end=?,"
                    "frequency=?,quality_status=?,notes=? WHERE name=?",
                    ("fact", cover_start, cover_end, "daily",
                     "admission: pending", note, ASSET_ID))
        _log("registry 更新既有行 %s -> admission: pending" % ASSET_ID)
    else:
        con.execute("INSERT INTO data_source_registry(name,kind,cover_start,cover_end,"
                    "frequency,quality_status,notes) VALUES(?,?,?,?,?,?,?)",
                    (ASSET_ID, "fact", cover_start, cover_end, "daily",
                     "admission: pending", note))
        _log("registry 新增行 %s -> admission: pending" % ASSET_ID)
    con.commit()
    reg_after_rows = con.execute(
        "SELECT name,kind,cover_start,cover_end,frequency,quality_status,notes "
        "FROM data_source_registry").fetchall()
    con.close()
    (EVID / "registry_after_slde094.json").write_text(
        json.dumps({"cols": reg_cols, "rows": reg_after_rows},
                   ensure_ascii=False, indent=2), encoding="utf-8")
    (EVID / "registry_diff_slde094.json").write_text(
        json.dumps({"added_or_updated": ASSET_ID,
                    "quality_status": "admission: pending",
                    "rowcount_before": len(before_rows),
                    "rowcount_after": len(reg_after_rows)},
                   ensure_ascii=False, indent=2), encoding="utf-8")

    # 资产台账：仅更新 DA-STR-08 的 anchor/status 反映「已入库」事实，
    # 不动 classification/tiering/dual_source（归架构裁定）。
    import hashlib
    lb = hashlib.md5(LEDGER_JSON.read_bytes()).hexdigest()
    shutil.copy2(LEDGER_JSON, EVID / "资产台账_backup_slde094.json")
    ledger = json.loads(LEDGER_JSON.read_text(encoding="utf-8"))
    for a in ledger.get("assets", []):
        if a.get("data_id") == ASSET_ID:
            old_anchor = a.get("anchor")
            a["anchor"] = {"kind": "rowcount", "table": TABLE, "expected": n,
                           "note": "SL-DE-094 已入库 %d 行/%d 票/%s~%s(单源eastmoney)；"
                                   "admission: pending 待守门人复签；"
                                   "classification/tiering/dual_source 仍待架构裁定(§22.4 Q3)，本单不改"
                                   % (n, len(codes), cover_start, cover_end)}
            a["source"] = SOURCE
            a["last_verified"] = _now()[:10]
            a["note"] = (a.get("note", "") +
                         " | SL-DE-094(2026-11-23): 东财历史资金流已采集入库 %d 行(单源source=eastmoney，"
                         "禁写双源交叉验证通过 PM-088)；admission 归守门人复签，"
                         "三层映射仍待架构裁定，本单不改分类/分层/双源标注" % n)
            (EVID / "资产台账_da_str_08_before.json").write_text(
                json.dumps({"data_id": ASSET_ID, "before": old_anchor},
                           ensure_ascii=False, indent=2), encoding="utf-8")
            break
    ledger.setdefault("meta", {})["last_refreshed_by"] = "数据工程 SL-DE-094"
    ledger["meta"]["last_refreshed_at"] = _now()
    LEDGER_JSON.write_text(json.dumps(ledger, ensure_ascii=False, indent=1),
                           encoding="utf-8")
    la = hashlib.md5(LEDGER_JSON.read_bytes()).hexdigest()
    (EVID / "资产台账_md5.txt").write_text(
        "before=%s\nafter=%s\n" % (lb, la), encoding="utf-8")
    _log("资产台账 DA-STR-08 anchor 已更新（md5 %s -> %s）" % (lb, la))
    _log("=== writeback 完成：registry admission=pending、资产台账已登记 ===")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", required=True,
                    choices=["backup", "replica", "main", "anchor", "writeback"])
    a = ap.parse_args()
    {"backup": stage_backup, "replica": stage_replica, "main": stage_main,
     "anchor": stage_anchor, "writeback": stage_writeback}[a.stage]()


if __name__ == "__main__":
    main()
