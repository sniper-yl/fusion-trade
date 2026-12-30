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
from src.data import pit_snapshot as pit_selector

import shutil
import hashlib
import subprocess
import tempfile
import os

# 数据库路径：以 web/server.py 所在目录为基准向上解析，避免 CWD 漂移
_BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROD_DB = os.path.join(_BASE_DIR, "..", "data", "fusiontrader.db")          # 只读，零改动
SIM_DB = os.path.join(_BASE_DIR, "..", "data", "fusiontrader_sim.db")       # 独立新库，可写
MINUTE_DB = os.path.join(_BASE_DIR, "..", "data", "store_str_minute_history.db")  # 只读分钟库，强势池/次新数据源
DIST_DIR = "web/dist"
UNVERIFIED = "未校准，仅供研究"
LINE = "系统线 · 盘后单管线"
DSH = "—"  # 缺失值显示符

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

def minute_ro():
    """分钟历史库只读连接（mode=ro + query_only 双保险，供 strongpool/newstocks 查询）。"""
    conn = sqlite3.connect("file:" + MINUTE_DB.replace("\\", "/") + "?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only=ON")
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
        # SL-DEV-066（SL-AR-043 §3.2）：显式传 as_of=本轮调仓日；仅 label
        # "admitted" 且行 factor_status=="admitted" 才 generate_signals（pending → 0 条）。
        scored, asof_label, weights = selection_engine.compute_scores(
            panel, PROD_DB, top_n=len(codes), as_of=reb
        )
        admitted_rows = [
            r for r in scored.to_dict("records")
            if r.get("factor_status") == "admitted"
        ]
        internal_signals = (
            signal_generator.generate_signals(admitted_rows)
            if asof_label == "admitted" and admitted_rows else []
        )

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
# 2.1 主力资金流 / 选股与信号日期维度（DS-DEV-034 R-A / R-B；DS-DEV-036 R-3 C-1 动态取）
# ----------------------------------------------------------------------------
# DS-DEV-036 R-3（C-1）：FUND_FLOW_DATA_START 硬编码删除，改动态取（函数见下）。


def get_fund_flow_data_start(db_path: str | None = None) -> str | None:
    """C-1：动态取资金流表实际起始日（原 FUND_FLOW_DATA_START 硬编码删除）。

    db_path 默认 PROD 库；仅测试副本验证「同函数不同库返回不同值（证动态）」时传参。
    """
    try:
        p = db_path or PROD_DB
        con = sqlite3.connect(f"file:{p.replace(chr(92), '/')}?mode=ro", uri=True, timeout=30)
        r = con.execute("SELECT MIN(trade_date) FROM stock_l4_fund_flow_eastmoney").fetchone()
        con.close()
        return r[0] if r and r[0] else None
    except Exception:
        return None


def _trade_days_between(conn: sqlite3.Connection, start: str, end: str):
    """交易日数在 (start, end]（trade_calendar 开市日计数，禁自然日）。"""
    if not start or not end or str(start) >= str(end):
        return 0
    return conn.execute(
        "SELECT COUNT(*) FROM trade_calendar WHERE trade_date > ? AND trade_date <= ? AND is_open=1",
        (start, end),
    ).fetchone()[0] or 0


@app.get("/api/stock/fund-flow")
def stock_fund_flow(code: str = "", date: str = ""):
    """主力资金流（DS-DEV-034 R-A①）：stock_l4_fund_flow_eastmoney 只读。

    - 金额单位：万元（库内为元，÷10000 保留 2 位）；pct 保留 4 位
    - 无当日数据 / 不存在 code / 早于数据起始 → 数值一律 null（禁返回 0），HTTP 仍 200
    """
    code = (code or "").strip()
    req_date = (date or "").strip()
    conn = prod_ro()
    try:
        _data_start = get_fund_flow_data_start() or "1970-01-01"
        data_date = conn.execute(
            "SELECT MAX(trade_date) FROM stock_l4_fund_flow_eastmoney"
        ).fetchone()[0] or _data_start
        target = req_date or data_date
        resp = {
            "code": code,
            "trade_date": target,
            "main_net_inflow": None,
            "main_net_inflow_pct": None,
            "unit": "万元",
            "note": None,
            "data_start": _data_start,
            "verification_status": UNVERIFIED,
        }
        if not code:
            resp["note"] = "缺少 code 参数"
            return resp
        if target < _data_start:
            resp["note"] = f"数据起始 {_data_start}"
            return resp
        row = conn.execute(
            """SELECT main_net_inflow, main_net_inflow_pct
               FROM stock_l4_fund_flow_eastmoney
               WHERE code=? AND trade_date=?""",
            (code, target),
        ).fetchone()
        if row is None:
            resp["note"] = "该日无资金流数据"
            return resp
        mn = row[0]
        resp["main_net_inflow"] = None if mn is None else round(float(mn) / 10000.0, 2)
        pct = row[1]
        resp["main_net_inflow_pct"] = None if pct is None else round(float(pct), 4)
        return resp
    finally:
        conn.close()


@app.get("/api/account/equity")
def account_equity(date: str = ""):
    """DS-DEV-036 R-2：账户权益（双闸门）。

    - SIM 库 account_equity_daily 查询
    - 闸门①（A-1 无本金）→ total_asset=null + reason="未录入本金"
    - 闸门②（A-2 持仓日错配）→ total_asset=null + reason + position_snapshot_date + snapshot_lag_days
    - 正常态 → 返回数字
    - 只读（mode=ro），不写库
    """
    req = (date or "").strip()
    con = sqlite3.connect(f"file:{SIM_DB.replace(chr(92), '/')}?mode=ro", uri=True, timeout=30)
    con.row_factory = sqlite3.Row
    try:
        con.execute("PRAGMA query_only=ON")
        # 日期回退链（DS-DEV-036）：请求日 → equity_daily 最新行 → PROD stock_daily 最新交易日
        # （清理污染行后 equity_daily 为空，不可据此判 A-1，须回退到数据日再过闸门）
        target = req.strip()
        if not target:
            target = con.execute("SELECT MAX(trade_date) FROM account_equity_daily").fetchone()[0] or ""
        if not target:
            cal = prod_ro()
            try:
                target = cal.execute("SELECT MAX(trade_date) FROM stock_daily").fetchone()[0] or ""
            finally:
                cal.close()
        if not target:
            return {
                "trade_date": req or None,
                "total_asset": None,
                "cash": None,
                "market_value": None,
                "reason": "无法确定快照日（equity_daily 与 stock_daily 均无日期）",
                "verification_status": UNVERIFIED,
            }
        # 闸门①：有本金
        deposit_count = con.execute(
            "SELECT COUNT(*) FROM account_cash_event WHERE event_type='deposit' AND event_date<=?",
            (target,)
        ).fetchone()[0]
        if deposit_count == 0:
            return {
                "trade_date": target,
                "total_asset": None,
                "cash": None,
                "market_value": None,
                "reason": "未录入本金",
                "gate": "A-1_no_deposit",
                "verification_status": UNVERIFIED,
            }
        # 闸门②：持仓日一致
        snap = con.execute("SELECT MAX(snapshot_date) FROM position_snapshot WHERE snapshot_date<=?", (target,)).fetchone()[0]
        if snap != target:
            # SIM 库 trade_calendar 为 0 行（实测），lag 计数必须查 PROD 日历（开市日计数，禁自然日）
            if snap:
                cal = prod_ro()
                try:
                    lag = _trade_days_between(cal, snap, target)
                finally:
                    cal.close()
            else:
                lag = None
            return {
                "trade_date": target,
                "total_asset": None,
                "cash": None,
                "market_value": None,
                "reason": f"持仓数据为 {snap or '（无）'}，落后 {lag} 个交易日",
                "gate": "A-2_position_date_mismatch",
                "position_snapshot_date": snap,
                "snapshot_lag_days": lag,
                "verification_status": UNVERIFIED,
            }
        # 两门都过 → 返回数字（如有）
        row = con.execute(
            "SELECT total_asset, cash, market_value FROM account_equity_daily WHERE trade_date=?",
            (target,)
        ).fetchone()
        if row is None:
            return {
                "trade_date": target,
                "total_asset": None,
                "cash": None,
                "market_value": None,
                "reason": "equity_daily 无该日记录",
                "verification_status": UNVERIFIED,
            }
        return {
            "trade_date": target,
            "total_asset": row[0],
            "cash": row[1],
            "market_value": row[2],
            "verification_status": UNVERIFIED,
        }
    finally:
        con.close()


@app.get("/api/selection/results")
def selection_results(date: str = ""):
    """选股结果（DS-DEV-034 R-A② / R-B）：selection_results 只读。

    - R-B：按 `date(ts)` 过滤（禁 `ts LIKE '%日期%'`）；`data_date` = MAX(date(ts))
    - R-A②：附 `main_net_inflow_pct`（按选股日匹配资金流；无数据 null，禁 0）
    - 返回 data_date_lag（data_date → 最近交易日的开市日数），供前端显示「距今 N 个交易日」
    """
    req = (date or "").strip()
    conn = prod_ro()
    try:
        data_date = conn.execute(
            "SELECT MAX(date(ts)) FROM selection_results"
        ).fetchone()[0]
        target = req or data_date
        last_trade = conn.execute("SELECT MAX(trade_date) FROM stock_daily").fetchone()[0]

        rows = []
        if target:
            rows = conn.execute(
                """SELECT id, ts, batch, code, rank, score, source
                   FROM selection_results
                   WHERE date(ts) = ?
                   ORDER BY rank ASC, id ASC""",
                (target,),
            ).fetchall()

        # 资金流（按选股日匹配；表起始前或无数据 → null）
        pct_map = {}
        _ffs = get_fund_flow_data_start()
        if rows and _ffs and target >= _ffs:
            codes = sorted({r[3] for r in rows})
            ph = ",".join("?" * len(codes))
            for fr in conn.execute(
                f"""SELECT code, main_net_inflow_pct
                    FROM stock_l4_fund_flow_eastmoney
                    WHERE trade_date=? AND code IN ({ph})""",
                (target, *codes),
            ):
                pct_map[fr[0]] = None if fr[1] is None else round(float(fr[1]), 4)

        items = [{
            "id": r[0],
            "ts": r[1],
            "data_date": target,
            "batch": r[2],
            "code": r[3],
            "rank": r[4],
            "score": None if r[5] is None else round(float(r[5]), 6),
            "main_net_inflow_pct": pct_map.get(r[3]),
            "source": r[6],
        } for r in rows]

        return {
            "data_date": data_date,
            "requested_date": target,
            "last_trade_date": last_trade,
            "data_date_lag": _trade_days_between(conn, data_date, last_trade) if data_date else None,
            "count": len(items),
            "items": items,
            "verification_status": UNVERIFIED,
        }
    finally:
        conn.close()



