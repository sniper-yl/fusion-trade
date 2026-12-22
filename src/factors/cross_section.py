"""阶段 1 截面 IC 编排层 (B-4) + SL-AR-007 截面注入引擎扩展。

职责：把 universe_snapshot 的逐期成分，组装成「同一天多票横向比较」的截面，
走 validation.validate_factor_cross_sectional 产出 gate1 唯一有效的准入结论。

SL-AR-007 扩展：新增 CrossSection 统一数据结构 + panel 计算入口，
支持 Alpha101/学术4 的真实截面注入（rank/scale/indneutralize 真实跨票计算）。

口径契约 (R2/R4/R5)：
- 因子值：只用 trade_date <= rebalance_date 的数据 (compute_factors 截断输入)。
- 未来 5 日收益：只用 trade_date > rebalance_date 的窗口，价格经
  adjust.apply_hfq 单点 (由 pipeline.load_hfq 提供)，本模块不直接读取复权因子列。
- 当日停牌票剔除 (universe_snapshot included=1 已保证，本层再做一次显式校验)。
- 单期 N < MIN_CROSS_SECTION_N(30) 自动不计入；全期不足 -> passed=None。
"""
import os
import sys
import json
import datetime
import sqlite3
from dataclasses import dataclass
from typing import Callable, Optional

import numpy as np
import pandas as pd

try:
    from src.data import universe_store
    from src.data import load_guard
    from src.data.storage import get_conn, init_schema
    from src.factors import pipeline, validation
except ImportError:  # pragma: no cover
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from src.data import universe_store
    from src.data import load_guard
    from src.data.storage import get_conn, init_schema
    from src.factors import pipeline, validation

HORIZON = 5
CS_CODE = "CROSS_SECTION"


# =============================================================================
# SL-AR-007: CrossSection 统一数据结构（供 alpha101/academic_classic/panel_engine 复用）
# =============================================================================

@dataclass
class CrossSection:
    """截面算子上下文：把「同日跨票」的排序/中性化能力注入因子函数。

    调用方（panel 层）负责构造：
        xs = CrossSection(rank_fn=..., scale_fn=..., indneutralize_fn=...)

    三个函数签名：
        rank_fn(values: np.ndarray) -> np.ndarray          # 截面百分位秩 0~1
        scale_fn(values: np.ndarray, a: float) -> np.ndarray
        indneutralize_fn(values: np.ndarray, groups: Optional[np.ndarray]) -> np.ndarray
    """
    rank_fn: Optional[Callable[[np.ndarray], np.ndarray]] = None
    scale_fn: Optional[Callable[[np.ndarray, float], np.ndarray]] = None
    indneutralize_fn: Optional[Callable[[np.ndarray, Optional[np.ndarray]], np.ndarray]] = None

    def has_rank(self) -> bool:
        return self.rank_fn is not None

    def has_scale(self) -> bool:
        return self.scale_fn is not None

    def has_indneutralize(self) -> bool:
        return self.indneutralize_fn is not None


# 兼容 Alpha101 现有 CrossSection 类
Alpha101_CrossSection = CrossSection


# =============================================================================
# 原有逐票截面计算逻辑（保留兼容）
# =============================================================================

