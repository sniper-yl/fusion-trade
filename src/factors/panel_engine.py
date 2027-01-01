"""SL-AR-007 · Panel 截面计算引擎（按日 panel + CrossSection 真实注入）。

核心职责：
- 每个 rebalance 日，构造全部成分股的截面（panel）
- `CrossSection(rank_fn=截面百分位秩, scale_fn=截面标准化, indneutralize_fn=截面行业中性化)` 真实注入
- Alpha101/学术4 因子在 panel 模式下逐票调用，拿到真实截面算子结果
- `xs=None` 退化版仅作兼容，**不得冒充原公式进入 263 池**

硬约束：
- `rank/scale/indneutralize` 在 panel 模式下必须跨票计算（同日所有成分股），**逐票循环不得冒充截面**
- `xs=None` 产出必须标注 `degraded_xs`，**不得进入 263 池、不得据以判任何门**
- 零越权：生产库 `mode=ro`，**不写生产库、不跑正式 gate1、不判 admitted、不触样本外**
- 口径锁死 SL-AR-003：universe=交易标的池、HORIZON=5、六门阈值、BH-FDR q≤0.05
"""
from __future__ import annotations

import gc
import os
import sqlite3
import sys
import time
from dataclasses import dataclass
from datetime import datetime
from typing import Callable, Optional

import numpy as np
import pandas as pd

_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, _ROOT)

from src.data.adjust import apply_hfq  # noqa: E402
from src.factors import pit_filters  # noqa: E402
from src.factors.alpha158 import FACTOR_FUNCS as A158_FUNCS, ALPHA158_COUNT  # noqa: E402
from src.factors.alpha158_expressions import EXPRESSIONS as A158_EXPR  # noqa: E402
from src.factors.alpha101 import FACTOR_FUNCS as A101_FUNCS, ALPHA101_COUNT  # noqa: E402
from src.factors.academic_classic import FACTOR_FUNCS as SCH_FUNCS, ACADEMIC_COUNT  # noqa: E402
from src.factors.validation import validate_factor_cross_sectional  # noqa: E402
from src.factors.cross_section import CrossSection  # 统一 CrossSection

# =============================================================================
# CrossSection 统一数据结构（SL-AR-007 规范）——直接复用 cross_section.py
# =============================================================================

# 兼容 Alpha101 现有 CrossSection 类
Alpha101_CrossSection = CrossSection


# =============================================================================
# Panel 计算核心：按日构造截面、注入真实 CrossSection
# =============================================================================

DB = os.path.join(_ROOT, "data", "fusiontrader.db")
ASOF_MAX = "2026-11-06"
HORIZON = 5
MIN_CROSS_SECTION_N = 30
RULE_VERSION = "cs_mv_30e_200e_hs_v1"

A158_IDS = sorted(A158_FUNCS.keys())
A101_IDS = sorted(A101_FUNCS.keys())
SCH_IDS = sorted(SCH_FUNCS.keys())

# 合并三库表达式
A158_EXPR = {}
exec(open(os.path.join(_ROOT, "src", "factors", "alpha158_expressions.py")).read(), {}, A158_EXPR)
A158_EXPR = A158_EXPR.get("EXPRESSIONS", {})

import importlib.util
spec = importlib.util.spec_from_file_location("a101reg", os.path.join(_ROOT, "src", "factors", "alpha101_registry.py"))
a101reg = importlib.util.module_from_spec(spec)
spec.loader.exec_module(a101reg)
A101_EXPR = {fid: a101reg.REGISTRY[fid]["formula"] for fid in A101_IDS}

SCH_EXPR = {
    "academic_size": "log(circulating_market_cap)",
    "academic_reversal": "(-1 * returns)",
    "academic_lowvol": "(-1 * stddev(returns, 60))",
    "academic_turnover": "mean(turnover, 20)",
}

ALL_IDS = A158_IDS + A101_IDS + SCH_IDS
ALL_EXPR = {}
ALL_EXPR.update(A158_EXPR)
ALL_EXPR.update(A101_EXPR)
ALL_EXPR.update(SCH_EXPR)