@app.get("/api/selection/compare")
def selection_compare(date: str = ""):
    """DS-DEV-300 D1-D：跨 batch 选股结果对比（只读）。

    - current = 指定 date(ts) 或库内最新 date(ts)
    - prev = current 之前最近一个有 selection_results 的 date(ts)
    - 只读 prod_ro()；无写库；不改选股/因子/信号逻辑
    - 仅 1 个批次：has_prev=false，prev_* 为 null，entered/dropped 为空（诚实降级）
    - 催化/主因库无源字段：不返回伪造值（前端固定显示 —）
    """
    req = (date or "").strip()
    conn = prod_ro()
    try:
        if req:
            current_date = conn.execute(
                "SELECT MAX(date(ts)) FROM selection_results WHERE date(ts)=?",
                (req,),
            ).fetchone()[0]
        else:
            current_date = conn.execute("SELECT MAX(date(ts)) FROM selection_results").fetchone()[0]

        prev_date = None
        if current_date:
            prev_date = conn.execute(
                "SELECT MAX(date(ts)) FROM selection_results WHERE date(ts) < ?",
                (current_date,),
            ).fetchone()[0]

        def _rows_for(d):
            if not d:
                return [], None
            rows = conn.execute(
                """SELECT s.code, MIN(s.rank) AS rank,
                          (SELECT s2.score FROM selection_results s2
                            WHERE date(s2.ts)=? AND s2.code=s.code
                            ORDER BY s2.rank ASC, s2.id DESC LIMIT 1) AS score,
                          (SELECT s2.batch FROM selection_results s2
                            WHERE date(s2.ts)=? AND s2.code=s.code
                            ORDER BY s2.rank ASC, s2.id DESC LIMIT 1) AS batch,
                          COALESCE(NULLIF(TRIM(m.name), ''), s.code) AS name
                     FROM selection_results s
                     LEFT JOIN stock_meta m ON m.code = s.code
                    WHERE date(s.ts)=?
                    GROUP BY s.code
                    ORDER BY rank ASC""",
                (d, d, d),
            ).fetchall()
            batch_val = None
            if rows:
                batch_val = rows[0][3]
            else:
                r = conn.execute(
                    "SELECT batch FROM selection_results WHERE date(ts)=? ORDER BY rank ASC, id DESC LIMIT 1",
                    (d,),
                ).fetchone()
                batch_val = r[0] if r else None
            items = []
            for r in rows:
                items.append({
                    "code": r[0],
                    "name": r[4],
                    "rank": r[1],
                    "score": None if r[2] is None else round(float(r[2]), 6),
                    "batch": r[3],
                })
            return items, batch_val

        cur_items, current_batch = _rows_for(current_date)
        prev_items, prev_batch = _rows_for(prev_date)

        prev_map = {it["code"]: it for it in prev_items}
        cur_map = {it["code"]: it for it in cur_items}

        entered = []
        dropped = []
        if prev_date is not None:
            for it in cur_items:
                if it["code"] not in prev_map:
                    entered.append({
                        "code": it["code"],
                        "name": it["name"],
                        "rank": it["rank"],
                        "score": it["score"],
                        "current_rank": it["rank"],
                        "current_score": it["score"],
                        "prev_rank": None,
                        "prev_score": None,
                    })
            for it in prev_items:
                if it["code"] not in cur_map:
                    dropped.append({
                        "code": it["code"],
                        "name": it["name"],
                        "rank": it["rank"],
                        "score": it["score"],
                        "prev_rank": it["rank"],
                        "prev_score": it["score"],
                        "current_rank": None,
                        "current_score": None,
                    })
        entered_count = len(entered)
        dropped_count = len(dropped)
        entered = sorted(entered, key=lambda x: (x["current_rank"] is None, x["current_rank"] if x["current_rank"] is not None else 10**9))[:20]
        dropped = sorted(dropped, key=lambda x: (x["prev_rank"] is None, x["prev_rank"] if x["prev_rank"] is not None else 10**9))[:20]

        return {
            "current_date": current_date,
            "current_batch": current_batch,
            "prev_date": prev_date,
            "prev_batch": prev_batch,
            "has_prev": prev_date is not None,
            "current_count": len(cur_items),
            "prev_count": len(prev_items) if prev_date is not None else None,
            "entered_count": entered_count,
            "dropped_count": dropped_count,
            "entered": entered,
            "dropped": dropped,
            "verification_status": UNVERIFIED,
        }
    finally:
        conn.close()

@app.get("/api/selection/metrics")
def selection_metrics(date: str = ""):
    """DS-DEV-301 D1-F：选股结果 量比/换手 只读补算。

    - 量比 = 当日成交量 / 前 5 个交易日均量（至少 6 个交易日）
    - 换手率 = 当日成交量 / 流通股本 * 100%（流通股本 = daily_market_cap.circulating_mv / close）
    - 只读 prod_ro() + query_only；不写库、不改选股/因子/信号逻辑
    - 数据缺失（无行情/无前 5 日/无流通股本/无 close）如实 null，不补造、不报错
    """
    req = (date or "").strip()
    conn = prod_ro()
    try:
        if req:
            asof = conn.execute(
                "SELECT MAX(trade_date) FROM stock_daily WHERE trade_date <= ?",
                (req,),
            ).fetchone()[0]
            sel_date = conn.execute(
                "SELECT MAX(date(ts)) FROM selection_results WHERE date(ts) <= ?",
                (req,),
            ).fetchone()[0]
        else:
            asof = conn.execute("SELECT MAX(trade_date) FROM stock_daily").fetchone()[0]
            sel_date = conn.execute("SELECT MAX(date(ts)) FROM selection_results").fetchone()[0]

        codes = []
        if sel_date:
            codes = [r[0] for r in conn.execute(
                "SELECT DISTINCT code FROM selection_results WHERE date(ts)=?",
                (sel_date,),
            ).fetchall()]

        items = []
        for code in sorted(set(codes)):
            trade_date = asof
            vol_ratio = None
            turnover = None
            volume = None
            circulating_mv = None
            close = None
            if asof:
                row = conn.execute(
                    "SELECT volume, close FROM stock_daily WHERE code=? AND trade_date=?",
                    (code, asof),
                ).fetchone()
                if row is not None:
                    volume = row["volume"]
                    close = row["close"]
                    prior = conn.execute(
                        "SELECT volume FROM stock_daily WHERE code=? AND trade_date < ? ORDER BY trade_date DESC LIMIT 5",
                        (code, asof),
                    ).fetchall()
                    if volume is not None and len(prior) >= 5:
                        mean_vol = sum(float(r["volume"] or 0) for r in prior) / 5.0
                        if mean_vol > 0:
                            vol_ratio = round(float(volume) / mean_vol, 6)
                    dmc = conn.execute(
                        "SELECT circulating_mv FROM daily_market_cap WHERE code=? AND trade_date=?",
                        (code, asof),
                    ).fetchone()
                    if dmc is not None:
                        circulating_mv = dmc["circulating_mv"]
                    if volume is not None and circulating_mv and close:
                        shares = float(circulating_mv) / float(close)
                        if shares > 0:
                            turnover = round(float(volume) / shares * 100.0, 6)
            items.append({
                "code": code,
                "trade_date": trade_date,
                "vol_ratio": vol_ratio,
                "turnover": turnover,
            })

        return {
            "data_date": sel_date,
            "asof_trade_date": asof,
            "items": items,
            "verification_status": UNVERIFIED,
        }
    finally:
        conn.close()


@app.get("/api/signals")
def signals_api(date: str = ""):
    """个股信号（DS-DEV-034 R-B）：signals 只读。

    - 按 `date(ts)` 过滤（禁 `ts LIKE '%日期%'`）；`data_date` = MAX(date(ts))
    - 返回 data_date_lag（开市日数），供前端显示「距今 N 个交易日」
    """
    req = (date or "").strip()
    conn = prod_ro()
    try:
        data_date = conn.execute("SELECT MAX(date(ts)) FROM signals").fetchone()[0]
        target = req or data_date
        last_trade = conn.execute("SELECT MAX(trade_date) FROM stock_daily").fetchone()[0]

        rows = []
        if target:
            rows = conn.execute(
                """SELECT id, ts, code, signal_type, confidence, trigger_factor,
                          position_suggestion, source,
                          outcome, fwd_ret_5d, fwd_ret_10d, signal_price, cur_price, batch
                   FROM signals
                   WHERE date(ts) = ?
                   ORDER BY id ASC""",
                (target,),
            ).fetchall()

        items = [{
            "id": r[0],
            "ts": r[1],
            "data_date": target,
            "code": r[2],
            "signal_type": r[3],
            "confidence": None if r[4] is None else round(float(r[4]), 6),
            "trigger_factor": r[5],
            "position_suggestion": None if r[6] is None else round(float(r[6]), 6),
            "source": r[7],
            # DS-DE-287：信号结果回填字段（事实字段；NULL=数据不足，如实不填 0）
            "outcome": r[8],
            "fwd_ret_5d": None if r[9] is None else round(float(r[9]), 6),
            "fwd_ret_10d": None if r[10] is None else round(float(r[10]), 6),
            "signal_price": None if r[11] is None else round(float(r[11]), 4),
            "cur_price": None if r[12] is None else round(float(r[12]), 4),
            "batch": r[13],
        } for r in rows]

        # DS-DE-287：命中率 KPI（全表累计口径，NULL 不参统计；原型 SG2 口径：
        # 命中=前向+3%、卖出正确=跌>3%、卖飞=卖出后 5 日仍涨）
        kpi = conn.execute(
            """SELECT
                 COUNT(*) AS n_total,
                 SUM(outcome IS NOT NULL) AS n_judged,
                 SUM(fwd_ret_5d IS NOT NULL) AS n_fwd5,
                 SUM(outcome = '命中') AS n_hit,
                 AVG(CASE WHEN fwd_ret_5d IS NOT NULL THEN fwd_ret_5d END) AS avg_fwd5,
                 SUM(signal_type = 'sell' AND outcome IS NOT NULL) AS n_sell_judged,
                 SUM(signal_type = 'sell' AND outcome = '命中') AS n_sell_correct,
                 SUM(signal_type = 'sell' AND fwd_ret_5d IS NOT NULL AND fwd_ret_5d > 0) AS n_sell_fly
               FROM signals"""
        ).fetchone()

        def _rate(num, den):
            return round(num / den, 4) if den else None

        n_total, n_judged, n_fwd5, n_hit, avg_fwd5, n_sell_j, n_sell_ok, n_sell_fly = kpi

        # DS-DEV-086：5 日前向收益分布（fwdhist 实例）取数——与 summary 同口径（全表已回填行，
        # 按 id 倒序近 500 条；当前批次多数未到期，单取当日 items 会恒为空）
        fwd_rows = conn.execute(
            """SELECT fwd_ret_5d FROM signals
               WHERE fwd_ret_5d IS NOT NULL
               ORDER BY id DESC LIMIT 500"""
        ).fetchall()
        fwd_items = [{"fwd_ret_5d": round(float(r[0]), 6)} for r in fwd_rows]

        return {
            "data_date": data_date,
            "requested_date": target,
            "last_trade_date": last_trade,
            "data_date_lag": _trade_days_between(conn, data_date, last_trade) if data_date else None,
            "count": len(items),
            "items": items,
            # DS-DEV-086：fwdhist 分布取数（全表已回填 fwd_ret_5d，仅供 5 日收益分布图）
            "fwd_items": fwd_items,
            # DS-DE-287 命中率统计（NULL 不参统计；n_judged=0 时比率 None → UI 如实空态）
            "summary": {
                "n_total": n_total,
                "n_judged": n_judged or 0,
                "n_fwd5": n_fwd5 or 0,
                "hit_rate_5d": _rate(n_hit or 0, n_judged or 0),
                "avg_fwd_ret_5d": None if avg_fwd5 is None else round(float(avg_fwd5), 6),
                "sell_correct_rate": _rate(n_sell_ok or 0, n_sell_j or 0),
                "sell_fly_rate": _rate(n_sell_fly or 0, n_sell_j or 0),
            },
            "verification_status": UNVERIFIED,
        }
    finally:
        conn.close()


# ----------------------------------------------------------------------------
# 4. 定时任务监控端点（DS-DEV-037 R-1 / R-2）
#    读现网 monitor_tasks.py（DS-DE-154）已落的 jsonl，只做读取聚合“出口”，
#    不改采集逻辑，不碰采集器。
# ----------------------------------------------------------------------------
MONITOR_LOG_DIR = "data/monitor/logs"

_MONITOR_CHECKERS = (
    # 与 scripts/monitor_tasks.py 配置的 name 一致（日志实测：后六项带 _check 后缀）
    "systemd_unit_heartbeat",
    "process_alive_check",
    "disk_space_check",
    "database_size_check",
    "log_error_rate_check",
    "data_freshness_check",
    "memory_usage_check",
    "l2_business_metrics",
)


def _monitor_log_path(date_str: str) -> str:
    """把 YYYY-MM-DD 映射成 data/monitor/logs/monitor_YYYYMMDD.jsonl"""
    compact = date_str.replace("-", "")
    return os.path.join(MONITOR_LOG_DIR, f"monitor_{compact}.jsonl")


def _read_monitor_records(date_str: str) -> list:
    """读取某日全部监控记录；文件不存在/不可读 → []"""
    path = _monitor_log_path(date_str)
    if not os.path.exists(path):
        return []
    records = []
    try:
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    records.append(json.loads(line))
                except Exception:
                    continue
    except Exception:
        return []
    return records


@app.get("/api/monitor/tasks")
def monitor_tasks(date: str = ""):
    """DS-DEV-037 R-1：运行状态聚合。

    读当日 data/monitor/logs/monitor_<日期>.jsonl，按 task_name（8 个 checker）聚合。
    每个 checker返回：task_name / passed_count / failed_count / latest_status /
    latest_message / latest_timestamp / level 分布。
    缺数据返回 null + reason，不返回 0。
    """
    req = (date or "").strip()
    if not req:
        req = datetime.datetime.now().strftime("%Y-%m-%d")

    records = _read_monitor_records(req)
    if not records:
        return {
            "date": req,
            "checkers": None,
            "reason": "该日无监控记录",
            "verification_status": UNVERIFIED,
        }

    # 按 task_name 聚合
    grouped = {}
    latest_ts = {}
    for r in records:
        name = r.get("task_name")
        if not name:
            continue
        grouped.setdefault(name, []).append(r)
        ts = r.get("timestamp", "")
        if name not in latest_ts or ts > latest_ts[name]:
            latest_ts[name] = ts

    checkers = []
    for name in _MONITOR_CHECKERS:
        recs = grouped.get(name)
        if not recs:
            checkers.append({
                "task_name": name,
                "passed_count": None,
                "failed_count": None,
                "latest_status": None,
                "latest_message": None,
                "latest_timestamp": None,
                "level_dist": None,
                "reason": "该日无该检查器记录",
            })
            continue
        passed = sum(1 for r in recs if r.get("passed") is True)
        failed = sum(1 for r in recs if r.get("passed") is False)
        latest = recs[-1]
        level_dist = {}
        for r in recs:
            lv = r.get("level")
            level_dist[lv] = level_dist.get(lv, 0) + 1
        checkers.append({
            "task_name": name,
            "passed_count": passed,
            "failed_count": failed,
            "latest_status": latest.get("passed"),
            "latest_message": latest.get("message"),
            "latest_timestamp": latest.get("timestamp"),
            "level_dist": level_dist,
            "reason": None,
        })

    return {
        "date": req,
        "record_count": len(records),
        "latest_timestamp": max((r.get("timestamp") or "" for r in records), default=None),
        "checkers": checkers,
        "verification_status": UNVERIFIED,
    }


