"""P1-3 universe 装载专用存储层。

职责：建表 + ETL 阶段的增量落库/断点续传/查询助手。
刻意与 S1 的 storage.py 解耦：本模块只服务于 universe 装载，便于独立演进。
所有表均幂等 CREATE TABLE IF NOT EXISTS。

红线约束落地：
- R1：缺失字段（circulating_mv / adj_factor / 股本）一律留 NULL，绝不填充/插值。
- R5：circulating_mv 仅由 daily_market_cap 派生（引用 stock_daily.close 原始价），本层不触碰 adjust.py。
- C7：data_source_registry 由 ETL 主流程落实际覆盖起止。
"""
import sqlite3
import datetime
from collections import defaultdict
from pathlib import Path as _P

from src.data import load_guard

DB_PATH = _P("data/fusiontrader.db")


def get_conn(db_path=DB_PATH):
    db_path = _P(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), timeout=30)
    conn.row_factory = sqlite3.Row
    return conn


def ensure_universe_tables(db_path=DB_PATH):
    """创建 universe 装载所需全部新表（幂等）。在 init_schema 末尾调用。"""
    conn = get_conn(db_path)
    cur = conn.cursor()
    cur.executescript("""
    CREATE TABLE IF NOT EXISTS trade_calendar (
        trade_date TEXT PRIMARY KEY,
        is_open INTEGER NOT NULL DEFAULT 1
    );
    CREATE TABLE IF NOT EXISTS stock_meta (
        code TEXT PRIMARY KEY,
        name TEXT,
        exchange TEXT,
        ipo_date TEXT,
        out_date TEXT,
        status TEXT,
        is_st INTEGER NOT NULL DEFAULT 0,
        listing_days INTEGER,
        source_tag TEXT,
        st_snapshot_note TEXT
    );
    CREATE TABLE IF NOT EXISTS share_capital (
        code TEXT NOT NULL,
        change_date TEXT NOT NULL,
        total_shares REAL,
        circulating_shares REAL,
        change_reason TEXT,
        source_tag TEXT,
        PRIMARY KEY (code, change_date)
    );
    CREATE TABLE IF NOT EXISTS daily_market_cap (
        code TEXT NOT NULL,
        trade_date TEXT NOT NULL,
        circulating_mv REAL,
        source_tag TEXT,
        PRIMARY KEY (code, trade_date)
    );
    CREATE TABLE IF NOT EXISTS universe_snapshot (
        rebalance_date TEXT NOT NULL,
        code TEXT NOT NULL,
        included INTEGER NOT NULL DEFAULT 0,
        exclude_reason TEXT,
        circulating_mv_at_screen REAL,
        rule_version TEXT,
        n_cross_section INTEGER,
        PRIMARY KEY (rebalance_date, code)
    );
    CREATE TABLE IF NOT EXISTS etl_state (
        task TEXT PRIMARY KEY,
        last_code TEXT,
        updated_at TEXT,
        note TEXT
    );
    CREATE TABLE IF NOT EXISTS stock_st_history (
        code TEXT NOT NULL,
        trade_date TEXT NOT NULL,
        is_st INTEGER NOT NULL,
        source_tag TEXT,
        PRIMARY KEY (code, trade_date)
    );
    """)
    conn.commit()
    conn.close()


# ---------------- etl_state 断点续传 ----------------
def get_etl_progress(task, db_path=DB_PATH):
    conn = get_conn(db_path)
    row = conn.execute("SELECT last_code FROM etl_state WHERE task=?", (task,)).fetchone()
    conn.close()
    return row["last_code"] if row else None


def set_etl_progress(task, last_code, note="", db_path=DB_PATH):
    conn = get_conn(db_path)
    conn.execute(
        "INSERT INTO etl_state (task, last_code, updated_at, note) VALUES (?,?,?,?) "
        "ON CONFLICT(task) DO UPDATE SET last_code=excluded.last_code, "
        "updated_at=excluded.updated_at, note=excluded.note",
        (task, last_code, datetime.datetime.now().isoformat(), note),
    )
    conn.commit()
    conn.close()


# ---------------- trade_calendar ----------------
def insert_trade_calendar(dates, db_path=DB_PATH):
    conn = get_conn(db_path)
    rows = [(d.isoformat() if hasattr(d, "isoformat") else str(d), 1) for d in dates]
    conn.executemany(
        "INSERT OR IGNORE INTO trade_calendar (trade_date, is_open) VALUES (?,?)", rows
    )
    conn.commit()
    conn.close()


