# -*- coding: utf-8 -*-
"""DS-DE-059 · D 族灌库 · 概念属性（DA-CMN-12，双线共用）（DS-DE-008 六步）

前置：双线签字齐备（签字请求-DS-DE-059-ACD三族双线准入-数据工程.md 签字栏全签）
      未签字齐 **禁止运行本脚本**（派单 §二 前置手续 + §五 R7）。
产物源：data/tdx_parsed/D_concept/（em_concept_list / em_concept_cons /
        tdx_concept / tdx_industry_blocks .parquet）
目标表：新建 concept_block / concept_membership（DS-AR-016 §3.4 口径）
口径锁死：仅当前快照（snapshot_date 承载 as-of）、禁历史回测概念判定（L23）；
        东财主源 + 本地交叉印证，单源可入标 source_tag，禁冒充双源（PM-088）。
"""
from __future__ import annotations
import json, shutil, sqlite3, sys, hashlib
from datetime import datetime
from pathlib import Path
import pandas as pd
import db_snapshot  # DS-DE-277：写库前快照统一助手

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "fusiontrader.db"
OUT = ROOT / "data" / "de059"
OUT.mkdir(parents=True, exist_ok=True)
STAMP = datetime.now().strftime("%Y%m%d_%H%M%S")
SRC = ROOT / "data/tdx_parsed/D_concept"


def fingerprint_table(conn, table):
    """逐表指纹：行数 + 数值列 SUM + 首列 MAX（SQL 聚合，C 层计算，适配千万行表）。"""
    info = conn.execute(f"PRAGMA table_info({table})").fetchall()
    cols = [r[1] for r in info]
    decls = {r[1]: (r[2] or "").upper() for r in info}
    n = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    fp = {"rows": n}
    for c in cols:
        if any(t in decls[c] for t in ("INT", "REAL", "NUM", "FLOAT", "DOUB")):
            fp[f"sum_{c}"] = conn.execute(
                f"SELECT SUM({c}) FROM {table}").fetchone()[0]
    fp["max_first"] = conn.execute(
        f"SELECT MAX({cols[0]}) FROM {table}").fetchone()[0]
    return fp


def protected_tables(conn):
    """零污染判据：D 族只新建 2 表，不动任何既有表。"""
    return ["stock_daily", "stock_meta", "share_capital", "daily_market_cap",
            "stock_st_period", "trade_calendar", "stock_industry",
            "industry_tree", "zs_index"]


