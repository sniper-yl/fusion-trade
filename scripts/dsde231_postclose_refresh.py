#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DS-DE-231 · postclose pipeline 编排（选股+信号日更）

职责：
  1. 交易日 gate（查 trade_calendar，非交易日 skip exit 0）
  2. 从 universe_snapshot 取 included=1 最新期全量 codes
  3. 调用 src.selection.pipeline 的选股+信号流水线（写 PROD selection_results/signals）
  4. 取证落 data/dsde231/

R1 红线：pipeline 产出基于真实因子/ICIR 计算；因子池空或 ICIR 无值导致 0 产出时，
        如实产出 0 行 + 日志说明，不得造数。

用法：python scripts/dsde231_postclose_refresh.py [--check-only]
  --check-only  只跑交易日 gate + adj 就绪门，不调用流水线（用于就绪性核验）
"""
from __future__ import annotations

import json
import logging
import argparse
import sqlite3
import subprocess
import sys
import time
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# [DE-275 三层防护] 锁层 + 磁盘层（盘后刷新链与 daily-chain 并发撞锁防护）
sys.path.insert(0, str(ROOT / "scripts"))
import _disk_guard  # noqa: E402
import _proc_lock   # noqa: E402
DB = ROOT / "data" / "fusiontrader.db"
LOG_DIR = ROOT / "data" / "dsde231"
LOG_DIR.mkdir(parents=True, exist_ok=True)

# DS-DE-242 市场级成熟度门槛：目标日 adj_factor 非空数 < 5000 视为「未就绪」，
# 禁止以 0 只/1 只结果冒充成功（DS-DE-249 R-2，不得调低/绕过）。
ADJ_READY_MIN = 5000
# DS-DE-288：daily-chain 20:40 触发时，adjfactor 可能仍在补当日因子。
# 只延长等待，不降低 ADJ_READY_MIN、不跳过就绪门；轮询等待而不是一次性睡到失败。
ADJ_READY_WAIT_SECONDS = 1200
ADJ_READY_POLL_SECONDS = 30

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler(LOG_DIR / f"refresh_{datetime.now().strftime('%Y%m%d')}.log"),
        logging.StreamHandler(sys.stdout),
    ],
)
log = logging.getLogger("dsde231")


def is_trading_day(td: str) -> tuple[bool, str]:
    """查 trade_calendar 判定交易日（禁 weekday()，参照 DS-DE-228 防线）。"""
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    con.execute("PRAGMA query_only=1")
    try:
        r = con.execute("SELECT is_open FROM trade_calendar WHERE trade_date=?", (td,)).fetchone()
        if r is None:
            return False, "not_in_calendar"
        if r[0] != 1:
            return False, f"is_open={r[0]}"
        return True, "is_open=1"
    finally:
        con.close()


def get_universe_codes() -> list[str]:
    """从 universe_snapshot 取 included=1 最新期的全量 codes。"""
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    con.execute("PRAGMA query_only=1")
    try:
        latest = con.execute(
            "SELECT MAX(rebalance_date) FROM universe_snapshot WHERE included=1"
        ).fetchone()[0]
        # 【R1 防线】pipeline load_hfq 检查全历史 adj_factor 不能有 NULL，
        #   预过滤：只取 universe 中全历史 adj_factor 从未有 NULL 的票。
        rows = con.execute(
            "SELECT u.code FROM universe_snapshot u "
            "WHERE u.included=1 AND u.rebalance_date=? "
            "AND u.code NOT IN (SELECT DISTINCT code FROM stock_daily WHERE adj_factor IS NULL) "
            "ORDER BY u.code",
            (latest,),
        ).fetchall()
        all_codes = [r[0] for r in con.execute(
            "SELECT code FROM universe_snapshot WHERE included=1 AND rebalance_date=? ORDER BY code",
            (latest,),
        ).fetchall()]
        codes = [r[0] for r in rows]
        log.info(f"universe codes: {len(codes)}/{len(all_codes)} (rebalance_date={latest}, "
                 f"adj_factor filter dropped {len(all_codes)-len(codes)})")
        return codes
    finally:
        con.close()


def adj_ready(td: str) -> tuple[bool, int, int]:
    """adj 就绪门（DS-DE-249 R-2）：目标日 stock_daily 总数=0 或 adj 非空 < ADJ_READY_MIN → 未就绪。"""
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    con.execute("PRAGMA query_only=1")
    try:
        total = con.execute(
            "SELECT COUNT(*) FROM stock_daily WHERE trade_date=?", (td,)).fetchone()[0]
        filled = con.execute(
            "SELECT COUNT(*) FROM stock_daily WHERE trade_date=? AND adj_factor IS NOT NULL",
            (td,)).fetchone()[0]
        return (total > 0 and filled >= ADJ_READY_MIN), total, filled
    finally:
        con.close()


def main(check_only: bool = False, trade_date: str = None) -> int:
    # [DE-275 锁层+磁盘层] 与 daily-chain/fundflow 并发撞锁防护 + 写库前空间门槛
    _proc_lock.startup_guard("postclose_refresh",
                             dbs=[ROOT / "data" / "fusiontrader.db"])
    _disk_guard.abort_if_low_space("dsde231 盘后刷新写库前")
    if trade_date:
        td = trade_date
    else:
        # 自动查找数据库中最新的交易日期
        con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
        try:
            r = con.execute("SELECT MAX(trade_date) FROM stock_daily").fetchone()
            td = r[0] if r and r[0] else date.today().isoformat()
        finally:
            con.close()
    log.info(f"=== DS-DE-231 postclose refresh start td={td} ===")
    log.info(f"=== DS-DE-231 postclose refresh start td={td} ===")

    ok, reason = is_trading_day(td)
    if not ok:
        log.warning(f"[skip_non_trading_day] {td}: {reason}，exit 0")
        (LOG_DIR / f"skip_{datetime.now().strftime('%Y%m%d')}.json").write_text(
            json.dumps({"td": td, "result": "skip_non_trading_day", "reason": reason},
                       ensure_ascii=False),
            encoding="utf-8",
        )
        return 0

    # 【DS-DE-249 R-2】adj 就绪门：数据不就绪不跑，不得以 0 只/1 只冒充成功。
    # 韧性修复：adjfactor timer 完成时间可能晚于 daily-chain 启动（时序竞争），
    #   DS-DE-288：轮询等待最多 ADJ_READY_WAIT_SECONDS，仍不就绪才判 NOT_READY。
    ready, total_rows, filled_rows = adj_ready(td)
    if not ready:
        log.warning(f"[WAIT] {td} adj 未就绪（总数={total_rows}，非空={filled_rows} < {ADJ_READY_MIN}），"
                    f"最多等待 {ADJ_READY_WAIT_SECONDS}s，每 {ADJ_READY_POLL_SECONDS}s 重查（时序竞争韧性）")
        deadline = time.monotonic() + max(0, ADJ_READY_WAIT_SECONDS)
        while not ready:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            time.sleep(min(ADJ_READY_POLL_SECONDS, remaining))
            ready, total_rows, filled_rows = adj_ready(td)
    if not ready:
        ts = datetime.now().strftime('%Y%m%d_%H%M%S')
        log.error(f"[NOT_READY] {td} adj 未就绪（重查后）：stock_daily 总数={total_rows}，"
                  f"adj 非空={filled_rows} < 门槛 {ADJ_READY_MIN}，exit 1，不调用流水线")
        (LOG_DIR / f"not_ready_{ts}.json").write_text(
            json.dumps({"td": td, "result": "not_ready", "total_rows": total_rows,
                        "filled_rows": filled_rows, "threshold": ADJ_READY_MIN,
                        "note": "DS-DE-249 R-2 数据不就绪不跑，禁以 0/1 只冒充成功；已在有限窗口内重试"},
                       ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return 1
    log.info(f"[READY] {td} adj 就绪：总数={total_rows}，非空={filled_rows} >= {ADJ_READY_MIN}")
    if check_only:
        log.info("[check-only] 就绪门通过，按参数不调用流水线，exit 0")
        return 0

    codes = get_universe_codes()
    if not codes:
        log.warning("[R1] universe codes 为空，如实产出 0 行（不造数）")
        (LOG_DIR / f"empty_universe_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json").write_text(
            json.dumps({"td": td, "result": "empty_universe", "note": "R1 禁造数"},
                       ensure_ascii=False),
            encoding="utf-8",
        )
        return 0

    # 调用 pipeline
    cmd = [
        sys.executable, "-m", "src.selection.pipeline",
        "--codes", *codes,
        "--top-n", "30",
    ]
    log.info(f"[pipeline] running: {' '.join(cmd[:8])} ... ({len(codes)} codes)")
    t0 = time.time()
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=str(ROOT))
    el = time.time() - t0
    log.info(f"[pipeline] rc={r.returncode} elapsed={el:.1f}s")

    # 写取证
    evidence = {
        "td": td, "codes_count": len(codes), "rc": r.returncode, "elapsed_s": round(el, 1),
        "stdout_tail": r.stdout[-2000:], "stderr_tail": r.stderr[-2000:],
    }
    (LOG_DIR / f"pipeline_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json").write_text(
        json.dumps(evidence, ensure_ascii=False, indent=2), encoding="utf-8")

    if r.returncode != 0:
        log.error(f"[pipeline] FAILED rc={r.returncode}")
        return 1

    log.info("=== done ===")
    return 0


if __name__ == "__main__":
    sys.exit(main(check_only="--check-only" in sys.argv))