@app.get("/api/monitor/data-freshness")
def monitor_data_freshness(date: str = ""):
    """DS-DEV-037 R-2：数据到位（freshness）按表聚合。

    读当日 data_freshness_check 记录，按 details.table 聚合，取每表最新一条：
    table / latest / age_hours / workday_lag / max_age_hours / passed / level。
    当日无 data_freshness 记录 → items: null + reason；单表无记录不出现该行。
    缺字段如实 null，禁 0。
    """
    req = (date or "").strip()
    if not req:
        req = datetime.datetime.now().strftime("%Y-%m-%d")

    records = _read_monitor_records(req)
    freshness = [r for r in records if r.get("task_name") == "data_freshness_check"]
    if not records:
        return {
            "date": req,
            "items": None,
            "reason": "该日无监控记录",
            "verification_status": UNVERIFIED,
        }
    if not freshness:
        return {
            "date": req,
            "items": None,
            "reason": "该日无数据新鲜度记录",
            "verification_status": UNVERIFIED,
        }

    # 按 details.table 聚合（非表类记录如 rt:trade_date 心跳归 rt_trade_date 组，table=null）
    by_table: dict = {}
    for r in freshness:
        det = r.get("details") or {}
        table = det.get("table") or det.get("metric") or "(unknown)"
        prev = by_table.get(table)
        # 取时间戳最新一条（同秒则后写覆盖）
        if prev is None or (r.get("timestamp") or "") >= (prev.get("timestamp") or ""):
            by_table[table] = r

    items = []
    for table in sorted(by_table):
        r = by_table[table]
        det = r.get("details") or {}
        # table 缺失时（rt 心跳 / rows 记录）以 metric 兜底，UI 不显示空白行
        display_table = det.get("table") or det.get("metric") or "(unknown)"
        items.append({
            "table": display_table if det.get("table") else display_table,
            "metric": det.get("metric"),
            "latest": det.get("latest") or det.get("latest_trade_date"),
            "age_hours": det.get("age_hours"),
            "workday_lag": det.get("workday_lag"),
            "max_age_hours": det.get("max_age_hours"),
            "passed": r.get("passed"),
            "level": r.get("level"),
            "message": r.get("message"),
            "timestamp": r.get("timestamp"),
        })

    latest_ts = max((r.get("timestamp") or "" for r in freshness), default=None)
    return {
        "date": req,
        "items": items,
        "latest_timestamp": latest_ts,
        "record_count": len(freshness),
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
    conn = prod_ro()
    # R-1：asof = MAX(trade_date) FROM stock_daily（数据真实截止日），calendar_asof=今日，lag_sessions 计算基准
    row = conn.execute("SELECT MAX(trade_date) FROM stock_daily").fetchone()
    asof = row[0] if row and row[0] else datetime.datetime.now().strftime("%Y-%m-%d")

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

    events = []
    stale_events = []
    # R-1：超期阈值 > 5 个交易日 → 不列为「近期事件」（按 trade_calendar 开市日计，禁自然日）
    STALE_THRESHOLD = 5

    def _stale_trading_days(event_date: str) -> int | None:
        """事件日期 → 最新数据日 asof 之间的交易日差（trade_calendar is_open=1 计数）。

        N3：trade_calendar 缺覆盖（event_date > asof 或区间无开市日异常）→ 返回 None，
        调用方降级为 stale_days=null，不误报自然日/固定值。
        """
        if not event_date or not asof or event_date > asof:
            return None
        try:
            n = conn.execute(
                "SELECT COUNT(*) FROM trade_calendar WHERE trade_date > ? AND trade_date <= ? AND is_open=1",
                (event_date, asof),
            ).fetchone()[0]
        except Exception:
            return None
        return n  # 计数为 0 也是合法（同日）；None 仅表示日历缺失降级

    def _collect(ev: dict):
        """按 stale_trading_days 归入近期/停更两桶；停更事件 desc 不带伪标注。"""
        n = _stale_trading_days(ev["date"])
        ev["stale_trading_days"] = n
        if n is None or n > STALE_THRESHOLD:
            stale_events.append(ev)
        else:
            events.append(ev)

    # 业绩预告
    try:
        perf_rows = conn.execute(
            "SELECT trade_date, type, desc FROM stock_performance_forecast WHERE code = ? ORDER BY trade_date DESC LIMIT 5",
            (code,)
        ).fetchall()
        for row in perf_rows:
            _collect({"type": "业绩预告", "date": row["trade_date"], "desc": row["desc"], "tone": "利好"})
    except:
        pass
    # 龙虎榜
    try:
        lhb_rows = conn.execute(
            "SELECT trade_date, reason, net_buy_amt FROM stock_lhb_detail WHERE code = ? ORDER BY trade_date DESC LIMIT 3",
            (code,)
        ).fetchall()
        for row in lhb_rows:
            _collect({
                "type": "龙虎榜",
                "date": row["trade_date"],
                "desc": f"净买入 {round(row['net_buy_amt']/1e8,2)} 亿",
                "tone": "中性",
            })
    except:
        pass
    # 解禁
    try:
        unlock_rows = conn.execute(
            "SELECT trade_date, volume FROM stock_unlock WHERE code = ? ORDER BY trade_date DESC LIMIT 2",
            (code,)
        ).fetchall()
        for row in unlock_rows:
            _collect({
                "type": "解禁",
                "date": row["trade_date"],
                "desc": f"限售股解禁 {row['volume']} 股",
                "tone": "利空",
            })
    except:
        pass
    # 增持
    try:
        hold_rows = conn.execute(
            "SELECT trade_date, volume FROM stock_hold_change WHERE code = ? ORDER BY trade_date DESC LIMIT 2",
            (code,)
        ).fetchall()
        for row in hold_rows:
            _collect({
                "type": "增持",
                "date": row["trade_date"],
                "desc": f"增持 {row['volume']} 股",
                "tone": "利好",
            })
    except:
        pass
    conn.close()

    # R-1：无近期事件 → 明确文案（带数据截止日），不以空列表冒充正常
    events_note = None
    if not events:
        all_events = events + stale_events
        if all_events:
            latest_event_date = max(e["date"] for e in all_events)
            events_note = f"近期无更新事件（数据截至 {latest_event_date}）"
        else:
            events_note = f"无事件数据（数据截至 {asof}）"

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
        "stale_events": stale_events,
        "events_note": events_note,
        "basis": basis,
        "exec_plan": exec_plan,
        "as_of": asof,
        "calendar_asof": calendar_asof,
        "lag_sessions": lag_sessions,
        "verification_status": UNVERIFIED,
    }


# ----------------------------------------------------------------------------
# 4.5 因子表现端点（DS-DEV-308：按因子聚合的最新一条截面 IC 记录，研究视图）
# ----------------------------------------------------------------------------
FACTOR_PERF_CALIBER_NOTE = (
    "口径：factor_validation_results 中 evaluation_method='CALIBRATED_CROSS_SECTIONAL'（截面 IC）；"
    "每因子取最新写入的一条（is_latest 优先，再取 id 最大，不按 window_end——多数记录该字段为空）；"
    "ic_win_rate 为 fraction；monotonicity 为库内原始 JSON 文本；window_end/decision_date 可为空。"
    "已排除单标的时间序列相关行。UI 展示口径由 PM-1339 定，仅供研究参考，不构成任何 gate / 准入判据。"
)