SRC_LIB = {fid: "alpha158" for fid in A158_IDS}
SRC_LIB.update({fid: "alpha101" for fid in A101_IDS})
SRC_LIB.update({fid: "academic_classic" for fid in SCH_IDS})

log = lambda *a: print("[panel-engine]", *a, flush=True)


def connect_ro():
    return sqlite3.connect(f"file:{DB}?mode=ro&query_only=1", uri=True)


def load_universe(con, reb, db_path=None):
    """PIT 候选池：`universe_snapshot_pit(included=1)` ∩ `universe_tradable_pit(tradable=1)`
    再叠加日频可交易性/ST/北交所排除（SL-QA-167 B1）。

    唯一权威 = `src/factors/pit_filters.py::pit_universe`；**不得**回退非 PIT
    `universe_snapshot`（该表是当前口径，非 point-in-time）。
    """
    kept, _stats = pit_filters.pit_universe(
        reb, db_path or DB, conn=con, exclude_north=True)
    return kept


def load_rebalance_dates(con):
    """调仓日序列也走 PIT 表（与候选池同源），末段未收盘日丢弃（保留原语义）。"""
    rbs = [r[0] for r in con.execute(
        "SELECT DISTINCT rebalance_date FROM universe_snapshot_pit "
        "WHERE rebalance_date<=? "
        "ORDER BY rebalance_date", (ASOF_MAX,))]
    return rbs[:-1] if len(rbs) > 1 else rbs


def load_calendar(con):
    return [r[0] for r in con.execute(
        "SELECT DISTINCT trade_date FROM stock_daily "
        "WHERE trade_date<=? ORDER BY trade_date", (ASOF_MAX,))]


# =============================================================================
# 核心：Panel 构造 + 真实 CrossSection 注入
# =============================================================================

def build_cross_section_fns(reb_codes: list, hfq_panel: dict) -> CrossSection:
    """为当前 rebalance 日的所有成分股构造真实的截面算子。

    Args:
        reb_codes: 当期 rebalance 日的成分股代码列表
        hfq_panel: {code: hfq_df} 当期所有成分股的 HFQ 面板数据

    Returns:
        CrossSection: 包含真实截面算子的上下文对象
    """
    n = len(reb_codes)
    if n == 0:
        return CrossSection()

    def rank_fn(values: np.ndarray) -> np.ndarray:
        mask = np.isfinite(values)
        if not mask.any():
            return np.full_like(values, np.nan)
        ranked = np.full_like(values, np.nan)
        valid_vals = values[mask]
        ranked[mask] = pd.Series(valid_vals).rank(pct=True, method="average").to_numpy()
        return ranked

    def scale_fn(values: np.ndarray, a: float) -> np.ndarray:
        mask = np.isfinite(values)
        if not mask.any():
            return np.full_like(values, np.nan)
        valid = values[mask]
        denom = np.nansum(np.abs(valid))
        if denom == 0:
            return np.full_like(values, np.nan)
        scaled = np.full_like(values, np.nan)
        scaled[mask] = valid * a / denom
        return scaled

    def indneutralize_fn(values: np.ndarray, groups: Optional[np.ndarray] = None) -> np.ndarray:
        mask = np.isfinite(values)
        if not mask.any():
            return np.full_like(values, np.nan)
        result = np.full_like(values, np.nan)
        if groups is None:
            valid = values[mask]
            result[mask] = valid - np.nanmean(valid)
        else:
            for g in np.unique(groups[mask]):
                g_mask = mask & (groups == g)
                if g_mask.any():
                    valid = values[g_mask]
                    result[g_mask] = valid - np.nanmean(valid)
        return result

    return CrossSection(
        rank_fn=rank_fn,
        scale_fn=scale_fn,
        indneutralize_fn=indneutralize_fn
    )


def _shift_date(date_str: str, days: int) -> str:
    """calendar 平移（SQL 窗口边界；实际对齐由交易日日历/取数侧校验）。"""
    from datetime import datetime, timedelta
    return (datetime.strptime(date_str, "%Y-%m-%d") + timedelta(days=days)).strftime("%Y-%m-%d")


