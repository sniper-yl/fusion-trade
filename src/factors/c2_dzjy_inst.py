"""C-2 dzjy_inst_net_30d（大宗机构专用席位轴）只读构造（SL-DEV-072）。

口径（冻结件「预注册-C2-dzjy_inst_net_30d冻结-守门人.md」§二）：
- 对每调仓日 rb：窗口 [rb-29, rb]（30 自然日，含端点）内该票 stock_dzjy_detail 大宗交易行；
- 截面 = 窗口内该票存在 ≥1 行任一侧（buyer_dept/seller_dept）含「机构专用」的票；
- 分子 = Σdeal_amount（买方含「机构专用」且卖方不含）− Σdeal_amount（卖方含「机构专用」且买方不含）；
  两侧均含「机构专用」的行不计分子（自相抵），但仍计入分母；
- 分母 = 该票窗口内全部大宗行 deal_amount 之和；
- F = 分子/分母；无任一侧含「机构专用」或分母 ≤0 的票不入截面；
- 与 PIT 名册交集后 MIN_N=30（不足 30 只的日期不产出截面）；
- 预注册方向 positive，G1–G7 与 Bonferroni 直接对 F = dzjy_inst_net_30d 判，flip_allowed=false。

本模块只做只读查询与纯函数构造，不含任何写库语句。
"""
from __future__ import annotations

from bisect import bisect_left, bisect_right
from datetime import date, timedelta

FACTOR_ID = "dzjy_inst_net_30d"
SOURCE_TABLE = "stock_dzjy_detail"
WINDOW_DAYS = 30
MIN_N = 30
DIRECTION = "positive"
FLIP_ALLOWED = False
POSITIVE_EQUIVALENT = "F = dzjy_inst_net_30d"
INST_TOKEN = "机构专用"


def window_bounds(rb: str, window_days: int = WINDOW_DAYS) -> tuple[str, str]:
    """返回闭区间 [rb-(window_days-1), rb]（30 自然日含端点）。"""
    end = date.fromisoformat(str(rb))
    start = end - timedelta(days=int(window_days) - 1)
    return start.isoformat(), end.isoformat()


def has_inst_dept(dept: str | None) -> bool:
    """「机构专用」字面匹配（子串，非部门映射）。"""
    return INST_TOKEN in (dept or "")


def load_dzjy_rows(con, start: str, end: str) -> list[tuple]:
    """按日期范围有界只读查询；返回 (code, trade_date, deal_amount, buyer_dept, seller_dept)。"""
    rows = con.execute(
        "SELECT code, trade_date, deal_amount, buyer_dept, seller_dept "
        "FROM stock_dzjy_detail WHERE trade_date BETWEEN ? AND ? "
        "ORDER BY trade_date, code, rowid",
        (str(start), str(end)),
    ).fetchall()
    return [(str(r[0]), str(r[1]), float(r[2]), str(r[3] or ""), str(r[4] or ""))
            for r in rows]


def aggregate_rows(rows) -> dict[tuple[str, str], dict]:
    """按 (trade_date, code) 聚合窗口内的逐票逐日指标。"""
    agg: dict[tuple[str, str], dict] = {}
    for code, td, amount, buyer, seller in rows:
        key = (str(td), str(code))
        a = agg.get(key)
        if a is None:
            a = {"denominator": 0.0, "net": 0.0, "has_inst": False,
                 "rows": 0, "inst_rows": 0, "self_offset_rows": 0,
                 "self_offset_amount": 0.0}
            agg[key] = a
        a["denominator"] += float(amount)
        a["rows"] += 1
        b = has_inst_dept(buyer)
        s = has_inst_dept(seller)
        if b or s:
            a["has_inst"] = True
            a["inst_rows"] += 1
        if b and s:
            # 两侧均含：不计分子（自相抵），仍计入分母
            a["self_offset_rows"] += 1
            a["self_offset_amount"] += float(amount)
        elif b:
            a["net"] += float(amount)
        elif s:
            a["net"] -= float(amount)
    return agg


def group_by_date(agg: dict[tuple[str, str], dict]) -> dict[str, dict[str, dict]]:
    per_date: dict[str, dict[str, dict]] = {}
    for (td, code), a in agg.items():
        per_date.setdefault(td, {})[code] = a
    return per_date


