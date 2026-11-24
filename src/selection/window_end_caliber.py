"""window_end（信息闭合日）口径模块 · DS-DEV-016。

唯一口径来源：架构裁定 DS-AR-062（台账 AR-065）§二.1：

    window_end = T_last_closed + H 个交易日

其中
  * T_last_closed ＝ 验证窗口内最后一个「其 T→T+H 未来收益行情已实际存在
    （完整回收）」的截面日；
  * H ＝ 该因子绑定持有期（h5=5 / h20=20 交易日）。

⚠️ 禁令（R1 不造数 + 前视防线）：
  * window_end **不是最后一个截面日**、**不是最后一个行情日**——末截面 T_last 的
    IC 用到 T_last+H 个交易日价格（`src/factors/cross_section.py` L107/L115：
    `future = hfq[trade_date > reb]`，`fwd = future.iloc[HORIZON-1].close/base.close-1`），
    标截面末日 ＝ 新字段名重犯前视红线（AR-062 §二.2 明确驳回）。
  * window_end **必须由截面清单 + H 公式推导，禁止手填常量**。
  * 末截面未来收益未回收时（T_last + H 超出已知行情/日历），**回退到最后一个
    已闭合截面**，而非取末截面（AR-062 §三.1「截断重算」纪律）。

本模块是**纯推导 + 机械断言**，供两方共用（DEV-016 引擎/单测 + DS-DE-158 存量回填），
**自身不写库、不判 gate/admission/OOS、不改因子逻辑**。交易日历来自
`trade_calendar`（is_open=1），缺失该表时由调用方显式传入日历（单测可注入固定日历）。

机械断言（AR-062 §四.3，防回填的设计性自净）：
  * assert_window_end_le_ts：window_end ≤ ts（信息闭合不可能早于统计量被算出的时刻）；
  * detect_constant_window_end：window_end 不得为手填常量批量同值（防伪造早闭合记录）。
"""
from __future__ import annotations

import sqlite3
from collections import Counter
from typing import Dict, Iterable, List, Optional, Sequence

# 持有期 → 交易日数（SL-AR-009 双口径；未知口径显式报错，不默认、不造数）
HOLDING_PERIOD_DAYS: Dict[str, int] = {"h5": 5, "h20": 20}


def holding_period_days(holding_period: str) -> int:
    """持有期标识 → 交易日数 H。未知口径抛 ValueError（禁默认、禁造数）。"""
    if holding_period not in HOLDING_PERIOD_DAYS:
        raise ValueError(
            f"未知持有期口径 {holding_period!r}；仅支持 "
            f"{sorted(HOLDING_PERIOD_DAYS)}（SL-AR-009 双口径）。"
            "window_end 推导禁默认 H、禁手填。")
    return HOLDING_PERIOD_DAYS[holding_period]


def _norm_date(d) -> str:
    """统一为 YYYY-MM-DD（兼容 datetime / ISO 时间戳 / 已是日期串）。"""
    s = str(d)
    return s[:10]


def load_trading_calendar(db_path) -> List[str]:
    """从 trade_calendar 读全部交易日（升序，is_open=1）。只读。"""
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    conn.execute("PRAGMA query_only=ON")
    try:
        rows = [r[0] for r in conn.execute(
            "SELECT trade_date FROM trade_calendar WHERE is_open=1 ORDER BY trade_date")]
    finally:
        conn.close()
    return rows


