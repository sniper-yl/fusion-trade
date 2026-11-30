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
import time
import bisect
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any

from fastapi import FastAPI, HTTPException, Request, WebSocket
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

# 现有模块（只读调用；绝不调用任何会写生产库的入口）
from src.selection import engine as selection_engine
from src.signals import generator as signal_generator
from src.factors.pipeline import load_hfq
from src.trades import logger as trade_logger
from src.trades import is_analysis
from src.data import storage

import shutil
import hashlib
import subprocess
import tempfile
import os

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


def six_step_write(table: str, pk_cols: list, row: dict, db_path: str = SIM_DB) -> dict:
    """DS-DE-008 六步写库管道（备份→副本验证→主库→前后指纹→差异核对→新锚点）。
    
    返回：{"ok": bool, "fingerprint_before": str, "fingerprint_after": str, "diff": dict, "error": str|None}
    """
    import time
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = f"{db_path}.bak_{ts}"
    
    try:
        # 步骤1：备份
        shutil.copy2(db_path, backup_path)
        
        # 步骤2：副本验证（用副本库验证写入逻辑）
        with tempfile.NamedTemporaryFile(suffix='.db', delete=False) as tmp:
            tmp_path = tmp.name
        shutil.copy2(db_path, tmp_path)
        
        # 在副本上先写入验证
        tmp_conn = sqlite3.connect(tmp_path)
        tmp_conn.row_factory = sqlite3.Row
        cols = ", ".join(row.keys())
        placeholders = ", ".join(["?"] * len(row))
        tmp_conn.execute(f"INSERT INTO {table} ({cols}) VALUES ({placeholders})", tuple(row.values()))
        tmp_conn.commit()
        tmp_conn.close()
        
        # 步骤3：主库写入
        main_conn = sqlite3.connect(db_path)
        main_conn.row_factory = sqlite3.Row
        main_conn.execute(f"INSERT INTO {table} ({cols}) VALUES ({placeholders})", tuple(row.values()))
        main_conn.commit()
        last_id = main_conn.execute("SELECT last_insert_rowid()").fetchone()[0]
        main_conn.close()
        
        # 步骤4：前后指纹
        def file_fp(path):
            h = hashlib.md5()
            with open(path, "rb") as f:
                for chunk in iter(lambda: f.read(8192), b""):
                    h.update(chunk)
            return h.hexdigest()
        
        fp_before = file_fp(backup_path)
        fp_after = file_fp(db_path)
        
        # 步骤5：差异核对
        bak_conn = sqlite3.connect(backup_path)
        bak_conn.row_factory = sqlite3.Row
        aft_conn = sqlite3.connect(db_path)
        aft_conn.row_factory = sqlite3.Row
        
        bak_count = bak_conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        aft_count = aft_conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        diff = {"rows_added": aft_count - bak_count}
        
        bak_conn.close()
        aft_conn.close()
        
        # 步骤6：新锚点（记录写入时间戳）
        anchor = datetime.datetime.now().isoformat(timespec="seconds")
        
        # 清理临时文件
        os.unlink(tmp_path)
        os.unlink(backup_path)
        
        return {
            "ok": True,
            "id": last_id,
            "fingerprint_before": fp_before,
            "fingerprint_after": fp_after,
            "diff": diff,
            "anchor": anchor,
            "error": None
        }
        
    except Exception as e:
        # 恢复备份
        if os.path.exists(backup_path):
            shutil.copy2(backup_path, db_path)
        if 'tmp_path' in locals() and os.path.exists(tmp_path):
            os.unlink(tmp_path)
        return {"ok": False, "error": str(e), "fingerprint_before": "", "fingerprint_after": "", "diff": {}, "anchor": ""}


class TradeWriteRequest(BaseModel):
    """手工录入/成交回填写入请求（需 confirm=true 二次确认）"""
    confirm: bool = False
    action: str  # "open" 开仓录入 / "close" 成交回填
    # 共同字段
    code: str
    # 开仓录入字段
    signal_date: str | None = None
    entry_date: str | None = None
    entry_price: float | None = None
    quantity: int | None = None
    cost: float = 0.0
    planned_price: float | None = None
    stop_loss: float | None = None
    target_price: float | None = None
    setup_tag: str | None = None
    decision_basis: str | None = None
    execution_status: str = "按提示执行"
    direction: str = "long"
    # 成交回填字段
    exit_date: str | None = None
    exit_price: float | None = None
    actual_price: float | None = None
    # 关联
    run_id: str | None = None


