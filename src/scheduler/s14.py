"""系统线第二批 (DS-DEV-003 / C-5)：S14 自动化调度 + 模拟成交自动生成。

线别：系统线（AD-026 双线并行：本模块不挂 gate1 前置、不写生产库、不产出买卖指令/信号方向）。

职责：
  * 调度：start_scheduler(interval_minutes) 在后台守护线程按固定间隔触发自动运行；
         亦可由 web/server.py 的 /api/s14/auto-run 按需触发（二者共用 s14_auto_run）。
  * 自动模拟成交：复用 web/ 第一批 MVP 已落地的 source=simulated 三态机制
    （src.trades.logger.record_trade / record_abandoned / snapshot_positions 均标记 source=simulated）。
  * 数据口径：仅用生产库只读行情（pipeline.load_hfq 单点）；entry=最新收盘、exit=其後第
    EXIT_LOOKAHEAD 个交易日收盘（真实数据，不虚构）；数据不足时落 持仓 快照或 放弃 记录，
    三种状态按「数据可得性」透明分流，不臆造方向、不造数。
  * 边界（验收 6 / 派单 §五）：模拟成交仅作研究参考占位（页面固定「未校准，仅供研究」），
    不得作为策略验证通过凭证；不输出买卖指令/信号方向/IC/门槛判定/通过率；不写生产库（只写模拟库）。
"""
import os
import sys
import sqlite3
import datetime
import threading

try:
    from src.data.storage import init_schema
    from src.factors import pipeline
    from src.selection import engine as selection_engine
    from src.signals import generator as signal_generator
    from src.trades import logger as trade_logger
except ImportError:  # pragma: no cover
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from src.data.storage import init_schema
    from src.factors import pipeline
    from src.selection import engine as selection_engine
    from src.signals import generator as signal_generator
    from src.trades import logger as trade_logger

PROD_DB = "data/fusiontrader.db"          # 只读，零改动
SIM_DB = "data/fusiontrader_sim.db"       # 独立新库，可写
UNVERIFIED = selection_engine.UNVERIFIED_TEXT  # 「未校准，仅供研究」（engine.py:29 单一源）
LINE = "系统线 · 盘后单管线 · S14"

# 模拟成交观察窗口：仅用于从真实行情派生 entry/exit，不虚构价格（R1 不造数）
EXIT_LOOKAHEAD = 5


def _readonly_conn(prod_db):
    """生产库只读连接（硬约束：mode=ro + query_only）。"""
    conn = sqlite3.connect("file:" + prod_db.replace("\\", "/") + "?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only=ON")
    return conn


def _latest_close_and_exit(code, prod_db, reb):
    """取该票在 reb（含）之前最新收盘（entry）与其后第 EXIT_LOOKAHEAD 个交易日收盘（exit）。

    真实数据，不虚构（R1 不造数）。as-of 语义：以 rebalance_date 为模拟时点，
    entry=reb 当日或之前最近收盘，exit=reb 之后第 5 个交易日收盘（真实数据边界内）。
    返回 ((entry_date, entry_price), (exit_date, exit_price))；任一缺失为 None。
    """
    try:
        hfq = pipeline.load_hfq(code, prod_db)
    except Exception:
        return (None, None), (None, None)
    if hfq is None or len(hfq) == 0:
        return (None, None), (None, None)
    hfq = hfq.sort_values("trade_date").reset_index(drop=True)
    at_or_before = hfq[hfq["trade_date"] <= reb]
    if at_or_before.empty:
        return (None, None), (None, None)
    last = at_or_before.iloc[-1]
    entry_date = str(last["trade_date"])
    entry_price = float(last["close"])
    future = hfq[hfq["trade_date"] > reb]
    if len(future) >= EXIT_LOOKAHEAD:
        ext = future.iloc[EXIT_LOOKAHEAD - 1]
        exit_date = str(ext["trade_date"])
        exit_price = float(ext["close"])
    else:
        exit_date, exit_price = None, None
    return (entry_date, entry_price), (exit_date, exit_price)


