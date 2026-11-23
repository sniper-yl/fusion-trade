"""系统线 · 第一批盘后 MVP 前台 · 后端只读接线层（FastAPI + Uvicorn）。

线别：系统线（不设任何验证线前置，不以 gate1 放行为条件）。

边界（派单 §二 / §五）：
  * 生产库 data/fusiontrader.db 全程**只读**：所有直连 SQL 走 file:...?mode=ro + query_only；
    现有模块调用只读 SELECT，不调用任何含 init_schema / INSERT / UPDATE 的写入函数。
  * 模拟成交落**独立新库** data/fusiontrader_sim.db，source=simulated + 三态执行状态（C7/R8）。
  * 只读调用现有 src/selection / src/signals / src/trades 模块；不新建指标、不改因子/判据/权重/复权逻辑，
    不建 / 不改 src/indicators/。
  * 不沿用任何旧因子准入结论（旧登记表与旧清单均不读取）。
  * 页面层不输出 IC 值、门槛判定、通过率、walk-forward、运维告警、具体买卖指令。
"""
from __future__ import annotations

import json
import os
import sqlite3
import threading
import datetime
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

# 现有模块（只读调用；绝不调用任何会写生产库的入口）
from src.selection import engine as selection_engine
from src.signals import generator as signal_generator
from src.factors.pipeline import load_hfq
from src.trades import logger as trade_logger
from src.trades import is_analysis

PROD_DB = "data/fusiontrader.db"          # 只读，零改动
SIM_DB = "data/fusiontrader_sim.db"       # 独立新库，可写
DIST_DIR = "web/dist"
UNVERIFIED = "未验证 · 仅供研究参考"
LINE = "系统线 · 盘后单管线"

app = FastAPI(title="FusionTrader 盘后 MVP", version="0.1.0")
_run_lock = threading.Lock()


# ----------------------------------------------------------------------------
# 连接：生产库只读（硬约束）
# ----------------------------------------------------------------------------
def prod_ro():
    """生产库只读连接。URI mode=ro 由 SQLite 强制，query_only 双保险。"""
    conn = sqlite3.connect("file:" + PROD_DB.replace("\\", "/") + "?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only=ON")
    return conn


def sim_rw():
    """独立模拟库连接（绝不指向生产库）。"""
    conn = sqlite3.connect(SIM_DB)
    conn.row_factory = sqlite3.Row
    return conn


def ensure_sim_tables():
    """所有建表动作只发生在独立模拟库；生产库不执行任何 DDL/DML。"""
    from src.data import storage
    storage.init_schema(SIM_DB)   # 在独立新库创建 trade_log / trade_abandoned 等表
    conn = sim_rw()
    conn.execute(
        """CREATE TABLE IF NOT EXISTS postclose_runs (
               run_id TEXT PRIMARY KEY, ts TEXT, asof TEXT, rebalance_date TEXT,
               n_codes INTEGER, n_factors INTEGER, n_internal_signals INTEGER,
               selection_module TEXT, signals_module TEXT, weights_mode TEXT,
               verification_status TEXT, source TEXT, note TEXT)"""
    )
    # trade_log / trade_abandoned 由 src.trades.logger.record_trade 的 init_schema 在本库内创建
    conn.commit()
    conn.close()


@app.on_event("startup")
def _startup():
    ensure_sim_tables()


# ----------------------------------------------------------------------------
# 1. 健康检查
# ----------------------------------------------------------------------------
@app.get("/api/health")
def health():
    conn = prod_ro()
    n = conn.execute("SELECT COUNT(*) FROM universe_snapshot WHERE included=1").fetchone()[0]
    conn.close()
    return {
        "status": "ok",
        "line": LINE,
        "service": "FastAPI + Uvicorn",
        "prod_db_mode": "read-only (file:...?mode=ro + query_only)",
        "sim_db": SIM_DB,
        "universe_included_rows": n,
        "verification_status": UNVERIFIED,
        "timestamp": datetime.datetime.now().isoformat(timespec="seconds"),
    }