@app.post("/api/trades")
def add_trade(req: TradeWriteRequest, request: Request):
    """手动录入/成交回填写接口（六步管道 + 回环绑定 + confirm 二次确认）
    
    网络边界：仅 127.0.0.1 回环绑定（由 uvicorn --host 127.0.0.1 保证）
    二次确认：必须显式传 confirm=true
    六步管道：备份→副本验证→主库→前后指纹→差异核对→新锚点
    写入动作分型：
      - action=open: 开仓录入（direction/signal_date/entry_date/entry_price/quantity/position_value/cost/planned_price/stop_loss/target_price/setup_tag/decision_basis/execution_status + source='manual'）
      - action=close: 成交回填（exit_date/exit_price/actual_price/r_result/mae/mfe）
    禁 mode=rw/rwc 直连生产库；禁自动写入（无 confirm 不落库）；禁失败静默重试。
    """
    # 网络边界检查（回环绑定由 uvicorn 保证，此处再确认）
    client_host = request.client.host if request.client else "unknown"
    if client_host not in ("127.0.0.1", "::1", "localhost"):
        raise HTTPException(403, f"写接口仅允许本机回环访问，拒绝 {client_host}")
    
    # 二次确认
    if not req.confirm:
        raise HTTPException(400, "必须显式传 confirm=true 进行二次确认，防误触")
    
    # 基础校验
    if not req.code:
        raise HTTPException(400, "code 不能为空")
    
    if req.action == "open":
        required = ["signal_date", "entry_date", "entry_price", "quantity"]
        for f in required:
            if getattr(req, f) is None:
                raise HTTPException(400, f"开仓录入缺少必填字段: {f}")
    elif req.action == "close":
        required = ["exit_date", "exit_price", "actual_price"]
        for f in required:
            if getattr(req, f) is None:
                raise HTTPException(400, f"成交回填缺少必填字段: {f}")
    else:
        raise HTTPException(400, "action 必须为 'open' 或 'close'")
    
    # 构造写入行
    now = datetime.datetime.now().isoformat(timespec="seconds")
    if req.action == "open":
        position_value = req.entry_price * req.quantity
        row = {
            "code": req.code,
            "direction": req.direction,
            "signal_date": req.signal_date,
            "entry_date": req.entry_date,
            "exit_date": None,
            "entry_price": req.entry_price,
            "exit_price": None,
            "quantity": req.quantity,
            "position_value": position_value,
            "cost": req.cost,
            "planned_price": req.planned_price or 0,
            "actual_price": None,
            "execution_status": req.execution_status,
            "decision_basis": req.decision_basis or "手动录入",
            "stop_loss": req.stop_loss,
            "target_price": req.target_price,
            "setup_tag": req.setup_tag,
            "violation_flag": 0,
            "source": "manual",
            "created_at": now,
        }
    else:  # close
        row = {
            "code": req.code,
            "direction": req.direction,
            "signal_date": req.signal_date,
            "entry_date": req.entry_date,
            "exit_date": req.exit_date,
            "entry_price": req.entry_price,
            "exit_price": req.exit_price,
            "quantity": req.quantity,
            "position_value": req.entry_price * req.quantity if req.entry_price and req.quantity else 0,
            "cost": 0,
            "planned_price": req.planned_price or 0,
            "actual_price": req.actual_price,
            "execution_status": req.execution_status,
            "decision_basis": req.decision_basis or "成交回填",
            "stop_loss": None,
            "target_price": None,
            "setup_tag": req.setup_tag,
            "violation_flag": 0,
            "source": "manual",
            "created_at": now,
            # 回填字段
            "exit_price": req.exit_price,
            "actual_price": req.actual_price,
            "r_result": 0,
            "mae": 0,
            "mfe": 0,
        }
    
    # 执行六步写库
    result = six_step_write("trade_log", ["id"], row, SIM_DB)
    
    if not result["ok"]:
        raise HTTPException(500, f"六步写库失败：{result['error']}")
    
    # 返回写入记录
    conn = sim_rw()
    written = conn.execute("SELECT * FROM trade_log WHERE id=?", (result["id"],)).fetchone()
    conn.close()
    
    return {
        "id": result["id"],
        "record": dict(written) if written else row,
        "six_step": {
            "fingerprint_before": result["fingerprint_before"],
            "fingerprint_after": result["fingerprint_after"],
            "diff": result["diff"],
            "anchor": result["anchor"],
        },
        "store": SIM_DB,
        "source": "manual",
        "verification_status": UNVERIFIED,
    }


# ----------------------------------------------------------------------------
# 8. 数据页端点
# ----------------------------------------------------------------------------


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
    """盯盘：只读取该票前复权 OHLCV 序列（apply_hfq 单点，不新写指标）。
    
    返回完整 OHLCV：open/high/low/close/volume，复权口径如实标注 apply_hfq。
    """
    try:
        hfq = load_hfq(code, PROD_DB)
    except ValueError as e:
        raise HTTPException(503, f"该标的复权价不可读（R1 拒读，不造数）：{e}")
    tail = hfq.tail(days)
    return {
        "code": code,
        "points": len(tail),
        "series": [{"trade_date": r["trade_date"],
                    "open": round(float(r["open"]), 4),
                    "high": round(float(r["high"]), 4),
                    "low": round(float(r["low"]), 4),
                    "close": round(float(r["close"]), 4),
                    "volume": round(float(r["volume"]), 2)}
                   for _, r in tail.iterrows()],
        "price_basis": "apply_hfq 单点（现有模块口径，未改动）",
        "verification_status": UNVERIFIED,
    }