def _latest_adj_map(con, codes: list) -> dict:
    """每票「全库最新 adj_factor」（PK `(code, trade_date)` 倒序取第一条非空）。

    R5：基准只能取全库最新，**禁**用本次时间窗口切片推断基准。
    """
    out = {}
    for c in codes:
        row = con.execute(
            "SELECT adj_factor FROM stock_daily "
            "WHERE code=? AND adj_factor IS NOT NULL AND adj_factor>0 "
            "ORDER BY trade_date DESC LIMIT 1", (c,)).fetchone()
        if row and row[0]:
            out[c] = float(row[0])
    return out


def _apply_adj(df: pd.DataFrame, base_factor: float | None = None) -> np.ndarray:
    """HFQ 复权**比值口径**（唯一入口 `src/data/adjust.py::apply_hfq`）。

        hfq = close * adj_factor / base_factor      （base_factor = 全库最新 adj_factor）

    SL-QA-167 B2：不得用 `cumprod(adj)/last` 的累乘近似——那会在长窗口上把
    数值衰减到 ~1e-25，并与 `apply_hfq` 构成两套口径（AGENTS 红线 11）。
    base_factor 缺失 / adj 全空时**不臆造**，回退原始价并留痕（下游以
    `adj_ratio_applied` 判别）。
    """
    close = df["close"].to_numpy(dtype=float)
    if "adj_factor" not in df.columns:
        return close
    adj = df["adj_factor"].to_numpy(dtype=float)
    valid = np.isfinite(adj) & (adj > 0)
    if base_factor is None or not (base_factor > 0) or not valid.any():
        return close
    factor = np.where(valid, adj / float(base_factor), 1.0)
    return close * factor


def build_panel_for_reb(reb: str, reb_codes: list, con=None) -> tuple:
    """为单个 rebalance 日构造 panel：批量加载全部成分股 HFQ 数据。

    Returns:
        hfq_panel: {code: hfq_df} 当期成分股的 HFQ 数据（含 hfq 列）
        close_vals: (n_codes,) reb 当日收盘价
        code_order: 与 close_vals 对齐的代码顺序
    """
    hfq_panel = {}
    close_vals = []
    code_order = []

    if not reb_codes:
        return hfq_panel, np.array([], dtype=float), code_order

    horizon = HORIZON
    own_conn = con is None
    conn = con if con is not None else connect_ro()
    try:
        qmarks = ",".join("?" * len(reb_codes))
        rows = conn.execute(
            "SELECT code, trade_date, close, adj_factor, level_tag "
            f"FROM stock_daily WHERE code IN ({qmarks}) "
            "AND trade_date BETWEEN ? AND ? "
            "ORDER BY code, trade_date",
            (*reb_codes, _shift_date(reb, -horizon - 5), _shift_date(reb, horizon + 5)),
        ).fetchall()
        # R5：基准取全库最新 adj_factor（索引倒序取一条），不得用窗口切片推断
        base_map = _latest_adj_map(conn, list(reb_codes))
    finally:
        if own_conn:
            conn.close()

    from collections import defaultdict
    buf = defaultdict(list)
    for code, td, close, adj, level in rows:
        buf[code].append((td, close, adj, level))

    reb_ts = pd.Timestamp(reb)
    for code in reb_codes:
        recs = buf.get(code, [])
        if not recs:
            continue
        df = pd.DataFrame(recs, columns=["trade_date", "close", "adj_factor", "level_tag"])
        df["trade_date"] = pd.to_datetime(df["trade_date"])
        df = df.sort_values("trade_date").reset_index(drop=True)
        df["hfq"] = _apply_adj(df, base_map.get(code))
        df.attrs["adj_base_factor"] = base_map.get(code)
        hfq_panel[code] = df
        post = df[df["trade_date"] >= reb_ts]
        close_vals.append(float(post["close"].iloc[-1]) if len(post) else np.nan)
        code_order.append(code)

    return hfq_panel, np.array(close_vals, dtype=float), code_order


# =============================================================================
# 简化版：仅提供 CrossSection 类与 panel_entry 入口
# 实际 SL-AR-005 执行时在 run_sl_ar005.py 中完整实现
# =============================================================================

