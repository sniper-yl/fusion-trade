"""SL-2 PIT 池与可交易性接线（SL-AR-042 六：PIT 候选池；SL-DEV-069 B1 重写）。

规则（R11 / SL-QA-167 B1）：
- **双表取交**：`universe_snapshot_pit(included=1)` ∩ `universe_tradable_pit(tradable=1)`
  —— 候选池唯一权威是 PIT 两表，不得回退到非 PIT `universe_snapshot`；
- 日频可交易性 `stock_tradability`：停牌 / 零成交（`suspend_basis='zero_volume'`）/
  涨停不可买 / 跌停不可卖，逐类剔除并在 stats 留痕（A5 口径）；
- ST 段 `stock_st_history` 照实叠加（`universe_snapshot_pit` 已标 `exclude_reason='st'`
  的票本就不在候选内，此处为独立兜底，防上游 snapshot 口径漂移）；
- 默认排除北交所（`bj.` 前缀或代码 `83/87/92` 开头）；
- **sz.000078 caveat 代码级保留**（SL-DE-152）：该票来源与价格行为差异不因入池/剔除而消失，
  出现在候选内即在 `stats["caveats"]` 留痕，下游不得静默用主源价格覆盖；
- 行业取数只准走 `src/data/pit_snapshot.py::select_stock_industry`（step-function 时点选择），
  禁 `stock_industry` 全表无时点过滤。

本模块只读：仅 SELECT，连接用 `mode=ro`（调用方传入的连接沿用其只读属性）。
"""
from __future__ import annotations

import sqlite3
from typing import Iterable

import pandas as pd

NORTH_PREFIXES = ("83", "87", "92")
NORTH_EXCHANGES = ("bj",)
PIT_RULE_VERSION = "research_universe_v1_pit"

# sz.000078：ST 来源与价格行为差异 caveat（SL-DE-152）。代码级常量，docstring 不替代代码留痕。
CAVEAT_CODES: dict[str, str] = {
    "sz.000078": (
        "来源与价格行为差异 caveat 原样保留（SL-DE-152）："
        "PIT 池不得以主源价格覆盖该票价格行，入池/剔除均需留痕"
    ),
}


def _connect_ro(db_path: str) -> sqlite3.Connection:
    """只读连接（禁止 `immutable=1` 与写库并发时的陈旧读，这里沿用项目惯例 ro）。"""
    return sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)


def _is_north(code: str, exchange: str | None = None) -> bool:
    """北交所判定：交易场所 `bj` 或代码前缀 `83/87/92`（两表口径并集，取严）。"""
    if exchange is not None and str(exchange).strip().lower() in NORTH_EXCHANGES:
        return True
    return str(code)[:2] in NORTH_PREFIXES


def _rows(con: sqlite3.Connection, sql: str, params: tuple = ()) -> list:
    """只读执行；仅「表不存在」（单测内存库裁剪）静默为空，其余错误照抛（fail-closed）。"""
    try:
        return list(con.execute(sql, params).fetchall())
    except sqlite3.OperationalError as e:
        if "no such table" in str(e):
            return []
        raise


def snapshot_included(con: sqlite3.Connection, reb: str) -> dict[str, str | None]:
    """`universe_snapshot_pit(included=1)` → {code: exclude_reason}（PIT 候选第一表）。"""
    rows = _rows(
        con,
        "SELECT code, exclude_reason FROM universe_snapshot_pit "
        "WHERE rebalance_date=? AND included=1 ORDER BY code",
        (reb,),
    )
    return {str(c): r for c, r in rows}


def tradable_pit(con: sqlite3.Connection, reb: str) -> dict[str, str]:
    """`universe_tradable_pit(tradable=1)` → {code: exchange}（PIT 候选第二表）。"""
    rows = _rows(
        con,
        "SELECT code, exchange FROM universe_tradable_pit "
        "WHERE rebalance_date=? AND tradable=1 ORDER BY code",
        (reb,),
    )
    return {str(c): (r or "") for c, r in rows}


def st_segments(con: sqlite3.Connection, reb: str) -> set[str]:
    """`stock_st_history` 在 reb 当日 `is_st=1` 的票（独立兜底）。

    该表为**日频行**（PK `(code, trade_date)`），不是 ST 段区间表；按日取截面。
    """
    rows = _rows(
        con,
        "SELECT DISTINCT code FROM stock_st_history "
        "WHERE trade_date=? AND is_st=1",
        (reb,),
    )
    return {str(r[0]) for r in rows}


def daily_tradability(con: sqlite3.Connection, reb: str) -> pd.DataFrame:
    """`stock_tradability` 当日截面（停牌/零成交/涨跌停方向），PK `(code, trade_date)`。"""
    rows = _rows(
        con,
        "SELECT code, is_suspended, suspend_basis, tradable_buy, tradable_sell "
        "FROM stock_tradability WHERE trade_date=?",
        (reb,),
    )
    return pd.DataFrame(
        rows,
        columns=["code", "is_suspended", "suspend_basis", "tradable_buy", "tradable_sell"],
    )


def caveats_for(codes: Iterable[str]) -> list[dict[str, str]]:
    """候选内命中 caveat 常量表的票（代码级留痕，docstring 不替代）。"""
    out = []
    for c in codes:
        reason = CAVEAT_CODES.get(str(c))
        if reason:
            out.append({"code": str(c), "caveat": reason})
    return out