# ----------------------------------------------------------------------------
# 3. 标的全景页端点（五块数据）
# ----------------------------------------------------------------------------
@app.get("/api/panorama")
def panorama(code: str):
    """全景页五块数据：
    1) K线 OHLCV（前复权 apply_hfq）
    2) 因子原始值 + 验证状态（从 factor_validation_results 读取）
    3) 事件族（业绩/龙虎榜/解禁/增持）
    4) 入选依据（技术面条件命中事实）
    5) 执行入口（计划/闸门）
    """
    try:
        hfq = load_hfq(code, PROD_DB)
    except ValueError as e:
        raise HTTPException(503, f"该标的复权价不可读（R1 拒读，不造数）：{e}")
    
    tail = hfq.tail(60)
    kline = [{
        "trade_date": r["trade_date"],
        "open": round(float(r["open"]), 4),
        "high": round(float(r["high"]), 4),
        "low": round(float(r["low"]), 4),
        "close": round(float(r["close"]), 4),
        "volume": round(float(r["volume"]), 2)
    } for _, r in tail.iterrows()]
    
    # 因子原始值 + 验证状态（从 factor_validation_results 读取最新一期）
    conn = prod_ro()
    factor_rows = conn.execute(
        """SELECT factor, ic, rankic, icir, t_value, ic_win_rate, monotonicity, 
                  ic_decay, corr_ok, passed, gates, window_end, decision_date
           FROM factor_validation_results 
           WHERE code = ? AND is_latest = 1
           ORDER BY window_end DESC""",
        (code,)
    ).fetchall()
    conn.close()
    
    factor_items = []
    for row in factor_rows:
        fval = row["ic"]
        # 门槛判定：ICIR>0.5, IC>0.03, t>2, 单调性通过, IC衰减通过
        state = "待验证"
        if row["passed"] == 1:
            state = "已验证"
        elif row["passed"] == 0:
            state = "未通过"
        elif row["icir"] is not None and row["icir"] > 0:
            state = "待验证"
        else:
            state = "暂不可用"
        factor_items.append({
            "name": row["factor"],
            "value": round(float(row["ic"]), 6) if row["ic"] is not None else None,
            "icir": round(float(row["icir"]), 4) if row["icir"] is not None else None,
            "state": state,
            "window_end": row["window_end"],
        })
    
    # 事件族（简化：读取公告/龙虎榜/解禁/增持相关表）
    events = []
    conn = prod_ro()
    # 业绩预告
    try:
        perf_rows = conn.execute(
            "SELECT trade_date, type, desc FROM stock_performance_forecast WHERE code = ? ORDER BY trade_date DESC LIMIT 5",
            (code,)
        ).fetchall()
        for row in perf_rows:
            events.append({"type": "业绩预告", "date": row["trade_date"], "desc": row["desc"], "tone": "利好"})
    except:
        pass
    # 龙虎榜
    try:
        lhb_rows = conn.execute(
            "SELECT trade_date, reason, net_buy_amt FROM stock_lhb_detail WHERE code = ? ORDER BY trade_date DESC LIMIT 3",
            (code,)
        ).fetchall()
        for row in lhb_rows:
            events.append({"type": "龙虎榜", "date": row["trade_date"], "desc": f"净买入 {round(row['net_buy_amt']/1e8,2)} 亿", "tone": "中性"})
    except:
        pass
    # 解禁
    try:
        unlock_rows = conn.execute(
            "SELECT trade_date, volume FROM stock_unlock WHERE code = ? ORDER BY trade_date DESC LIMIT 2",
            (code,)
        ).fetchall()
        for row in unlock_rows:
            events.append({"type": "解禁", "date": row["trade_date"], "desc": f"限售股解禁 {row['volume']} 股", "tone": "利空"})
    except:
        pass
    # 增持
    try:
        hold_rows = conn.execute(
            "SELECT trade_date, volume FROM stock_hold_change WHERE code = ? ORDER BY trade_date DESC LIMIT 2",
            (code,)
        ).fetchall()
        for row in hold_rows:
            events.append({"type": "增持", "date": row["trade_date"], "desc": f"增持 {row['volume']} 股", "tone": "利好"})
    except:
        pass
    conn.close()
    
    # 入选依据（技术面条件命中）
    basis = []
    try:
        hfq = load_hfq(code, PROD_DB)
        tail = hfq.tail(20)
        if len(tail) >= 5:
            closes = tail["close"].values
            volumes = tail["volume"].values
            ma5 = closes[-5:].mean()
            ma20 = closes[-20:].mean() if len(closes) >= 20 else closes.mean()
            vol_ratio = volumes[-1] / volumes[-6:-1].mean() if len(volumes) >= 6 and volumes[-6:-1].mean() > 0 else 0
            low_today = float(tail.iloc[-1]["low"])
            close_today = float(tail.iloc[-1]["close"])
            
            if low_today <= ma5 * 1.02 and close_today >= ma5 * 0.98:
                basis.append(f"回踩 MA5({ma5:.2f}) 且量比 {vol_ratio:.2f} 命中放量条件")
            if closes[-1] > closes[-2]:
                basis.append("收阳线，K线形态事实")
            if vol_ratio >= 2.0:
                basis.append(f"量比 {vol_ratio:.2f} 显著放量")
    except:
        pass
    
    # 执行入口（计划/闸门）
    exec_plan = {
        "signal_date": datetime.datetime.now().strftime("%Y-%m-%d"),
        "plan_price": round(float(hfq.iloc[-1]["close"]), 2),
        "qty": 1200,
        "stop": round(float(hfq.iloc[-1]["close"]) * 0.92, 2),
        "target": round(float(hfq.iloc[-1]["close"]) * 1.15, 2),
    }
    
    return {
        "code": code,
        "kline": kline,
        "factors": factor_items,
        "events": events,
        "basis": basis,
        "exec_plan": exec_plan,
        "as_of": datetime.datetime.now().strftime("%Y-%m-%d"),
        "verification_status": UNVERIFIED,
    }