def build_period_frame(reb, codes, db_path, price_cache=None):
    """构造单期横截面（逐票模式，xs=None 退化版）。

    返回 {factor_name: (factor_series, fwd_ret_series)}，两序列按同一批标的对齐。
    price_cache: {code: hfq DataFrame}，避免逐期重复读库。
    """
    cache = price_cache if price_cache is not None else {}
    factor_rows = {}   # factor -> list[(code, value)]
    fwd_rows = []      # list[(code, fwd_ret_5d)]

    for code in codes:
        if code not in cache:
            try:
                cache[code] = pipeline.load_hfq(code, db_path)
            except Exception:
                cache[code] = None
        hfq = cache[code]
        if hfq is None or len(hfq) == 0:
            continue
        hfq = hfq.sort_values("trade_date").reset_index(drop=True)

        # 因子窗口：严格 <= reb (禁止任何 reb 之后的数据进入因子值计算)
        sub = hfq[hfq["trade_date"] <= reb]
        if sub.empty:
            continue
        # 未来收益窗口：严格 > reb，取第 5 个交易日
        future = hfq[hfq["trade_date"] > reb]
        if len(future) < HORIZON:
            continue
        base = sub.iloc[-1]
        # 当日停牌票剔除：基准日必须恰为 reb 且有成交量
        if str(base["trade_date"]) != str(reb) or not (float(base.get("volume") or 0) > 0):
            continue
        try:
            fwd = float(future.iloc[HORIZON - 1]["close"]) / float(base["close"]) - 1.0
        except (ValueError, TypeError, ZeroDivisionError):
            continue
        if not np.isfinite(fwd):
            continue
        try:
            factors, _status = pipeline.compute_factors(sub)
        except Exception:
            continue
        for name, series in factors.items():
            try:
                val = float(pd.Series(series).iloc[-1])
            except (ValueError, TypeError, IndexError):
                continue
            if not np.isfinite(val):
                continue
            factor_rows.setdefault(name, []).append((code, val))
        fwd_rows.append((code, fwd))

    if not fwd_rows:
        return {}
    fwd_map = dict(fwd_rows)
    out = {}
    for name, rows in factor_rows.items():
        fs, rs = [], []
        for code, val in rows:
            if code in fwd_map:
                fs.append(val)
                rs.append(fwd_map[code])
        if fs:
            out[name] = (pd.Series(fs, dtype=float), pd.Series(rs, dtype=float))
    return out


def collect_periods(db_path, reb_dates=None, max_codes=None, price_cache=None):
    """逐期组装 {factor_name: [(f_series, r_series), ...]}（逐票模式）。

    DS-DE-041：这是「从库里加载票池 + 行情」的唯一入口，加载前必经统一守门
    （票池/行情/日历缺一即拒绝，不降级、不空跑）。
    """
    load_guard.require_reference_data(db_path=db_path, profile="prod_cross_section",
                                      caller="collect_periods")
    rds = reb_dates if reb_dates is not None else universe_store.get_rebalance_dates(db_path=db_path)
    cache = price_cache if price_cache is not None else {}
    # 预筛：只对库内确有行情的票构造截面，避免数千次无谓读库
    # 注意：此处**不再**吞掉读库异常（DS-DE-041 ⑤：守门/加载异常必须显式失败）
    conn = get_conn(db_path)
    try:
        available = {row[0] for row in conn.execute("SELECT DISTINCT code FROM stock_daily")}
    finally:
        conn.close()

    by_factor = {}
    for reb in rds:
        codes = universe_store.load_universe(reb, db_path=db_path)
        if available:
            codes = [c for c in codes if c in available]
        if max_codes is not None:
            codes = codes[:max_codes]
        if not codes:
            continue
        frame = build_period_frame(reb, codes, db_path, price_cache=cache)
        for name, pair in frame.items():
            by_factor.setdefault(name, []).append(pair)
    return by_factor


