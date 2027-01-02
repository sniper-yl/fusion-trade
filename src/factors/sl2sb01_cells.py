"""SL2-SB01 小批 8 格构造器（SL-DE-157 / 批次 SL2-SB01）。

唯一口径源 = `虚拟团队/流转/附件-SL2小批8格预注册名册-守门人.json`
及 `虚拟团队/流转/预注册-SL2小批8格过筛冻结-守门人.md`（不得改公式）。

8 格（C-SB1..C-SB8）均为截面滚动窗，信号日 d = PIT 调仓期日；
`as_of`=次一交易日开盘进、H=5；等权不补零；方向预注册锁死，`flip_allowed=false`。

本模块只做纯函数构造与只读输入加载，不含任何写库语句。
"""
from __future__ import annotations

import json
import os
import sqlite3
from bisect import bisect_left, bisect_right

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ROSTER_PATH = os.path.join(_REPO_ROOT, "虚拟团队", "流转", "附件-SL2小批8格预注册名册-守门人.json")

BATCH = "SL2-SB01"
DATA_START = "2019-09-01"
MAIN_START = "2020-01-01"
MAIN_END = "2026-11-20"
MIN_VALID_CODES = 50
MIN_VALID_PERIODS = 60
MIN_EVENTS_CSB7 = 60
INST_TOKEN = "机构专用"

CELL_IDS = tuple(f"C-SB{i}" for i in range(1, 9))
DIRECTIONS = {
    "C-SB1": "negative", "C-SB2": "positive", "C-SB3": "positive",
    "C-SB4": "negative", "C-SB5": "negative", "C-SB6": "positive",
    "C-SB7": "negative", "C-SB8": "negative",
}
WINDOWS = {
    "C-SB1": 30, "C-SB2": 30, "C-SB3": 60, "C-SB4": 30,
    "C-SB5": 30, "C-SB6": 30, "C-SB7": 30, "C-SB8": 20,
}


def load_roster() -> dict:
    """只读加载冻结名册。"""
    with open(ROSTER_PATH, "r", encoding="utf-8") as fh:
        return json.load(fh)


def _assert_frozen_roster(roster: dict) -> None:
    """构造前核对名册口径未被改写（失败即 fail-closed）。"""
    assert roster["batch"] == BATCH, "batch 不符"
    assert roster["m_cum"] == 731 and roster["m"] == 739, "m 不符"
    assert len(roster["cells"]) == 8, "格数不符"
    for c in roster["cells"]:
        assert DIRECTIONS[c["cell_id"]] == c["direction"], f"{c['cell_id']} 方向不符"
        assert WINDOWS[c["cell_id"]] == c["window_trading_days"], f"{c['cell_id']} 窗不符"


def load_trading_days(con: sqlite3.Connection, start: str, end: str) -> list[str]:
    """返回 [start, end] 内开市日（升序）。"""
    rows = con.execute(
        "SELECT trade_date FROM trade_calendar "
        "WHERE is_open=1 AND trade_date BETWEEN ? AND ? ORDER BY trade_date",
        (start, end),
    ).fetchall()
    return [str(r[0]) for r in rows]


def window_days(td: list[str], d: str, n: int) -> list[str]:
    """返回以 d 结尾的 n 个交易日窗口 [d−(n−1), d]（含端点）。"""
    idx = bisect_right(td, d) - 1
    if idx < 0 or td[idx] != d:
        return []
    start_idx = max(0, idx - n + 1)
    return td[start_idx:idx + 1]


def as_of_next_trade_day(td: list[str], trade_date: str) -> str | None:
    """返回 trade_date 的次一交易日（as_of 应等于此值）。"""
    idx = bisect_right(td, trade_date)
    return td[idx] if idx < len(td) else None


# ---------------------------------------------------------------------------
# Context：一次性只读批量加载所需表（按 code 索引）
# ---------------------------------------------------------------------------