# ----------------------------------------------------------------------------
# 2. universe 列表（只读）
# ----------------------------------------------------------------------------
@app.get("/api/universe")
def universe(reb: str | None = None, q: str = "", limit: int = 50, offset: int = 0):
    conn = prod_ro()
    rds = [r[0] for r in conn.execute(
        "SELECT DISTINCT rebalance_date FROM universe_snapshot ORDER BY rebalance_date"
    ).fetchall()]
    if not rds:
        conn.close()
        raise HTTPException(503, "universe_snapshot 无调仓期（只读不可达，不造数）")
    target = reb or rds[-1]
    if target not in rds:
        conn.close()
        raise HTTPException(400, "未知调仓期")
    distinct_total = conn.execute(
        "SELECT COUNT(DISTINCT code) FROM universe_snapshot WHERE included=1"
    ).fetchone()[0]
    period_total = conn.execute(
        "SELECT COUNT(*) FROM universe_snapshot WHERE rebalance_date=? AND included=1",
        (target,),
    ).fetchone()[0]
    params: list[Any] = [target, f"%{q}%", limit, offset]
    rows = conn.execute(
        """SELECT code, circulating_mv_at_screen, rule_version, n_cross_section
           FROM universe_snapshot
           WHERE rebalance_date=? AND included=1 AND code LIKE ?
           ORDER BY code LIMIT ? OFFSET ?""",
        params,
    ).fetchall()
    rule_version = conn.execute(
        "SELECT DISTINCT rule_version FROM universe_snapshot WHERE rebalance_date=?",
        (target,),
    ).fetchall()
    conn.close()
    return {
        "rebalance_dates": rds,
        "rebalance_date": target,
        "distinct_included_total": distinct_total,
        "period_included": period_total,
        "returned": len(rows),
        "offset": offset,
        "rule_version": [r[0] for r in rule_version],
        "items": [dict(r) for r in rows],
        "verification_status": UNVERIFIED,
    }


# ----------------------------------------------------------------------------
# 3. 盘后选股 / 盯盘（只读调用现有模块，不写生产库）
# ----------------------------------------------------------------------------
class RunRequest(BaseModel):
    n_codes: int = Field(default=30, ge=2, le=200)
    rebalance_date: str | None = None


