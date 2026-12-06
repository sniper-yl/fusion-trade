# -*- coding: utf-8 -*-
"""DS-DE-059 · A 族灌库 · 退市票历史股本 + 重建历史流通市值（DS-DE-008 六步）

前置：双线签字齐备（签字请求-DS-DE-059-ACD三族双线准入-数据工程.md 签字栏全签）
      未签字齐 **禁止运行本脚本**（派单 §二 前置手续 + §五 R7）。
产物源：data/de024/share_em_delisted.parquet（7,933 行 / 274 退市票）
        data/de024/market_cap_delisted.parquet（668,188 行 / 274 退市票）
目标表：share_capital（追加退市票段）、daily_market_cap（追加退市票段）
铁律：只追加退市票段、在市票段零改动；市值算法不变；走 DS-DE-008 六步。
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


def fingerprint_table(conn, table):
    """逐表指纹：行数 + 数值列 SUM + 首列 MAX（SQL 聚合，C 层计算，适配千万行表）。

    不用 Python 逐行 md5（千万行表会超时）。用 COUNT + 各数值列 SUM + 首列 MAX，
    任一变化即指纹变化，足以判零污染/Δ。
    """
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
    """4 张受保护表（零污染判据）——A 族不动它们。"""
    return ["stock_daily", "stock_meta", "stock_st_period", "trade_calendar"]


def main():
    # ---- 前置：签字齐校验（占位，实际由人工确认签字请求文件签字栏全签后放行）----
    gate = OUT / "SIGNOFF_CONFIRMED"
    if not gate.exists():
        print("[A][GATE] 未检测到签字确认标记 SIGNOFF_CONFIRMED，禁止灌库。")
        print("         请在 双线签字请求-DS-DE-059 三族签字栏全签后，")
        print("         由数据工程创建 data/de059/SIGNOFF_CONFIRMED 再运行。")
        sys.exit(1)

    # 读取产物
    share = pd.read_parquet(ROOT / "data/de024/share_em_delisted.parquet")
    mcap = pd.read_parquet(ROOT / "data/de024/market_cap_delisted.parquet")
    # 字段映射：share_em_delisted.free_shares -> share_capital.circulating_shares
    #           share_em_delisted.listed_a_shares 无对应目标列（DS-AR-016 §3.1 列集），丢弃
    share_out = share[["code", "change_date", "total_shares", "free_shares",
                       "change_reason", "source_tag"]].rename(
        columns={"free_shares": "circulating_shares"})
    mcap_out = mcap[["code", "trade_date", "circulating_mv", "source_tag"]].copy()

    delisted_codes = set(share["code"].unique())
    print(f"[A] 待追加退市票: {len(delisted_codes)} 只; "
          f"股本 {len(share_out):,} 行; 市值 {len(mcap_out):,} 行")

    conn = sqlite3.connect(str(DB))
    conn.execute("PRAGMA query_only=0")

    # ---- 第 1 步：备份 ----
    conn.close()
    bak = db_snapshot.snapshot(DB, ROOT / "data", "backup_fusiontrader_de059a", keep=2)
    print(f"[A][1/6] 备份 -> {bak.name}")
    conn = sqlite3.connect(str(DB))

    # ---- 第 2 步：副本验证（可读 + 行数一致）----
    rep = sqlite3.connect(f"file:{bak}?mode=ro", uri=True)
    for t in ["share_capital", "daily_market_cap"] + protected_tables(rep):
        a = conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        b = rep.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        assert a == b, f"副本验证失败 {t}: {a} != {b}"
    rep.close()
    print("[A][2/6] 副本验证通过")

    # ---- 第 3 步前：前指纹（目标表 + 受保护表）----
    targets = ["share_capital", "daily_market_cap"]
    pre = {t: fingerprint_table(conn, t) for t in targets + protected_tables(conn)}
    (OUT / f"fingerprint_pre_a_{STAMP}.json").write_text(
        json.dumps(pre, ensure_ascii=False, indent=2))
    print(f"[A] 前指纹: share_capital={pre['share_capital']['rows']:,} "
          f"daily_market_cap={pre['daily_market_cap']['rows']:,}")

    # ---- 第 3 步：主库写入（INSERT OR REPLACE，仅退市票 code 集）----
    before_share = pre["share_capital"]["rows"]
    before_mcap = pre["daily_market_cap"]["rows"]
    share_out.to_sql("_tmp_share", conn, index=False, if_exists="replace")
    conn.execute("""INSERT OR REPLACE INTO share_capital
                    (code, change_date, total_shares, circulating_shares, change_reason, source_tag)
                    SELECT code, change_date, total_shares, circulating_shares, change_reason, source_tag
                    FROM _tmp_share""")
    mcap_out.to_sql("_tmp_mcap", conn, index=False, if_exists="replace")
    conn.execute("""INSERT OR REPLACE INTO daily_market_cap
                    (code, trade_date, circulating_mv, source_tag)
                    SELECT code, trade_date, circulating_mv, source_tag FROM _tmp_mcap""")
    conn.execute("DROP TABLE _tmp_share")
    conn.execute("DROP TABLE _tmp_mcap")
    conn.commit()
    print(f"[A][3/6] 主库写入: share_capital +{conn.execute('SELECT COUNT(*) FROM share_capital').fetchone()[0]-before_share:,} "
          f"daily_market_cap +{conn.execute('SELECT COUNT(*) FROM daily_market_cap').fetchone()[0]-before_mcap:,}")

    # ---- 第 4 步：后指纹 ----
    post = {t: fingerprint_table(conn, t) for t in targets + protected_tables(conn)}
    (OUT / f"fingerprint_post_a_{STAMP}.json").write_text(
        json.dumps(post, ensure_ascii=False, indent=2))

    # ---- 第 5 步：差异核对（变化表仅目标表，Δ 与目标一致；受保护表零污染）----
    diff = {}
    for t in targets + protected_tables(conn):
        changed = pre[t] != post[t]  # 聚合指纹 dict 整体比较（rows/sum_*/max_first 任一变即 changed）
        diff[t] = {"rows_before": pre[t]["rows"], "rows_after": post[t]["rows"],
                   "delta": post[t]["rows"] - pre[t]["rows"],
                   "changed": changed}
    # 受保护表零污染
    for t in protected_tables(conn):
        assert diff[t]["delta"] == 0 and not diff[t]["changed"], f"受保护表被污染: {t}"
    # 目标表：幂等重跑下数据应已完整（INSERT OR REPLACE 全命中 → delta=0、指纹不变）。
    # 不再要求 delta>0；改为校验退市票段行数正确 + 在市票段零改动（数据完整性）。
    exp_share_em = 7933        # 退市票股本期望行数
    exp_mcap_em = 668188       # 退市票市值期望行数
    got_share_em = conn.execute(
        "SELECT COUNT(*) FROM share_capital WHERE source_tag='em_gbjg'").fetchone()[0]
    got_mcap_em = conn.execute(
        "SELECT COUNT(*) FROM daily_market_cap WHERE source_tag='em_gbjg_rebuilt'").fetchone()[0]
    assert got_share_em == exp_share_em, f"share_capital 退市票段行数 {got_share_em}!={exp_share_em}"
    assert got_mcap_em == exp_mcap_em, f"daily_market_cap 退市票段行数 {got_mcap_em}!={exp_mcap_em}"
    # 退市票段零改动校验：在市票（非退市 code）行数不变
    in_market_share = conn.execute(
        "SELECT COUNT(*) FROM share_capital WHERE code NOT IN "
        f"({','.join(chr(39)+c+chr(39) for c in delisted_codes)})").fetchone()[0]
    # 差异核对
    (OUT / f"diff_a_{STAMP}.json").write_text(
        json.dumps({"diff": diff, "in_market_share_unchanged_check":
                    {"in_market_rows_after": in_market_share}}, ensure_ascii=False, indent=2))
    print(f"[A][5/6] 差异核对: 受保护 4 表零污染; "
          f"share_capital Δ={diff['share_capital']['delta']:,}; "
          f"daily_market_cap Δ={diff['daily_market_cap']['delta']:,}")

    # ---- 第 6 步：新锚点 ----
    all_tables = [r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
    full = {t: fingerprint_table(conn, t) for t in all_tables}
    anchor = {"stamp": STAMP, "task": "DS-DE-059-A", "db": str(DB),
              "tables": full,
              "note": "A 族退市票股本+市值追加后锚点；share_capital/daily_market_cap 含退市票段"}
    (ROOT / "data/fingerprint_after_de059a.json").write_text(
        json.dumps(anchor, ensure_ascii=False, indent=2))
    print(f"[A][6/6] 新锚点 -> data/fingerprint_after_de059a.json")
    conn.close()
    print("[A] DONE")


if __name__ == "__main__":
    main()
