#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""SL-DE-108 · 补齐 stock_st_history 按日 ST as-of（11-01~最新交易日）

守门人授权（SL-191）：ST as-of 只到 10-30 且 baostock 不可达，用本地可用源补 ST 至月末。
本环境 tdxhy.cfg 缺位、incon.dat ST 标记可靠性存疑；而 stock_st_period（cninfo 公告权威源）
本身是本地可靠区间表，覆盖 11 月（11-19 派生 204 张 ST 票，与 10-30 按日表 193 张同量级）。
故从 stock_st_period 区间表派生按日 is_st，写入 stock_st_history，source_tag=cninfo_period_derived。
口径与既有 ST 一致：is_st=1 当 start_date<=td<=(end_date or ∞)。

不删不改已有行，只 UPSERT 缺失日期（幂等，重跑无副作用）。
用法：python scripts/slde108_st_history_incr.py [--apply]
  默认 dry-run 只读预演；--apply 才写库。
"""
import hashlib
import json
import sqlite3
import sys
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
START = "2026-11-01"


def md5_file(p: Path) -> str:
    h = hashlib.md5()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def table_sig(conn, t):
    n = conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
    max_td = conn.execute(f'SELECT MAX(trade_date) FROM "{t}"').fetchone()[0]
    st_nn = conn.execute(f'SELECT COUNT(*) FROM "{t}" WHERE is_st=1').fetchone()[0]
    return {"rows": n, "max_trade_date": max_td, "is_st_count": st_nn}


def main():
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    mode = "APPLY" if APPLY else "DRYRUN"
    print(f"=== SL-DE-108 ST 按日补齐 ({mode}) {ts} ===")
    _disk_guard.abort_if_low_space("slde108_st_history 写库前")

    conn = sqlite3.connect(str(DB), timeout=60)
    conn.execute("PRAGMA busy_timeout=60000")

    # 1) 取 >=START 且 stock_st_history 缺失的交易日
    have_dates = {r[0] for r in conn.execute("SELECT DISTINCT trade_date FROM stock_st_history")}
    cal_dates = [r[0] for r in conn.execute(
        "SELECT trade_date FROM trade_calendar WHERE is_open=1 AND trade_date>=? ORDER BY trade_date",
        (START,)).fetchall()]
    # 只处理有 stock_daily 行情的日期（universe 实际需要的）
    daily_dates = {r[0] for r in conn.execute(
        "SELECT DISTINCT trade_date FROM stock_daily WHERE trade_date>=?", (START,)).fetchall()}
    missing_dates = [d for d in cal_dates if d not in have_dates and d in daily_dates]
    print(f"[1] >=11-01 交易日中，stock_st_history 缺失 {len(missing_dates)} 日: {missing_dates}")
    if not missing_dates:
        print("    无缺失，无需补齐。")
        conn.close()
        return

    # 2) 载入 ST 区间（open-ended end_date=None 视为 ∞）
    periods = conn.execute(
        "SELECT code, start_date, end_date, status FROM stock_st_period").fetchall()
    print(f"[2] stock_st_period 区间 {len(periods)} 条")

    # 3) 逐日派生 is_st
    buf = []
    for td in missing_dates:
        for code, sd, ed, status in periods:
            if sd <= td and (ed is None or ed >= td):
                buf.append((code, td, 1, "cninfo_period_derived"))
    per_day = {}
    for code, td, isst, src in buf:
        per_day[td] = per_day.get(td, 0) + 1
    print(f"[3] 待写入 {len(buf)} 行；逐日 ST 数={per_day}")

    sig_before = table_sig(conn, "stock_st_history")
    print(f"[4] before sig: {sig_before}")

    if not APPLY:
        print("[DRYRUN] 仅预演，未写库。加 --apply 实际写入。")
        conn.close()
        return

    # 4) 备份 + 写库
    backup_path = WORK / f"backup_slde108_st_{ts}.db"
    print(f"[5] 备份 {backup_path.name} ...")
    backup_path = db_snapshot.snapshot(DB, WORK, "backup_slde108_st", keep=2)
    print(f"    md5={md5_file(backup_path)}")

    conn.execute("begin immediate")
    conn.executemany(
        "INSERT INTO stock_st_history (code,trade_date,is_st,source_tag) VALUES (?,?,?,?) "
        "ON CONFLICT(code,trade_date) DO UPDATE SET is_st=excluded.is_st, "
        "source_tag=excluded.source_tag", buf)
    conn.commit()

    # 5) 更新 registry
    max_td = max(missing_dates)
    conn.execute(
        "UPDATE data_source_registry SET cover_end=? WHERE name='stock_st_history'", (max_td,))
    conn.commit()

    sig_after = table_sig(conn, "stock_st_history")
    print(f"[6] after sig: {sig_after}")
    print(f"[7] 新增行数={sig_after['rows']-sig_before['rows']}（预期 {len(buf)}）")
    conn.close()

    out = {"ts": ts, "mode": mode, "missing_dates": missing_dates,
           "computed": len(buf), "per_day_st": per_day,
           "sig_before": sig_before, "sig_after": sig_after,
           "delta_rows": sig_after["rows"] - sig_before["rows"],
           "backup_md5": md5_file(backup_path)}
    (WORK / f"st_history_incr_{ts}.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[DONE] 留痕 st_history_incr_{ts}.json")
    return out


if __name__ == "__main__":
    main()