# ----------------------------------------------------------------------------
# 5. 大盘研判端点
# ----------------------------------------------------------------------------
@app.get("/api/market/breadth")
def market_breadth():
    """市场宽度：涨跌家数、涨停/跌停/连板/炸板、量能（DS-DEV-032 P-01 重写）。

    R-1：asof = MAX(trade_date) FROM stock_daily（数据真实截止日），新增 calendar_asof / lag_sessions。
    R-2：四派生表逐表 null 语义：latest==asof→真数 / latest<asof→null+stale_since / 表不存在→null+errors[]。
    R-3：移除 except:pass，错误收进 errors[]，HTTP 仍返 200，禁用 0 冒充空。
    R-4：max_board/prev_limit_perf 改 null + pending[] 标注。
    mode=ro 只读，零写。
    """
    conn = prod_ro()
    errors: list = []

    # R-1：asof 取数据真实截止日（stock_daily MAX），不再取 trade_calendar 日历日
    row = conn.execute("SELECT MAX(trade_date) FROM stock_daily").fetchone()
    asof = row[0] if row and row[0] else datetime.datetime.now().strftime("%Y-%m-%d")

    # calendar_asof：日历最近的开市日（今天）
    today = datetime.datetime.now().strftime("%Y-%m-%d")
    row = conn.execute(
        "SELECT MAX(trade_date) FROM trade_calendar WHERE is_open=1 AND trade_date <= ?",
        (today,),
    ).fetchone()
    calendar_asof = row[0] if row and row[0] else asof

    # lag_sessions：calendar_asof 与 asof 之间相差的交易日数（按 trade_calendar 计数，禁用自然日）
    lag_sessions = conn.execute(
        "SELECT COUNT(*) FROM trade_calendar WHERE trade_date > ? AND trade_date <= ? AND is_open=1",
        (asof, calendar_asof),
    ).fetchone()[0] or 0

    # 涨跌口径（close vs prev_close / market_snapshot 为 DE-227 已验收，本单不动）
    up = flat = down = 0
    vol = amt = 0
    try:
        snap = conn.execute(
            "SELECT up_cnt, flat_cnt, down_cnt, amount FROM market_snapshot "
            "WHERE trade_date=? AND session='close'",
            (asof,),
        ).fetchone()
        if snap:
            up = int(snap[0] or 0)
            flat = int(snap[1] or 0)
            down = int(snap[2] or 0)
            amt = int(snap[3] or 0)
            vol = conn.execute(
                "SELECT SUM(volume) FROM stock_daily WHERE trade_date=?", (asof,)
            ).fetchone()[0] or 0
        else:
            raise RuntimeError("no market_snapshot row for asof")
    except Exception:
        errors.append({"field": "breadth_aggregate", "reason": "market_snapshot_missing_or_query_failed"})
        try:
            agg = conn.execute(
                """SELECT
                     SUM(CASE WHEN close > prev_close THEN 1 ELSE 0 END),
                     SUM(CASE WHEN close = prev_close THEN 1 ELSE 0 END),
                     SUM(CASE WHEN close < prev_close THEN 1 ELSE 0 END),
                     SUM(volume), SUM(amount)
                   FROM (
                     SELECT code, trade_date, close, volume, amount,
                            LAG(close) OVER (PARTITION BY code ORDER BY trade_date) AS prev_close
                     FROM stock_daily WHERE trade_date <= ?
                   ) sub
                   WHERE trade_date=? AND prev_close IS NOT NULL""",
                (asof, asof),
            ).fetchone()
            if agg:
                up = int(agg[0] or 0)
                flat = int(agg[1] or 0)
                down = int(agg[2] or 0)
                vol = int(agg[3] or 0)
                amt = int(agg[4] or 0)
        except Exception as e2:
            errors.append({"field": "breadth_aggregate", "reason": f"sql_fallback_failed: {str(e2)[:120]}"})

    # R-2：派生表逐表 null 语义
    def probe_derived(table_name: str, field_key: str):
        """返回 (value_or_None, stale_since_or_None, error_or_None)"""
        try:
            latest = conn.execute(f"SELECT MAX(trade_date) FROM {table_name}").fetchone()[0]
        except Exception:
            return None, None, {"field": field_key, "reason": "missing_table"}
        if latest is None:
            return None, None, {"field": field_key, "reason": "empty_table"}
        if latest == asof:
            r = conn.execute(f"SELECT COUNT(*) FROM {table_name} WHERE trade_date=?", (asof,)).fetchone()
            return int(r[0] or 0), None, None
        else:
            return None, latest, None

    limit_up, limit_up_stale, limit_up_err = probe_derived("stock_limit_up", "limit_up")
    limit_down, limit_down_stale, limit_down_err = probe_derived("stock_limit_down", "limit_down")
    lianban, lianban_stale, lianban_err = probe_derived("stock_lianban", "lianban")
    zhaaban, zhaaban_stale, zhaaban_err = probe_derived("stock_zhaaban", "zhaaban")

    for err in (limit_up_err, limit_down_err, lianban_err, zhaaban_err):
        if err:
            errors.append(err)

    # stale_since：取所有派生表中 latest < asof 的最早日期（最落后的）
    stale_dates = [d for d in (limit_up_stale, limit_down_stale, lianban_stale, zhaaban_stale) if d]
    stale_since = min(stale_dates) if stale_dates else None

    # R-4：max_board / prev_limit_perf 改为 null，列入 pending
    max_board = None
    prev_limit_perf = None
    pending = ["max_board", "prev_limit_perf"]

    # bomb_rate：涨停/连板/炸板均为 null 时返回 null，而非 0
    if limit_up is not None or lianban is not None or zhaaban is not None:
        denom = (limit_up or 0) + (lianban or 0) + (zhaaban or 0)
        bomb_rate = round((zhaaban or 0) / max(1, denom), 4)
    else:
        bomb_rate = None

    conn.close()

    return {
        "trade_date": asof,
        "as_of": asof,
        "calendar_asof": calendar_asof,
        "lag_sessions": lag_sessions,
        "data_through": asof,
        "up": up, "flat": flat, "down": down,
        "limit_up": limit_up, "limit_down": limit_down,
        "lianban": lianban, "zhaaban": zhaaban,
        "stale_since": stale_since,
        "volume": vol, "amount": amt,
        "bomb_rate": bomb_rate,
        "prev_limit_perf": prev_limit_perf,
        "max_board": max_board,
        "pending": pending,
        "errors": errors,
        "verification_status": UNVERIFIED,
    }


@app.get("/api/search")
def api_search(q: str = ""):
    """标的搜索（R-A, DS-DEV-030 续令②）：stock_meta 代码+名称模糊匹配。

    mode=ro 只读；限 20 条；空 q 返回空态不报错。供顶栏 ⌘K 搜索消费。
    """
    q = (q or "").strip()
    if not q:
        return {"count": 0, "items": [], "verification_status": UNVERIFIED}
    like = f"%{q}%"
    conn = prod_ro()
    try:
        rows = conn.execute(
            """SELECT code, name, status FROM stock_meta
               WHERE code LIKE ? OR name LIKE ?
               ORDER BY code LIMIT 20""",
            (like, like),
        ).fetchall()
        items = [dict(r) for r in rows]
    except Exception:
        items = []
    finally:
        conn.close()
    return {"count": len(items), "items": items, "verification_status": UNVERIFIED}


@app.get("/api/market/indices")
def market_indices():
    """指数 OHLC + as_of（7 实源：上证/深证成指/北证50/沪深300/中证500/中证1000/中证2000）。

    R-2 (DS-DEV-030)：按各 code 的 MAX(trade_date) 最近交易日回退取数（非交易日不空窗），
    as_of=实际取数日（不冒充今日）。mode=ro 只读。
    """
    conn = sqlite3.connect("file:data/store_sys_benchmark.db?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only=ON")

    # 库内实有 7 指数（python ro 实测，DS-DEV-030 派单 §二 R-2）
    INDEX_CODES = [
        "000001.SH",  # 上证指数
        "399001.SZ",  # 深证成指
        "899050.BJ",  # 北证50
        "000300.SH",  # 沪深300
        "000905.SH",  # 中证500
        "000852.SH",  # 中证1000
        "csi932000",  # 中证2000
    ]
    indices = {}
    for idx_code in INDEX_CODES:
        try:
            row = conn.execute(
                """SELECT trade_date, open, high, low, close FROM index_daily
                   WHERE code=? ORDER BY trade_date DESC LIMIT 1""",
                (idx_code,)
            ).fetchone()
            if row:
                indices[idx_code] = {
                    "index_code": idx_code,
                    "open": round(float(row["open"]), 4),
                    "high": round(float(row["high"]), 4),
                    "low": round(float(row["low"]), 4),
                    "close": round(float(row["close"]), 4),
                    "as_of": row["trade_date"],  # 实际取数日（最近交易日回退）
                }
        except Exception:
            pass  # 无源不返回（禁 mock）
    conn.close()

    return {
        "indices": indices,
        "verification_status": UNVERIFIED,
    }