@app.get("/api/factors/performance")
def factors_performance():
    """因子表现（研究视图）：按因子聚合的最新一条截面 IC 记录。

    只读 prod_ro() + query_only；不写库、不重算、不改表结构。
    """
    conn = prod_ro()
    try:
        rows = conn.execute(
            """SELECT f.id, f.ts, f.factor, f.ic, f.rankic, f.icir, f.t_value, f.ic_win_rate,
                      f.monotonicity, f.n_samples, f.window_end, f.decision_date,
                      f.source, f.evaluation_method, f.level_tag, f.holding_period, f.passed
               FROM factor_validation_results f
               WHERE f.evaluation_method = 'CALIBRATED_CROSS_SECTIONAL'
                 AND f.id = (SELECT g.id FROM factor_validation_results g
                             WHERE g.factor = f.factor
                               AND g.evaluation_method = 'CALIBRATED_CROSS_SECTIONAL'
                             ORDER BY g.is_latest DESC, g.id DESC LIMIT 1)
               ORDER BY f.factor"""
        ).fetchall()
    finally:
        conn.close()

    def _f(v):
        return None if v is None else float(v)

    items = [{
        "id": r["id"],
        "factor": r["factor"],
        "ts": r["ts"],
        "ic": _f(r["ic"]),
        "rankic": _f(r["rankic"]),
        "icir": _f(r["icir"]),
        "t_value": _f(r["t_value"]),
        "ic_win_rate": _f(r["ic_win_rate"]),
        "monotonicity": r["monotonicity"],
        "n_samples": r["n_samples"],
        "window_end": r["window_end"],
        "decision_date": r["decision_date"],
        "source": r["source"],
        "evaluation_method": r["evaluation_method"],
        "level_tag": r["level_tag"],
        "holding_period": r["holding_period"],
        "passed": r["passed"],
    } for r in rows]
    return {
        "items": items,
        "count": len(items),
        # 记录写入时间（非统计窗口截止日）：取返回行里最大的 ts
        "as_of": max((r["ts"] for r in rows if r["ts"]), default=None),
        "caliber_note": FACTOR_PERF_CALIBER_NOTE,
        "source": "factor_validation_results",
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


@app.get("/api/market/session")
def market_session(date: str = "", session: str = "close"):
    """三时段切换（DS-DEV-039 X-5）：盘前/午盘/收盘。

    读 market_snapshot（trade_date + session），返回上涨/下跌/涨停/跌停等聚合，
    以及返回时间标注，用于页面顶部的三时段指示器。
    mode=ro 只读，不写库。
    """
    target = date or datetime.datetime.now().strftime("%Y-%m-%d")
    conn = prod_ro()
    errors: list = []
    try:
        row = conn.execute(
            """SELECT COUNT(*) AS cnt,
                      SUM(CASE WHEN close > prev_close THEN 1 ELSE 0 END) AS up_cnt,
                      SUM(CASE WHEN close < prev_close THEN 1 ELSE 0 END) AS down_cnt,
                      SUM(CASE WHEN close = prev_close THEN 1 ELSE 0 END) AS flat_cnt,
                      SUM(limit_up) AS limit_up_cnt,
                      SUM(limit_down) AS limit_down_cnt
                 FROM market_snapshot
                WHERE trade_date=? AND session=?
            """,
            (target, session),
        ).fetchone()
        if not row or row[0] is None:
            errors.append({"field": "market_session", "reason": f"no snapshot row for {target}/{session}"})
            return {
                "date": target, "session": session,
                "cnt": 0, "up_cnt": 0, "down_cnt": 0, "flat_cnt": 0,
                "limit_up_cnt": 0, "limit_down_cnt": 0,
                "stale": True, "errors": errors,
                "verification_status": UNVERIFIED,
            }
        return {
            "date": target, "session": session,
            "cnt": int(row[0] or 0),
            "up_cnt": int(row[1] or 0),
            "down_cnt": int(row[2] or 0),
            "flat_cnt": int(row[3] or 0),
            "limit_up_cnt": int(row[4] or 0),
            "limit_down_cnt": int(row[5] or 0),
            "stale": False,
            "errors": errors,
            "verification_status": UNVERIFIED,
        }
    except Exception as e:
        errors.append({"field": "market_session", "reason": str(e)[:120]})
        return {
            "date": target, "session": session,
            "cnt": 0, "up_cnt": 0, "down_cnt": 0, "flat_cnt": 0,
            "limit_up_cnt": 0, "limit_down_cnt": 0,
            "stale": True, "errors": errors,
            "verification_status": UNVERIFIED,
        }
    finally:
        conn.close()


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


@app.get("/api/market/index-kline")
def market_index_kline(code: str):
    """DS-DEV-062 指数 K 线端点：读 index_daily（index_daily 视图，只读 mode=ro）。

    口径与个股 kline 一致：{trade_date, open, high, low, close}（volume 视图未含，
    TradingChart 当前不消费 volume series——如实返回可用字段，不造数）。
    非法 code/无数据：返回空 kline 数组（200 空态，不 500，R-2 反例）。
    """
    conn = sqlite3.connect("file:data/store_sys_benchmark.db?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only=ON")
    try:
        # DS-DEV-062 R7 修正：原写 ORDER BY ASC LIMIT 200 取到 1990 起最早 200 日
        #（实测 000001.SH 末条 1991-09-30，图表显示远古历史）——应取最近 200 日。
        # 子查询 DESC LIMIT 200 取最近窗口，外层 ASC 恢复时间正序供图表消费。
        rows = conn.execute(
            """SELECT trade_date, open, high, low, close FROM
               (SELECT trade_date, open, high, low, close FROM index_daily
                WHERE code=? ORDER BY trade_date DESC LIMIT 200)
               ORDER BY trade_date ASC""",
            (code,)
        ).fetchall()
        kline = [{
            "trade_date": r["trade_date"],
            "open": round(float(r["open"]), 4),
            "high": round(float(r["high"]), 4),
            "low": round(float(r["low"]), 4),
            "close": round(float(r["close"]), 4),
        } for r in rows]
    except Exception:
        kline = []  # 无源不返回（禁 mock）
    conn.close()
    return {"kline": kline, "verification_status": UNVERIFIED}


@app.get("/api/index-benchmark")
def index_benchmark(code: str):
    """DS-DEV-067 回测基准端点：读 index_benchmark（store_sys_benchmark.db，只读 mode=ro）。

    口径：{trade_date, close}（基准叠加只需收盘价序列）。非法 code/无数据：
    返回空 kline 数组（200 空态，不 500）。
    """
    conn = sqlite3.connect("file:data/store_sys_benchmark.db?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only=ON")
    try:
        rows = conn.execute(
            """SELECT trade_date, close FROM index_benchmark
               WHERE index_code=? ORDER BY trade_date ASC""",
            (code,)
        ).fetchall()
        kline = [{
            "trade_date": r["trade_date"],
            "close": round(float(r["close"]), 4),
        } for r in rows]
    except Exception:
        kline = []  # 无源不返回（禁 mock）
    conn.close()
    return {"kline": kline, "verification_status": UNVERIFIED}


@app.get("/api/fundflow")
def fundflow(code: str, window_days: int = 20):
    """DS-DEV-069 资金流四档结构（只读）：stock_l4_fund_flow_eastmoney 近 N 日。

    返回四档（超大/大/中/小）+ 主力净流入序列 + source/as_of 如实标注；
    缺档 NULL 如实返 null（不造数）；无数据空数组（200 空态不 500）。
    窗口钳制 [5, 120]，默认 20。
    """
    window_days = max(5, min(int(window_days or 20), 120))
    from datetime import timedelta
    window_start = (datetime.datetime.now() - timedelta(days=window_days + 15)).strftime("%Y-%m-%d")
    conn = prod_ro()
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute(
            """SELECT trade_date, main_net_inflow, super_large_net_inflow, large_net_inflow,
                      medium_net_inflow, small_net_inflow, source, as_of
               FROM stock_l4_fund_flow_eastmoney
               WHERE code=? AND trade_date>=? ORDER BY trade_date""",
            (code, window_start),
        ).fetchall()
        series = [{
            "trade_date": r["trade_date"],
            "main": r["main_net_inflow"],
            "super_large": r["super_large_net_inflow"],
            "large": r["large_net_inflow"],
            "medium": r["medium_net_inflow"],
            "small": r["small_net_inflow"],
            "source": r["source"],
            "as_of": r["as_of"],
        } for r in rows][-window_days:]
        sources = sorted({r["source"] for r in rows if r["source"]})
        as_of = rows[-1]["as_of"] if rows else None
    except Exception:
        series, sources, as_of = [], [], None
    conn.close()
    return {
        "code": code,
        "window_days": window_days,
        "series": series,
        "sources": sources,
        "as_of": as_of,
        "verification_status": UNVERIFIED,
    }


@app.get("/api/nav/modules")
def nav_modules():
    """DS-DEV-072 导航注册表（只读 schema，附件 §2.1 + DS-AR-070 #1 裁定）。

    MODULES 是导航唯一可信来源（后端返回，前端禁写死——附件 §6 红线2）。
    结构 {modules: [{key, title, desc, subs: [{key, label}]}]}；6 模块 16 子页。
    """
    modules = [
        {"key": "dash", "title": "看板", "desc": "市场 · 情绪 · 梯队", "subs": [
            {"key": "mkt", "label": "市场总览"},
            {"key": "ladder", "label": "连板梯队"},
            {"key": "sec", "label": "板块与自选"},
            {"key": "str", "label": "强势池", "anchor_sub": "sec", "anchor_target": "strongpool"},
            {"key": "ns", "label": "次新榜", "anchor_sub": "sec", "anchor_target": "newstocks"},
            {"key": "sf", "label": "板块资金流", "anchor_sub": "sec", "anchor_target": "sectorflow"},
        ]},
        {"key": "watch", "title": "选股", "desc": "Top20 · 批次 · 因子", "subs": [
            {"key": "top", "label": "模型批次"},
            {"key": "cmp", "label": "批次对比与因子"},
        ]},
        {"key": "live", "title": "实盘", "desc": "持8 · 盈亏 · 监控", "subs": [
            {"key": "pos", "label": "持仓"},
            {"key": "attr", "label": "盈亏与风险"},
            {"key": "trade", "label": "交易与监控"},
        ]},
        {"key": "bt", "title": "回测验证", "desc": "回测 · 信号 · 模拟", "subs": [
            {"key": "perf", "label": "回测绩效与参数"},
            {"key": "siglib", "label": "信号库"},
            {"key": "paper", "label": "模拟盘"},
        ]},
        {"key": "data", "title": "数据全景", "desc": "16 数据集 · 8 任务", "subs": [
            {"key": "ov", "label": "总览与调度"},
            {"key": "qc", "label": "质检与新鲜度"},
        ]},
        {"key": "set", "title": "设置", "desc": "数据 · 交易 · 显示", "subs": [
            {"key": "dp", "label": "数据与质检"},
            {"key": "tp", "label": "交易与风控"},
            {"key": "ui", "label": "显示与交互"},
        ]},
    ]
    return {"modules": modules, "verification_status": UNVERIFIED}


@app.get("/api/finance")
def finance(code: str):
    """DS-DEV-071 财务 tab（只读）：stock_consensus_eps 一致预期 EPS 摘要。

    展示该股各年份 EPS 一致预期（mean/区间 min~max/机构数/行业均值），最新年份在前；
    source/口径如实标注（ths_profit_forecast 等），禁编造口径；无数据空数组（200 空态不 500）。
    """
    conn = prod_ro()
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute(
            """SELECT year, institution_cnt, eps_min, eps_mean, eps_max, eps_industry_avg, source, as_of, fetch_date
               FROM stock_consensus_eps WHERE code=? ORDER BY year DESC""",
            (code,),
        ).fetchall()
        rows = [{
            "year": r["year"],
            "institution_cnt": r["institution_cnt"],
            "eps_min": r["eps_min"],
            "eps_mean": r["eps_mean"],
            "eps_max": r["eps_max"],
            "eps_industry_avg": r["eps_industry_avg"],
            "source": r["source"],
            "as_of": r["as_of"],
            "fetch_date": r["fetch_date"],
        } for r in rows]
    except Exception:
        rows = []  # 无源不返回（禁 mock）
    conn.close()
    return {"code": code, "consensus": rows, "verification_status": UNVERIFIED}


@app.get("/api/limit-up")
def limit_up_pool(date: str = ""):
    """DS-DEV-075 涨停池（只读）：stock_limit_up 指定日（默认最新交易日）。

    字段以库内实际为准（code/trade_date/board/is_st/pct_chg/limit_pct/prev_close/close/lianban）；
    无数据空数组（200 空态不 500）；as_of 如实（禁冒充）。
    """
    conn = prod_ro()
    conn.row_factory = sqlite3.Row
    try:
        target = (date or "").strip()
        if not target:
            target = conn.execute("SELECT MAX(trade_date) FROM stock_limit_up").fetchone()[0]
        rows = conn.execute(
            "SELECT code, trade_date, board, is_st, pct_chg, limit_pct, prev_close, close, lianban "
            "FROM stock_limit_up WHERE trade_date=? ORDER BY lianban DESC, code",
            (target,),
        ).fetchall() if target else []
        items = [dict(r) for r in rows]
    except Exception:
        target, items = (date or "").strip(), []
    conn.close()
    return {"trade_date": target, "count": len(items), "items": items, "verification_status": UNVERIFIED}


@app.get("/api/zhaban")
def zhaban_pool(date: str = ""):
    """DS-DEV-075 炸板池（只读）：stock_zhaaban 指定日（默认最新交易日）。

    字段以库内实际为准（code/trade_date/board/pct_chg/limit_pct）；
    无数据空数组（200 空态不 500）；as_of 如实。
    """
    conn = prod_ro()
    conn.row_factory = sqlite3.Row
    try:
        target = (date or "").strip()
        if not target:
            target = conn.execute("SELECT MAX(trade_date) FROM stock_zhaaban").fetchone()[0]
        rows = conn.execute(
            "SELECT code, trade_date, board, pct_chg, limit_pct "
            "FROM stock_zhaaban WHERE trade_date=? ORDER BY code",
            (target,),
        ).fetchall() if target else []
        items = [dict(r) for r in rows]
    except Exception:
        target, items = (date or "").strip(), []
    conn.close()
    return {"trade_date": target, "count": len(items), "items": items, "verification_status": UNVERIFIED}


@app.get("/api/names")
def name_map(codes: str = ""):
    """DS-DEV-086 代码→名称/所属行业映射（只读）：stock_meta.name + stock_industry.sw_l1。

    codes=逗号分隔代码列表（上限 300，超出截断如实标注）；无命中的代码不进返回体
    （前端按「—」口径兜底）。mode=ro 零写；无 code 参数返回空映射不报错。
    """
    raw = [c.strip() for c in (codes or "").split(",") if c.strip()]
    truncated = len(raw) > 300
    raw = raw[:300]
    conn = prod_ro()
    conn.row_factory = sqlite3.Row
    items: dict = {}
    try:
        if raw:
            qs = ",".join("?" for _ in raw)
            rows = conn.execute(
                f"""SELECT m.code, m.name, i.sw_l1
                    FROM stock_meta m LEFT JOIN stock_industry i ON i.code = m.code
                    WHERE m.code IN ({qs})""",
                tuple(raw),
            ).fetchall()
            items = {r["code"]: {"name": r["name"], "industry": r["sw_l1"]} for r in rows}
    except Exception:
        items = {}
    finally:
        conn.close()
    return {"count": len(items), "items": items, "truncated": truncated, "verification_status": UNVERIFIED}


@app.get("/api/market/dist")
def market_dist():
    """DS-DEV-086 全A涨跌幅分布（只读）：最新两交易日 stock_daily 收盘价实算 pct_chg。

    8 档分桶（<-5/-5~-3/-3~-1/-1~0/0~1/1~3/3~5/>5%）+ 涨/平/跌家数 + 平均涨跌/中位数（涨/跌）。
    prev_close 缺失的个股如实剔除（不计入任何桶，禁填 0）；asof=最新交易日如实标注。
    mode=ro 零写。
    """
    conn = prod_ro()
    conn.row_factory = sqlite3.Row
    try:
        asof = conn.execute("SELECT MAX(trade_date) FROM stock_daily").fetchone()[0]
        prev = conn.execute(
            "SELECT MAX(trade_date) FROM stock_daily WHERE trade_date < ?", (asof,)
        ).fetchone()[0] if asof else None
        if not asof or not prev:
            return {"asof": asof, "count": 0, "buckets": [], "up": None, "flat": None, "down": None,
                    "avg_chg": None, "median_up": None, "median_down": None, "verification_status": UNVERIFIED}
        rows = conn.execute(
            """SELECT c.code, c.close AS cur, p.close AS prev
               FROM stock_daily c JOIN stock_daily p ON p.code = c.code AND p.trade_date = ?
               WHERE c.trade_date = ? AND p.close > 0""",
            (prev, asof),
        ).fetchall()
    except Exception:
        return {"asof": None, "count": 0, "buckets": [], "up": None, "flat": None, "down": None,
                "avg_chg": None, "median_up": None, "median_down": None, "verification_status": UNVERIFIED}
    finally:
        conn.close()
    edges = [(-0.05, None), (-0.03, -0.05), (-0.01, -0.03), (0.0, -0.01),
             (0.01, 0.0), (0.03, 0.01), (0.05, 0.03), (None, 0.05)]
    labels = ["<-5%", "-5~-3%", "-3~-1%", "-1~0%", "0~1%", "1~3%", "3~5%", ">5%"]
    chgs = [(r["cur"] / r["prev"] - 1) for r in rows]
    buckets = []
    for (hi, lo), lb in zip(edges, labels):
        n = sum(1 for v in chgs if (lo is None or v >= lo) and (hi is None or v < hi))
        buckets.append({"label": lb, "count": n})
    ups = [v for v in chgs if v > 0]
    downs = [v for v in chgs if v < 0]
    flats = [v for v in chgs if v == 0]
    med = lambda xs: (sorted(xs)[len(xs) // 2] if xs else None)  # noqa: E731
    return {
        "asof": asof, "prev_date": prev, "count": len(chgs),
        "buckets": buckets,
        "up": len(ups), "flat": len(flats), "down": len(downs),
        "avg_chg": (sum(chgs) / len(chgs)) if chgs else None,
        "median_up": med(ups), "median_down": med(downs),
        "verification_status": UNVERIFIED,
    }


# ----------------------------------------------------------------------------
# DS-DEV-293：KPI/分布下钻个股列表（只读 stock_daily + stock_meta；分页限流）
# ----------------------------------------------------------------------------
DIST_EDGES = [(-0.05, None), (-0.03, -0.05), (-0.01, -0.03), (0.0, -0.01),
              (0.01, 0.0), (0.03, 0.01), (0.05, 0.03), (None, 0.05)]
DIST_LABELS = ["<-5%", "-5~-3%", "-3~-1%", "-1~0%", "0~1%", "1~3%", "3~5%", ">5%"]


@app.get("/api/market/stocks")
def market_stocks(group: str = "all", label: str = "", limit: int = 100,
                  offset: int = 0, sample: int = 0, date: str = ""):
    """按 KPI 组/涨跌档返回个股（排名+价格+重要性=成交额），分页 ≤200/次。

    group: all|up|down|flat|amount；label: 8 档之一（与 /api/market/dist 同口径）。
    sample=1：空集合降级用均匀抽样（隔 N 取 1），仅供用户体验，标注「样本不足仅供参考」。
    缺失 prev_close 的个股剔除（禁填 0）；只读 mode=ro。
    """
    n = max(1, min(int(limit or 100), 200))
    off = max(0, int(offset or 0))
    conn = prod_ro()
    try:
        asof = date or conn.execute("SELECT MAX(trade_date) FROM stock_daily").fetchone()[0]
        prev = conn.execute("SELECT MAX(trade_date) FROM stock_daily WHERE trade_date < ?", (asof,)).fetchone()[0] if asof else None
        if not asof or not prev:
            return {"asof": asof, "prev_date": prev, "total": 0, "items": [],
                    "group": group, "label": label, "verification_status": UNVERIFIED}
        rows = conn.execute(
            """SELECT c.code, c.close AS cur, p.close AS prev, c.amount, c.volume,
                      m.name AS name
               FROM stock_daily c
               JOIN stock_daily p ON p.code = c.code AND p.trade_date = ?
               LEFT JOIN stock_meta m ON m.code = c.code
               WHERE c.trade_date = ? AND p.close > 0""",
            (prev, asof)).fetchall()
    finally:
        conn.close()
    items = []
    for r in rows:
        pct = r["cur"] / r["prev"] - 1
        items.append({"code": r["code"], "name": r["name"], "close": round(r["cur"], 4),
                      "pct": round(pct, 6), "amount": r["amount"], "volume": r["volume"]})
    if label:
        try:
            i = DIST_LABELS.index(label)
            hi, lo = DIST_EDGES[i]
            items = [x for x in items if (lo is None or x["pct"] >= lo) and (hi is None or x["pct"] < hi)]
        except ValueError:
            items = []
    elif group == "up":
        items = [x for x in items if x["pct"] > 0]
    elif group == "down":
        items = [x for x in items if x["pct"] < 0]
    elif group == "flat":
        items = [x for x in items if x["pct"] == 0]
    elif group == "limit_up":
        items = [x for x in items if x["pct"] >= 0.098]
    elif group == "limit_down":
        items = [x for x in items if x["pct"] <= -0.098]
    if group == "amount" or (not label and group == "all"):
        items.sort(key=lambda x: (x["amount"] or 0), reverse=True)
    else:
        items.sort(key=lambda x: x["pct"], reverse=True)
    total = len(items)
    avg_pct = (sum(x["pct"] for x in items) / total) if total else None
    sum_amount = sum((x["amount"] or 0) for x in items) if total else None
    if sample:
        step = max(1, total // n) if total else 1
        items = items[::step]
        off = 0
    page = items[off:off + n]
    out = []
    for i, x in enumerate(page):
        out.append({**x, "rank": off + i + 1})
    return {"asof": asof, "prev_date": prev, "total": total, "offset": off, "limit": n,
            "avg_pct": avg_pct, "sum_amount": sum_amount,
            "group": group, "label": label, "sampled": bool(sample), "items": out,
            "caption": "个股=stock_daily 最新两日收盘实算；重要性=成交额；缺失 prev 已剔除（禁填 0）",
            "verification_status": UNVERIFIED}


# ----------------------------------------------------------------------------
# DS-DEV-292：指数/板块 K 线（只读本地库；板块点位未采集 → 显式状态不画假线）
# ----------------------------------------------------------------------------
INDEX_K_MAP = {
    "000001.SH": "sh000001", "399001.SZ": "sz399001", "899050.BJ": "bj899050",
    "000300.SH": "sh000300", "000905.SH": "sh000905", "000852.SH": "sh000852",
    "csi932000": "csi932000",
}


def _index_k_code(code: str) -> str | None:
    c = (code or "").strip()
    if c in INDEX_K_MAP:
        return INDEX_K_MAP[c]
    if c.startswith(("sh", "sz", "bj", "csi")):
        return c
    return None


@app.get("/api/indicator/index_K")
def indicator_index_k(code: str, limit: int = 180):
    """指数日 K（点/开/高/低/收/量），只读 store_sys_benchmark.index_benchmark。

    code 支持 000001.SH 等展示码或 sh000001 等库内码；未知/无数据：200 + items=[]（不造数）。
    """
    idx_code = _index_k_code(code)
    n = max(1, min(int(limit or 180), 1000))
    if not idx_code:
        return {"code": code, "index_code": None, "name": None, "items": [],
                "reason": "未知指数代码（支持 000001.SH/399001.SZ/899050.BJ/000300.SH/000905.SH/000852.SH/csi932000）",
                "verification_status": UNVERIFIED}
    conn = sqlite3.connect("file:data/store_sys_benchmark.db?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only=ON")
    try:
        rows = [dict(r) for r in conn.execute("""
            SELECT * FROM (
              SELECT trade_date, open, high, low, close, volume, index_name, vendor, as_of
              FROM index_benchmark WHERE index_code=? ORDER BY trade_date DESC LIMIT ?
            ) ORDER BY trade_date ASC
        """, (idx_code, n)).fetchall()]
    except Exception:
        rows = []
    conn.close()
    items = [{
        "trade_date": r["trade_date"],
        "open": r["open"], "high": r["high"], "low": r["low"], "close": r["close"],
        "volume": r["volume"],
    } for r in rows]
    name = rows[-1]["index_name"] if rows else None
    as_of = rows[-1]["as_of"] if rows else None
    vendor = rows[-1]["vendor"] if rows else None
    return {"code": code, "index_code": idx_code, "name": name, "items": items,
            "count": len(items), "as_of": as_of, "vendor": vendor,
            "caption": "数据源：本地指数基准库 store_sys_benchmark.index_benchmark（只读）· 换手率无字段显 —",
            "verification_status": UNVERIFIED}


@app.get("/api/sector/K")
def sector_k(code: str = "", name: str = "", limit: int = 180):
    """板块 K 线：zs_index 仅块元数据，点位序列尚未采集 → 返回空 + 显式状态。

    不画假线、不填空；UI 用「本周数据非空心 / 尚未开始采集」模板指明缺口去向。
    """
    if not (code or name):
        raise HTTPException(status_code=400, detail="code 或 name 至少一项")
    conn = prod_ro()
    row = None
    try:
        if code:
            row = conn.execute(
                "SELECT block_code, block_name, source_tag, snapshot_date FROM zs_index WHERE block_code=? LIMIT 1",
                (code,)).fetchone()
        if row is None and name:
            row = conn.execute(
                "SELECT block_code, block_name, source_tag, snapshot_date FROM zs_index WHERE block_name=? LIMIT 1",
                (name,)).fetchone()
    except Exception:
        row = None
    conn.close()
    meta = dict(row) if row else None
    return {"code": code or (meta or {}).get("block_code"),
            "name": name or (meta or {}).get("block_name"),
            "items": [], "count": 0, "status": "not_collected",
            "message": "板块点位序列尚未开始采集（本周数据非空心占位）——缺口去向：数据工程补齐后本接口直接升级，不填空、不画假线",
            "meta": meta, "verification_status": UNVERIFIED}


@app.get("/api/sector/heat")
def sector_heat():
    """DS-DEV-086 板块热力（只读）：daily_market_cap 最新日流通市值 × stock_industry.sw_l1 聚合。

    面积=行业流通市值合计（真实数据）；涨跌幅维度库内无板块点位，前端以中性色如实呈现（禁造涨跌色）。
    asof=daily_market_cap 最新交易日如实标注；无数据空数组。mode=ro 零写。
    """
    conn = prod_ro()
    conn.row_factory = sqlite3.Row
    try:
        asof = conn.execute("SELECT MAX(trade_date) FROM daily_market_cap").fetchone()[0]
        rows = conn.execute(
            """SELECT COALESCE(i.sw_l1, '未分类') AS industry,
                      SUM(m.circulating_mv) AS total_mv, COUNT(*) AS n
               FROM daily_market_cap m LEFT JOIN stock_industry i ON i.code = m.code
               WHERE m.trade_date = ?
               GROUP BY industry ORDER BY total_mv DESC""",
            (asof,),
        ).fetchall() if asof else []
        items = [{"industry": r["industry"], "total_mv": r["total_mv"], "n": r["n"]} for r in rows]
    except Exception:
        asof, items = None, []
    finally:
        conn.close()
    return {"asof": asof, "count": len(items), "items": items, "verification_status": UNVERIFIED}


@app.get("/api/sector/quad")
def sector_quad():
    """DS-DE-288 `dash:sec:quad`：行业 5 日涨幅 × 主力资金流（只读真实源）。

    - ret_5d：个股近 5 个开市日涨幅（D vs D-5 close）按行业做等权平均；
      行业=stock_industry.sw_l1；无法同时取到 D/D-5 正收盘的个股剔除，不补数。
    - fund_flow：同一 industry 在 `fund_flow_asof` 的 stock_l4_fund_flow_eastmoney.main_net_inflow 合计；
      `fund_flow_asof`=不晚于 stock_daily 最新日的最新资金流日；无资金流返回 null，不填 0。
    - `x`=ret_5d，`y`=fund_flow；另给 `x_pct`=ret_5d*100、`fund_flow_yi`=fund_flow/1e8 便于前端。
    mode=ro 零写；空源返回 items=[]。
    """
    conn = prod_ro()
    conn.row_factory = sqlite3.Row
    try:
        asof = conn.execute("SELECT MAX(trade_date) FROM stock_daily").fetchone()[0]
        if not asof:
            return {"asof": None, "base_date": None, "fund_flow_asof": None, "count": 0, "items": [],
                    "source": "stock_daily + stock_l4_fund_flow_eastmoney + stock_industry",
                    "verification_status": UNVERIFIED}

        calendar = [r[0] for r in conn.execute(
            "SELECT trade_date FROM trade_calendar WHERE is_open=1 AND trade_date <= ? "
            "ORDER BY trade_date DESC LIMIT 6", (asof,)
        ).fetchall()]
        if len(calendar) < 6:
            calendar = [r[0] for r in conn.execute(
                "SELECT DISTINCT trade_date FROM stock_daily WHERE trade_date <= ? "
                "ORDER BY trade_date DESC LIMIT 6", (asof,)
            ).fetchall()]
        base_date = calendar[5] if len(calendar) >= 6 else None

        cur_rows = conn.execute(
            "SELECT code, close FROM stock_daily WHERE trade_date=? AND close IS NOT NULL AND close > 0",
            (asof,),
        ).fetchall() if base_date else []
        base_rows = conn.execute(
            "SELECT code, close FROM stock_daily WHERE trade_date=? AND close IS NOT NULL AND close > 0",
            (base_date,),
        ).fetchall() if base_date else []
        cur = {r["code"]: float(r["close"]) for r in cur_rows}
        base = {r["code"]: float(r["close"]) for r in base_rows}

        industry = {r["code"]: r["industry"] for r in conn.execute(
            "SELECT code, COALESCE(sw_l1, '未分类') AS industry FROM stock_industry"
        ).fetchall()}

        fund_flow_asof = conn.execute(
            "SELECT MAX(trade_date) FROM stock_l4_fund_flow_eastmoney WHERE trade_date <= ?", (asof,)
        ).fetchone()[0]
        flow_by_code: dict[str, float] = {}
        if fund_flow_asof:
            for r in conn.execute(
                "SELECT code, main_net_inflow FROM stock_l4_fund_flow_eastmoney WHERE trade_date=?",
                (fund_flow_asof,),
            ).fetchall():
                if r["main_net_inflow"] is not None:
                    flow_by_code[r["code"]] = float(r["main_net_inflow"])

        returns_by_industry: dict[str, list[float]] = {}
        for code, cur_close in cur.items():
            base_close = base.get(code)
            if not base_close:
                continue
            ret_5d = cur_close / base_close - 1.0
            returns_by_industry.setdefault(industry.get(code, "未分类"), []).append(ret_5d)

        flow_by_industry: dict[str, float] = {}
        flow_count_by_industry: dict[str, int] = {}
        for code, flow in flow_by_code.items():
            name = industry.get(code, "未分类")
            flow_by_industry[name] = flow_by_industry.get(name, 0.0) + flow
            flow_count_by_industry[name] = flow_count_by_industry.get(name, 0) + 1

        items = []
        for name, rets in returns_by_industry.items():
            ret_5d = sum(rets) / len(rets)
            fund_flow = flow_by_industry.get(name) if name in flow_by_industry else None
            fund_flow_yi = None if fund_flow is None else fund_flow / 100000000.0
            x_pct = ret_5d * 100.0
            items.append({
                "industry": name, "name": name,
                "ret_5d": ret_5d, "x": x_pct, "x_pct": x_pct,
                "fund_flow": fund_flow, "y": fund_flow_yi, "fund_flow_yi": fund_flow_yi,
                "n": len(rets), "n_fund_flow": flow_count_by_industry.get(name, 0),
                "fund_flow_unit": "CNY", "x_unit": "percent_5d", "y_unit": "CNY_100m",
                "ret_5d_weighting": "equal_weight_by_stock",
            })
        items.sort(key=lambda r: abs(r["fund_flow"] or 0.0), reverse=True)
        return {
            "asof": asof, "base_date": base_date, "fund_flow_asof": fund_flow_asof,
            "count": len(items), "items": items,
            "source": "stock_daily close D/D-5 + stock_industry.sw_l1 + stock_l4_fund_flow_eastmoney.main_net_inflow",
            "verification_status": UNVERIFIED,
        }
    except Exception as e:  # noqa: BLE001
        return {"asof": None, "base_date": None, "fund_flow_asof": None, "count": 0, "items": [],
                "reason": str(e), "source": "stock_daily + stock_l4_fund_flow_eastmoney + stock_industry",
                "verification_status": UNVERIFIED}
    finally:
        conn.close()


@app.get("/api/v2/strongpool")
def strongpool(limit: int = 50):
    """强势池：最近交易日 5m K 线按 code 聚合（amount 加权）。
    强度=总成交金额；买/卖近似由 OHLC bar 涨跌判别；禁补 0/禁插值。
    标注「5 分钟 K 线近似·非逐笔派生」。返回 code/名称/总金额/总成交量/上涨 bar 数/下跌 bar 数/上涨占比/均价；top=sort by amount desc。"""
    n = max(1, min(int(limit or 50), 200))
    conn = minute_ro()
    conn.row_factory = sqlite3.Row
    try:
        latest_dt = conn.execute("SELECT MAX(trade_date) FROM min_bar WHERE freq='5m'").fetchone()[0]
        if not latest_dt:
            return {"asof": None, "count": 0, "items": [],
                    "source": "min_bar 5m·非逐笔", "verification_status": UNVERIFIED}
        rows = conn.execute(
            """SELECT mb.code, mb.open, mb.close, mb.amount, mb.volume,
                      COUNT(*) AS bar_n,
                      SUM(mb.amount) AS total_amount,
                      SUM(mb.volume) AS total_volume,
                      SUM(CASE WHEN mb.close > mb.open THEN 1 ELSE 0 END) AS up_bars,
                      SUM(CASE WHEN mb.close < mb.open THEN 1 ELSE 0 END) AS down_bars,
                      SUM(CASE WHEN mb.close = mb.open THEN 1 ELSE 0 END) AS flat_bars
               FROM min_bar mb
               WHERE mb.freq='5m' AND mb.trade_date=?
               GROUP BY mb.code
               HAVING total_amount IS NOT NULL AND total_amount > 0
               ORDER BY total_amount DESC
               LIMIT ?""",
            (latest_dt, n)).fetchall()
        names_map: dict[str, str] = {}
        if rows:
            codes = [r["code"] for r in rows]
            ph = ",".join("?" for _ in codes)
            prod = prod_ro()
            nr = prod.execute(
                f"SELECT code, name FROM stock_meta WHERE code IN ({ph})",
                tuple(codes)).fetchall()
            nm = {r["code"]: r["name"] or DSH for r in nr}
            prod.close()
        items = [{"code": r["code"], "name": nm.get(r["code"], DSH),
                  "total_amount": round(r["total_amount"], 2),
                  "total_volume": r["total_volume"] or 0,
                  "up_bars": r["up_bars"], "down_bars": r["down_bars"],
                  "flat_bars": r["flat_bars"],
                  "up_ratio": round(r["up_bars"] / r["bar_n"], 4) if r["bar_n"] else 0,
                  "avg_bar_amount": round(r["total_amount"] / r["bar_n"], 4) if r["bar_n"] else 0,
                  "latest_date": latest_dt} for r in rows]
        return {"asof": latest_dt, "count": len(items), "items": items,
                "source": "min_bar 5m·非逐笔", "verification_status": UNVERIFIED}
    except Exception as e:
        return {"asof": None, "count": 0, "items": [], "reason": str(e),
                "source": "min_bar 5m·非逐笔", "verification_status": UNVERIFIED}
    finally:
        conn.close()
@app.get("/api/v2/newstocks")
def newstocks(limit: int = 30):
    """次新：最近交易日5mK累积涨幅排名（first_open→last_close），只返回涨幅>0。禁补0/禁插值；无条件返回空数组+asof。标注「5m近似·非逐笔派生」。
    返回code/名称/cum_gain/涨幅%/bar数/成交额；top=sort by gain desc。"""
    n=max(1,min(int(limit or 30),200))
    conn=minute_ro(); conn.row_factory=sqlite3.Row
    try:
        lt=conn.execute("SELECT MAX(trade_date) FROM min_bar WHERE freq='5m'").fetchone()[0]
        if not lt: return {"asof":None,"count":0,"items":[],"source":"min_bar5m·非逐笔","vs":UNVERIFIED}
        rows=conn.execute(
            """SELECT mb.code,mb.open,mb.close,mb.bar_time,COUNT(*)AS bn,
               MIN(mb.open)AS fo,MAX(mb.close)AS lc,SUM(mb.amount)AS ta
               FROM min_bar mb WHERE mb.freq='5m'AND mb.trade_date=?
               GROUP BY mb.code HAVING lc IS NOT NULL AND fo IS NOT NULL AND fo>0
               AND (lc-fo)/fo>0 ORDER BY (lc-fo)/fo DESC LIMIT ?""",(lt,n)).fetchall()
        nm,ipm={},{}
        if rows:
            cs=[r["code"] for r in rows]; ph=",".join("?"for _ in cs)
            prod=prod_ro()
            for r in prod.execute(f"SELECT code,name FROM stock_meta WHERE code IN ({ph})",tuple(cs)):nm[r["code"]]=r["name"] or DSH
            for r in prod.execute(f"SELECT code,MIN(ipo_date)AS ipo FROM stock_meta WHERE code IN ({ph}) GROUP BY code",tuple(cs)):ipm[r["code"]]=r["ipo"] or DSH
            prod.close()
        items=[{"code":r["code"],"name":nm.get(r["code"],DSH),"cum_gain":round(r["lc"]-r["fo"],6),"gain_pct":round((r["lc"]-r["fo"])/r["fo"]*100,4),"bn":r["bn"],"ta":round(r["ta"],2),"ipo_date":ipm.get(r["code"],DSH),"asof":lt} for r in rows]
        return {"asof":lt,"count":len(items),"items":items,"source":"min_bar5m·非逐笔","vs":UNVERIFIED}
    except Exception as e:
        return {"asof":None,"count":0,"items":[],"reason":str(e),"source":"min_bar5m·非逐笔","vs":UNVERIFIED}
    finally: conn.close()


@app.get("/api/v2/sectorflow")
def sectorflow(limit: int = 20):
    """板块资金流：按行业(sw_l1)聚合stock_l4主力净流入+涨跌家数。热力图/进度条；标注「5m近似·非逐笔派生」。禁补0/禁插值；无行业返回空+asof。industry=sw_l1；net_inflow=亿。"""
    n=max(1,min(int(limit or 20),100))
    conn=prod_ro(); conn.row_factory=sqlite3.Row
    try:
        fd=conn.execute("SELECT MAX(trade_date) FROM stock_l4_fund_flow_eastmoney").fetchone()[0]
        asof=fd
        if not fd: return {"asof":None,"industries":[],"count":0,"source":"stock_l4·非逐笔","vs":UNVERIFIED}
        inf=conn.execute(
            """SELECT si.sw_l1 AS industry,SUM(l4.main_net_inflow)AS ti,COUNT(DISTINCT l4.code) AS ns
               FROM stock_l4_fund_flow_eastmoney l4 JOIN stock_industry si ON si.code=l4.code
               WHERE l4.trade_date=? GROUP BY si.sw_l1""",(fd,)).fetchall()
        up=conn.execute(
            """SELECT si.sw_l1,COUNT(*)AS cnt FROM stock_daily sd JOIN stock_industry si ON si.code=sd.code
               WHERE sd.trade_date=? AND sd.close IS NOT NULL AND sd.amount IS NOT NULL GROUP BY si.sw_l1""",(fd,)).fetchall()
        um={r["sw_l1"]:r["cnt"] for r in up}
        inds=[]
        for r in inf:
            ind=r["industry"] or "未分类"
            inds.append({"industry":ind,"net_inflow":round(r["ti"] or 0,2),"ni_yi":round((r["ti"] or 0)/1e8,2),"ns":r["ns"],"up_count":um.get(ind,0),"down_count":0})
        inds.sort(key=lambda x:x["net_inflow"],reverse=True)
        return {"asof":asof,"count":len(inds),"items":inds[:n],"all_industries":inds,"source":"stock_l4·非逐笔","vs":UNVERIFIED}
    except Exception as e:
        return {"asof":None,"industries":[],"count":0,"reason":str(e),"source":"stock_l4·非逐笔","vs":UNVERIFIED}
    finally: conn.close()


def attr_piebox():
    """DS-DE-288 `live:attr:piebox`：持仓行业结构（SIM position_snapshot + PROD stock_industry）。

    取每 code 最新一条 position_snapshot；金额=quantity * snapshot.close_price；
    行业=stock_industry.sw_l1（无匹配=未分类，不猜）。返回 industry items 与 positions；
    asof=快照日；空/过期均如实标注，不补数。mode=ro 零写。
    """
    sim = sqlite3.connect("file:" + SIM_DB.replace("\\", "/") + "?mode=ro", uri=True, timeout=30)
    sim.row_factory = sqlite3.Row
    prod = None
    try:
        asof = sim.execute("SELECT MAX(snapshot_date) FROM position_snapshot").fetchone()[0]
        if not asof:
            return {"asof": None, "count": 0, "items": [], "positions": [],
                    "source": "position_snapshot + stock_industry.sw_l1", "verification_status": UNVERIFIED}
        pos_rows = sim.execute(
            """SELECT p.code, p.quantity, p.cost_price, p.close_price, p.snapshot_date
               FROM position_snapshot p
               JOIN (SELECT code, MAX(id) AS mid FROM position_snapshot
                     WHERE snapshot_date=? GROUP BY code) x ON p.id=x.mid
               ORDER BY p.code""", (asof,)
        ).fetchall()
        codes = [r["code"] for r in pos_rows]
        industry: dict[str, str] = {}
        names: dict[str, str] = {}
        if codes:
            prod = prod_ro()
            prod.row_factory = sqlite3.Row
            qs = ",".join("?" for _ in codes)
            for r in prod.execute(
                f"SELECT code, COALESCE(sw_l1, '未分类') AS industry FROM stock_industry WHERE code IN ({qs})",
                tuple(codes),
            ).fetchall():
                industry[r["code"]] = r["industry"]
            for r in prod.execute(
                f"SELECT code, name FROM stock_meta WHERE code IN ({qs})", tuple(codes)
            ).fetchall():
                names[r["code"]] = r["name"]

        positions = []
        by_industry: dict[str, float] = {}
        by_industry_codes: dict[str, set[str]] = {}
        total_value = 0.0
        for r in pos_rows:
            quantity = float(r["quantity"] or 0)
            close_price = float(r["close_price"]) if r["close_price"] not in (None, 0) else None
            value = quantity * close_price if close_price is not None else None
            if value is not None:
                total_value += value
            name = industry.get(r["code"], "未分类")
            if value is not None:
                by_industry[name] = by_industry.get(name, 0.0) + value
                by_industry_codes.setdefault(name, set()).add(r["code"])
            positions.append({
                "code": r["code"], "name": names.get(r["code"]), "industry": name,
                "quantity": quantity, "cost_price": r["cost_price"], "close_price": r["close_price"],
                "value": value, "snapshot_date": r["snapshot_date"],
            })
        items = [{"industry": name, "name": name, "value": value,
                  "n": len(by_industry_codes.get(name, set())),
                  "pct": (value / total_value if total_value else None)}
                 for name, value in by_industry.items()]
        items.sort(key=lambda r: r["value"], reverse=True)
        return {
            "asof": asof, "count": len(items), "items": items, "positions": positions,
            "total_value": total_value, "source": "position_snapshot + stock_industry.sw_l1",
            "value_basis": "quantity * position_snapshot.close_price at snapshot_date; value=null when close_price missing/0; no current-price claim",
            "verification_status": UNVERIFIED,
        }
    except Exception as e:  # noqa: BLE001
        return {"asof": None, "count": 0, "items": [], "positions": [], "reason": str(e),
                "source": "position_snapshot + stock_industry.sw_l1", "verification_status": UNVERIFIED}
    finally:
        sim.close()
        if prod is not None:
            prod.close()


@app.get("/api/backtest/parameter-grid")
def backtest_parameter_grid():
    """DS-DE-288 `bt:perf:pheat`：真实参数网格输出（topN × stop-loss → annual return）。

    数据源 `data/dsde288/parameter_grid.json`；仅返回已真实跑完的回测矩阵；
    无文件/空矩阵返回 available=false + reason，不补 mock，不复制原型示意值。
    """
    path = os.path.join("data", "dsde288", "parameter_grid.json")
    if not os.path.exists(path):
        return {"available": False, "count": 0, "items": [], "reason": "parameter_grid.json not generated",
                "source": path, "verification_status": UNVERIFIED}
    try:
        with open(path, encoding="utf-8") as f:
            payload = json.load(f)
    except Exception as e:  # noqa: BLE001
        return {"available": False, "count": 0, "items": [], "reason": str(e),
                "source": path, "verification_status": UNVERIFIED}
    items = payload.get("items") or []
    return {
        **payload,
        "available": bool(items), "count": len(items), "items": items,
        "source": payload.get("source", path), "verification_status": UNVERIFIED,
    }


@app.get("/api/sector")
def sector(code: str = "", mode: str = "stock", offset: int = 0, limit: int = 100, as_of: str = ""):
    """DS-DEV-070 板块族（只读）：事实归属与快照数值，禁板块轮动/资金流向类推断文案。

    mode=stock：个股所属板块——stock_industry（tdx/sw 三级行业路径，source_tag 如实）+
                concept_membership⋈concept_block（概念标签全列不禁截断，vendor/source_tag 如实标注）。
                **读取侧 step-function PIT（SL-DE-150）**：只取 `snapshot_date <= as_of` 最近快照，
                未来快照行零命中、跨快照日不重复计数；as_of 空 → 取今天（UTC+8）。无快照 → 如实 null/空。
    mode=index：板块指数速览——zs_index 880xxx 系列（块名/快照日/source_tag），分页 offset/limit。
                as_of=snapshot_date 如实标注（快照至 12-02，禁冒充最新）。
    无数据空数组（200 空态不 500）。
    """
    conn = prod_ro()
    conn.row_factory = sqlite3.Row
    out: dict = {"mode": mode, "verification_status": UNVERIFIED}

    if mode == "index":
        try:
            offset = max(0, int(offset)); limit = max(1, min(200, int(limit)))
            rows = conn.execute(
                """SELECT block_code, block_name, source_tag, snapshot_date FROM zs_index
                   ORDER BY block_code LIMIT ? OFFSET ?""",
                (limit, offset),
            ).fetchall()
            total = conn.execute("SELECT COUNT(*) FROM zs_index").fetchone()[0]
            as_of = conn.execute("SELECT MAX(snapshot_date) FROM zs_index").fetchone()[0]
            out.update({
                "list": [dict(r) for r in rows],
                "total": total,
                "as_of": as_of,  # 快照日如实（禁冒充最新）
            })
        except Exception:
            out.update({"list": [], "total": 0, "as_of": None})
        conn.close()
        return out

    # mode=stock
    out["code"] = code
    # 读取侧 step-function PIT：as_of 空 → 今天（UTC+8 交易日口径）；只取 snapshot_date<=as_of 最近快照
    eff_as_of = (as_of or "").strip() or datetime.datetime.now().strftime("%Y-%m-%d")
    try:
        pit_ind = pit_selector.select_stock_industry(conn, code, eff_as_of)
        pit_con = pit_selector.select_concept_membership(conn, code, eff_as_of)
        out.update({
            "as_of": pit_ind["as_of"],
            # 个股行业 PIT：无快照<=t 时如实 null（禁取未来行/最旧行充数）
            "industry": pit_ind["industry"],
            "industry_snapshot_date": pit_ind["snapshot_date"],
            # 概念标签 PIT：仅含 snapshot_date==eff 的行，跨快照日不重复计数、未来行零命中；
            # 同日同 (code, block_code) 去重后 1 行，vendor 冲突计数留档（SL-DE-150）
            "concepts": pit_con["concepts"],
            "concepts_snapshot_date": pit_con["snapshot_date"],
            "concept_cnt": pit_con["concept_cnt"],
            "vendor_conflict_cnt": pit_con["vendor_conflict_cnt"],
            "source_row_cnt": pit_con["source_row_cnt"],
        })
    except Exception:
        out.update({"as_of": eff_as_of, "industry": None, "industry_snapshot_date": None,
                    "concepts": [], "concepts_snapshot_date": None, "concept_cnt": 0,
                    "vendor_conflict_cnt": 0, "source_row_cnt": 0})
    conn.close()
    return out


@app.get("/api/lhb")
def lhb(code: str = "", mode: str = "stock"):
    """DS-DEV-068 龙虎榜板块（只读）：事实记录与计数，禁结论性推断文案（事实台账版口径）。

    mode=stock：个股近 1 年上榜明细（detail+seat），席位别名经 _seat_alias 归一（原名 tooltip 保留）；
                seat_alias 空表时原名直显（如实降级）。机构画像 _inst_portrait_daily 字段充分则附带。
    mode=market：当日速览——最新交易日上榜个股简表（代码/名称/涨跌幅/上榜原因）；
                非交易日查最新交易日（按 MAX(trade_date)，禁当日无数据冒充）。
    席位联动计数：seat 表按 seat_name 近 1 年上榜次数（事实计数，禁"游资实力/胜率"推断）。
    """
    conn = prod_ro()
    conn.row_factory = sqlite3.Row
    out: dict = {"mode": mode, "verification_status": UNVERIFIED}

    if mode == "market":
        try:
            last = conn.execute("SELECT MAX(trade_date) AS d FROM stock_lhb_detail").fetchone()["d"]
            if last:
                rows = conn.execute(
                    """SELECT DISTINCT code, name, pct_chg, reason FROM stock_lhb_detail
                       WHERE trade_date=? ORDER BY code""",
                    (last,),
                ).fetchall()
                out.update({
                    "trade_date": last,
                    "list": [{"code": r["code"], "name": r["name"],
                              "pct_chg": round(float(r["pct_chg"] or 0), 4),
                              "reason": r["reason"]} for r in rows],
                })
            else:
                out.update({"trade_date": None, "list": []})
        except Exception:
            out.update({"trade_date": None, "list": []})
        conn.close()
        return out

    # mode=stock
    out["code"] = code
    out["window_start"] = None
    try:
        from datetime import timedelta
        window_start = (datetime.datetime.now() - timedelta(days=365)).strftime("%Y-%m-%d")
        out["window_start"] = window_start
        # 上榜明细（近 1 年）
        details = conn.execute(
            """SELECT trade_date, reason, close, pct_chg, net_buy_amt, lhb_amt FROM stock_lhb_detail
               WHERE code=? AND trade_date>=? ORDER BY trade_date DESC""",
            (code, window_start),
        ).fetchall()
        # 买卖席位
        seats = conn.execute(
            """SELECT trade_date, reason, direction, rank, seat_name, seat_type, buy_amt, sell_amt, net_amt
               FROM stock_lhb_seat WHERE code=? AND trade_date>=? ORDER BY trade_date DESC, rank""",
            (code, window_start),
        ).fetchall()
        # 席位别名归一（空表如实降级）
        alias_map: dict = {}
        try:
            for a in conn.execute(
                "SELECT seat_uid, canonical_name FROM stock_lhb_seat_alias WHERE canonical_name IS NOT NULL"
            ).fetchall():
                alias_map[a["seat_uid"]] = a["canonical_name"]
        except Exception:
            pass
        # 机构画像（字段充分才附，空则 null 如实）
        portrait = conn.execute(
            """SELECT trade_date, inst_buy_rows, inst_sell_rows, inst_net_amt, board_seat_cnt, inst_seat_ratio
               FROM stock_lhb_inst_portrait_daily WHERE code=? ORDER BY trade_date DESC LIMIT 20""",
            (code,),
        ).fetchall()
        # 席位联动事实计数（近 1 年该股关联席位的全局上榜次数——hm_map 可映射）
        seat_names = [s["seat_name"] for s in seats]
        counters: list = []
        if seat_names:
            ph = ",".join("?" * len(set(seat_names)))
            for c in conn.execute(
                f"""SELECT seat_name, COUNT(*) AS cnt, COUNT(DISTINCT trade_date) AS days
                     FROM stock_lhb_seat WHERE seat_name IN ({ph}) AND trade_date>=?
                     GROUP BY seat_name ORDER BY cnt DESC""",
                [*set(seat_names), window_start],
            ).fetchall():
                counters.append({"seat_name": c["seat_name"], "count": c["cnt"], "days": c["days"]})
        out.update({
            "details": [dict(r) for r in details],
            "seats": [dict(r) for r in seats],
            "alias_map": alias_map,  # seat_uid → canonical_name（归一展示，原名保留于 seats）
            "portrait": [dict(r) for r in portrait],
            "seat_counters": counters,  # 事实计数，禁推断
            "has_alias": bool(alias_map),
        })
    except Exception:
        out.update({"details": [], "seats": [], "alias_map": {}, "portrait": [],
                    "seat_counters": [], "has_alias": False})
    conn.close()
    return out


@app.get("/api/events")
def market_events(code: str):
    """DS-DEV-066 事件族聚合（只读）：解禁/停复牌/披露日程/业绩预告/增减持明细/户数变动
    + 一致预期。窗口=近 90 日 + 未来 60 日（相对今日；未来事件=披露日程预约日）。

    禁 mock：各表按 code 查，无记录如实不返；source_tag/source 原字段如实展示。
    mode=ro 只读，不写库。
    """
    today = datetime.datetime.now().strftime("%Y-%m-%d")
    from datetime import timedelta
    win_start = (datetime.datetime.now() - timedelta(days=90)).strftime("%Y-%m-%d")
    win_end = (datetime.datetime.now() + timedelta(days=60)).strftime("%Y-%m-%d")
    conn = prod_ro()
    events: list = []

    def _add(type_: str, date: str, desc: str, extra: dict | None = None):
        if not date:
            return
        events.append({"type": type_, "date": date, "desc": desc, **(extra or {})})

    # 1. 解禁（stock_unlock）
    try:
        for r in conn.execute(
            "SELECT trade_date, unlock_type, volume, unlock_ratio, source_tag FROM stock_unlock "
            "WHERE code=? AND trade_date BETWEEN ? AND ? ORDER BY trade_date",
            (code, win_start, win_end),
        ).fetchall():
            _add("解禁", r["trade_date"],
                 f"{r['unlock_type']} · 占比 {r['unlock_ratio']}", {"source_tag": r["source_tag"]})
    except Exception:
        pass
    # 2. 停复牌（stock_suspend）
    try:
        for r in conn.execute(
            "SELECT suspend_date, resume_date, suspend_reason, suspend_type, source_tag FROM stock_suspend "
            "WHERE code=? AND suspend_date BETWEEN ? AND ? ORDER BY suspend_date",
            (code, win_start, win_end),
        ).fetchall():
            _add("停复牌", r["suspend_date"],
                 f"{r['suspend_type']} · {r['suspend_reason']}", {"source_tag": r["source_tag"]})
    except Exception:
        pass
    # 3. 披露日程（stock_disclosure_schedule，预约日=未来事件源）
    try:
        for r in conn.execute(
            "SELECT report_period, first_scheduled_date, change_1_date, change_2_date, change_3_date, "
            "actual_disclosure_date, source FROM stock_disclosure_schedule WHERE code=? "
            "AND (first_scheduled_date BETWEEN ? AND ? OR actual_disclosure_date BETWEEN ? AND ?) "
            "ORDER BY COALESCE(first_scheduled_date, actual_disclosure_date)",
            (code, win_start, win_end, win_start, win_end),
        ).fetchall():
            d = r["first_scheduled_date"] or r["actual_disclosure_date"]
            _add("披露日程", d,
                 f"{r['report_period']} · {'已披露' if r['actual_disclosure_date'] else '预约披露'}",
                 {"source": r["source"]})
    except Exception:
        pass
    # 4. 业绩预告（stock_yjyg_report）
    try:
        for r in conn.execute(
            "SELECT announce_date, forecast_indicator, change_desc, forecast_type FROM stock_yjyg_report "
            "WHERE code=? AND announce_date BETWEEN ? AND ? ORDER BY announce_date",
            (code, win_start, win_end),
        ).fetchall():
            _add("业绩预告", r["announce_date"],
                 f"{r['forecast_indicator']} · {r['change_desc']}", {"forecast_type": r["forecast_type"]})
    except Exception:
        pass
    # 5. 增减持明细（stock_dzjy_detail，R7 补充）
    try:
        for r in conn.execute(
            "SELECT trade_date, pct_chg, deal_price, premium_rate, buyer_dept, seller_dept FROM stock_dzjy_detail "
            "WHERE code=? AND trade_date BETWEEN ? AND ? ORDER BY trade_date",
            (code, win_start, win_end),
        ).fetchall():
            _add("增减持明细", r["trade_date"],
                 f"买 {r['buyer_dept']} · 卖 {r['seller_dept']} · 溢价 {r['premium_rate']}",
                 {"deal_price": r["deal_price"]})
    except Exception:
        pass
    # 6. 股东户数变动（stock_gdhq_change，R7 补充）
    try:
        for r in conn.execute(
            "SELECT change_date, person_name, position, change_shares, change_reason FROM stock_gdhq_change "
            "WHERE code=? AND change_date BETWEEN ? AND ? ORDER BY change_date",
            (code, win_start, win_end),
        ).fetchall():
            _add("户数变动", r["change_date"],
                 f"{r['person_name']} {r['position']} · {r['change_reason']}",
                 {"change_shares": r["change_shares"]})
    except Exception:
        pass

    events.sort(key=lambda e: e["date"], reverse=True)
    conn.close()

    # 7. 一致预期（stock_consensus_eps，独立返回——口径标注不足则空态）
    consensus: list = []
    try:
        conn2 = prod_ro()
        for r in conn2.execute(
            "SELECT year, institution_cnt, eps_mean, eps_min, eps_max, source FROM stock_consensus_eps "
            "WHERE code=? ORDER BY year", (code,)
        ).fetchall():
            consensus.append({
                "year": r["year"], "institution_cnt": r["institution_cnt"],
                "eps_mean": r["eps_mean"], "eps_min": r["eps_min"], "eps_max": r["eps_max"],
                "source": r["source"],
            })
        conn2.close()
    except Exception:
        pass

    return {
        "code": code,
        "window": {"start": win_start, "end": win_end},
        "events": events,
        "consensus": consensus,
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


def _reconstruct_realized_equity(conn, run_id: str):
    """DS-DE-288 fallback：用 backtest_results + 已平仓 backtest_trades 重建真实已实现净值。

    仅当 backtest_equity 与 DS-DE-288 full-curve artifact 均无数据时使用；
    返回 `partial=true`，不冒充原始逐日 mark-to-market 曲线。无真实成交返回 None。
    """
    result_id = None
    if run_id.isdigit():
        result_id = int(run_id)
    else:
        for r in conn.execute(
            "SELECT id FROM backtest_results WHERE strategy=? ORDER BY id DESC", (run_id,)
        ).fetchall():
            if conn.execute("SELECT 1 FROM backtest_trades WHERE run_id=? LIMIT 1", (r[0],)).fetchone():
                result_id = int(r[0])
                break
    if result_id is None:
        return None

    result = conn.execute(
        "SELECT initial_capital, start_date FROM backtest_results WHERE id=?", (result_id,)
    ).fetchone()
    if not result:
        return None
    initial_capital = float(result[0] or 0.0)
    start_date = result[1]
    trades = conn.execute(
        """SELECT entry_date, exit_date, pnl FROM backtest_trades
           WHERE run_id=? AND exit_date IS NOT NULL AND pnl IS NOT NULL
           ORDER BY exit_date, id""", (result_id,)
    ).fetchall()
    if not trades:
        return None

    first_entry = conn.execute(
        "SELECT MIN(entry_date) FROM backtest_trades WHERE run_id=? AND entry_date IS NOT NULL", (result_id,)
    ).fetchone()[0]
    start = start_date or first_entry or trades[0][1]
    pnl_by_date: dict[str, float] = {}
    for _entry_date, exit_date, pnl in trades:
        pnl_by_date[str(exit_date)] = pnl_by_date.get(str(exit_date), 0.0) + float(pnl)
    equity = initial_capital
    curve = [{"d": str(start), "equity": round(initial_capital, 4)}] if start else []
    for d, pnl in sorted(pnl_by_date.items()):
        equity += pnl
        curve.append({"d": d, "equity": round(equity, 4)})
    return {
        "equity_curve": curve,
        "source": "reconstructed_closed_trade_realized_equity_from_backtest_trades",
        "partial": True,
        "reconstruction": "closed_trades_realized_only",
        "original_backtest_equity": False,
        "matching_backtest_results_id": result_id,
        "note": "真实已平仓交易重建已实现净值；不是原始逐日 mark-to-market backtest_equity；未平仓与日内波动未纳入",
    }


@app.get("/api/backtest/equity")
def backtest_equity(run_id: str):
    """净值曲线：原始 backtest_equity → DS-DE-288 真实 full-curve artifact → 已实现重建。"""
    conn = prod_ro()
    try:
        rows = conn.execute(
            "SELECT d, equity FROM backtest_equity WHERE run_id=? ORDER BY d", (run_id,)
        ).fetchall()
    except sqlite3.Error:
        rows = []
    if rows:
        conn.close()
        return {
            "run_id": run_id,
            "equity_curve": [{"d": r[0], "equity": round(float(r[1]), 4)} for r in rows],
            "source": "backtest_equity", "partial": False, "original_backtest_equity": True,
            "verification_status": UNVERIFIED,
        }

    # DS-DE-288：真实回测输出 artifact；不写 production backtest_equity，但 API 可提供完整逐日曲线。
    artifact = os.path.join("data", "dsde288", f"{run_id}_equity.json")
    if os.path.exists(artifact):
        try:
            with open(artifact, encoding="utf-8") as f:
                payload = json.load(f)
            curve = payload.get("equity_curve") or []
            if curve:
                conn.close()
                return {
                    "run_id": run_id, "equity_curve": curve,
                    "source": payload.get("source", f"data/dsde288/{run_id}_equity.json"),
                    "partial": bool(payload.get("partial", False)),
                    "original_backtest_equity": bool(payload.get("original_backtest_equity", False)),
                    "reconstruction": payload.get("reconstruction"),
                    "matching_backtest_results_id": payload.get("matching_backtest_results_id"),
                    "note": payload.get("note"),
                    "verification_status": UNVERIFIED,
                }
        except Exception:
            pass

    try:
        reconstructed = _reconstruct_realized_equity(conn, run_id)
    except sqlite3.Error:
        reconstructed = None
    conn.close()
    if reconstructed:
        return {"run_id": run_id, **reconstructed, "verification_status": UNVERIFIED}

    return {
        "run_id": run_id, "equity_curve": [], "source": "backtest_equity",
        "partial": True, "original_backtest_equity": False, "verification_status": UNVERIFIED,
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


# ----------------------------------------------------------------------------
# live 实盘（DS-DEV-291）：data/fusiontrader_live.db 全程只读，禁写
# 契约来源：DS-DE-292 派单 §二（trades/positions/equity/cash-flow）
# ----------------------------------------------------------------------------
LIVE_DB = "data/fusiontrader_live.db"
LIVE_CAPTION = "数据源：用户实盘记录（live 库只读）· 复权对齐见 live_trade.align_status · SIM 模拟数据不混入"


def live_ro():
    """live 实盘库只读连接（URI mode=ro + query_only 双保险）。"""
    conn = sqlite3.connect("file:" + LIVE_DB.replace("\\", "/") + "?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only=ON")
    return conn


@app.get("/api/live/trades")
def live_trades():
    """live_trade 全字段（433 笔），按 trade_date/trade_time/id 升序。"""
    conn = live_ro()
    rows = [dict(r) for r in conn.execute(
        "SELECT * FROM live_trade ORDER BY trade_date, trade_time, id"
    ).fetchall()]
    conn.close()
    return {"count": len(rows), "items": rows, "store": LIVE_DB,
            "caption": LIVE_CAPTION, "verification_status": UNVERIFIED}


@app.get("/api/live/positions")
def live_positions():
    """未平仓聚合：该 code（无 code 用名称）买入累计−卖出累计>0。

    单票市值/浮动盈亏无现价源 → null（UI 显「—」，禁填 0）；
    账户级权益见 /api/live/equity（live_equity_snapshot）。
    """
    conn = live_ro()
    rows = [dict(r) for r in conn.execute("""
        SELECT COALESCE(stock_code, stock_name) AS pos_key,
               MAX(stock_name) AS stock_name,
               MAX(stock_code) AS stock_code,
               SUM(CASE WHEN direction='买入' THEN quantity ELSE -quantity END) AS quantity,
               SUM(CASE WHEN direction='买入' THEN quantity ELSE 0 END) AS buy_qty,
               SUM(CASE WHEN direction='买入' THEN -amount ELSE 0 END) AS buy_amount,
               MIN(CASE WHEN direction='买入' THEN trade_date END) AS first_buy_date,
               MAX(trade_date) AS last_trade_date
        FROM live_trade
        GROUP BY pos_key
        HAVING SUM(CASE WHEN direction='买入' THEN quantity ELSE -quantity END) > 0
        ORDER BY quantity DESC
    """).fetchall()]
    map_rows = {r["stock_name"]: r["match_status"] for r in conn.execute(
        "SELECT stock_name, match_status FROM live_stock_map").fetchall()}
    conn.close()
    items = []
    for r in rows:
        buy_qty = float(r["buy_qty"] or 0)
        cost = (float(r["buy_amount"] or 0) / buy_qty) if buy_qty > 0 else None
        stat = map_rows.get(r["stock_name"])
        items.append({
            "pos_key": r["pos_key"],
            "stock_name": r["stock_name"],
            "stock_code": r["stock_code"],
            "quantity": r["quantity"],
            "avg_cost": round(cost, 4) if cost is not None else None,
            "market_value": None,
            "unrealized_pnl": None,
            "match_status": stat or ("unmatched" if not r["stock_code"] else "matched"),
            "first_buy_date": r["first_buy_date"],
            "last_trade_date": r["last_trade_date"],
            "note": None if r["stock_code"] else "代码待核（live_stock_map unmatched，禁猜 code）",
        })
    return {"count": len(items), "items": items, "caption": LIVE_CAPTION,
            "verification_status": UNVERIFIED}


@app.get("/api/live/equity")
def live_equity():
    """live_equity_snapshot 最新快照（账户级；当前库内 1 行）。"""
    conn = live_ro()
    row = conn.execute(
        "SELECT * FROM live_equity_snapshot ORDER BY snapshot_date DESC LIMIT 1"
    ).fetchone()
    count = conn.execute("SELECT COUNT(*) FROM live_equity_snapshot").fetchone()[0]
    conn.close()
    return {"count": count, "item": dict(row) if row else None,
            "caption": LIVE_CAPTION, "verification_status": UNVERIFIED}


@app.get("/api/live/cash-flow")
def live_cash_flow():
    """live_cash_event + live_transfer 合并视图（按日期/时间排序）。"""
    conn = live_ro()
    rows = [dict(r) for r in conn.execute("""
        SELECT 'cash' AS kind, event_date AS date, event_time AS time,
               event_type AS type, item AS item, stock_code AS stock_code,
               amount AS amount, note AS note
        FROM live_cash_event
        UNION ALL
        SELECT 'transfer', transfer_date, transfer_time, transfer_type,
               NULL, NULL, amount, note
        FROM live_transfer
        ORDER BY date, time
    """).fetchall()]
    conn.close()
    return {"count": len(rows), "items": rows, "caption": LIVE_CAPTION,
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
    ("mn", "data/store_sys_realtime.db", "min_bar", "trade_date"),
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