def trading_days_between(start, end, db_path=DB_PATH):
    conn = get_conn(db_path)
    n = conn.execute(
        "SELECT COUNT(*) FROM trade_calendar WHERE is_open=1 AND trade_date>=? AND trade_date<=?",
        (start, end),
    ).fetchone()[0]
    conn.close()
    return n


def all_trading_days(db_path=DB_PATH):
    """返回全部交易日（升序），供批量 O(log n) 计算 listing_days。"""
    conn = get_conn(db_path)
    rows = [r[0] for r in conn.execute(
        "SELECT trade_date FROM trade_calendar WHERE is_open=1 ORDER BY trade_date")]
    conn.close()
    return rows


def month_end_trading_days(start, end, db_path=DB_PATH):
    """返回 [start,end] 内每个月的最后交易日（按 trade_calendar 实际交易日）。"""
    conn = get_conn(db_path)
    rows = conn.execute(
        "SELECT trade_date FROM trade_calendar WHERE is_open=1 AND trade_date>=? AND trade_date<=? "
        "ORDER BY trade_date", (start, end)
    ).fetchall()
    conn.close()
    dates = [r["trade_date"] for r in rows]
    if not dates:
        return []
    months = {}
    for d in dates:
        m = d[:7]
        if m not in months or d > months[m]:
            months[m] = d
    return sorted(months.values())


# ---------------- stock_meta ----------------
def upsert_stock_meta(rows, db_path=DB_PATH):
    conn = get_conn(db_path)
    conn.executemany(
        """INSERT INTO stock_meta (code,name,exchange,ipo_date,out_date,status,is_st,listing_days,source_tag,st_snapshot_note)
           VALUES (?,?,?,?,?,?,?,?,?,?)
           ON CONFLICT(code) DO UPDATE SET name=excluded.name, exchange=excluded.exchange,
             ipo_date=excluded.ipo_date, out_date=excluded.out_date, status=excluded.status,
             is_st=excluded.is_st, listing_days=excluded.listing_days, source_tag=excluded.source_tag,
             st_snapshot_note=excluded.st_snapshot_note""",
        rows,
    )
    conn.commit()
    conn.close()


def all_stock_meta(db_path=DB_PATH):
    conn = get_conn(db_path)
    rows = conn.execute("SELECT * FROM stock_meta").fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ---------------- share_capital ----------------
def upsert_share_capital(rows, db_path=DB_PATH):
    conn = get_conn(db_path)
    conn.executemany(
        """INSERT INTO share_capital (code,change_date,total_shares,circulating_shares,change_reason,source_tag)
           VALUES (?,?,?,?,?,?)
           ON CONFLICT(code,change_date) DO UPDATE SET total_shares=excluded.total_shares,
             circulating_shares=excluded.circulating_shares, change_reason=excluded.change_reason,
             source_tag=excluded.source_tag""",
        rows,
    )
    conn.commit()
    conn.close()


def share_capital_asof(code, trade_date, db_path=DB_PATH):
    """取该 code 在 trade_date 当日（含）之前最近一次变动的流通股本（股）。无则返回 None。"""
    conn = get_conn(db_path)
    row = conn.execute(
        "SELECT circulating_shares FROM share_capital WHERE code=? AND change_date<=? "
        "ORDER BY change_date DESC LIMIT 1", (code, trade_date)
    ).fetchone()
    conn.close()
    return row["circulating_shares"] if row else None


# ---------------- stock_daily（OHLCV 仅插，保 adj_factor） ----------------
def upsert_daily_ohlcv(rows, db_path=DB_PATH):
    """rows: (code,trade_date,open,high,low,close,volume,amount,vendor,source,filled,filled_span,adj_factor)
    adj_factor 为 None 时保留既有值（COALESCE），避免重跑覆盖 S1 已算的因子。"""
    conn = get_conn(db_path)
    cur = conn.cursor()
    for r in rows:
        code, trade_date = r[0], r[1]
        vendor = r[8]
        existing = cur.execute(
            "SELECT vendor FROM stock_daily WHERE code=? AND trade_date=?", (code, trade_date)
        ).fetchone()
        if existing and existing["vendor"] != vendor:
            from .quality import record_dirty
            record_dirty(code, "vendor", "VENDOR_CHANGE_REJECTED",
                         f"existing={existing['vendor']} new={vendor} date={trade_date}", db_path)
            raise ValueError(f"vendor change rejected for {code} {trade_date}")
        cur.execute(
            """INSERT INTO stock_daily
               (code,trade_date,open,high,low,close,volume,amount,vendor,source,filled,filled_span,adj_factor)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)
               ON CONFLICT(code,trade_date) DO UPDATE SET
                 open=excluded.open, high=excluded.high, low=excluded.low, close=excluded.close,
                 volume=excluded.volume, amount=excluded.amount, source=excluded.source,
                 filled=excluded.filled, filled_span=excluded.filled_span,
                 adj_factor=COALESCE(excluded.adj_factor, stock_daily.adj_factor)""",
            r,
        )
    conn.commit()
    conn.close()