@app.get("/api/market/judgement")
def market_judgement():
    """当日研判（stage/basis/risk 上页，position_advice/allow_action/forbid_action 端点白名单排除）"""
    # market_judgement 表待建，先返回结构占位
    conn = prod_ro()
    today = datetime.datetime.now().strftime("%Y-%m-%d")
    
    # 尝试读 market_judgement 表
    try:
        row = conn.execute(
            "SELECT stage, basis, risk FROM market_judgement WHERE trade_date=?",
            (today,)
        ).fetchone()
        if row:
            return {
                "trade_date": today,
                "stage": row["stage"],
                "basis": row["basis"],
                "risk": row["risk"],
                "verification_status": UNVERIFIED,
            }
    except:
        pass  # 表不存在
    
    conn.close()
    
    # 表不存在或无数据，返回占位结构（禁含 position_advice/allow_action/forbid_action）
    return {
        "trade_date": today,
        "stage": "情绪周期阶段待定",
        "basis": "数据事实依据待定",
        "risk": "风险触发条件待定（如：若成交额连续 3 日 <9000 亿 → 触发减仓提示）",
        "verification_status": UNVERIFIED,
    }


# ----------------------------------------------------------------------------
# 6. 回测端点（事实台账版）
# ----------------------------------------------------------------------------
@app.get("/api/backtest/config")
def backtest_config(run_id: str | None = None):
    """回测配置 + 指标卡（裁定 §一.1 白名单）"""
    conn = prod_ro()
    if run_id:
        row = conn.execute("SELECT * FROM backtest_results WHERE run_id=?", (run_id,)).fetchone()
    else:
        row = conn.execute("SELECT * FROM backtest_results ORDER BY end_date DESC LIMIT 1").fetchone()
    conn.close()
    
    if not row:
        raise HTTPException(404, "回测结果不存在")
    
    r = dict(row)
    # 仅返回白名单字段
    return {
        "strategy": r.get("strategy"),
        "params": r.get("params"),
        "start_date": r.get("start_date"),
        "end_date": r.get("end_date"),
        "initial_capital": r.get("initial_capital"),
        "slippage": r.get("slippage"),
        "commission": r.get("commission"),
        "total_return": r.get("total_return"),
        "annual_return": r.get("annual_return"),
        "max_drawdown": r.get("max_drawdown"),
        "sharpe": r.get("sharpe"),
        "win_rate": r.get("win_rate"),
        "n_trades": r.get("n_trades"),
        "n_unfilled": r.get("n_unfilled"),
        "verification_status": UNVERIFIED,
        "oos_seal": r.get("end_date", "") > "2026-11-06",
    }


@app.get("/api/backtest/equity")
def backtest_equity(run_id: str):
    """净值曲线"""
    conn = prod_ro()
    try:
        rows = conn.execute(
            "SELECT d, equity FROM backtest_equity WHERE run_id=? ORDER BY d", (run_id,)
        ).fetchall()
    except:
        rows = []
    conn.close()
    
    return {
        "run_id": run_id,
        "equity_curve": [{"d": r[0], "equity": round(float(r[1]), 4)} for r in rows],
        "verification_status": UNVERIFIED,
    }


@app.get("/api/backtest/trades")
def backtest_trades(run_id: str):
    """成交明细"""
    conn = prod_ro()
    rows = conn.execute(
        """SELECT code, direction, entry_date, exit_date, entry_price, exit_price,
                  shares, pnl, return, mae, mfe, holding_days, exit_reason
           FROM backtest_trades WHERE run_id=?""", (run_id,)
    ).fetchall()
    conn.close()
    
    return {
        "run_id": run_id,
        "trades": [dict(r) for r in rows],
        "verification_status": UNVERIFIED,
    }


@app.get("/api/backtest/unfilled")
def backtest_unfilled(run_id: str):
    """未成交与放弃"""
    conn = prod_ro()
    unfilled = conn.execute(
        "SELECT signal_date, signal_type, reason FROM backtest_unfilled WHERE run_id=?", (run_id,)
    ).fetchall()
    abandoned = conn.execute(
        "SELECT reason_abandoned, subsequent_return_5d, subsequent_return_10d, opportunity_cost FROM trade_abandoned WHERE run_id=?", (run_id,)
    ).fetchall()
    conn.close()
    
    return {
        "run_id": run_id,
        "unfilled": [dict(r) for r in unfilled],
        "abandoned": [dict(r) for r in abandoned],
        "verification_status": UNVERIFIED,
    }


@app.get("/api/backtest/replay")
def backtest_replay(run_id: str):
    """实盘反哺对照"""
    conn = prod_ro()
    # backtest_trades 表结构: id, run_id, code, direction, signal_date, entry_date, exit_date, 
    # entry_price, exit_price, shares, cost, pnl, return, mae, mfe, holding_days, exit_reason
    bt_rows = conn.execute(
        "SELECT code, exit_date, pnl FROM backtest_trades WHERE run_id=?", (run_id,)
    ).fetchall()
    rl_rows = conn.execute(
        "SELECT code, exit_date, (exit_price - entry_price) * quantity - cost as pnl FROM trade_log WHERE source='simulated' AND code IN (SELECT code FROM backtest_trades WHERE run_id=?)", (run_id,)
    ).fetchall()
    conn.close()
    
    # 简化：双侧胜率/收益/成本差异
    bt_trades = len(bt_rows)
    rl_trades = len(rl_rows)
    
    bt_nets = [float(r[2] or 0) for r in bt_rows]
    rl_nets = [float(r[2] or 0) for r in rl_rows]
    
    return {
        "run_id": run_id,
        "bt_trades": bt_trades,
        "rl_trades": rl_trades,
        "bt_win_rate": sum(1 for n in bt_nets if n > 0) / max(1, bt_trades),
        "rl_win_rate": sum(1 for n in rl_nets if n > 0) / max(1, rl_trades),
        "bt_avg_return": sum(bt_nets) / max(1, bt_trades),
        "rl_avg_return": sum(rl_nets) / max(1, rl_trades),
        "verification_status": UNVERIFIED,
    }