def window_metrics(per_date: dict[str, dict[str, dict]], rb: str,
                   window_days: int = WINDOW_DAYS) -> dict[str, dict]:
    """把窗口内各交易日的逐票聚合合并为该 rb 的窗口指标。"""
    lo, hi = window_bounds(rb, window_days)
    out: dict[str, dict] = {}
    for td in sorted(per_date):
        if td < lo or td > hi:
            continue
        for code, a in per_date[td].items():
            o = out.get(code)
            if o is None:
                o = {"denominator": 0.0, "net": 0.0, "has_inst": False,
                     "rows": 0, "inst_rows": 0, "self_offset_rows": 0,
                     "self_offset_amount": 0.0}
                out[code] = o
            o["denominator"] += a["denominator"]
            o["net"] += a["net"]
            o["has_inst"] = o["has_inst"] or a["has_inst"]
            o["rows"] += a["rows"]
            o["inst_rows"] += a["inst_rows"]
            o["self_offset_rows"] += a["self_offset_rows"]
            o["self_offset_amount"] += a["self_offset_amount"]
    return out


def factor_values(metrics: dict[str, dict]) -> dict[str, float]:
    """F = 分子/分母；无机构专用行或分母≤0 的票不入截面。"""
    vals: dict[str, float] = {}
    for code in sorted(metrics):
        a = metrics[code]
        if not a["has_inst"]:
            continue
        if a["denominator"] <= 0:
            continue
        vals[code] = a["net"] / a["denominator"]
    return vals


def apply_roster(values: dict[str, float], roster_codes,
                 min_n: int = MIN_N) -> dict[str, float] | None:
    """与 PIT 名册交集；不足 min_n 返回 None（该期不产出截面）。"""
    roster = set(roster_codes or ())
    kept = {c: float(v) for c, v in values.items() if c in roster}
    if len(kept) < int(min_n):
        return None
    return {c: kept[c] for c in sorted(kept)}


def positive_equivalent(values: dict[str, float]) -> dict[str, float]:
    """预注册方向 positive 直接判；flip_allowed=false 不得翻向。"""
    if FLIP_ALLOWED:
        raise RuntimeError("C-2 预注册方向为 positive，flip_allowed 必须为 false")
    return {c: float(v) for c, v in values.items()}


def build_cross_sections(per_date: dict[str, dict[str, dict]],
                         signal_dates, roster_by_date: dict,
                         min_n: int = MIN_N) -> dict:
    """按调仓日构造截面：返回 f_by_date（rb -> {code: F}）与统计。"""
    dates = sorted(per_date)
    signal_dates_sorted = sorted(signal_dates)
    raw_by_date: dict[str, dict[str, float]] = {}
    f_by_date: dict[str, dict[str, float]] = {}
    excluded_total = 0
    dropped = 0
    obs = 0
    periods = 0
    for rb in signal_dates_sorted:
        lo, hi = window_bounds(rb)
        i0 = bisect_left(dates, lo)
        i1 = bisect_right(dates, hi)
        metrics: dict[str, dict] = {}
        for td in dates[i0:i1]:
            for code, a in per_date[td].items():
                o = metrics.get(code)
                if o is None:
                    o = {"denominator": 0.0, "net": 0.0, "has_inst": False,
                         "rows": 0, "inst_rows": 0, "self_offset_rows": 0,
                         "self_offset_amount": 0.0}
                    metrics[code] = o
                o["denominator"] += a["denominator"]
                o["net"] += a["net"]
                o["has_inst"] = o["has_inst"] or a["has_inst"]
                o["rows"] += a["rows"]
                o["inst_rows"] += a["inst_rows"]
                o["self_offset_rows"] += a["self_offset_rows"]
                o["self_offset_amount"] += a["self_offset_amount"]
        vals = factor_values(metrics)
        roster = roster_by_date.get(rb, set())
        excluded_total += sum(1 for c in roster if c not in vals)
        raw_by_date[rb] = dict(vals)
        kept = apply_roster(vals, roster, min_n=min_n)
        if kept is None:
            dropped += 1
            continue
        periods += 1
        obs += len(kept)
        f_by_date[rb] = positive_equivalent(kept)
    stats = {
        "periods": periods,
        "observations": obs,
        "min_n": int(min_n),
        "dates_dropped_min_n": dropped,
        "zero_event_excluded": excluded_total,
        "no_inst_or_zero_denominator_excluded": excluded_total,
        "signal_dates": len(signal_dates_sorted),
    }
    return {"raw_by_date": raw_by_date, "f_by_date": f_by_date, "stats": stats}


def build_factor_frame(f_by_date: dict):
    """把 rb -> {code: F} 转成 pandas DataFrame（index=日期, columns=股票代码）。"""
    import pandas as pd

    if not f_by_date:
        return pd.DataFrame()
    codes = sorted({c for vals in f_by_date.values() for c in vals})
    df = pd.DataFrame(index=sorted(f_by_date), columns=codes, dtype=float)
    for d, vals in f_by_date.items():
        for c, v in vals.items():
            df.at[d, c] = v
    return df
