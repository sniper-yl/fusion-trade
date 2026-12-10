#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DS-DE-227 · 派生表日更编排（R-3 挂调度用）

收盘后触发，按链路顺序跑 4 个脚本：
  1. de080_derive_limit_marks.py   → data/de080/limit_marks.pkl
  2. de080_ingest_limit_marks.py   → stock_limit_up/lianban/zhaaban
  3. slde108_market_cap_incr.py    → daily_market_cap
  4. slde108_st_history_incr.py    → stock_st_history

交易日判定：查 trade_calendar（is_open=1 且当天有 stock_daily 行情）。
非交易日 → skip_non_trading_day 日志 + exit 0（不算失败，不算告警）。
交易日但 stock_daily 未入库（数据未同步）→ skip_no_data 日志 + exit 0（重试窗口后重跑）。

用法：python scripts/dsde227_derived_refresh.py [--once]
（--once 为 systemd 参数化占位，本脚本本就单次运行；保留以与现有 fusiontrader-* service 风格一致）
"""
from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "fusiontrader.db"
LOG_DIR = ROOT / "data" / "dsde227"
LOG_DIR.mkdir(parents=True, exist_ok=True)

CHAIN = [
    ("de080_derive", [sys.executable, "-u", str(ROOT / "scripts" / "de080_derive_limit_marks.py")]),
    ("de080_ingest", [sys.executable, "-u", str(ROOT / "scripts" / "de080_ingest_limit_marks.py")]),
    ("slde108_mcap", [sys.executable, "-u", str(ROOT / "scripts" / "slde108_market_cap_incr.py"), "--apply"]),
    ("slde108_sthist", [sys.executable, "-u", str(ROOT / "scripts" / "slde108_st_history_incr.py"), "--apply"]),
]


def log(msg: str) -> None:
    ts = datetime.now().isoformat(timespec="seconds")
    line = f"[{ts}] {msg}"
    print(line, flush=True)


def today_str() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def is_trading_day_with_data(conn_path: Path, td: str) -> tuple[bool, str]:
    """返回 (是否应执行, 原因)。判定优先级：
    1) 非交易日（trade_calendar 无此日或 is_open!=1）→ skip
    2) 交易日但 stock_daily 无行情行 → skip（数据未同步，等下次触发）
    3) 否则 → 执行
    """
    conn = sqlite3.connect(f"file:{conn_path}?mode=ro", uri=True)
    conn.execute("PRAGMA query_only=1")
    try:
        cal = conn.execute(
            "SELECT is_open FROM trade_calendar WHERE trade_date=?", (td,)
        ).fetchone()
        if cal is None or cal[0] != 1:
            return False, "skip_non_trading_day"
        n = conn.execute("SELECT COUNT(*) FROM stock_daily WHERE trade_date=?", (td,)).fetchone()[0]
        if n == 0:
            return False, "skip_no_data"
        return True, f"run_trading_day(n={n})"
    finally:
        conn.close()


def main() -> int:
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    # DS-DE-288：daily-chain `--trade-date` 显式目标日透传；scheduled 默认今天。
    td = (os.environ.get("DS_DE_TRADE_DATE") or today_str()).strip()
    log(f"=== DS-DE-227 派生表日更编排 start td={td} ts={ts} ===")

    import sqlite3  # 延迟 import，让 --help 也能跑
    ok, reason = is_trading_day_with_data(DB, td)
    log(f"交易日判定: {reason}")
    if not ok:
        (LOG_DIR / f"refresh_{ts}.json").write_text(
            json.dumps({"ts": ts, "td": td, "result": reason}, ensure_ascii=False),
            encoding="utf-8",
        )
        log(f"[EXIT 0] {reason}（不算失败）")
        return 0

    results = []
    overall_ok = True
    # DS-DE-288：透传 DS_DE_TRADE_DATE 到子脚本（de080/slde108），避免子脚本默认今天
    sub_env = {**os.environ, "DS_DE_TRADE_DATE": td}
    for name, cmd in CHAIN:
        log(f"[chain] {name} start")
        t0 = time.time()
        r = subprocess.run(cmd, capture_output=True, text=True, cwd=str(ROOT), env=sub_env)
        el = time.time() - t0
        ok_one = r.returncode == 0
        results.append({"step": name, "rc": r.returncode, "elapsed_s": round(el, 1),
                        "stdout_tail": r.stdout[-500:], "stderr_tail": r.stderr[-500:]})
        log(f"[chain] {name} rc={r.returncode} elapsed={el:.1f}s")
        if not ok_one:
            overall_ok = False
            log(f"[chain] {name} FAILED, 后续步骤继续（脚本各自幂等，单步失败不阻塞他步）")

    out = {"ts": ts, "td": td, "result": "run_trading_day", "overall_ok": overall_ok,
           "steps": results}
    (LOG_DIR / f"refresh_{ts}.json").write_text(json.dumps(out, ensure_ascii=False, indent=2),
                                                encoding="utf-8")
    log(f"=== done overall_ok={overall_ok} ===")
    return 0 if overall_ok else 1


if __name__ == "__main__":
    sys.exit(main())