def set_adj_factor(code, trade_date, adj_factor, db_path=DB_PATH):
    conn = get_conn(db_path)
    conn.execute(
        "UPDATE stock_daily SET adj_factor=? WHERE code=? AND trade_date=?",
        (adj_factor, code, trade_date),
    )
    conn.commit()
    conn.close()


# ---------------- stock_st_history（ST 按日历史，供快照 as-of 判定，避免前视） ----------------
def upsert_st_history(rows, db_path=DB_PATH):
    """rows: (code, trade_date, is_st, source_tag)。"""
    conn = get_conn(db_path)
    conn.executemany(
        "INSERT INTO stock_st_history (code,trade_date,is_st,source_tag) VALUES (?,?,?,?) "
        "ON CONFLICT(code,trade_date) DO UPDATE SET is_st=excluded.is_st, "
        "source_tag=excluded.source_tag",
        rows,
    )
    conn.commit()
    conn.close()


def st_asof(code, trade_date, db_path=DB_PATH):
    """取该 code 在 trade_date 当日（含）之前最近一次的 ST 状态；无则 None。"""
    conn = get_conn(db_path)
    row = conn.execute(
        "SELECT is_st FROM stock_st_history WHERE code=? AND trade_date<=? "
        "ORDER BY trade_date DESC LIMIT 1", (code, trade_date),
    ).fetchone()
    conn.close()
    return row["is_st"] if row else None


def all_st_history(db_path=DB_PATH):
    """返回 {code: {trade_date: is_st}}，供快照阶段内存 as-of 查询。"""
    conn = get_conn(db_path)
    out = defaultdict(dict)
    for code, td, is_st in conn.execute(
        "SELECT code, trade_date, is_st FROM stock_st_history ORDER BY code, trade_date"
    ).fetchall():
        out[code][td] = is_st
    conn.close()
    return out


# ---------------- daily_market_cap ----------------
def upsert_market_cap(rows, db_path=DB_PATH):
    conn = get_conn(db_path)
    conn.executemany(
        "INSERT INTO daily_market_cap (code,trade_date,circulating_mv,source_tag) VALUES (?,?,?,?) "
        "ON CONFLICT(code,trade_date) DO UPDATE SET circulating_mv=excluded.circulating_mv, "
        "source_tag=excluded.source_tag",
        rows,
    )
    conn.commit()
    conn.close()


# ---------------- universe_snapshot ----------------
def upsert_universe_snapshot(rows, db_path=DB_PATH):
    conn = get_conn(db_path)
    conn.executemany(
        """INSERT INTO universe_snapshot
           (rebalance_date,code,included,exclude_reason,circulating_mv_at_screen,rule_version,n_cross_section)
           VALUES (?,?,?,?,?,?,?)
           ON CONFLICT(rebalance_date,code) DO UPDATE SET included=excluded.included,
             exclude_reason=excluded.exclude_reason, circulating_mv_at_screen=excluded.circulating_mv_at_screen,
             rule_version=excluded.rule_version, n_cross_section=excluded.n_cross_section""",
        rows,
    )
    conn.commit()
    conn.close()


# ---------------- 读取接口（B-2 三方接入统一入口） ----------------
def get_rebalance_dates(db_path=DB_PATH):
    conn = get_conn(db_path)
    rows = conn.execute("SELECT DISTINCT rebalance_date FROM universe_snapshot ORDER BY rebalance_date").fetchall()
    conn.close()
    return [r["rebalance_date"] for r in rows]


def load_universe(rebalance_date, db_path=DB_PATH):
    """返回该期 included=1 的 code 列表（与快照表实际日期对齐：rebalance_date 精确匹配）。

    DS-DE-041：加载前必经统一守门（`lite_read` 档：表/列/行数结构校验）。
    不齐备直接抛 `ReferenceDataMissing`，不返回空列表、不降级。
    """
    load_guard.require_cached(db_path=db_path, profile="lite_read")
    conn = get_conn(db_path)
    rows = conn.execute(
        "SELECT code FROM universe_snapshot WHERE rebalance_date=? AND included=1 ORDER BY code",
        (rebalance_date,),
    ).fetchall()
    conn.close()
    return [r["code"] for r in rows]


def get_universe_codes(rebalance_date, db_path=DB_PATH):
    return load_universe(rebalance_date, db_path=db_path)