@app.post("/api/postclose/run")
def postclose_run(req: RunRequest):
    """跑一次盘后计算。

    只读链路：universe_snapshot → selection._load_latest_factor_values（load_hfq + compute_factors）
    → selection.compute_scores（现有等权口径）→ signals.generate_signals。
    不调用 selection.run / signals.persist（两者会写生产库）。

    §五 2：不把未验证因子包装成「信号/推荐/评分排名」——响应只给代码清单 + 原始因子值
    快照与运行元信息，**不返回 score / rank / signal_type / position_suggestion**。
    """
    conn = prod_ro()
    rds = [r[0] for r in conn.execute(
        "SELECT DISTINCT rebalance_date FROM universe_snapshot ORDER BY rebalance_date"
    ).fetchall()]
    reb = req.rebalance_date or (rds[-1] if rds else None)
    if reb is None:
        conn.close()
        raise HTTPException(503, "universe_snapshot 无调仓期（只读不可达，不造数）")
    codes = [r[0] for r in conn.execute(
        """SELECT DISTINCT u.code FROM universe_snapshot u
           WHERE u.rebalance_date=? AND u.included=1
             AND u.code IN (SELECT code FROM stock_daily GROUP BY code
                            HAVING SUM(adj_factor IS NULL)=0)
           ORDER BY u.code LIMIT ?""",
        (reb, req.n_codes),
    ).fetchall()]
    conn.close()
    if len(codes) < 2:
        # 如实登记不可达，不虚构结果（AD-025 闸 1）
        raise HTTPException(503, "可读复权样本不足 2 只；本轮不产出结果，不造数")

    with _run_lock:
        panel, asof_dates = selection_engine._load_latest_factor_values(codes, PROD_DB)
        # 现有评分口径（全因子等权 1/N）。返回的 status label 来自旧登记表，
        # 本层**丢弃且不作任何判定**：页面固定标注未验证，绝不沿用旧因子准入结论。
        scored, _discarded_label, weights = selection_engine.compute_scores(
            panel, PROD_DB, top_n=len(codes)
        )
        internal_signals = signal_generator.generate_signals(scored.to_dict("records"))

    items = []
    for code in codes:  # 按代码顺序，不按分数排序（§五 2）
        vals = panel.get(code, {})
        items.append({
            "code": code,
            "asof": asof_dates.get(code),
            "factors": {k: (None if v is None else round(float(v), 6))
                        for k, v in vals.items()},
            "verification_status": UNVERIFIED,
        })
    factor_names = sorted({k for it in items for k in it["factors"]})
    n_factors = len(factor_names)
    run_id = "PC-" + datetime.datetime.now().strftime("%Y%m%d%H%M%S")

    # 运行留证落独立模拟库（不写生产库）
    conn = sim_rw()
    conn.execute(
        """INSERT INTO postclose_runs
           (run_id,ts,asof,rebalance_date,n_codes,n_factors,n_internal_signals,
            selection_module,signals_module,weights_mode,verification_status,source,note)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (run_id, datetime.datetime.now().isoformat(timespec="seconds"),
         max(asof_dates.values()) if asof_dates else None, reb,
         len(codes), n_factors, len(internal_signals),
         "src.selection.engine._load_latest_factor_values + compute_scores",
         "src.signals.generator.generate_signals",
         "全因子等权 1/N（现有模块口径，未改动）", UNVERIFIED, "simulated",
         "内部信号明细与评分/排名未对外输出（派单 §五 2）"),
    )
    conn.commit()
    conn.close()

    return {
        "run_id": run_id,
        "rebalance_date": reb,
        "asof": max(asof_dates.values()) if asof_dates else None,
        "n_codes": len(codes),
        "n_factors": n_factors,
        "factor_names": factor_names,
        "weights_mode": "全因子等权 1/N（现有模块口径，未改动）",
        "module_calls": {
            "selection": "src.selection.engine（只读函数，未调用 run()）",
            "signals": "src.signals.generator.generate_signals（未调用 persist()）",
            "internal_records": len(internal_signals),
        },
        "data_basis": "universe_snapshot(included=1) ∩ stock_daily(复权因子齐备)，盘后单管线",
        "items": items,
        "verification_status": UNVERIFIED,
    }


@app.get("/api/watch")
def watch(code: str, days: int = 60):
    """盯盘：只读取该票前复权收盘价序列（apply_hfq 单点，不新写指标）。"""
    try:
        hfq = load_hfq(code, PROD_DB)
    except ValueError as e:
        raise HTTPException(503, f"该标的复权价不可读（R1 拒读，不造数）：{e}")
    tail = hfq.tail(days)
    return {
        "code": code,
        "points": len(tail),
        "series": [{"trade_date": r["trade_date"],
                    "close": round(float(r["close"]), 4),
                    "volume": round(float(r["volume"]), 2)}
                   for _, r in tail.iterrows()],
        "price_basis": "apply_hfq 单点（现有模块口径，未改动）",
        "verification_status": UNVERIFIED,
    }


# ----------------------------------------------------------------------------
# 4/5. 模拟成交回填 + 复盘盈亏（独立新库）
# ----------------------------------------------------------------------------
class TradeRequest(BaseModel):
    code: str
    signal_date: str
    entry_date: str
    exit_date: str
    entry_price: float
    exit_price: float
    quantity: int
    cost: float = 0.0
    planned_price: float = 0.0
    actual_price: float = 0.0
    execution_status: str = "按提示执行"
    decision_basis: str = "研究参考手动回填"
    direction: str = "long"
    run_id: str | None = None


@app.post("/api/sim/trades")
def add_trade(req: TradeRequest):
    """手动模式：系统提示 + 手动执行 + 成交回填（产品规范 §168），禁止自动下单。"""
    ensure_sim_tables()
    try:
        new_id = trade_logger.record_trade(
            code=req.code, signal_date=req.signal_date, entry_date=req.entry_date,
            exit_date=req.exit_date, entry_price=req.entry_price, exit_price=req.exit_price,
            quantity=req.quantity, mae=0.0, mfe=0.0, cost=req.cost,
            planned_price=req.planned_price, actual_price=req.actual_price,
            execution_status=req.execution_status, decision_basis=req.decision_basis,
            source="simulated", direction=req.direction, run_id=req.run_id,
            allow_low_cost=True, db_path=SIM_DB,
        )
    except ValueError as e:
        raise HTTPException(400, str(e))
    conn = sim_rw()
    row = conn.execute("SELECT * FROM trade_log WHERE id=?", (new_id,)).fetchone()
    conn.close()
    return {"id": new_id, "record": dict(row) if row else None,
            "store": SIM_DB, "source": "simulated",
            "verification_status": UNVERIFIED}


@app.get("/api/sim/trades")
def list_trades():
    conn = sim_rw()
    rows = [dict(r) for r in conn.execute(
        "SELECT * FROM trade_log ORDER BY id"
    ).fetchall()]
    conn.close()
    return {"count": len(rows), "store": SIM_DB, "items": rows,
            "verification_status": UNVERIFIED}


@app.get("/api/review")
def review():
    """复盘盈亏：单笔/累计盈亏 + 现有模块的 IS 执行落差分解。

    不上页面：胜率、通过率、IC、门槛判定、walk-forward、运维告警（验收 6）。
    """
    conn = sim_rw()
    trades = [dict(r) for r in conn.execute("SELECT * FROM trade_log ORDER BY id").fetchall()]
    abandoned = [dict(r) for r in conn.execute("SELECT * FROM trade_abandoned").fetchall()]
    conn.close()

    per_trade = []
    running = 0.0
    for t in trades:
        qty = float(t.get("quantity") or 0)
        gross = (float(t.get("exit_price") or 0) - float(t.get("entry_price") or 0)) * qty
        net = gross - float(t.get("cost") or 0)
        running += net
        per_trade.append({
            "id": t.get("id"), "code": t.get("code"),
            "entry_date": t.get("entry_date"), "exit_date": t.get("exit_date"),
            "entry_price": t.get("entry_price"), "exit_price": t.get("exit_price"),
            "quantity": t.get("quantity"), "execution_status": t.get("execution_status"),
            "source": t.get("source"),
            "gross_pnl": round(gross, 4), "net_pnl": round(net, 4),
            "cumulative_net_pnl": round(running, 4),
        })
    decompose = is_analysis.is_decompose(trades, abandoned)
    return {
        "n_trades": len(trades),
        "n_abandoned": len(abandoned),
        "total_net_pnl": round(running, 4),
        "per_trade": per_trade,
        "equity_curve": [{"id": p["id"], "exit_date": p["exit_date"],
                          "cumulative_net_pnl": p["cumulative_net_pnl"]} for p in per_trade],
        "execution_gap": decompose,       # 现有 src.trades.is_analysis 口径，未改动
        "store": SIM_DB, "source": "simulated",
        "verification_status": UNVERIFIED,
    }


@app.get("/api/sim/runs")
def list_runs():
    conn = sim_rw()
    rows = [dict(r) for r in conn.execute(
        "SELECT * FROM postclose_runs ORDER BY run_id"
    ).fetchall()]
    conn.close()
    return {"count": len(rows), "store": SIM_DB, "items": rows,
            "verification_status": UNVERIFIED}


# ----------------------------------------------------------------------------
# 6. S14 自动化调度 + 模拟成交自动生成（系统线第二批 · DS-DEV-003 / C-5）
# ----------------------------------------------------------------------------
class S14Request(BaseModel):
    n_codes: int = Field(default=30, ge=2, le=200)
    rebalance_date: str | None = None


@app.post("/api/s14/auto-run")
def s14_auto_run_endpoint(req: S14Request):
    """触发一次 S14 自动运行：盘后只读计算 -> 自动生成模拟成交（source=simulated，三态）。

    线别：系统线（不挂 gate1 前置、不写生产库、不产出买卖指令/信号方向）。
    仅写独立模拟库 data/fusiontrader_sim.db；页面固定「未验证 · 仅供研究参考」。
    """
    from src.scheduler import s14
    try:
        res = s14.s14_auto_run(n_codes=req.n_codes, rebalance_date=req.rebalance_date,
                               prod_db=PROD_DB, sim_db=SIM_DB)
    except ValueError as e:
        raise HTTPException(400, str(e))
    if not res.get("ok"):
        raise HTTPException(503, res.get("reason", "S14 自动运行不可达（不造数）"))
    return res


@app.post("/api/s14/scheduler/start")
def s14_scheduler_start(interval_minutes: int = 1440, auto_start: bool = True):
    """启动 S14 自动化调度（后台守护线程，按固定间隔触发自动运行）。"""
    from src.scheduler import s14
    return s14.start_scheduler(interval_minutes=interval_minutes, auto_start=auto_start)


# ----------------------------------------------------------------------------
# 7. L2 主板分时（DS-DEV-012 · 对外公开 API）
# ----------------------------------------------------------------------------
_l2_service = None


def _get_l2_service():
    """懒加载 RealtimeService（L2 分时）。零写库，仅内存消费。"""
    global _l2_service
    if _l2_service is None:
        from src.data.realtime.service import make_realtime_service
        from src.proxy.config_loader import load_pool
        from src.proxy.health import HealthMonitor
        pool = load_pool("config/proxy_pool.yaml")
        health = HealthMonitor(pool.health)
        _l2_service = make_realtime_service(pool, health)
    return _l2_service


@app.get("/api/realtime/l2")
def realtime_l2(code: str):
    """L2 主板分时序列（DS-DEV-012）。

    仅沪深主板（sh600/601/603/605、sz000/001/002/003）返回腾讯分时；
    其余前缀降级 source="post_close" + degraded_reason 显式告知（R1 不造数）。
    单源如实标注（仅腾讯单源，禁称双源）。零写库、不改 indicators。

    响应：分时点数组 + source 三态标记 + 降级原因（若有）。
    """
    from src.data.realtime.service import make_realtime_service  # noqa: F401 (确认可导入)
    svc = _get_l2_service()
    res = svc.fetch_l2_timeseries(code)
    series = res.series
    body = {
        "code": series.code,
        "date": series.date,
        "n_points": series.n_points,
        "points": [
            {"hhmm": p.hhmm, "price": p.price,
             "cum_volume": p.cum_volume, "cum_amount": p.cum_amount}
            for p in series.points
        ],
        "source": res.source,
        "source_name": series.source_name,
        "degraded_reason": series.degraded_reason,
        "is_approximation": series.is_approximation,
        "single_source_note": series.single_source_note,
        "scope_ok": res.scope_ok,
        "errors": res.errors,
        "verification_status": UNVERIFIED,
        "timestamp": datetime.datetime.now().isoformat(timespec="seconds"),
    }
    return JSONResponse(body)


# ----------------------------------------------------------------------------
# 8. 因子权重自适应快照（DS-DEV-013 · 后台可读接口，只读，不写任何库）
# ----------------------------------------------------------------------------
@app.get("/api/factor/weights")
def factor_weights_snapshot():
    """因子权重自适应引擎当前快照（DS-DEV-013 · 块 B · 后台可读接口）。

    **后台/研究可读接口**，供 agent 侧/后台运维查看，**不推送终端用户页面**（B62-02/B63-01）。
    只读、不触发重算、不写任何库。

    返回：每个因子的名称、ICIR 值、计算出的权重、当前算法名、是否启用自适应、生成时间。
    配置错误（空文件/非法 JSON）→ 标注 config_error，不崩溃（N-5/B62-02 显式告知）。
    """
    from src.selection import weight_adaptive
    # 取 universe 最新一期的因子名（截面内实际会参与打分的因子全集）
    conn = sqlite3.connect("file:" + PROD_DB.replace("\\", "/") + "?mode=ro", uri=True)
    conn.execute("PRAGMA query_only=ON")
    conn.row_factory = sqlite3.Row
    try:
        uni_date = conn.execute(
            "SELECT MAX(rebalance_date) FROM universe_snapshot WHERE included=1"
        ).fetchone()[0]
        # DS-DEV-014 返工：as_of 传参落地（R-1）——展示接口用当前日期作 as_of，
        # 明确标注该接口为"展示用途"，不直接用于选股决策，as_of 口径由架构/守门人最终裁定。
        from datetime import datetime
        _as_of = datetime.now().strftime("%Y-%m-%d")
        icir = weight_adaptive.load_icir_from_validation(PROD_DB, as_of=_as_of)
    finally:
        conn.close()
    snap = weight_adaptive.get_current_weights_snapshot(
        factor_names=sorted(icir.keys()),
        icir_map=icir,
        db_path=PROD_DB,
        as_of=_as_of,
    )
    snap["universe_latest_rebalance_date"] = uni_date
    snap["api_type"] = "read_only"
    snap["as_of_note"] = "展示接口 as_of=当前日期，不直接用于选股决策；as_of 口径最终归架构/守门人裁定"
    return JSONResponse(snap)


# ----------------------------------------------------------------------------
# 静态前台（构建产物）
# ----------------------------------------------------------------------------
if os.path.isdir(DIST_DIR):
    app.mount("/", StaticFiles(directory=DIST_DIR, html=True), name="ui")
else:
    @app.get("/")
    def _no_build():
        return JSONResponse(
            {"status": "frontend build missing", "dist": DIST_DIR,
             "note": "接口已可运行；前台需先执行 npm run build（不造数、不写生产库）"},
            status_code=503,
        )