def run_postclose(prod_db, n_codes=30, rebalance_date=None):
    """只读盘后计算（复用 MVP 链路），返回代码清单 / 因子面板 / asof / 调仓期。

    不调用 selection.run / signals.persist（两者会写生产库）。不可达时返回 None（不造数）。
    """
    conn = _readonly_conn(prod_db)
    rds = [r[0] for r in conn.execute(
        "SELECT DISTINCT rebalance_date FROM universe_snapshot ORDER BY rebalance_date"
    ).fetchall()]
    if not rds:
        conn.close()
        return None
    reb = rebalance_date or rds[-1]
    codes = [r[0] for r in conn.execute(
        """SELECT DISTINCT u.code FROM universe_snapshot u
           WHERE u.rebalance_date=? AND u.included=1
             AND u.code IN (SELECT code FROM stock_daily GROUP BY code
                            HAVING SUM(adj_factor IS NULL)=0)
           ORDER BY u.code LIMIT ?""",
        (reb, n_codes),
    ).fetchall()]
    conn.close()
    if len(codes) < 2:
        # 如实登记不可达，不虚构结果（AD-025 闸 1）
        return None
    panel, asof_dates = selection_engine._load_latest_factor_values(codes, prod_db)
    # SL-DEV-066（SL-AR-043 §3.2）：显式传 as_of=本轮调仓日；仅 label=="admitted" 且
    # 行 factor_status=="admitted" 才 generate_signals（pending → 0 条有效信号）。
    scored, sel_label, _weights = selection_engine.compute_scores(
        panel, prod_db, top_n=len(codes), as_of=reb
    )
    admitted_rows = [
        r for r in scored.to_dict("records")
        if r.get("factor_status") == "admitted"
    ]
    internal_signals = (
        signal_generator.generate_signals(admitted_rows)
        if sel_label == "admitted" and admitted_rows else []
    )
    return {
        "codes": codes,
        "panel": panel,
        "asof": asof_dates,
        "reb": reb,
        "n_internal_signals": len(internal_signals),
    }


def generate_sim_trades(sim_db, postclose, prod_db, run_id):
    """把盘后候选自动生成模拟成交（source=simulated，三态），落独立模拟库。

    三态分流（按「真实数据可得性」透明判定，不臆造方向）：
      * 成交：entry/exit 均取自真实行情 -> record_trade（execution_status=按提示执行，研究参考占位）。
      * 持仓：仅有 entry、无未来 exit（真实数据边界）-> snapshot_positions（开仓观察）。
      * 放弃：无复权收盘价（真实数据不足）-> record_abandoned（研究参考放弃，source=simulated）。
    不写入 violation_flag（DS-DEV-002：历史不补值、开发不判定违规口径）；不写生产库。
    """
    init_schema(sim_db)  # 确保 sim 库有 trade_log / position_snapshot / trade_abandoned
    codes = postclose["codes"]
    reb = postclose["reb"]
    created = {"filled": 0, "holding": 0, "abandoned": 0}
    for code in codes:
        (entry_date, entry_price), (exit_date, exit_price) = _latest_close_and_exit(code, prod_db, reb)
        if entry_price is None:
            # 放弃：真实数据不足，研究参考放弃，不虚构
            trade_logger.record_abandoned(
                code=code, signal_date=reb, signal_type="research_ref",
                confidence=None, trigger_factor=None,
                reason_abandoned="无复权收盘价·S14 自动模拟研究参考放弃（非买卖指令）",
                run_id=run_id, source="simulated", db_path=sim_db,
            )
            created["abandoned"] += 1
            continue
        if exit_date is not None:
            # 成交：entry/exit 均取自真实行情，模拟成交（研究参考占位，非买卖指令）
            trade_logger.record_trade(
                code=code, signal_date=reb, entry_date=entry_date, exit_date=exit_date,
                entry_price=entry_price, exit_price=exit_price, quantity=100,
                mae=0.0, mfe=0.0, cost=0.0, planned_price=entry_price,
                actual_price=entry_price, execution_status="按提示执行",
                decision_basis="S14 自动模拟·研究参考（未验证，非买卖指令）",
                source="simulated", direction="long", run_id=run_id,
                allow_low_cost=True, db_path=sim_db,
            )
            created["filled"] += 1
        else:
            # 持仓：仅有 entry 无未来 exit（真实数据边界），落持仓快照（研究参考）
            trade_logger.snapshot_positions(
                [{"code": code, "quantity": 100, "cost_price": entry_price,
                  "close_price": entry_price}],
                run_id=run_id, snapshot_date=entry_date, source="simulated", db_path=sim_db,
            )
            created["holding"] += 1
    return created