def main():
    gate = OUT / "SIGNOFF_CONFIRMED"
    if not gate.exists():
        print("[D][GATE] 未检测到签字确认标记 SIGNOFF_CONFIRMED，禁止灌库。")
        sys.exit(1)

    em_list = pd.read_parquet(SRC / "em_concept_list.parquet")      # block_name/block_code
    em_cons = pd.read_parquet(SRC / "em_concept_cons.parquet")      # block_name/code/source_tag
    tdx_con = pd.read_parquet(SRC / "tdx_concept.parquet")          # block_name/block_code/code/source_tag
    snapshot = "2026-11-11"  # 产物解析日（dual_source_match 实测日）

    # ---- 板块维度：东财 531 主源 + 本地 268 交叉印证（并集，标 source_tag）----
    em_blocks = em_list[["block_code", "block_name"]].copy()
    em_blocks["source_tag"] = "em"
    # 本地板块：tdx_concept 含 block_code/block_name（268 板块）
    tdx_blocks = tdx_con[["block_code", "block_name"]].drop_duplicates().copy()
    tdx_blocks["source_tag"] = "tdx_local"
    # 并集：block_code 为主键，东财优先，本地补充
    blocks = pd.concat([em_blocks, tdx_blocks]).drop_duplicates(subset=["block_code"], keep="first")
    print(f"[D] 板块: 东财 {len(em_blocks)} + 本地 {len(tdx_blocks)} -> 并集 {len(blocks)}")

    # ---- 成分：东财 + 本地，标 source_tag ----
    em_m = em_cons[["code", "block_name", "source_tag"]].copy()
    em_m = em_m.merge(em_list[["block_name", "block_code"]], on="block_name", how="left")
    em_m = em_m.rename(columns={"source_tag": "vendor"})[["code", "block_code", "vendor"]]
    em_m["source_tag"] = "em"
    tdx_m = tdx_con[["code", "block_code", "source_tag"]].copy()
    tdx_m = tdx_m.rename(columns={"source_tag": "vendor"})
    tdx_m["source_tag"] = "tdx_local"
    mem = pd.concat([em_m, tdx_m])[["code", "block_code", "vendor", "source_tag"]].dropna(subset=["block_code"])
    mem = mem.drop_duplicates(subset=["code", "block_code", "source_tag"])
    print(f"[D] 成分: 东财 {len(em_m):,} + 本地 {len(tdx_m):,} -> 去重 {len(mem):,}")

    conn = sqlite3.connect(str(DB))

    # ---- 1 备份 ----
    conn.close()
    bak = db_snapshot.snapshot(DB, ROOT / "data", "backup_fusiontrader_de059d", keep=2)
    print(f"[D][1/6] 备份 -> {bak.name}")
    conn = sqlite3.connect(str(DB))

    # ---- 2 副本验证 ----
    rep = sqlite3.connect(f"file:{bak}?mode=ro", uri=True)
    for t in protected_tables(conn):
        a = conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        b = rep.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        assert a == b, f"副本验证失败 {t}"
    rep.close()
    print("[D][2/6] 副本验证通过")

    # 前指纹
    pre = {t: fingerprint_table(conn, t) for t in protected_tables(conn)}
    (OUT / f"fingerprint_pre_d_{STAMP}.json").write_text(json.dumps(pre, ensure_ascii=False, indent=2))

    # ---- 3 主库写入（新建 2 表，DS-AR-016 §3.4）----
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS concept_block (
        block_code TEXT NOT NULL, block_name TEXT, source_tag TEXT, snapshot_date TEXT,
        PRIMARY KEY (block_code));
    CREATE TABLE IF NOT EXISTS concept_membership (
        code TEXT NOT NULL, block_code TEXT NOT NULL, vendor TEXT, source_tag TEXT,
        snapshot_date TEXT, PRIMARY KEY (code, block_code, source_tag));
    """)
    blocks.to_sql("_tmp_blk", conn, index=False, if_exists="replace")
    conn.execute("""INSERT OR REPLACE INTO concept_block
                    (block_code, block_name, source_tag, snapshot_date)
                    SELECT block_code, block_name, source_tag, ? FROM _tmp_blk""", (snapshot,))
    mem.to_sql("_tmp_mem", conn, index=False, if_exists="replace")
    conn.execute("""INSERT OR REPLACE INTO concept_membership
                    (code, block_code, vendor, source_tag, snapshot_date)
                    SELECT code, block_code, vendor, source_tag, ? FROM _tmp_mem""", (snapshot,))
    conn.execute("DROP TABLE _tmp_blk")
    conn.execute("DROP TABLE _tmp_mem")
    conn.commit()
    print("[D][3/6] 主库写入: concept_block/concept_membership 已建并灌库")

    # ---- 4 后指纹 ----
    new_tables = ["concept_block", "concept_membership"]
    post = {t: fingerprint_table(conn, t) for t in protected_tables(conn) + new_tables}
    (OUT / f"fingerprint_post_d_{STAMP}.json").write_text(json.dumps(post, ensure_ascii=False, indent=2))

    # ---- 5 差异核对 ----
    diff = {}
    for t in protected_tables(conn):
        changed = pre[t] != post[t]
        d = {"delta": post[t]["rows"] - pre[t]["rows"], "changed": changed}
        assert d["delta"] == 0 and not changed, f"既有表被污染: {t}"
        diff[t] = d
    for t in new_tables:
        assert post[t]["rows"] > 0, f"新表为空: {t}"
        diff[t] = {"rows": post[t]["rows"]}
    (OUT / f"diff_d_{STAMP}.json").write_text(json.dumps(diff, ensure_ascii=False, indent=2))
    print(f"[D][5/6] 差异核对: 既有表零污染; concept_block={post['concept_block']['rows']} "
          f"concept_membership={post['concept_membership']['rows']:,}")

    # ---- 6 新锚点 ----
    all_tables = [r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
    full = {t: fingerprint_table(conn, t) for t in all_tables}
    (ROOT / "data/fingerprint_after_de059d.json").write_text(json.dumps(
        {"stamp": STAMP, "task": "DS-DE-059-D", "tables": full,
         "note": "D 族概念属性新建 2 表后锚点；仅当前快照禁历史回测；东财主源+本地交叉印证，单源标 source_tag"},
        ensure_ascii=False, indent=2))
    print("[D][6/6] 新锚点 -> data/fingerprint_after_de059d.json")
    conn.close()
    print("[D] DONE")


if __name__ == "__main__":
    main()
