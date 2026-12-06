#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""SL-DE-108 · 增量补齐 daily_market_cap（11-07~最新交易日）

守门人授权（SL-191）：daily_market_cap 只到 11-06，补到月末属"补既有依赖"非越权。
口径与 stage_market_cap 完全一致：circulating_mv = circulating_shares(change_date<=td 最近一次) × close。
不删不改已有行，只 UPSERT 缺失日期；缺股本/缺 close 留 NULL（R1 不造数）。
用法：python scripts/slde108_market_cap_incr.py [--apply]
  默认 dry-run 只读预演；--apply 才写库。
"""
import bisect
import hashlib
import json
import sqlite3
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

# 【DS-DE-227 R-1】路径改为 __file__ 推导仓库根（原 Windows 盘符硬编码，Ubuntu 无 D 盘挂载，data/de080/ 从未在服务器产出）
ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "fusiontrader.db"

# [DE-275 磁盘层] 写库前空间门槛（本脚本无网络：本地增量计算，网络层不适用）
sys.path.insert(0, str(Path(__file__).resolve().parent))
import _disk_guard  # noqa: E402
import db_snapshot  # DS-DE-277：写库前快照统一助手
WORK = ROOT / "data" / "slde108"
WORK.mkdir(parents=True, exist_ok=True)

APPLY = "--apply" in sys.argv


def md5_file(p: Path) -> str:
    h = hashlib.md5()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def table_sig(conn, t):
    """目标表数据签名（rows + mv 非空数 + 最新日期 + sum）。"""
    n = conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
    mv_nn = conn.execute(f'SELECT COUNT(*) FROM "{t}" WHERE circulating_mv IS NOT NULL').fetchone()[0]
    max_td = conn.execute(f'SELECT MAX(trade_date) FROM "{t}"').fetchone()[0]
    return {"rows": n, "mv_nonnull": mv_nn, "max_trade_date": max_td}


def main():
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    mode = "APPLY" if APPLY else "DRYRUN"
    print(f"=== SL-DE-108 市值增量补齐 ({mode}) {ts} ===")
    _disk_guard.abort_if_low_space("slde108_market_cap 写库前")

    conn = sqlite3.connect(str(DB), timeout=60)
    conn.execute("PRAGMA busy_timeout=60000")

    # 1) 找出 stock_daily 有、daily_market_cap 缺的日期（只处理 >= 2026-11-07）
    have_dates = {r[0] for r in conn.execute(
        "SELECT DISTINCT trade_date FROM daily_market_cap").fetchall()}
    daily_dates = [r[0] for r in conn.execute(
        "SELECT DISTINCT trade_date FROM stock_daily WHERE trade_date >= '2026-11-07' "
        "ORDER BY trade_date").fetchall()]
    missing_dates = [d for d in daily_dates if d not in have_dates]
    print(f"[1] stock_daily >=11-07 共 {len(daily_dates)} 日，daily_market_cap 缺 {len(missing_dates)} 日")
    print(f"    缺失日期: {missing_dates}")
    if not missing_dates:
        print("    无缺失，无需补齐。")
        conn.close()
        return

    # 2) 载入股本变动点（与 stage_market_cap 同口径）
    cap_rows = conn.execute(
        "SELECT code, change_date, circulating_shares FROM share_capital ORDER BY code, change_date"
    ).fetchall()
    cap_by_code = defaultdict(list)
    for code, cd, cs in cap_rows:
        cap_by_code[code].append((cd, cs))
    cap_keys = {c: [cd for cd, _ in v] for c, v in cap_by_code.items()}

    # 3) 对缺失日期逐行算 mv
    buf = []
    stats = {"computed": 0, "no_share": 0, "close_null": 0}
    for td in missing_dates:
        rows = conn.execute(
            "SELECT code, close FROM stock_daily WHERE trade_date=? AND close IS NOT NULL",
            (td,)).fetchall()
        for code, close in rows:
            caps = cap_by_code.get(code)
            if not caps:
                stats["no_share"] += 1
                continue  # 留 NULL（不造数）
            i = bisect.bisect_right(cap_keys[code], td) - 1
            if i < 0:
                stats["no_share"] += 1
                continue
            cs = caps[i][1]
            if cs is None or close is None:
                stats["close_null"] += 1
                continue
            buf.append((code, td, cs * close, "akshare+tdx_incr"))
            stats["computed"] += 1
    print(f"[2] 待写入 {len(buf)} 行；stats={stats}")

    sig_before = table_sig(conn, "daily_market_cap")
    print(f"[3] before sig: {sig_before}")

    if not APPLY:
        print("[DRYRUN] 仅预演，未写库。加 --apply 实际写入。")
        conn.close()
        return

    # 4) 备份 + 写库
    backup_path = WORK / f"backup_slde108_{ts}.db"
    print(f"[4] 备份 {backup_path.name} ...")
    backup_path = db_snapshot.snapshot(DB, WORK, "backup_slde108", keep=2)
    print(f"    md5={md5_file(backup_path)}")

    conn.execute("begin immediate")
    conn.executemany(
        "INSERT INTO daily_market_cap (code,trade_date,circulating_mv,source_tag) VALUES (?,?,?,?) "
        "ON CONFLICT(code,trade_date) DO UPDATE SET circulating_mv=excluded.circulating_mv, "
        "source_tag=excluded.source_tag", buf)
    conn.commit()

    # 5) 更新 registry 覆盖起止
    max_td = max(missing_dates)
    conn.execute(
        "UPDATE data_source_registry SET cover_end=? WHERE name='daily_market_cap'", (max_td,))
    conn.commit()

    sig_after = table_sig(conn, "daily_market_cap")
    print(f"[5] after sig: {sig_after}")
    delta = sig_after["rows"] - sig_before["rows"]
    print(f"[6] 新增行数={delta}（预期 {len(buf)}）")
    conn.close()

    out = {"ts": ts, "mode": mode, "missing_dates": missing_dates,
           "computed": len(buf), "stats": stats,
           "sig_before": sig_before, "sig_after": sig_after,
           "delta_rows": delta, "backup_md5": md5_file(backup_path)}
    (WORK / f"market_cap_incr_{ts}.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[DONE] 留痕 market_cap_incr_{ts}.json")
    return out


if __name__ == "__main__":
    main()