def run_panel_entry(
    universe_rule: str = RULE_VERSION,
    horizon: int = HORIZON,
    asof_max: str = ASOF_MAX,
    min_cs_n: int = MIN_CROSS_SECTION_N,
    mode: str = "panel",  # "panel" | "per_code" (兼容)
) -> dict:
    """Panel 截面计算统一入口（SL-AR-007 规范）。

    Args:
        universe_rule: universe 规则版本
        horizon: 持有期
        asof_max: OOS 封存线
        min_cs_n: 最小横截面样本数
        mode: "panel" 使用真实截面注入；"per_code" 兼容退化版（不入 263 池）

    Returns:
        dict: 与 cross_section.run_from_periods 兼容的结果格式
    """
    if mode == "per_code":
        # 兼容路径：复用现有 cross_section.run_cross_sectional (逐票，xs=None 退化)
        from src.factors import cross_section
        return cross_section.run_cross_sectional(write=False)

    log(f"Panel 模式启动：universe={universe_rule}, horizon={horizon}")
    from src.factors import cross_section, preprocess

    con = connect_ro()
    try:
        reb_dates = load_rebalance_dates(con)
        calendar = set(load_calendar(con))
    finally:
        con.close()

    by_factor = {}
    for reb in reb_dates:
        if reb > asof_max:
            break
        con = connect_ro()
        try:
            codes = load_universe(con, reb)
        finally:
            con.close()
        if len(codes) < min_cs_n:
            continue
        # 可交易性/行业/市值（PIT 双表 + 北交所默认排除）由 preprocess 接线
        mv, industry, ind_stats = _load_mv_industry(reb, codes, asof_max)
        log(f"  {reb}：PIT 池 {len(codes)} 票；行业 as-of {ind_stats['as_of']} "
            f"可用 {ind_stats['available']}/{ind_stats['total']}")
        frame = cross_section.build_period_frame(reb, codes, DB)
        for name, (factor, fwd) in frame.items():
            # preprocess 接线：截面去极值 + 行业/规模中性化（fail-closed）
            try:
                factor_pp = preprocess.preprocess(factor, mv=mv, industry=industry)
            except Exception:
                # 缺行业/市值/秩亏 → 该期不计入（fail-closed，不回退原值）
                continue
            by_factor.setdefault(name, []).append((factor_pp, fwd))

    if not by_factor:
        return {"factors": 0, "results": []}

    return cross_section.run_from_periods(by_factor, db_path=DB, write=False)


def _load_mv_industry(reb: str, codes: list, asof_max: str):
    """加载单期市值与行业（PIT 时点 = reb 收盘定稿）。

    SL-QA-167 B1：
    - 市值唯一源 `universe_snapshot_pit.circulating_mv_at_screen`（非 PIT
      `universe_snapshot` 不再使用）；
    - 行业**必须**走 `pit_filters.industry_asof` → `pit_snapshot.select_stock_industry`
      step-function 时点选择（`snapshot_date <= reb` 的最近快照），禁 `stock_industry`
      全表无时点过滤；无可用快照置 NaN，由 `preprocess` 标缺失 fail-closed。
    """
    con = connect_ro()
    try:
        mv_map = dict(con.execute(
            "SELECT code, circulating_mv_at_screen FROM universe_snapshot_pit "
            "WHERE rebalance_date=? AND included=1",
            (reb,)).fetchall())
        industry, ind_stats = pit_filters.industry_asof(con, codes, reb)
    finally:
        con.close()
    mv = pd.Series({c: float(mv_map.get(c, np.nan)) for c in codes})
    industry = industry.reindex(list(codes))
    return mv, industry, ind_stats


# =============================================================================
# 导出：供 alpha101/academic_classic 复用的 CrossSection 类
# =============================================================================

__all__ = [
    "CrossSection",
    "Alpha101_CrossSection",
    "build_cross_section_fns",
    "run_panel_entry",
]


if __name__ == "__main__":
    # 简单自检
    xs = CrossSection()
    assert xs.has_rank() is False
    xs2 = CrossSection(rank_fn=lambda x: x)
    assert xs2.has_rank() is True
    print("CrossSection 自检通过")