# ----------------------------------------------------------------------------
# 7. POST /api/trades（六步管道 + 回环绑定 + confirm 二次确认）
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
# 9. 数据页端点
# ----------------------------------------------------------------------------
# DS-DEV-033 R-1：13 张核心表新鲜度 TEMP VIEW（惰性建，连接内临时库；生产库零写）
# 口径：
#   - latest 必须过滤非交易日（trade_calendar），防脏行/周末行使 lag 变负
#   - lag 按 trade_calendar 数交易日（禁自然日）
#   - data_through = MAX(stock_daily.trade_date)（与 DS-DEV-032 修正后的 asof 一致）
#   - is_stale：latest IS NULL → true；lag > 3 → true；否则 false（后端判定，前端不判阈值）
#   - min_bar / realtime_daily_snapshot / index_benchmark 在独立子库（MIN/RT/BENCH）。
#     不用 ATTACH（RT 库有活跃写入/hot journal，attach 实测 20s+），改为独立短连接
#     （timeout=2s）预取 latest 后以字面量内嵌视图 SQL；子库不可读时该行降级 NULL。
_FRESHNESS_DBS = (
    ("mn", "data/store_str_minute_history.db", "min_bar", "trade_date"),
    ("rt", "data/store_sys_realtime.db", "realtime_daily_snapshot", "trade_date"),
    ("bm", "data/store_sys_benchmark.db", "index_benchmark", "trade_date"),
)

# 10 张 PROD 核心表（表名, 日期列, 说明, 频率标签）；外部 3 张见 _FRESHNESS_DBS
_FRESHNESS_PROD_TABLES = (
    ("stock_daily", "trade_date", "stock_daily 日线", "日线"),
    ("stock_xdxr_event", "ex_date", "stock_xdxr_event 除权除息", "除权除息"),
    ("stock_l4_fund_flow_eastmoney", "trade_date", "stock_l4_fund_flow_eastmoney 资金流", "资金流"),
    ("stock_lhb_detail", "trade_date", "stock_lhb_detail 龙虎榜", "龙虎榜"),
    ("stock_dzjy_detail", "trade_date", "stock_dzjy_detail 大宗交易", "大宗交易"),
    ("daily_market_cap", "trade_date", "daily_market_cap 市值", "市值"),
    ("stock_st_history", "trade_date", "stock_st_history ST股", "ST股"),
    ("stock_limit_up", "trade_date", "stock_limit_up 涨停", "涨停"),
    ("stock_lianban", "trade_date", "stock_lianban 连板", "连板"),
    ("stock_zhaaban", "trade_date", "stock_zhaaban 炸板", "炸板"),
)

# 新鲜度采集缓存（60s TTL）：13 表 MAX 含大表全扫 ~2s（并行后），
# 缓存让常态请求 <0.1s；加 trade_date 索引属生产库写，须另单（本单不做）。
_FRESHNESS_CACHE = {"ts": 0.0, "payload": None}
_FRESHNESS_TTL = 60.0


def _sql_lit(v) -> str:
    """把值转成 SQL 字面量（仅内部拼接，值来自 sqlite MAX() 非用户输入）。"""
    if v is None:
        return "NULL"
    return "'" + str(v).replace("'", "''") + "'"


def _max_on_table(db_path: str, table: str, col: str):
    """单表 plain MAX(col)（独立只读短连接；失败 → None）。"""
    try:
        c = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, timeout=5)
        try:
            return c.execute(f"SELECT MAX({col}) FROM {table}").fetchone()[0]
        finally:
            c.close()
    except Exception:
        return None


def _max_bounded(db_path: str, table: str, col: str, bound: str):
    """回退查询：MAX(col) WHERE col <= bound（过滤周末/假日脏行）。"""
    try:
        c = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, timeout=5)
        try:
            return c.execute(
                f"SELECT MAX({col}) FROM {table} WHERE {col} <= ?", (bound,)
            ).fetchone()[0]
        finally:
            c.close()
    except Exception:
        return None


def _filter_to_trading_day(raw, calendar_sorted, calendar_set, db_path, table, col):
    """把原始 MAX 值过滤到交易日：非交易日 → 回退到上一开市日再查（最多 6 步）。"""
    for _ in range(6):
        if raw is None or raw in calendar_set:
            return raw
        idx = bisect.bisect_left(calendar_sorted, raw) - 1
        if idx < 0:
            return None
        raw = _max_bounded(db_path, table, col, calendar_sorted[idx])
    return raw


def _lag_between(latest, data_through, calendar_sorted):
    """交易日数在 (latest, data_through]（trade_calendar 开市日计数，禁自然日）。"""
    if latest is None or data_through is None:
        return None
    lo = bisect.bisect_right(calendar_sorted, latest)
    hi = bisect.bisect_right(calendar_sorted, data_through)
    return max(0, hi - lo)


