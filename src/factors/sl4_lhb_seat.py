"""SL-4 龙虎榜席位轴只读构造器（SL-DE-156 / 批次 SL2-SL4-01）。

两格事件型因子，纯函数、只读输入 DataFrame/连接：

- lhb_inst_net_ratio（C-3a）：
  事件 = 该票在 e 上榜且 ≥1 行 seat_type='institution'；
  F = (Σbuy_amt_inst − Σsell_amt_inst) / Σ(buy_amt+sell_amt)_all ∈ [−1,1]。

- lhb_hotseat_follow（C-3b）：
  热席位 = seat_uid 非 NULL 非 S0 且 trailing [e−120 交易日, e−1]
  （只用 trade_date<e 行）净买入上榜（net_amt>0）≥3 次；
  事件 = 该票在 e 上榜且 ≥1 买方行属热席位；
  F = Σbuy_amt_hotseat / Σbuy_amt_all ∈ [0,1]。

seat_uid 沿 SL-AR-041：'S'+OPERATEDEPT_CODE；institution 固定 S0；
伪码 NULL 行不入热席位统计；禁姓名哈希。

本模块只做只读查询与纯函数构造，不含任何写库语句。
"""
from __future__ import annotations

import sqlite3
from bisect import bisect_left

FACTOR_IDS = ("lhb_inst_net_ratio", "lhb_hotseat_follow")
SOURCE_TABLE = "stock_lhb_seat_history"
HOT_SEAT_LOOKBACK = 120  # 交易日
HOT_SEAT_MIN_NET_BUY = 3  # 净买入上榜次数下限
DIRECTION = "positive"
FLIP_ALLOWED = False
DATA_START = "2024-05-01"  # 热席位 trailing 窗口数据起点
IS_START = "2024-11-01"
IS_END = "2026-11-20"
HOLDING_DAYS = 5
BATCH = "SL2-SL4-01"


def load_trading_days(con: sqlite3.Connection, start: str | None = None,
                      end: str | None = None) -> list[str]:
    """返回 [start, end] 内开市日列表（升序）；缺省全量。"""
    if start and end:
        rows = con.execute(
            "SELECT trade_date FROM trade_calendar "
            "WHERE is_open=1 AND trade_date BETWEEN ? AND ? "
            "ORDER BY trade_date",
            (str(start), str(end)),
        ).fetchall()
    else:
        rows = con.execute(
            "SELECT trade_date FROM trade_calendar "
            "WHERE is_open=1 ORDER BY trade_date",
        ).fetchall()
    return [str(r[0]) for r in rows]


def trailing_window(trading_days: list[str], e: str,
                    lookback: int = HOT_SEAT_LOOKBACK) -> tuple[str, str]:
    """返回 [e−lookback 交易日, e−1] 闭区间（只用 trade_date<e 行）。

    trading_days: 升序全量交易日列表（需覆盖 e 之前至少 lookback+1 日）。
    若 e 之前无交易日，返回 ("", "")。
    """
    idx = bisect_left(trading_days, e)
    if idx == 0:
        return "", ""
    end_idx = idx - 1  # e−1 交易日
    start_idx = max(0, idx - lookback)
    return trading_days[start_idx], trading_days[end_idx]


def is_institution(seat_type: str) -> bool:
    """institution 识别：只认 seat_type='institution'（固定 S0）。"""
    return seat_type == "institution"


def is_hot_seat_uid(seat_uid: str | None) -> bool:
    """热席位 UID 候选：非 NULL 非 S0 非空。"""
    return bool(seat_uid) and seat_uid != "S0"


def lhb_inst_net_ratio(con: sqlite3.Connection, code: str, e: str) -> float | None:
    """C-3a：机构净额占比。

    事件 = 该票在 e 上榜且 ≥1 行 seat_type='institution'；
    F = (Σbuy_amt_inst − Σsell_amt_inst) / Σ(buy_amt+sell_amt)_all。

    无事件（不上榜 / 无 institution 行 / 分母 ≤0）返回 None（不补零）。
    """
    rows = con.execute(
        "SELECT seat_type, buy_amt, sell_amt "
        "FROM stock_lhb_seat_history "
        "WHERE code=? AND trade_date=?",
        (code, e),
    ).fetchall()
    if not rows:
        return None

    buy_inst = 0.0
    sell_inst = 0.0
    denom = 0.0
    has_inst = False
    for seat_type, buy_amt, sell_amt in rows:
        b = float(buy_amt or 0.0)
        s = float(sell_amt or 0.0)
        denom += b + s
        if is_institution(seat_type):
            has_inst = True
            buy_inst += b
            sell_inst += s

    if not has_inst or denom <= 0:
        return None
    f = (buy_inst - sell_inst) / denom
    return max(-1.0, min(1.0, f))


def _hot_seat_uids(con: sqlite3.Connection, e: str,
                  trading_days: list[str]) -> set[str]:
    """返回事件日 e 的热席位 UID 集合。

    热席位 = seat_uid 非 NULL 非 S0 且 trailing [e−120 交易日, e−1]
    净买入上榜（net_amt>0）≥3 次（跨全市场，不限个股）。
    """
    start, end = trailing_window(trading_days, e)
    if not start:
        return set()

    rows = con.execute(
        "SELECT seat_uid, COUNT(*) "
        "FROM stock_lhb_seat_history "
        "WHERE trade_date BETWEEN ? AND ? "
        "  AND seat_uid IS NOT NULL AND seat_uid <> 'S0' "
        "  AND net_amt > 0 "
        "GROUP BY seat_uid",
        (start, end),
    ).fetchall()
    return {str(r[0]) for r in rows if r[1] >= HOT_SEAT_MIN_NET_BUY}


def lhb_hotseat_follow(con: sqlite3.Connection, code: str, e: str,
                       trading_days: list[str],
                       hot_uids: set[str] | None = None) -> float | None:
    """C-3b：热席位跟买占比。

    热席位 = seat_uid 非 NULL 非 S0 且 trailing [e−120 交易日, e−1] 净买入 ≥3 次；
    事件 = 该票在 e 上榜且 ≥1 买方行（direction='buy'）属热席位；
    F = Σbuy_amt_hotseat / Σbuy_amt_all ∈ [0,1]。

    hot_uids: 预计算的热席位集合（跨全市场），省时用；缺省内部计算。
    无事件（不上榜 / 无热席位 / 无热席位买方行 / 分母 ≤0）返回 None（不补零）。
    """
    if hot_uids is None:
        hot_uids = _hot_seat_uids(con, e, trading_days)
    if not hot_uids:
        return None

    rows = con.execute(
        "SELECT direction, seat_uid, buy_amt "
        "FROM stock_lhb_seat_history "
        "WHERE code=? AND trade_date=?",
        (code, e),
    ).fetchall()
    if not rows:
        return None

    buy_hot = 0.0
    buy_all = 0.0
    has_hot_buy = False
    for direction, seat_uid, buy_amt in rows:
        b = float(buy_amt or 0.0)
        if direction == "buy":
            buy_all += b
            if seat_uid in hot_uids:
                has_hot_buy = True
                buy_hot += b

    if not has_hot_buy or buy_all <= 0:
        return None
    f = buy_hot / buy_all
    return max(0.0, min(1.0, f))
