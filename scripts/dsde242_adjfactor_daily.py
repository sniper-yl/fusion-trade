#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DS-DE-242 · 复权因子回补幂等日更入口（常态化，防每晚 20:00 dsde155 刷入后全 NULL 复发）。

职责（派单 §二 R-2.1）：
  每晚 dsde155 入库新交易日后（20:00），把 `stock_daily` 中该交易日及窗口内 adj_factor IS NULL
  的行用 **路线 A（本地 TDX gbbq，数据字典 §二 AD-012 唯一口径）** 回补。
  仅补 NULL 行，不重算已有值（幂等：同参数重跑 0 变更）。本脚本自身不写库——
  计算与六步写库（作用域守卫/备份/副本回验/单事务/前后指纹/锚点）全部复用
  scripts/dsde200_backfill_adjfactor_routeA.py（先例 SL-DE-129/SL-DE-130，R11 已过），
  禁第三套复权口径（硬规矩 11 / DS-DE-199 教训）。

窗口推导（关键口径，勿改错）：
  routeA 的连续性锚点日 = start 的**前一自然日**，且要求锚点日在库内有非空 adj_factor 行。
  若直接 start=end=最新交易日 D，锚点日落在 D-1，可能是周末/停牌无行情行 → 全票判无锚零写入。
  本入口先把 start 回推到「使锚点日 = 最近一个有非空 adj_factor 的交易日」：
      anchor_day = MAX(trade_date) WHERE adj_factor IS NOT NULL
      start      = anchor_day 的下一交易日（trade_calendar，is_open=1）
      end        = MAX(trade_date) FROM stock_daily（即最新入库日 D）
  这样单次跑同时补齐 anchor_day 之后所有 NULL 行（含 D 全量 + 零星遗留票），
  270 只全历史无因子票（在 anchor 后无行或无因子）继续 NULL 不动（宁缺不造，R1）。

用法：
  .venv/bin/python scripts/dsde242_adjfactor_daily.py            # 目标日=库内最新交易日
  .venv/bin/python scripts/dsde242_adjfactor_daily.py --end 2026-11-30
  .venv/bin/python scripts/dsde242_adjfactor_daily.py --out-dir data/dsde242 --phase-only main

退出码：0=成功（含 0 行可补）；2=前置不满足（无锚点/窗口倒挂/gbbq 不可用）。

进链（派单 R-2.2 选定方案 b）：独立 systemd timer 20:10（dsde155 20:00 之后、postclose 20:30 之前），
单元文件与命令清单见 data/dsde242/systemd_units/；不并入 daily_chain.yaml（链首跑 20:40 晚于
postclose 20:30，进链回补赶不上当日 postclose，N4 解锁失效——选型依据见交付件 §二）。
"""
from __future__ import annotations

import argparse
import sqlite3
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "fusiontrader.db"
ENTRY_ROUTE = ROOT / "scripts" / "dsde200_backfill_adjfactor_routeA.py"

# [DE-275 三层防护] 锁层 + 磁盘层公共模块
sys.path.insert(0, str(ROOT / "scripts"))
import _disk_guard  # noqa: E402
import _proc_lock   # noqa: E402


def derive_window(conn, end: str) -> tuple[str, str]:
    """返回 (start, anchor_day)：锚点日=库内最近一个有非空 adj_factor 的交易日；
    start=锚点日的**下一自然日**，使 routeA 的 start-1（自然日）正落在 anchor_day。

    关键（勿改回 next_calendar_day）：routeA 的连续性锚点日 = start 的前一**自然日**。
    若 start 取「锚点日下一交易日」，当锚点为周五、下一交易日为周一时，start-1=周日≠周五，
    routeA 找不到锚点 → 全票零写入（2026-12-01 首次跑即踩此坑，11-30 全 NULL 未补）。
    取「锚点日+1 自然日」后 start-1 恒等于 anchor_day，周末/节假日同样成立；
    窗口内非交易日在库内无行、.day 无 bar，routeA 自然忽略。"""
    anchor = conn.execute(
        "SELECT MAX(trade_date) FROM stock_daily WHERE adj_factor IS NOT NULL").fetchone()[0]
    if not anchor:
        raise SystemExit("[STOP] 库内无任何非空 adj_factor，锚点无从建立——不得造数，停手上报")
    start = (datetime.strptime(anchor, "%Y-%m-%d") + timedelta(days=1)).strftime("%Y-%m-%d")
    if start > end:
        # 最新数据日 <= 锚点日（或仅差非交易日无新行）：无缺口可补
        print(f"[skip] 锚点日 {anchor} 的下一自然日 {start} 已晚于目标日 {end}，无可补窗口（幂等空跑）", flush=True)
        return anchor, anchor
    return start, anchor


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(DB))
    ap.add_argument("--end", default=None, help="目标交易日（默认=库内 MAX(trade_date)）")
    ap.add_argument("--out-dir", default=str(ROOT / "data" / "dsde242"))
    ap.add_argument("--phase-only", default="main", choices=["main", "hist270", "both"])
    args = ap.parse_args()

    # [DE-275 锁层+磁盘层] 进程锁（与链/其他回补互斥）+ 写库前空间门槛
    _proc_lock.startup_guard("dsde242_adjfactor", dbs=[Path(args.db)])
    _disk_guard.abort_if_low_space("dsde242 复权回补写库前")

    db_path = Path(args.db)
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        end = args.end or conn.execute(
            "SELECT MAX(trade_date) FROM stock_daily").fetchone()[0]
        if not end:
            print("[skip] stock_daily 为空", flush=True)
            return 0
        start, anchor = derive_window(conn, end)
    finally:
        conn.close()
    if start == anchor:
        return 0

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    cmd = [sys.executable, "-u", str(ENTRY_ROUTE),
           "--phase", args.phase_only, "--start", start, "--end", end,
           "--db", str(db_path), "--out-dir", str(out_dir),
           # 【DS-DE-242 修复】必须 --ignore-checkpoint：否则复用 data/dsde200 的 done_main，
           # 同一批 code 首日写完后次日全被判「已完成」直接 continue，零写入（20:15 首次常态跑即 0 行根因）。
           "--ignore-checkpoint",
           # checkpoint 隔离到本单取证目录，绝不改写 dsde200 历史续算状态。
           "--ckpt-path", str(out_dir / "checkpoint.json")]
    print(f"[dsde242] window {start}~{end} (anchor={anchor}) -> routeA main", flush=True)
    print("[dsde242] cmd:", " ".join(cmd), flush=True)
    log_path = out_dir / f"daily_{ts}.log"
    with open(log_path, "a", encoding="utf-8") as lf:
        r = subprocess.run(cmd, cwd=str(ROOT), stdout=lf, stderr=subprocess.STDOUT, timeout=7200)
    print(f"[dsde242] routeA exit={r.returncode} log={log_path}", flush=True)
    return r.returncode


if __name__ == "__main__":
    sys.exit(main())
