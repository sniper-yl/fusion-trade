"""C-1 zb_cnt_30d（炸板轴）只读构造（SL-DEV-071）。

口径（冻结件「预注册-C1-zb_cnt_30d冻结-守门人.md」§二）：
- 对每调仓日 rb：过去 30 自然日 [rb-29, rb] 含端点内 stock_zhaaban 事件次数；
- 同日同码多行先按 code+trade_date 去重计 1；
- 无事件票不入截面（不以 0 填充）；
- 与 PIT 名册交集后 MIN_N=30（不足 30 只的日期不产出截面）；
- 预注册方向 negative，检验用正向等价 F = -zb_cnt_30d 入 G1–G7 与 Bonferroni。

本模块只做只读查询与纯函数构造，不含任何写库语句。
"""
from __future__ import annotations

from datetime import date, timedelta

FACTOR_ID = "zb_cnt_30d"
SOURCE_TABLE = "stock_zhaaban"
WINDOW_DAYS = 30
MIN_N = 30
DIRECTION = "negative"
FLIP_ALLOWED = False
POSITIVE_EQUIVALENT = "F = -zb_cnt_30d"


def window_bounds(rb: str, window_days: int = WINDOW_DAYS) -> tuple[str, str]:
    """返回闭区间 [rb-window_days+1, rb] 的起止日期（ISO 文本）。"""
    d = date.fromisoformat(rb)
    lo = d - timedelta(days=window_days - 1)
    return lo.isoformat(), d.isoformat()


def load_events(con, start: str, end: str) -> list[tuple[str, str]]:
    """按日期范围有界读取 stock_zhaaban 事件，去重为 (code, trade_date) 集合。"""
    rows = con.execute(
        "SELECT code, trade_date FROM stock_zhaaban "
        "WHERE trade_date BETWEEN ? AND ? ORDER BY trade_date, code",
        (start, end),
    ).fetchall()
    return sorted({(str(r[0]), str(r[1])) for r in rows})


def count_in_window(events, rb: str, window_days: int = WINDOW_DAYS) -> dict[str, int]:
    """按去重后的 (code, trade_date) 事件统计 [rb-window_days+1, rb] 内每码次数。"""
    lo, hi = window_bounds(rb, window_days)
    seen = set()
    for code, td in events:
        if lo <= str(td) <= hi:
            seen.add((str(code), str(td)))
    counts: dict[str, int] = {}
    for code, _td in sorted(seen):
        counts[code] = counts.get(code, 0) + 1
    return counts


def apply_roster(counts: dict[str, int], roster_codes,
                 min_n: int = MIN_N) -> dict[str, int] | None:
    """无事件不入截面：只保留有事件且属于 PIT 名册的票；不足 min_n 返回 None。"""
    roster = set(roster_codes or ())
    kept = {c: int(v) for c, v in counts.items() if int(v) > 0 and c in roster}
    if len(kept) < int(min_n):
        return None
    return {c: kept[c] for c in sorted(kept)}


def positive_equivalent(counts: dict[str, int]) -> dict[str, float]:
    """方向固定为 negative：正向等价 F = -zb_cnt_30d（不可翻转）。"""
    if FLIP_ALLOWED:
        raise RuntimeError("C-1 方向预注册冻结，禁止翻转")
    return {c: -float(v) for c, v in counts.items()}


def build_cross_sections(events, dates, roster_by_date, min_n: int = MIN_N) -> dict:
    """逐日构造 C-1 截面，返回 raw counts / 正向等价 F 与样本统计。"""
    raw_by_date: dict[str, dict[str, int]] = {}
    f_by_date: dict[str, dict[str, float]] = {}
    dropped_min_n = 0
    zero_event_excluded = 0
    observations = 0
    for rb in dates:
        roster = roster_by_date.get(rb)
        if roster is None:
            dropped_min_n += 1
            continue
        counts = count_in_window(events, rb)
        kept = apply_roster(counts, roster, min_n=min_n)
        if kept is None:
            dropped_min_n += 1
            continue
        raw_by_date[rb] = kept
        f_by_date[rb] = positive_equivalent(kept)
        observations += len(kept)
        zero_event_excluded += max(0, len(set(roster)) - len(kept))
    return {
        "raw_by_date": raw_by_date,
        "f_by_date": f_by_date,
        "stats": {
            "periods": len(f_by_date),
            "observations": observations,
            "min_n": int(min_n),
            "dates_dropped_min_n": dropped_min_n,
            "zero_event_excluded": zero_event_excluded,
        },
    }


def build_factor_frame(f_by_date: dict[str, dict[str, float]]):
    """把 F = -zb_cnt_30d 截面转为 index=日期、columns=代码 的宽表（无事件为 NaN）。"""
    import pandas as pd

    rows = []
    index = []
    for d in sorted(f_by_date):
        vals = f_by_date[d]
        index.append(d)
        rows.append(vals)
    df = pd.DataFrame(rows, index=index)
    df.index.name = "trade_date"
    return df.sort_index()