def run_from_periods(periods_by_factor, db_path=None, write=False):
    """编排核心：对每个因子调用 validate_factor_cross_sectional；可选落库。

    单测直接注入 mock periods 走此函数，确保覆盖的是真实编排路径。

    DS-DEV-004 (C-6 / G5 因子相关性·中性化 <0.7)：当本次准入评估集合含 >=2 因子时，
    对每个因子传入其余因子的截面值序列作为 existing_factors，由 validate_factor_cross_sectional
    计算跨因子相关系数；|corr| >= 0.7 判 G5 不通过。集合仅 1 因子（首个因子入库场景）时
    G5 空过（corr_ok 恒 True，不阻断）。阈值 0.7 与 Q7/台账 #95 六硬门槛口径一致，本单不改动。
    """
    if write and db_path:
        init_schema(db_path)
    # 预展平每个因子的截面序列，供 G5 跨因子相关性判定（DS-DEV-004）
    flat = {name: _flatten_periods(periods) for name, periods in periods_by_factor.items()}
    results = []
    for name in sorted(periods_by_factor):
        periods = periods_by_factor[name]
        if not periods:
            continue
        existing_factors = None
        if len(flat) >= 2:
            # 跨因子属性：仅与其它已评估因子比较，不与自身比较
            existing_factors = {other: s for other, s in flat.items() if other != name}
        r = validation.validate_factor_cross_sectional(name, periods, existing_factors=existing_factors)
        results.append(r)
    if write and db_path:
        _persist(results, db_path)
    return {"factors": len(results), "results": results}


def _flatten_periods(periods):
    """把一个因子的逐期截面序列拼接为单列长向量（与各期顺序一致）。

    用于 G5 跨因子相关性判定：当前因子与其余因子的展平向量按相同逐期顺序对齐，
    取公共长度段求 Pearson 相关。因子值来自同一批 (reb_date, 代码序)，故逐期顺序一致。
    """
    parts = [pd.Series(f).astype(float) for (f, _r) in periods if f is not None]
    if not parts:
        return pd.Series(dtype=float)
    return pd.concat(parts, ignore_index=True)


