#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""盘中实时行情轮询脚本（DS-DEV-011 · 块 A）。

职责：每轮调用 RealtimeService.fetch_l1_l3 抓 L1 报价 → 走 indicators_bridge
唯一入口（R4）算实时指标 → UPSERT 写 store_sys_realtime.db.realtime_daily_snapshot。
零写生产库 fusiontrader.db；降级显式告知写 agent 侧日志（N-5/B62-02）；
不判 gate、不触 OOS、不升 admission（DS-DEV-011 硬边界）。

用法：
  python scripts/rt_realtime_poll.py --once --dry-run   # 打印拟写数据，不写库
  python scripts/rt_realtime_poll.py --once --execute   # 单次实跑写库
  python scripts/rt_realtime_poll.py --loop             # 盘中循环轮询（计划任务用）
"""
from __future__ import annotations

import json
import logging
import sqlite3
import sys
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(r"D:/文档/WorkBuddy/FusionTrader")
PROD_DB = ROOT / "data" / "fusiontrader.db"
RT_DB = ROOT / "data" / "store_sys_realtime.db"
LOG_DIR = ROOT / "data" / "rt_poll_log"          # 降级事件 agent 侧日志（B62-02，不上页面）
DEPLOY_DIR = ROOT / "data" / "dsdev011"
CST = timezone(timedelta(hours=8))
POLL_INTERVAL_S = 4.0                            # 校准值：DE-053 实测刷新 3s + 新鲜阈值 5s，取 4s 落在 3~5s 区间
SESSION_START, SESSION_END = "09:25", "15:05"    # 计划任务运行窗口

sys.path.insert(0, str(ROOT))

from src.data.realtime.indicators_bridge import (   # noqa: E402
    compute_realtime_indicators, BarRejected,
)
from src.data.realtime.service import FetchResult   # noqa: E402
from src.data.realtime.quote import StockQuote      # noqa: E402
from src.data.realtime import service as rt_service # noqa: E402
from src.proxy.config_loader import load_pool       # noqa: E402
from src.proxy.health import HealthMonitor          # noqa: E402

# 复用 DS-DE-131 落地的 get_signal_direction（DS-AR-058 四项口径，R7 复用不改）
sys.path.insert(0, str(ROOT / "scripts"))
from r5_realtime_snapshot import get_signal_direction  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("rt_poll")


# ---------------------------------------------------------------------------
# 降级事件落 agent 侧日志（N-5：显式告知，不上用户页面）
# ---------------------------------------------------------------------------
def dump_degradation(event, where: str) -> dict:
    """降级事件落 agent 侧日志（N-5：显式告知，不上用户页面）。

    返回 {"logged": bool, "dedup": bool}：
      * 真实状态迁移（from_state != to_state）→ 落日志，logged=True；
      * 空操作事件（from_state == to_state，即"已处于 X 忽略降级"）→ 去重不落盘，
        仅计数（N-5 去重机制本身设计：同态重复告知属噪音，不刷盘）。
    """
    if event is None:
        return {"logged": False, "dedup": False}
    from_s = getattr(event, "from_state", None)
    to_s = getattr(event, "to_state", None)
    reason = getattr(event, "reason", str(event))
    if from_s is not None and to_s is not None and from_s == to_s:
        return {"logged": False, "dedup": True}   # 空操作，去重
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(CST).strftime("%Y%m%d_%H%M%S")
    payload = {
        "ran_at": datetime.now(CST).isoformat(timespec="seconds"),
        "where": where,
        "from_state": str(from_s), "to_state": str(to_s),
        "reason": reason,
    }
    (LOG_DIR / f"degrade_{ts}.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    log.warning("[N-5 降级] %s → 已写 agent 侧日志 %s", reason, where)
    return {"logged": True, "dedup": False}


def build_service():
    """构造 RealtimeService（transport + freshness + degradation）。"""
    pool = load_pool(ROOT / "config" / "proxy_pool.yaml")
    health = HealthMonitor(pool.health)
    return rt_service.make_realtime_service(pool, health)


def load_codes(rconn: sqlite3.Connection) -> list:
    """标的列表：优先当日快照已有 code；空则回退 universe_snapshot 当期 included=1。"""
    today = datetime.now(CST).strftime("%Y-%m-%d")
    codes = [r[0] for r in rconn.execute(
        "SELECT DISTINCT code FROM realtime_daily_snapshot WHERE trade_date=?", (today,))]
    if codes:
        return sorted(codes)
    pconn = sqlite3.connect(f"file:{PROD_DB}?mode=ro", uri=True)
    try:
        uni = pconn.execute(
            "SELECT MAX(rebalance_date) FROM universe_snapshot WHERE included=1").fetchone()[0]
        return [r[0] for r in pconn.execute(
            "SELECT code FROM universe_snapshot WHERE rebalance_date=? AND included=1", (uni,))]
    finally:
        pconn.close()


def load_adj_factor(pconn: sqlite3.Connection, code: str, trade_date: str):
    """adj_factor：当日非空取当日；否则取该票最近非空值（R1 禁造数，缺失返回 None）。"""
    v = pconn.execute(
        "SELECT adj_factor FROM stock_daily WHERE code=? AND trade_date=? AND adj_factor IS NOT NULL",
        (code, trade_date)).fetchone()
    if v:
        return v[0]
    v = pconn.execute(
        "SELECT adj_factor FROM stock_daily WHERE code=? AND adj_factor IS NOT NULL "
        "ORDER BY trade_date DESC LIMIT 1", (code,)).fetchone()
    return v[0] if v else None


def load_hist(pconn: sqlite3.Connection, code: str):
    rows = pconn.execute(
        "SELECT trade_date, open, high, low, close, volume, amount FROM stock_daily "
        "WHERE code=? ORDER BY trade_date", (code,)).fetchall()
    import pandas as pd
    return pd.DataFrame(rows, columns=["trade_date", "open", "high", "low", "close", "volume", "amount"])


def poll_once(service, rconn: sqlite3.Connection, pconn: sqlite3.Connection,
              dry_run: bool, batch_size: int = 50) -> dict:
    """单轮：抓全量标的 L1 → 算指标 → UPSERT。返回汇总 dict。"""
    trade_date = datetime.now(CST).strftime("%Y-%m-%d")
    codes = load_codes(rconn)
    written = failed = 0
    notes = {}
    degrade_events = []
    degrade_logged = degrade_dedup = 0

    for i in range(0, len(codes), batch_size):
        batch = codes[i:i + batch_size]
        res = service.fetch_l1_l3(batch)
        if res.degradation_event is not None:
            st = dump_degradation(res.degradation_event, f"batch_{i//batch_size}")
            if st["logged"]:
                degrade_logged += 1
                degrade_events.append(getattr(res.degradation_event, "reason", str(res.degradation_event)))
            elif st["dedup"]:
                degrade_dedup += 1

        if not res.quotes:
            for c in batch:
                notes[c] = "fetch_empty: " + ("; ".join(res.errors) if res.errors else "no quote")
                failed += 1
            continue

        by_code = {q.code: q for q in res.quotes}
        for c in batch:
            q = by_code.get(c)
            if q is None:
                notes[c] = "not_in_fetch_result"
                failed += 1
                continue
            hist_df = load_hist(pconn, c)
            fetch_result = FetchResult(quotes=[q], source=res.source)
            try:
                br = compute_realtime_indicators(fetch_result, hist_df, c, trade_date=trade_date)
            except BarRejected as e:
                notes[c] = f"BarRejected: {e.reason}"
                failed += 1
                continue
            except Exception as e:  # noqa: BLE001
                notes[c] = f"bridge_error: {type(e).__name__}: {e}"
                failed += 1
                continue

            import pandas as pd
            factor_json = {}
            for k, series in (br.factors or {}).items():
                try:
                    v = series.iloc[-1] if hasattr(series, "iloc") else series
                    factor_json[k] = None if v is None or (isinstance(v, float) and pd.isna(v)) else float(v)
                except Exception:
                    factor_json[k] = None

            adjf = load_adj_factor(pconn, c, trade_date)
            prev_close = None
            if len(hist_df) >= 2:
                prev_close = float(hist_df["close"].iloc[-2])
            signal_direction = get_signal_direction(c, trade_date, float(q.price), prev_close, pconn)

            # L3 一档盘口（新浪源仅 L1，bid/ask 常缺）→ 落 note JSON 扩展，不越权改表 schema
            l3 = {"bid1_price": q.bid1_price, "bid1_volume": q.bid1_volume,
                  "ask1_price": q.ask1_price, "ask1_volume": q.ask1_volume,
                  "n_factors": len(factor_json), "bridge_source": br.source,
                  "bar_action": br.bar_action}

            if dry_run:
                written += 1
                notes[c] = {"price": q.price, "volume": q.volume, "amount": q.amount,
                            "signal_direction": signal_direction, "adj_factor": adjf,
                            "n_factors": len(factor_json)}
                continue

            now_iso = datetime.now(CST).isoformat(timespec="seconds")
            rconn.execute(
                """INSERT INTO realtime_daily_snapshot
                   (code, trade_date, open, high, low, close, volume, amount, quote_ts, adj_factor,
                    factor_json, signal_direction, source, level_tag, vendor, ingested_at, note)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                   ON CONFLICT(code, trade_date) DO UPDATE SET
                     open=excluded.open, high=excluded.high, low=excluded.low, close=excluded.close,
                     volume=excluded.volume, amount=excluded.amount, quote_ts=excluded.quote_ts,
                     adj_factor=excluded.adj_factor, factor_json=excluded.factor_json,
                     signal_direction=excluded.signal_direction, source=excluded.source,
                     level_tag=excluded.level_tag, vendor=excluded.vendor,
                     ingested_at=excluded.ingested_at, note=excluded.note""",
                (c, trade_date, q.open, q.high, q.low, q.price, q.volume, q.amount, q.timestamp, adjf,
                 json.dumps(factor_json), signal_direction, res.source, "advice", "sina_realtime", now_iso,
                 json.dumps(l3, ensure_ascii=False)))
            written += 1

    if not dry_run:
        rconn.execute("DELETE FROM realtime_daily_snapshot WHERE trade_date < date('now', '-30 days')")
        rconn.commit()

    total = len(codes)
    return {
        "ran_at": datetime.now(CST).isoformat(timespec="seconds"),
        "trade_date": trade_date, "dry_run": dry_run,
        "source": (res.source if codes else "no_batch"),
        "pool_total": total, "written": written, "failed": failed,
        "coverage": round(written / total, 4) if total else 0,
        "degrade_events": degrade_events,
        "degrade_logged": degrade_logged,
        "degrade_dedup": degrade_dedup,
        "notes_sample": dict(list(notes.items())[:10]),
    }


def main(argv) -> int:
    once = "--once" in argv
    loop = "--loop" in argv
    dry_run = "--dry-run" in argv
    execute = "--execute" in argv
    if not (once or loop):
        print("用法：--once --dry-run | --once --execute | --loop")
        return 2
    if loop and (dry_run or execute):
        print("错误：--loop 不能与 --dry-run/--execute 同用")
        return 2

    service = build_service()
    rconn = sqlite3.connect(str(RT_DB))
    rconn.execute("PRAGMA busy_timeout=60000")
    pconn = sqlite3.connect(f"file:{PROD_DB}?mode=ro", uri=True)

    exit_code = 0
    try:
        if once:
            summary = poll_once(service, rconn, pconn, dry_run=dry_run)
            DEPLOY_DIR.mkdir(parents=True, exist_ok=True)
            tag = "dryrun" if dry_run else "execute"
            (DEPLOY_DIR / f"{tag}.json").write_text(
                json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
            print(json.dumps(summary, ensure_ascii=False, indent=2))
            # 退出码：盘中全部不可达 → 1；盘后/非交易时段全失败属预期降级（收盘无实时报价）→ 0；
            # 部分成功或降级但有产出 → 0（降级已写 agent 侧日志）。
            hm = datetime.now(CST).strftime("%H:%M")
            in_session = SESSION_START <= hm <= SESSION_END
            if summary["written"] == 0 and summary["failed"] > 0 and in_session:
                exit_code = 1
            elif summary["written"] == 0 and summary["failed"] > 0:
                log.info("盘后/非交易时段无实时报价，预期降级，退出码 0（%d 个标的未写入）", summary["failed"])
        else:
            while True:
                hm = datetime.now(CST).strftime("%H:%M")
                if not (SESSION_START <= hm <= SESSION_END):
                    log.info("非交易时段（%s，窗口 %s-%s），休眠 60s", hm, SESSION_START, SESSION_END)
                    time.sleep(60)
                    continue
                summary = poll_once(service, rconn, pconn, dry_run=False)
                log.info("轮询：%s", json.dumps({k: summary[k] for k in ("written", "failed", "source")}, ensure_ascii=False))
                time.sleep(POLL_INTERVAL_S)
    finally:
        rconn.close()
        pconn.close()
    return exit_code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