class CellContext:
    """只读预加载上下文（纯数据容器，不含写操作）。"""

    def __init__(self, con: sqlite3.Connection, start: str, end: str):
        self.start = start
        self.end = end
        self.con = con
        self._daily_amount_cache: dict[tuple[str, str, str], float] = {}
        self.td = load_trading_days(con, "2010-01-01", "2027-12-31")
        self.td_set = set(self.td)
        self.reload()

    def reload(self) -> None:
        """只读重加载各表（夹具插入后调用；生产 probe 仅初始化一次）。"""
        con = self.con
        start, end = self.start, self.end
        self._daily_amount_cache.clear()

        # C-SB1/2/3: LHB 席位行（有界日期范围）
        self.lhb: dict[str, list[tuple]] = {}
        for r in con.execute(
            "SELECT code, trade_date, seat_uid, seat_type, buy_amt, net_amt, as_of "
            "FROM stock_lhb_seat_history WHERE trade_date BETWEEN ? AND ?",
            (start, end),
        ):
            self.lhb.setdefault(str(r[0]), []).append(
                (str(r[1]), r[2], str(r[3]), float(r[4] or 0.0),
                 float(r[5] or 0.0), str(r[6]))
            )

        # C-SB6: 大宗明细
        self.dzjy_detail: dict[str, list[tuple]] = {}
        for r in con.execute(
            "SELECT code, trade_date, deal_amount, buyer_dept, premium_rate "
            "FROM stock_dzjy_detail WHERE trade_date BETWEEN ? AND ?",
            (start, end),
        ):
            self.dzjy_detail.setdefault(str(r[0]), []).append(
                (str(r[1]), float(r[2] or 0.0), str(r[3] or ""), r[4])
            )

        # C-SB7: 大宗因子
        self.dzjy_factor: dict[str, list[tuple]] = {}
        for r in con.execute(
            "SELECT code, trade_date, factor_value, as_of "
            "FROM stock_dzjy_factor WHERE trade_date BETWEEN ? AND ?",
            (start, end),
        ):
            self.dzjy_factor.setdefault(str(r[0]), []).append(
                (str(r[1]), r[2], str(r[3]))
            )

        # C-SB4: 炸板/封板（按 code+trade_date 去重）
        self.zhaaban: dict[str, set[str]] = {}
        for r in con.execute(
            "SELECT DISTINCT code, trade_date FROM stock_zhaaban WHERE trade_date BETWEEN ? AND ?",
            (start, end),
        ):
            self.zhaaban.setdefault(str(r[0]), set()).add(str(r[1]))

        self.limit_up: dict[str, set[str]] = {}
        for r in con.execute(
            "SELECT DISTINCT code, trade_date FROM stock_limit_up WHERE trade_date BETWEEN ? AND ?",
            (start, end),
        ):
            self.limit_up.setdefault(str(r[0]), set()).add(str(r[1]))

        # C-SB5/C-SB8: 跌停标记（只加载 is_limit_down=1 行）
        self.limit_down_days: dict[str, set[str]] = {}
        for r in con.execute(
            "SELECT code, trade_date FROM stock_tradability "
            "WHERE trade_date BETWEEN ? AND ? AND is_limit_down=1",
            (start, end),
        ):
            self.limit_down_days.setdefault(str(r[0]), set()).add(str(r[1]))

    def daily_amount_sum(self, code: str, lo: str, hi: str) -> float:
        """C-SB2 分母：单票有界日期区间成交额之和（只读主键索引查询 + 缓存）。"""
        key = (code, lo, hi)
        if key not in self._daily_amount_cache:
            r = self.con.execute(
                "SELECT SUM(amount) FROM stock_daily "
                "WHERE code=? AND trade_date BETWEEN ? AND ? AND amount>0",
                (code, lo, hi),
            ).fetchone()
            self._daily_amount_cache[key] = float(r[0] or 0.0)
        return self._daily_amount_cache[key]


# ---------------------------------------------------------------------------
# 8 格纯函数（输入 code, d, ctx；输出 float | None）
# ---------------------------------------------------------------------------

def csb1_lhb_broker_conc_30d(code: str, d: str, ctx: CellContext) -> float | None:
    """C-SB1：券商席位买盘 top-3 集中度（30 交易日，as_of≤d）。"""
    win = set(window_days(ctx.td, d, WINDOWS["C-SB1"]))
    if not win:
        return None
    by_uid: dict[str, float] = {}
    for td, uid, stype, buy, _net, asof in ctx.lhb.get(code, ()):
        if td in win and asof <= d and uid and uid != "S0" and stype != "northbound":
            by_uid[uid] = by_uid.get(uid, 0.0) + buy
    denom = sum(by_uid.values())
    if denom <= 0:
        return None
    top3 = sum(sorted(by_uid.values(), reverse=True)[:3])
    return max(0.0, min(1.0, top3 / denom))


def csb2_lhb_northbound_net_30d(code: str, d: str, ctx: CellContext) -> float | None:
    """C-SB2：北向净买强度（30 交易日，as_of≤d）。"""
    win = set(window_days(ctx.td, d, WINDOWS["C-SB2"]))
    if not win:
        return None
    num = sum(net for td, _uid, stype, _buy, net, asof in ctx.lhb.get(code, ())
              if td in win and asof <= d and stype == "northbound")
    wlist = window_days(ctx.td, d, WINDOWS["C-SB2"])
    denom = ctx.daily_amount_sum(code, wlist[0], wlist[-1])
    if denom <= 0:
        return None
    return num / denom