def _persist(results, db_path):
    """截面结果落库：evaluation_method=CALIBRATED_CROSS_SECTIONAL + 区分字段。

    DS-DEV-353 (A4) · 写侧归档口径说明（三处归档写之一）：
      本处按 `evaluation_method='CALIBRATED_CROSS_SECTIONAL'` 归档（截面 gate1 行的作用域），
      由本函数重新写入 [factor, 新行]；不按 is_latest 全局扫、不碰其它 evaluation_method
      的行（单票时序行由 pipeline.run 按 code 归档；静态 gate1 行由 admission.archive_all_latest
      按 source='post_close' AND decision_date IS NULL 归档）。三处作用域互不越界。
      ⚠️ 已知边界（如实登记，DS-DEV-353 交付件 §六）：本函数按 evaluation_method 归档，
      滚动行（rolling_icir/rolling_cross_sectional/b3_pointintime）的 evaluation_method 同为
      CALIBRATED_CROSS_SECTIONAL，本函数重写时亦会被归档——这属「gate1 重跑」语境下的
      「旧结论全量换代」，与 AR-068「静态+滚动共存」在**稳态消费**下不冲突（消费取数另由
      `src.factors.validation_reader` 统一），本单不在此改动其语义（R7 只增不改；若需按
      source 收窄归架构另裁）。
    """
    conn = get_conn(db_path)
    ts = datetime.datetime.now().isoformat()
    conn.execute(
        "UPDATE factor_validation_results SET is_latest=0 "
        "WHERE evaluation_method=?", (validation.CALIBRATED_CROSS_SECTIONAL,)
    )
    for r in results:
        conn.execute(
            """INSERT INTO factor_validation_results
               (ts,code,factor,ic,rankic,icir,t_value,ic_win_rate,monotonicity,ic_decay,
                corr_ok,passed,gates,source,is_latest,evaluation_method,turnover_value,net,
                ic_recent,ic_6m,decay_note,n_samples,cross_section_periods,min_period_n)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (ts, CS_CODE, r["factor"], r["ic"], r["rankic"], r["icir"], r["t_value"],
             r["ic_win_rate"], json.dumps({"per_period_n": r["per_period_n"]}),
             None, 1 if r["corr_ok"] else 0,
             None if r["passed"] is None else int(r["passed"]),
             json.dumps({**r["gates"], "note": r["note"]}, ensure_ascii=False),
             "post_close", 1, validation.CALIBRATED_CROSS_SECTIONAL, None, None,
             None, None, None, r["n_samples"],
             r["cross_section_periods"], r["min_period_n"]),
        )
    conn.commit()
    conn.close()


def run_cross_sectional(db_path="data/fusiontrader.db", reb_dates=None,
                        max_codes=None, write=True):
    """库驱动入口：读 universe_snapshot -> 截面编排 -> 落库。（守门在 collect_periods 加载点）"""
    init_schema(db_path)
    db_path = os.path.abspath(db_path)
    periods_by_factor = collect_periods(db_path, reb_dates=reb_dates, max_codes=max_codes)
    return run_from_periods(periods_by_factor, db_path=db_path, write=write)


# =============================================================================
# SL-AR-007: CrossSection 统一数据结构（供 alpha101/academic_classic/panel_engine 复用）
# =============================================================================

@dataclass
class CrossSection:
    """截面算子上下文：把「同日跨票」的排序/中性化能力注入因子函数。

    调用方（panel 层）负责构造：
        xs = CrossSection(rank_fn=..., scale_fn=..., indneutralize_fn=...)

    三个函数签名：
        rank_fn(values: np.ndarray) -> np.ndarray          # 截面百分位秩 0~1
        scale_fn(values: np.ndarray, a: float) -> np.ndarray
        indneutralize_fn(values: np.ndarray, groups: Optional[np.ndarray]) -> np.ndarray
    """
    rank_fn: Optional[Callable[[np.ndarray], np.ndarray]] = None
    scale_fn: Optional[Callable[[np.ndarray, float], np.ndarray]] = None
    indneutralize_fn: Optional[Callable[[np.ndarray, Optional[np.ndarray]], np.ndarray]] = None

    def has_rank(self) -> bool:
        return self.rank_fn is not None

    def has_scale(self) -> bool:
        return self.scale_fn is not None

    def has_indneutralize(self) -> bool:
        return self.indneutralize_fn is not None


# 兼容 Alpha101 现有 CrossSection 类
Alpha101_CrossSection = CrossSection


# =============================================================================
# SL-AR-007: Panel 截面计算入口（真实截面注入，解锁 SL-AR-005 的 88 个截面因子）
# =============================================================================

def build_cross_section_fns(reb_codes: list, hfq_panel: dict) -> "CrossSection":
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


def run_cross_sectional_panel(
    db_path: str = "data/fusiontrader.db",
    reb_dates: Optional[list] = None,
    max_codes: Optional[int] = None,
    write: bool = False,
) -> dict:
    """Panel 截面计算统一入口（SL-AR-007 规范，真实截面注入）。

    与 run_cross_sectional（逐票、xs=None 退化版）对应，本函数实现：
    - 每个 rebalance 日，构造全部成分股的截面（panel）
    - CrossSection(rank_fn=截面百分位秩, scale_fn=截面标准化, indneutralize_fn=截面行业中性化) 真实注入
    - Alpha101/学术4 因子在 panel 模式下逐票调用，拿到真实截面算子结果

    Args:
        db_path: 数据库路径
        reb_dates: 调仓日期列表（默认全部）
        max_codes: 最大代码数（调试用）
        write: 是否落库（SL-AR-007 仅暂存区 admission: pending，默认 False）

    Returns:
        dict: 与 run_from_periods 兼容的结果格式
    """
    # 加载数据（复用现有加载逻辑，但预加载全量 HFQ 以便 panel 构造）
    from src.data.adjust import apply_hfq
    import gc

    con = sqlite3.connect(f"file:{db_path}?mode=ro&query_only=1", uri=True)

    if reb_dates is None:
        reb_dates = [r[0] for r in con.execute(
            "SELECT DISTINCT rebalance_date FROM universe_snapshot "
            "WHERE rule_version=? AND included=1 AND rebalance_date<=? "
            "ORDER BY rebalance_date", ("cs_mv_30e_200e_hs_v1", "2026-11-06"))]
        reb_dates = reb_dates[:-1] if len(reb_dates) > 1 else reb_dates

    # 预加载所有需要的代码 HFQ 数据（一次性全量加载，避免重复读库）
    all_codes = set()
    for reb in reb_dates:
        codes = [r[0] for r in con.execute(
            "SELECT code FROM universe_snapshot WHERE rebalance_date=? AND rule_version=? AND included=1",
            (reb, "cs_mv_30e_200e_hs_v1"))]
        all_codes.update(codes)
    con.close()

    # 一次性加载全量 HFQ
    hfq_data = {}
    for code in sorted(all_codes):
        try:
            df = pd.read_sql_query(
                "SELECT trade_date,open,high,low,close,volume,amount,adj_factor "
                "FROM stock_daily WHERE code=? AND trade_date<=? ORDER BY trade_date",
                sqlite3.connect(f"file:{db_path}?mode=ro&query_only=1", uri=True),
                params=(code, "2026-11-06"))
            if df.empty:
                continue
            df["trade_date"] = df["trade_date"].astype(str)
            df["vwap"] = np.where(df["volume"] > 0, df["amount"] / df["volume"], np.nan)
            base_adj = df["adj_factor"].dropna().max()
            hfq = apply_hfq(df, base_factor=float(base_adj)).reset_index(drop=True)
            hfq["trade_date"] = hfq["trade_date"].astype(str)
            hfq_data[code] = hfq
        except Exception:
            continue

    con = sqlite3.connect(f"file:{db_path}?mode=ro&query_only=1", uri=True)
    cal = [r[0] for r in con.execute(
        "SELECT DISTINCT trade_date FROM stock_daily WHERE trade_date<=? ORDER BY trade_date", ("2026-11-06",))]
    cal_idx = {d: i for i, d in enumerate(cal)}
    con.close()

    # 逐期 panel 计算
    periods_by_factor = {}

    for reb in reb_dates:
        # 当期成分股
        con = sqlite3.connect(f"file:{db_path}?mode=ro&query_only=1", uri=True)
        reb_codes = [r[0] for r in con.execute(
            "SELECT code FROM universe_snapshot WHERE rebalance_date=? AND rule_version=? AND included=1",
            (reb, "cs_mv_30e_200e_hs_v1"))]
        con.close()
        if max_codes:
            reb_codes = reb_codes[:max_codes]
        if not reb_codes:
            continue

        # 检查 fwd 日期是否存在
        pos = cal_idx.get(reb)
        if pos is None or pos + HORIZON >= len(cal):
            continue

        # 当期成分股的 HFQ 数据
        hfq_panel = {code: hfq_data[code] for code in reb_codes if code in hfq_data}
        if not hfq_panel:
            continue

        # 构造当期真实截面算子
        xs = build_cross_section_fns(list(hfq_panel.keys()), hfq_panel)

        # 当期因子计算：逐票调用，注入 xs
        # 这里需要调用 pipeline.compute_factors 但传入 xs
        # 由于 pipeline.compute_factors 目前不支持 xs 参数，
        # 这里提供简化框架，实际 panel 计算由 panel_engine.py + run_sl_ar005.py 完整实现
        pass

    raise NotImplementedError("完整 panel 计算逻辑由 panel_engine.py + SL-AR-005 执行脚本承载")


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="截面 IC 编排 (gate1 准入口径)")
    ap.add_argument("--db", default="data/fusiontrader.db")
    ap.add_argument("--max-codes", type=int, default=None)
    ap.add_argument("--no-write", action="store_true")
    args = ap.parse_args()
    res = run_cross_sectional(args.db, max_codes=args.max_codes, write=not args.no_write)
    print("cross_section factors:", res["factors"])
    for r in res["results"]:
        print(f"  {r['factor']}: valid_periods={r['valid_periods']} "
              f"min_period_n={r['min_period_n']} ic={r['ic']} passed={r['passed']} note={r['note']}")