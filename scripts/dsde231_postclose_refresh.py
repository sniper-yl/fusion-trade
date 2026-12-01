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

用法：python scripts/dsde231_postclose_refresh.py [--once]
"""
from __future__ import annotations

import json
import logging
import sqlite3
import subprocess
import sys
import time
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "fusiontrader.db"
LOG_DIR = ROOT / "data" / "dsde231"
LOG_DIR.mkdir(parents=True, exist_ok=True)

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


def main() -> int:
    td = date.today().isoformat()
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
    sys.exit(main())