def last_closed_cross_section(cross_section_dates: Sequence[str],
                              holding_period: str,
                              trading_calendar: Sequence[str]) -> Optional[str]:
    """返回最后一个「未来收益已完整回收」的截面日 T_last_closed。

    判定：截面日 T 的 T→T+H 收益已完整回收 ＝ 在日历中 T 之后至少还有 H 个交易日
    （即 T+H 落在已知日历内）。末截面未回收则**回退**到最后一个已闭合截面。

    参数:
      cross_section_dates: 该次验证的截面日清单（可乱序/含重复，内部去重升序）。
      holding_period: 'h5' / 'h20'。
      trading_calendar: 已知交易日升序清单（is_open=1）。

    返回:
      T_last_closed（YYYY-MM-DD）；若无任何截面已闭合 → None（宁缺不造，R1）。
    """
    if not cross_section_dates:
        return None
    H = holding_period_days(holding_period)
    cal = [_norm_date(d) for d in trading_calendar]
    cal_sorted = sorted(set(cal))
    # 截面日 → 其在日历中的位置；截面日不在日历内则跳过（无行情依据，不造数）
    pos = {d: i for i, d in enumerate(cal_sorted)}
    n_cal = len(cal_sorted)
    best = None
    for raw in cross_section_dates:
        d = _norm_date(raw)
        i = pos.get(d)
        if i is None:
            continue  # 截面日非交易日/不在日历 → 无法定窗口，跳过（不造数）
        # T+H 需落在日历内：i+H 必须是合法索引（T 之后还有 H 个交易日）
        if i + H < n_cal:
            if best is None or d > best:
                best = d
    return best


def derive_window_end(cross_section_dates: Sequence[str],
                      holding_period: str,
                      trading_calendar: Sequence[str]) -> Optional[str]:
    """由截面清单 + H 推导 window_end ＝ T_last_closed + H 个交易日（AR-062 §二.1）。

    返回:
      window_end（YYYY-MM-DD）；无已闭合截面（含空清单）→ None（宁缺不造，R1）。

    可复算性：给定同一截面清单 + H + 日历，结果确定唯一（R-4 单测据此断言）。
    末截面未回收时自动回退到最后已闭合截面（AR-062 §三.1 截断重算纪律）。
    """
    if not cross_section_dates:
        return None
    H = holding_period_days(holding_period)
    t_last_closed = last_closed_cross_section(cross_section_dates, holding_period,
                                              trading_calendar)
    if t_last_closed is None:
        return None
    cal_sorted = sorted(set(_norm_date(d) for d in trading_calendar))
    pos = {d: i for i, d in enumerate(cal_sorted)}
    i = pos[t_last_closed]
    target = i + H
    if target >= len(cal_sorted):
        # T_last_closed 已闭合却仍越界，理论不应发生（last_closed 已保证 i+H<n）；
        # 防御：越界即无法定 window_end，返回 None（不造数）。
        return None
    return cal_sorted[target]


# =============================================================================
# 机械断言（AR-062 §四.3）
# =============================================================================

def assert_window_end_le_ts(window_end: Optional[str], ts: str) -> bool:
    """断言 window_end ≤ ts（信息闭合不可能早于统计量被算出的时刻）。

    window_end 为 None（未定窗口/宁缺不造）不参与断言，返回 True（引擎不取）。
    违反则抛 AssertionError（防伪造「早闭合」记录——那需同时篡改行情窗口证据链）。
    """
    if window_end is None:
        return True
    assert _norm_date(window_end) <= _norm_date(ts), (
        f"window_end 断言失败：window_end={window_end} > ts={ts}——"
        "信息闭合日不可能早于统计量被算出的时刻（AR-062 §四.3 防回填）。")
    return True


def detect_constant_window_end(window_end_values: Iterable[Optional[str]],
                               threshold: int = 5) -> List[str]:
    """检测 window_end 是否为手填常量批量同值（防伪造早闭合记录）。

    正常情况下 window_end 由各次验证的截面清单+H 推导，随验证时点/窗口滚动而变化；
    若同一 window_end 值出现 ≥ threshold 次，提示疑似手填常量（人工复核，不自动删）。

    返回: 疑似常量异常的 window_end 值列表（出现次数 ≥ threshold 的值）。
    """
    vals = [_norm_date(v) for v in window_end_values if v is not None]
    counts = Counter(vals)
    return sorted(v for v, c in counts.items() if c >= threshold)


__all__ = [
    "HOLDING_PERIOD_DAYS", "holding_period_days", "load_trading_calendar",
    "last_closed_cross_section", "derive_window_end",
    "assert_window_end_le_ts", "detect_constant_window_end",
]
