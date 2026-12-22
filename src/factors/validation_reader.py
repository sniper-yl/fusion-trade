"""factor_validation_results 单一取数入口（DS-DEV-353 · O-1② / A3）。

**为什么要有这个模块**：`factor_validation_results` 同一因子可多行 `is_latest=1` 共存
（静态 gate1 + N 条滚动，AR-068 §二 Q2 已裁定合法，**不在表内强制每因子唯一**）。
消费侧若各写各的 SQL，排序/过滤稍有不一致就会取到不稳定或相互矛盾的行。
本模块是全仓消费侧取数的**唯一口径**：给定 `(factor, holding_period, source, as_of)`
必得唯一一行；语义逐条按 AR-068 §二 Q2 + 唯一索引 `ux_fv_factor_hp_source_decision_date`。

**取数语义（AR-068 §二 Q2，与本函数实现逐条对应）**：
  1. 只取 `is_latest=1` 且 `window_end IS NOT NULL` 的行（未定窗口行不消费，宁缺不造）；
  2. `as_of` 非空 → 前视过滤 `window_end <= as_of`（信息闭合日 ≤ 决策日）；
     `as_of` 为空 → 不加上界过滤（调用方自行保证无前视）；
  3. 指定 `holding_period` → 只取该持有期口径的行（双口径禁混合，SL-AR-009）；
  4. 指定 `source` → 只取该来源的行；不指定 → 全来源候选，按优先级排序；
  5. 排序：`window_end DESC` → 同 window_end 静态(`source='post_close'`)优先于滚动 →
     `ts DESC`（最后兜底）→ `id DESC`（同分确定性）；
  6. 只取排序后**第一行** → 单查询上下文恒唯一一行（不是返回多行让调用方挑）。

**不做什么**：
  - 不写库（只读 URI `mode=ro` + `PRAGMA query_only=ON`）；
  - 不改 `decision_date` / 唯一索引 / 引擎既有排序（AR-068 原样保留）；
  - 不新增表内唯一约束（AR-068 §二 Q2：共存合法）；
  - 不判 gate / admission（准入判据见 `src/selection/engine.py::_factor_library_status`，
    读 `custom_factor_registry`，不在本模块）。
"""
from __future__ import annotations

import sqlite3
from typing import Dict, Optional


# 取数排序（AR-068 §二 Q2）：与 tests/test_decision_date_ar068.py C1–C4 语义一致。
# 末尾 id DESC 仅作同分确定性兜底（同 window_end 同 source 同 ts 时不让结果随机）。
ORDER_BY = (
    " ORDER BY window_end DESC, "
    "CASE WHEN source='post_close' THEN 0 ELSE 1 END, "
    "ts DESC, id DESC"
)

# 读取的字段（完整行，供审计与下游按需取 icir/ic/ts/window_end/source 等）
_SELECT_COLS = (
    "id, ts, code, factor, ic, rankic, icir, t_value, ic_win_rate, monotonicity, "
    "ic_decay, corr_ok, passed, gates, source, is_latest, evaluation_method, "
    "turnover_value, net, ic_recent, ic_6m, decay_note, n_samples, "
    "cross_section_periods, min_period_n, level_tag, holding_period, window_end, decision_date"
)


def _ro_conn(db_path):
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only=ON")
    return conn


def select_latest_factor_validation(db_path, factor: str, holding_period: Optional[str] = None,
                                    source: Optional[str] = None,
                                    as_of: Optional[str] = None) -> Optional[Dict]:
    """单一取数入口：给定 (factor, holding_period, source, as_of) 返回唯一一行（dict）或 None。

    参数：
      db_path        SQLite 库路径（生产库亦可，只读 URI 打开，不写）
      factor         因子名（必填，NULL/空 → ValueError）
      holding_period 持有期口径 'h5' / 'h20'（None = 不按口径过滤，双口径调用方须分别传）
      source         来源过滤（如 'post_close' / 'rolling_icir'）；None = 全来源按优先级排序
      as_of          决策日 YYYY-MM-DD（非空 → window_end <= as_of 前视过滤；None = 不加上界）

    返回：
      唯一一行 dict（列名为键），按 AR-068 Q2 优先级排序后的第一行；无候选 → None。
    """
    if not factor:
        raise ValueError("factor 不能为空（单一取数入口须给定因子）")
    sql = f"SELECT {_SELECT_COLS} FROM factor_validation_results WHERE is_latest=1 AND factor=?"
    params = [factor]
    sql += " AND window_end IS NOT NULL"
    if as_of:
        sql += " AND window_end <= ?"
        params.append(as_of)
    if holding_period:
        sql += " AND holding_period = ?"
        params.append(holding_period)
    if source:
        sql += " AND source = ?"
        params.append(source)
    sql += ORDER_BY + " LIMIT 1"
    conn = _ro_conn(db_path)
    try:
        row = conn.execute(sql, params).fetchone()
    finally:
        conn.close()
    return dict(row) if row is not None else None


def select_latest_factor_validations(db_path, holding_period: Optional[str] = None,
                                      as_of: Optional[str] = None) -> Dict[str, Dict]:
    """批量版单一取数入口：每个 factor 一行（按 AR-068 优先级取最优），返回 {factor: row}。

    语义与 `select_latest_factor_validation` 逐条一致（同一 ORDER_BY / 过滤），
    只是按 factor 分组取各组首行。给定 holding_period 时只含该口径因子
    （h5 与 h20 调用互斥，禁混合）；给定 as_of 时做 window_end <= as_of 前视过滤。
    """
    sql = (f"SELECT {_SELECT_COLS} FROM factor_validation_results "
           "WHERE is_latest=1 AND window_end IS NOT NULL")
    params = []
    if as_of:
        sql += " AND window_end <= ?"
        params.append(as_of)
    if holding_period:
        sql += " AND holding_period = ?"
        params.append(holding_period)
    sql += " ORDER BY factor, window_end DESC, "
    sql += "CASE WHEN source='post_close' THEN 0 ELSE 1 END, ts DESC, id DESC"
    conn = _ro_conn(db_path)
    try:
        rows = conn.execute(sql, params).fetchall()
    finally:
        conn.close()
    out: Dict[str, Dict] = {}
    for r in rows:
        d = dict(r)
        if d["factor"] not in out:
            out[d["factor"]] = d
    return out


__all__ = ["select_latest_factor_validation", "select_latest_factor_validations", "ORDER_BY"]