def csb3_lhb_inst_persist_60d(code: str, d: str, ctx: CellContext) -> float | None:
    """C-SB3：机构净买上榜频次（60 交易日，distinct 交易日 / 60）。"""
    win = set(window_days(ctx.td, d, WINDOWS["C-SB3"]))
    if not win:
        return None
    days = {td for td, _uid, stype, _buy, net, asof in ctx.lhb.get(code, ())
            if td in win and asof <= d and stype == "institution" and net > 0}
    return max(0.0, min(1.0, len(days) / WINDOWS["C-SB3"]))


def csb4_zhaaban_fail_share_30d(code: str, d: str, ctx: CellContext) -> float | None:
    """C-SB4：触板失败率（30 交易日）；两表交集 fail-closed 返回 None。"""
    win = set(window_days(ctx.td, d, WINDOWS["C-SB4"]))
    if not win:
        return None
    zb = ctx.zhaaban.get(code, set()) & win
    lu = ctx.limit_up.get(code, set()) & win
    if zb & lu:
        # 两表按 code+trade_date 交集，交集规则 fail-closed 报告（不静默去重）
        return None
    denom = len(zb) + len(lu)
    if denom <= 0:
        return None
    return max(0.0, min(1.0, len(zb) / denom))


def csb5_limit_down_stress_30d(code: str, d: str, ctx: CellContext) -> float | None:
    """C-SB5：跌停封死频次（30 交易日，is_limit_down=1 天数 / 窗长）。"""
    win = set(window_days(ctx.td, d, WINDOWS["C-SB5"]))
    if not win:
        return None
    cnt = len(ctx.limit_down_days.get(code, set()) & win)
    return max(0.0, min(1.0, cnt / WINDOWS["C-SB5"]))


def csb6_dzjy_inst_buy_share_30d(code: str, d: str, ctx: CellContext) -> float | None:
    """C-SB6：大宗机构买方占比（30 交易日，buyer_dept 字面匹配）。"""
    win = set(window_days(ctx.td, d, WINDOWS["C-SB6"]))
    if not win:
        return None
    num = 0.0
    denom = 0.0
    for td, amount, buyer, _prem in ctx.dzjy_detail.get(code, ()):
        if td in win:
            denom += amount
            if INST_TOKEN in buyer:
                num += amount
    if denom <= 0:
        return None
    return max(0.0, min(1.0, num / denom))


def csb7_dzjy_factor_divergence_30d(code: str, d: str, ctx: CellContext) -> float | None:
    """C-SB7：大宗口径背离（30 交易日，mean(factor_value − premium_rate/100)）。

    字段尺度不符 fail-closed 报告（premium_rate 库内为小数而非百分数），
    禁静默换公式：此处严格按冻结公式计算；尺度诊断由 probe 的 scale_check 单独输出。
    """
    win = set(window_days(ctx.td, d, WINDOWS["C-SB7"]))
    if not win:
        return None
    # detail 按 (code, trade_date) 聚合 premium_rate（唯一值）
    prem_by_td: dict[str, float] = {}
    for td, _amt, _buyer, prem in ctx.dzjy_detail.get(code, ()):
        if td in win and prem is not None:
            prem_by_td[td] = float(prem)
    diffs = []
    for td, fv, asof in ctx.dzjy_factor.get(code, ()):
        if td in win and asof <= d and fv is not None and td in prem_by_td:
            diffs.append(float(fv) - prem_by_td[td] / 100.0)
    if not diffs:
        return None
    return sum(diffs) / len(diffs)


def csb8_limit_down_open_20d(code: str, d: str, ctx: CellContext) -> float | None:
    """C-SB8：跌停次日打开频次（20 交易日，t−1 跌停且 t 未跌停）。"""
    win = window_days(ctx.td, d, WINDOWS["C-SB8"])
    if not win:
        return None
    ld = ctx.limit_down_days.get(code, set())
    cnt = 0
    for t in win:
        idx = bisect_left(ctx.td, t)
        if idx <= 0:
            continue
        prev = ctx.td[idx - 1]
        if prev in ld and t not in ld:
            cnt += 1
    return max(0.0, min(1.0, cnt / WINDOWS["C-SB8"]))


CELL_FUNCS = {
    "C-SB1": csb1_lhb_broker_conc_30d,
    "C-SB2": csb2_lhb_northbound_net_30d,
    "C-SB3": csb3_lhb_inst_persist_60d,
    "C-SB4": csb4_zhaaban_fail_share_30d,
    "C-SB5": csb5_limit_down_stress_30d,
    "C-SB6": csb6_dzjy_inst_buy_share_30d,
    "C-SB7": csb7_dzjy_factor_divergence_30d,
    "C-SB8": csb8_limit_down_open_20d,
}


def compute_cell(cell_id: str, code: str, d: str, ctx: CellContext) -> float | None:
    """按格号纯函数计算 F 值；无事件返回 None（不补零）。"""
    return CELL_FUNCS[cell_id](code, d, ctx)