def s14_auto_run(n_codes=30, rebalance_date=None, prod_db=PROD_DB, sim_db=SIM_DB):
    """S14 自动运行主入口：盘后只读计算 -> 落 postclose_runs 留证 -> 自动生成模拟成交（三态）。

    返回结构化结果；不可达时返回 ok=False（不造数）。
    """
    postclose = run_postclose(prod_db, n_codes=n_codes, rebalance_date=rebalance_date)
    if postclose is None:
        return {"ok": False, "reason": "可读复权样本不足 2 只；本轮不产出结果，不造数",
                "verification_status": UNVERIFIED}
    run_id = "S14-" + datetime.datetime.now().strftime("%Y%m%d%H%M%S")
    # 运行留证落独立模拟库（不写生产库）
    conn = sqlite3.connect(sim_db)
    conn.execute(
        """INSERT INTO postclose_runs
           (run_id,ts,asof,rebalance_date,n_codes,n_factors,n_internal_signals,
            selection_module,signals_module,weights_mode,verification_status,source,note)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (run_id, datetime.datetime.now().isoformat(timespec="seconds"),
         max(postclose["asof"].values()) if postclose["asof"] else None, postclose["reb"],
         len(postclose["codes"]), len(postclose["panel"]), postclose["n_internal_signals"],
         "src.selection.engine._load_latest_factor_values + compute_scores",
         "src.signals.generator.generate_signals", "全因子等权 1/N（未改动）",
         UNVERIFIED, "simulated", "S14 自动模拟成交生成（研究参考占位，非买卖指令）"),
    )
    conn.commit()
    conn.close()
    created = generate_sim_trades(sim_db, postclose, prod_db, run_id)
    return {
        "ok": True,
        "run_id": run_id,
        "rebalance_date": postclose["reb"],
        "n_codes": len(postclose["codes"]),
        "three_state": created,
        "verification_status": UNVERIFIED,
    }


# ----------------------------------------------------------------------------
# 自动化调度（后台守护线程，按固定间隔触发 s14_auto_run）
# ----------------------------------------------------------------------------
_sched_timer = None
_sched_lock = threading.Lock()


def _scheduler_loop(interval_minutes):
    try:
        s14_auto_run()
    except Exception:
        # 调度失败不阻塞主线程：打印堆栈（不写生产库、不静默吞掉）
        import traceback
        traceback.print_exc()
    finally:
        global _sched_timer
        with _sched_lock:
            _sched_timer = threading.Timer(
                interval_minutes * 60, _scheduler_loop, args=(interval_minutes,)
            )
            _sched_timer.daemon = True
            _sched_timer.start()


def start_scheduler(interval_minutes=1440, auto_start=False):
    """S14 自动化调度：后台线程按固定间隔触发 s14_auto_run。

    auto_start=False 时仅完成模块注册，不立即启动（由部署/运维按需调用
    start_scheduler(auto_start=True)，或外部 cron 直接请求 /api/s14/auto-run）。
    默认日频（1440 分钟）。模块已就绪即代表「自动化调度」机制到位；是否启用由部署决定。
    """
    if auto_start:
        with _sched_lock:
            global _sched_timer
            if _sched_timer is None or not _sched_timer.is_alive():
                _sched_timer = threading.Timer(
                    interval_minutes * 60, _scheduler_loop, args=(interval_minutes,)
                )
                _sched_timer.daemon = True
                _sched_timer.start()
    return {
        "scheduler": "registered",
        "interval_minutes": interval_minutes,
        "auto_start": auto_start,
        "line": LINE,
        "verification_status": UNVERIFIED,
    }


if __name__ == "__main__":
    import json
    print(json.dumps(s14_auto_run(), ensure_ascii=False, indent=2, default=str))