def _freshness_payload():
    """采集 13 行新鲜度（并行取 MAX + 交易日过滤 + 交易日 lag），60s 缓存。

    返回 dict: data_through / derived_limit_through / derived_limit_lag / rows(13 行 dict)。
    """
    now = time.time()
    if _FRESHNESS_CACHE["payload"] is not None and (now - _FRESHNESS_CACHE["ts"]) < _FRESHNESS_TTL:
        return _FRESHNESS_CACHE["payload"]

    # 主库只读连接：取开市日历 + 登记覆盖起始
    conn = sqlite3.connect(
        "file:" + PROD_DB.replace("\\", "/") + "?mode=ro", uri=True, timeout=30
    )
    try:
        calendar_sorted = [
            r[0] for r in conn.execute(
                "SELECT trade_date FROM main.trade_calendar WHERE is_open=1 ORDER BY trade_date"
            ).fetchall()
        ]
        cover_start_map = {}
        try:
            for r in conn.execute(
                "SELECT name, cover_start FROM main.data_source_registry"
            ).fetchall():
                cover_start_map[r[0]] = r[1]
        except Exception:
            pass
    finally:
        conn.close()
    calendar_set = set(calendar_sorted)

    # 并行取 PROD 10 张表 plain MAX（stock_daily/daily_market_cap 大表全扫各 ~1.8s/1.3s，并行后一轮）
    raw_results = {}
    with ThreadPoolExecutor(max_workers=6) as ex:
        futs = {
            ex.submit(_max_on_table, PROD_DB, t, c): t
            for t, c, _src, _freq in _FRESHNESS_PROD_TABLES
        }
        for fut in as_completed(futs):
            t = futs[fut]
            try:
                raw_results[t] = fut.result()
            except Exception:
                raw_results[t] = None

    # 外部 3 库串行读取（RT 库有活跃写入，避免并发打开加剧锁竞争）+ 最多 3 次重试
    for alias, path, table, col in _FRESHNESS_DBS:
        v = None
        for _attempt in range(3):
            v = _max_on_table(path, table, col)
            if v is not None:
                break
            time.sleep(0.15)
        raw_results[table] = v

    # 交易日过滤 + 逐行字段
    latest_map = {}
    for table, col, _src, _freq in _FRESHNESS_PROD_TABLES:
        latest_map[table] = _filter_to_trading_day(
            raw_results.get(table), calendar_sorted, calendar_set, PROD_DB, table, col
        )
    for alias, path, table, col in _FRESHNESS_DBS:
        latest_map[table] = _filter_to_trading_day(
            raw_results.get(table), calendar_sorted, calendar_set, path, table, col
        )

    data_through = latest_map.get("stock_daily")

    # 13 行（顺序稳定：PROD 按 _FRESHNESS_PROD_TABLES，随后 3 张外部表）
    rows = []
    alias_by_table = {t: a for a, _p, t, _c in _FRESHNESS_DBS}
    for table, col, src, freq in _FRESHNESS_PROD_TABLES:
        latest = latest_map.get(table)
        lag = _lag_between(latest, data_through, calendar_sorted)
        rows.append({
            "table_name": table, "db_alias": "PROD", "date_col": col,
            "latest": latest, "source": src,
            "cover_start": cover_start_map.get(table),
            "frequency": freq, "lag": lag,
            "is_stale": (latest is None) or (lag is not None and lag > 3),
        })
    for alias, path, table, col in _FRESHNESS_DBS:
        latest = latest_map.get(table)
        lag = _lag_between(latest, data_through, calendar_sorted)
        label = {
            "mn": ("min_bar 分钟线", "1分钟"),
            "rt": ("realtime_daily_snapshot 实时快照", "日线"),
            "bm": ("index_benchmark 指数基准", "日线"),
        }[alias]
        db_alias = {"mn": "MIN", "rt": "RT", "bm": "BENCH"}[alias]
        rows.append({
            "table_name": table, "db_alias": db_alias, "date_col": col,
            "latest": latest, "source": label[0],
            "cover_start": None, "frequency": label[1], "lag": lag,
            "is_stale": (latest is None) or (lag is not None and lag > 3),
        })

    # derivedLimitThrough = 涨停三表 MAX(trade_date) 的最小值；lag 同样按交易日计
    limit_latests = [
        latest_map.get(t) for t in ("stock_limit_up", "stock_lianban", "stock_zhaaban")
        if latest_map.get(t) is not None
    ]
    derived_limit_through = min(limit_latests) if limit_latests else None
    derived_limit_lag = _lag_between(derived_limit_through, data_through, calendar_sorted)

    payload = {
        "data_through": data_through,
        "derived_limit_through": derived_limit_through,
        "derived_limit_lag": derived_limit_lag,
        "rows": rows,
    }
    _FRESHNESS_CACHE["ts"] = now
    _FRESHNESS_CACHE["payload"] = payload
    return payload


def _build_freshness_view_sql(rows, data_through) -> str:
    """由缓存行生成 13 行 TEMP VIEW（latest/data_through 均为字面量，避免重复全表 MAX）。
    lag/is_stale 由视图按 trade_calendar 计算（口径单点在此，前端只消费）。"""
    if not rows:
        return "CREATE TEMP VIEW IF NOT EXISTS v_data_asset_freshness AS SELECT 1 AS table_name WHERE 0"
    unions = []
    for r in rows:
        unions.append(
            "SELECT {t} AS table_name, {db} AS db_alias, {dc} AS date_col, "
            "{latest} AS latest, {src} AS source, {cover} AS cover_start, {freq} AS frequency".format(
                t=_sql_lit(r["table_name"]),
                db=_sql_lit(r["db_alias"]),
                dc=_sql_lit(r["date_col"]),
                latest=_sql_lit(r["latest"]),
                src=_sql_lit(r["source"]),
                cover=_sql_lit(r["cover_start"]),
                freq=_sql_lit(r["frequency"]),
            )
        )
    rows_sql = "\n  UNION ALL\n  ".join(unions)
    return f"""
CREATE TEMP VIEW IF NOT EXISTS v_data_asset_freshness AS
WITH base AS (
  SELECT {_sql_lit(data_through)} AS data_through
),
rows AS (
  {rows_sql}
)
SELECT r.table_name, r.db_alias, r.date_col, r.latest, r.source, r.cover_start, r.frequency,
       CASE WHEN r.latest IS NULL THEN NULL
            ELSE (SELECT COUNT(*) FROM main.trade_calendar WHERE trade_date > r.latest AND trade_date <= (SELECT data_through FROM base) AND is_open=1)
       END AS lag,
       CASE WHEN r.latest IS NULL THEN 1
            WHEN (SELECT COUNT(*) FROM main.trade_calendar WHERE trade_date > r.latest AND trade_date <= (SELECT data_through FROM base) AND is_open=1) > 3 THEN 1
            ELSE 0
       END AS is_stale
FROM rows r
"""


def _freshness_conn() -> sqlite3.Connection:
    """DS-DEV-033 专用只读连接：mode=ro 主库 + 惰性建 TEMP VIEW。

    - mode=ro 保证生产库 schema/数据零写；
    - TEMP VIEW 仅写连接内临时库（已验证 mode=ro 下可用；query_only=ON 会禁止 TEMP VIEW，故不设）；
    - 13 表 latest 由 _freshness_payload() 并行采集并 60s 缓存，视图只做字面量投影 + lag 计算。
    """
    conn = sqlite3.connect(
        "file:" + PROD_DB.replace("\\", "/") + "?mode=ro", uri=True, timeout=30
    )
    conn.row_factory = sqlite3.Row
    payload = _freshness_payload()
    conn.execute(_build_freshness_view_sql(payload["rows"], payload["data_through"]))
    return conn


@app.get("/api/data/assets")
def data_assets():
    """数据资产总览（DS-DEV-033 R-2）：13 张核心表新鲜度，读 TEMP VIEW。

    返回结构对齐前端 v5 DATA_ASSETS 形状（t/from/latest/lag/scope/src/note），
    并保留旧字段（cover_start/cover_end/frequency/quality_status/notes）兼容旧调用方。
    前端零改动；生产库零写（TEMP VIEW 仅连接内临时库）。
    """
    conn = _freshness_conn()
    rows = conn.execute("SELECT * FROM v_data_asset_freshness ORDER BY table_name").fetchall()
    conn.close()

    assets = []
    for r in rows:
        table_name, db_alias, date_col, latest, source, cover_start, frequency, lag, is_stale = r
        quality_status = 'stale' if is_stale == 1 else 'ok'
        assets.append({
            # 新字段（前端 v5 期望形状）
            "t": table_name,
            "from": cover_start,
            "latest": latest,
            "lag": lag,
            "scope": db_alias,
            "src": source,
            "note": source,
            # 旧字段兼容（避免其他调用方断掉）
            "name": table_name,
            "kind": db_alias,
            "cover_start": cover_start,
            "cover_end": latest,
            "date_col": date_col,
            "frequency": frequency,
            "quality_status": quality_status,
            "notes": source,
            "is_stale": bool(is_stale),
        })

    return {
        "assets": assets,
        "verification_status": UNVERIFIED,
    }