def pit_universe(
    reb: str,
    db_path: str | None = None,
    *,
    codes: Iterable[str] | None = None,
    exclude_north: bool = True,
    conn: sqlite3.Connection | None = None,
) -> tuple[list[str], dict]:
    """PIT 可交易池：**双表取交** + 日频可交易性 + ST + 北交所排除。

    Args:
        reb: 调仓日（PIT 语义：只用 `<= reb` 的截面，本函数按 `rebalance_date == reb` 取）。
        db_path: `conn` 未给时的只读库路径。
        codes: 为 None 时以 `universe_snapshot_pit(included=1)` 全量为候选；给了则先按此
            交集（用于「锁定池 → 当日可交易」场景）。
        exclude_north: 默认 True，排除北交所。
        conn: 调用方已有的只读连接（避免重复开库）。

    Returns:
        `(kept_codes, stats)`；`stats` 键：
        `reb, total, snapshot_included, not_in_snapshot, not_tradable_at_t, north,
         st, zero_volume, suspended, limit_buy, limit_sell, no_tradability,
         kept, source, caveats`
    """
    if db_path is None and conn is None:
        raise ValueError("pit_universe 需要 db_path 或 conn")
    own = conn is None
    con = conn if conn is not None else _connect_ro(str(db_path))
    try:
        # ── ① PIT 第一表：snapshot_pit(included=1) ─────────────────────────────
        snap = snapshot_included(con, reb)
        # ── ② PIT 第二表：tradable_pit(tradable=1) ─────────────────────────────
        trad = tradable_pit(con, reb)
        # ── ③ ST 段（独立兜底） ────────────────────────────────────────────────
        st = st_segments(con, reb)
        # ── ④ 日频可交易性 ─────────────────────────────────────────────────────
        df = daily_tradability(con, reb)
        daily = {}
        for r in df.itertuples(index=False):
            daily[str(r.code)] = r
    finally:
        if own and con is not None:
            con.close()

    if codes is None:
        cand = list(snap.keys())
        total = len(cand)
    else:
        cand = [str(c) for c in codes]
        total = len(cand)

    stats = {
        "reb": reb,
        "total": total,
        "snapshot_included": len(snap),
        "not_in_snapshot": 0,
        "not_tradable_at_t": 0,
        "north": 0,
        "st": 0,
        "zero_volume": 0,
        "suspended": 0,
        "limit_buy": 0,
        "limit_sell": 0,
        "no_tradability": 0,
        "kept": 0,
        "source": "universe_snapshot_pit∩universe_tradable_pit",
        "caveats": [],
    }
    caveat_seed: list[str] = []

    kept: list[str] = []
    for c in cand:
        # ① 双表取交：两表同时命中才可能是候选
        if c not in snap:
            stats["not_in_snapshot"] += 1
            continue
        if c not in trad:
            stats["not_tradable_at_t"] += 1
            continue
        # ② 北交所（先记 caveat 再剔，caveat 不因剔除消失）
        if exclude_north and _is_north(c, trad.get(c)):
            stats["north"] += 1
            caveat_seed.append(c)
            continue
        # ③ ST 段
        if c in st:
            stats["st"] += 1
            caveat_seed.append(c)
            continue
        # ④ 日频可交易性
        row = daily.get(c)
        if row is None:
            stats["no_tradability"] += 1
            continue
        if str(row.suspend_basis) == "zero_volume":
            stats["zero_volume"] += 1
            caveat_seed.append(c)
            continue
        if int(row.is_suspended or 0) == 1:
            stats["suspended"] += 1
            caveat_seed.append(c)
            continue
        if int(row.tradable_buy if row.tradable_buy is not None else 0) == 0:
            stats["limit_buy"] += 1
            caveat_seed.append(c)
            continue
        if int(row.tradable_sell if row.tradable_sell is not None else 0) == 0:
            stats["limit_sell"] += 1
            caveat_seed.append(c)
            continue
        kept.append(c)
        caveat_seed.append(c)

    stats["kept"] = len(kept)
    stats["caveats"] = caveats_for(caveat_seed)
    return kept, stats


def industry_asof(
    con: sqlite3.Connection, codes: Iterable[str], as_of: str
) -> tuple[pd.Series, dict]:
    """行业 PIT as-of：逐票走 `pit_snapshot.select_stock_industry`（step-function）。

    禁 `stock_industry` 全表无时点过滤；无 `<= as_of` 快照的票置 NaN（缺失照实，
    下游 `preprocess` fail-closed 标缺失），不得取未来快照、不得前向填充。

    Returns:
        `(Series[code→industry], stats)`；stats 键：
        `as_of, total, available, missing, multi_rows, snapshot_dates`
    """
    from src.data import pit_snapshot

    idx: list[str] = []
    vals: list[str] = []
    missing = 0
    multi = 0
    dates: dict[str, int] = {}
    for c in codes:
        c = str(c)
        r = pit_snapshot.select_stock_industry(con, c, as_of)
        idx.append(c)
        if r.get("available") and r.get("industry"):
            vals.append(str(r["industry"]["sw_l1"]))
            d = str(r.get("snapshot_date"))
            dates[d] = dates.get(d, 0) + 1
            if int(r.get("multi_rows") or 0) > 1:
                multi += 1
        else:
            vals.append(None)  # type: ignore[arg-type]
            missing += 1
    s = pd.Series(vals, index=idx, name="industry", dtype=object)
    stats = {
        "as_of": str(as_of),
        "total": len(idx),
        "available": len(idx) - missing,
        "missing": missing,
        "multi_rows": multi,
        "snapshot_dates": dict(sorted(dates.items())),
    }
    return s, stats
