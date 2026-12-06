# -*- coding: utf-8 -*-
"""DS-DE-059 · C 族灌库 · 行业分类（通达信 HY，DA-CMN-09）（DS-DE-008 六步）

前置：双线签字齐备（签字请求-DS-DE-059-ACD三族双线准入-数据工程.md 签字栏全签）
      未签字齐 **禁止运行本脚本**（派单 §二 前置手续 + §五 R7）。
产物源：data/tdx_parsed/C_industry/（incon_tree / stock_industry / zs_index .parquet）
目标表：新建 stock_industry / industry_tree / zs_index（DS-AR-016 §3.3 口径）
口径锁死：当前快照语义（snapshot_date 承载 as-of），禁历史回测行业中性化（L23）。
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
SRC = ROOT / "data/tdx_parsed/C_industry"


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
    """零污染判据：C 族只新建 3 表，不动任何既有表。"""
    return ["stock_daily", "stock_meta", "share_capital", "daily_market_cap",
            "stock_st_period", "trade_calendar"]


def main():
    gate = OUT / "SIGNOFF_CONFIRMED"
    if not gate.exists():
        print("[C][GATE] 未检测到签字确认标记 SIGNOFF_CONFIRMED，禁止灌库。")
        sys.exit(1)

    tree = pd.read_parquet(SRC / "incon_tree.parquet")      # taxonomy/level/code/name
    si = pd.read_parquet(SRC / "stock_industry.parquet")    # code/tdx_industry_code/sw_industry_code/tdx_l1..3/sw_l1..3
    zs = pd.read_parquet(SRC / "zs_index.parquet")
    snapshot = "2026-11-11"  # 产物解析日（c_acceptance 实测日）
    print(f"[C] 行业树 {len(tree)} 行; 个股映射 {len(si)} 行; 板块指数 {len(zs)} 行")

    conn = sqlite3.connect(str(DB))

    # ---- 1 备份 ----
    conn.close()
    bak = db_snapshot.snapshot(DB, ROOT / "data", "backup_fusiontrader_de059c", keep=2)
    print(f"[C][1/6] 备份 -> {bak.name}")
    conn = sqlite3.connect(str(DB))

    # ---- 2 副本验证 ----
    rep = sqlite3.connect(f"file:{bak}?mode=ro", uri=True)
    for t in protected_tables(conn):
        a = conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        b = rep.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        assert a == b, f"副本验证失败 {t}"
    rep.close()
    print("[C][2/6] 副本验证通过")

    # 前指纹
    pre = {t: fingerprint_table(conn, t) for t in protected_tables(conn)}
    (OUT / f"fingerprint_pre_c_{STAMP}.json").write_text(json.dumps(pre, ensure_ascii=False, indent=2))

    # ---- 3 主库写入（新建 3 表，按 DS-AR-016 §3.3）----
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS industry_tree (
        taxonomy TEXT NOT NULL, level INTEGER NOT NULL, code TEXT NOT NULL,
        name TEXT, source_tag TEXT DEFAULT 'tdx_local',
        PRIMARY KEY (taxonomy, level, code));
    CREATE TABLE IF NOT EXISTS stock_industry (
        code TEXT NOT NULL, tdx_industry_code TEXT, sw_industry_code TEXT,
        tdx_l1 TEXT, tdx_l2 TEXT, tdx_l3 TEXT, sw_l1 TEXT, sw_l2 TEXT, sw_l3 TEXT,
        source_tag TEXT DEFAULT 'tdx_local', snapshot_date TEXT,
        PRIMARY KEY (code));
    CREATE TABLE IF NOT EXISTS zs_index (
        block_code TEXT NOT NULL, block_name TEXT, source_tag TEXT DEFAULT 'tdx_local',
        snapshot_date TEXT, PRIMARY KEY (block_code));
    """)
    tree.to_sql("_tmp_tree", conn, index=False, if_exists="replace")
    # industry_tree = 分类树结构表（taxonomy/level/code/name），无快照语义（AR-016 §3.3），
    # 快照语义在 stock_industry.snapshot_date 上。故此处不写 snapshot_date。
    conn.execute("""INSERT OR REPLACE INTO industry_tree
                    (taxonomy, level, code, name, source_tag)
                    SELECT taxonomy, level, code, name, 'tdx_local'
                    FROM _tmp_tree""")
    si.to_sql("_tmp_si", conn, index=False, if_exists="replace")
    conn.execute("""INSERT OR REPLACE INTO stock_industry
                    (code, tdx_industry_code, sw_industry_code, tdx_l1, tdx_l2, tdx_l3,
                     sw_l1, sw_l2, sw_l3, source_tag, snapshot_date)
                    SELECT code, tdx_industry_code, sw_industry_code, tdx_l1, tdx_l2, tdx_l3,
                     sw_l1, sw_l2, sw_l3, 'tdx_local', ? FROM _tmp_si""", (snapshot,))
    # zs_index 列名适配
    zs_cols = list(zs.columns)
    zs.to_sql("_tmp_zs", conn, index=False, if_exists="replace")
    # 尝试常见列名映射
    bcode = "block_code" if "block_code" in zs_cols else zs_cols[0]
    bname = "block_name" if "block_name" in zs_cols else (zs_cols[1] if len(zs_cols) > 1 else zs_cols[0])
    conn.execute(f"""INSERT OR REPLACE INTO zs_index (block_code, block_name, source_tag, snapshot_date)
                     SELECT {bcode}, {bname}, 'tdx_local', ? FROM _tmp_zs""", (snapshot,))
    for t in ["_tmp_tree", "_tmp_si", "_tmp_zs"]:
        conn.execute(f"DROP TABLE {t}")
    conn.commit()
    print(f"[C][3/6] 主库写入: industry_tree/stock_industry/zs_index 已建并灌库")

    # ---- 4 后指纹 ----
    new_tables = ["industry_tree", "stock_industry", "zs_index"]
    post = {t: fingerprint_table(conn, t) for t in protected_tables(conn) + new_tables}
    (OUT / f"fingerprint_post_c_{STAMP}.json").write_text(json.dumps(post, ensure_ascii=False, indent=2))

    # ---- 5 差异核对：既有表零污染，3 新表非空 ----
    diff = {}
    for t in protected_tables(conn):
        changed = pre[t] != post[t]
        diff[t] = {"delta": post[t]["rows"] - pre[t]["rows"], "changed": changed}
        assert diff[t]["delta"] == 0 and not changed, f"既有表被污染: {t}"
    for t in new_tables:
        assert post[t]["rows"] > 0, f"新表为空: {t}"
        diff[t] = {"rows": post[t]["rows"]}
    (OUT / f"diff_c_{STAMP}.json").write_text(json.dumps(diff, ensure_ascii=False, indent=2))
    print(f"[C][5/6] 差异核对: 既有表零污染; 新表 stock_industry={post['stock_industry']['rows']:,} "
          f"industry_tree={post['industry_tree']['rows']} zs_index={post['zs_index']['rows']}")

    # ---- 6 新锚点 ----
    all_tables = [r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
    full = {t: fingerprint_table(conn, t) for t in all_tables}
    (ROOT / "data/fingerprint_after_de059c.json").write_text(json.dumps(
        {"stamp": STAMP, "task": "DS-DE-059-C", "tables": full,
         "note": "C 族行业分类（通达信 HY）新建 3 表后锚点；当前快照禁历史回测"},
        ensure_ascii=False, indent=2))
    print("[C][6/6] 新锚点 -> data/fingerprint_after_de059c.json")
    conn.close()
    print("[C] DONE")


if __name__ == "__main__":
    main()