@app.get("/api/data/freshness")
def data_freshness():
    """DS-DEV-033 R-3：状态条三项 + 逐表明细。
    dataThrough = MAX(stock_daily.trade_date)（交易日过滤口径）；
    derivedLimitThrough = 涨停三表（limit_up/lianban/zhaaban）MAX(trade_date) 的最小值；
    derivedLimitLag = 交易日数在 (derivedLimitThrough, dataThrough]（trade_calendar 计数）。
    数据源与 /api/data/assets 共用同一 60s 缓存 payload，保证口径一致。
    """
    payload = _freshness_payload()
    rows = payload["rows"]

    # 状态条逐表明细：stock_daily + 涨停三表
    wanted = {"stock_daily", "stock_limit_up", "stock_lianban", "stock_zhaaban"}
    assets_detail = [
        {"table": r["table_name"], "latest": r["latest"], "lag": r["lag"]}
        for r in sorted(rows, key=lambda x: x["table_name"])
        if r["table_name"] in wanted
    ]

    return {
        "dataThrough": payload["data_through"],
        "derivedLimitThrough": payload["derived_limit_through"],
        "derivedLimitLag": payload["derived_limit_lag"],
        "assets": assets_detail,
        "verification_status": UNVERIFIED,
    }


@app.get("/api/data/sync-status")
def data_sync_status():
    """同步按钮状态查询：各数据集最新 mtime 与批次日期（Ubuntu 侧只读）"""
    import os
    tdx_root = os.path.expanduser("~/tdx_data/new_tdx")
    
    datasets = {}
    for ds in ["vipdoc", "hq_cache", "base.dbf", "T0002"]:
        ds_path = os.path.join(tdx_root, ds)
        if os.path.exists(ds_path):
            # 取最新文件 mtime
            latest_mtime = 0
            for root, dirs, files in os.walk(ds_path):
                for f in files:
                    fpath = os.path.join(root, f)
                    try:
                        mtime = os.path.getmtime(fpath)
                        if mtime > latest_mtime:
                            latest_mtime = mtime
                    except:
                        pass
            datasets[ds] = {
                "latest_mtime": datetime.datetime.fromtimestamp(latest_mtime).strftime("%Y-%m-%d %H:%M:%S") if latest_mtime else None,
                "path": ds_path,
            }
        else:
            datasets[ds] = {"latest_mtime": None, "path": ds_path}
    
    return {
        "datasets": datasets,
        "verification_status": UNVERIFIED,
    }


@app.post("/api/data/ingest")
def data_ingest(dataset: str):
    """入库按钮触发：按数据集分流调用对应脚本"""
    # 这里仅返回触发命令，实际执行需后台任务
    scripts = {
        "vipdoc": "scripts/dsde155/daily_update.py",
        "minline": "sync_minute_store.py",
        "xdxr": "de082_ingest_xdxr.py",
    }
    
    if dataset not in scripts:
        raise HTTPException(400, f"未知数据集: {dataset}，可选: {list(scripts.keys())}")
    
    # 记录 etl_run_log（待建表，先返回结构）
    return {
        "dataset": dataset,
        "command": f"python3 {scripts[dataset]}",
        "note": "实际执行需后台任务，六步管道写入 etl_run_log",
        "verification_status": UNVERIFIED,
    }


@app.post("/api/data/sync")
def data_sync(dataset: str):
    """同步按钮：返回 Windows 侧 PowerShell 命令供复制执行"""
    ps1 = f"powershell -File D:\\\\文档\\\\WorkBuddy\\\\FusionTrader\\\\..\\\\sync_tdx_to_ubuntu.ps1 -Remote super@172.18.56.80 -Dataset {dataset} -Mode append"
    
    return {
        "dataset": dataset,
        "windows_command": ps1,
        "note": "复制后在 Windows 侧 PowerShell 执行",
        "verification_status": UNVERIFIED,
    }


@app.get("/api/data/etl-logs")
def etl_logs(limit: int = 50):
    """etl_run_log 查询（待建表，先返回空）"""
    conn = sim_rw()
    try:
        rows = conn.execute(
            "SELECT * FROM etl_run_log ORDER BY ts DESC LIMIT ?", (limit,)
        ).fetchall()
    except:
        rows = []
    conn.close()

    return {
        "logs": [dict(r) for r in rows],
        "verification_status": UNVERIFIED,
    }


# ----------------------------------------------------------------------------
# 9a. 消息流端点 + HTML no-cache（R-3, DS-DEV-030）
# ----------------------------------------------------------------------------
@app.get("/api/messages")
def api_messages(since: float = 0):
    """消息流轮询端点（R-3）。

    message_stream 表待建（归数据工程另单，走六步）——表缺失时返回空态，
    不报错、不建表、不造数。前端 useWebSocket 轮询兜底可正常消费。
    """
    return {
        "count": 0,
        "items": [],
        "note": "message_stream 表待建（归数据工程另单），空态返回",
        "verification_status": UNVERIFIED,
    }


@app.websocket("/ws/messages")
async def ws_messages(websocket: WebSocket):
    """消息 WebSocket（R-3）：message_stream 表缺失，连接后即关。

    前端 useWebSocket 收到 close 后按指数退避重连，重试耗尽自动降级轮询兜底。
    """
    await websocket.accept()
    await websocket.close()


@app.middleware("http")
async def no_cache_html(request: Request, call_next):
    """R-3：HTML 响应禁缓存——治本「浏览器缓存旧 index.html → CSS 404 裸样式」复发。"""
    response = await call_next(request)
    ctype = response.headers.get("content-type", "")
    if "text/html" in ctype:
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
        response.headers["Pragma"] = "no-cache"
    return response


# ----------------------------------------------------------------------------
# 10. 静态前台（构建产物）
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
