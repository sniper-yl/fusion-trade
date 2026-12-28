#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SL-DE-149 · 停牌/涨跌停可交易性推导表（G2 · DATA-2）

用途：每日每股给出 is_suspended / is_limit_up / is_limit_down / tradable_buy / tradable_sell，
供回测/检验的成交假设引用（涨跌停不可买、停牌不可卖）。

推导口径（本脚本写死，交付件同步）：
  交易日历     data/fusiontrader.db trade_calendar（is_open=1）
  未上市/已退市 stock_meta.ipo_date / out_date（北交所 bj.* 无 stock_meta 行，按首末日推上市）
  停牌         交易日历开市日 − 日线行：
               A 零成交行（volume=0，价=平）：已知停牌，可核对昨收
               B 缺行（日历开市但当日无行）：缺失，按「数据缺失」与「停牌」不可区分，
                 保守取 is_suspended=1 且 suspend_basis='missing_row'
  昨收         stock_daily 该股上一可用交易日 close（不做前向填充、不插值）
  涨跌停价     round_half_up(prev_close × (1 ± limit_pct), 2)；限幅取
               abs(close/prev_close − 1) ≤ limit_pct + 1e-6（1 个价格最小变动容差）
  限幅比例     主板(sh.60*/sz.00*) 10%；创业板 sz.30*/科创板 sh.68* 20%；北交所 bj.* 30%；
               ST 5%（取自 baostock query_history_k_data_plus(...,"isST")，2024-11-04 起库内有存量，
               更早的 ST 日标 st_known=0 → 限幅不可靠）
  新股首日     限幅放宽（主板 44%、双创无限制、北交所不设限）；
               因无法可靠区分「注册制后新股无涨跌停」与「核准制首日 44%」，推导表对上市首日
               标 first_day=1 + spec_note，不参与限幅判据（限幅列仍按常规计算作参考）。

数据来源（本机无 tdx 下载端，见 AGENTS.md 数据供给侧事实）：
  推导全部基于本地库，0 网络请求；
  对拍：baostock query_history_k_data_plus 的 tradestatus（单线程、请求间隔 ≥1s）。
  本机 baostock 只覆盖 2010-01-01 之后（更早无返回），对拍窗口须落在其后。

写库（--write）：只写白名单一表 stock_tradability，禁改 stock_daily / trade_calendar；
  须先跑 scripts/db_snapshot.py 并传 --snapshot-db；连接 busy_timeout=30000ms；
  'database is locked' 有界重试 3 次（2s/4s/8s）后停报阻断。
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import logging
import os
import sqlite3
import sys
import time
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = str(ROOT / "data" / "fusiontrader.db")
TABLE = "stock_tradability"
TABLES = (TABLE,)
BUSY_TIMEOUT_MS = 30000
SPEC_VERSION = "tradability_v1.1"

DDL_STMTS = (
    f"""CREATE TABLE IF NOT EXISTS {TABLE} (
        code TEXT NOT NULL,
        trade_date TEXT NOT NULL,
        is_suspended INTEGER NOT NULL,
        suspend_basis TEXT NOT NULL,
        prev_close REAL,
        limit_pct REAL,
        limit_up_price REAL,
        limit_down_price REAL,
        is_limit_up INTEGER,
        is_limit_down INTEGER,
        tradable_buy INTEGER NOT NULL,
        tradable_sell INTEGER NOT NULL,
        first_day INTEGER NOT NULL DEFAULT 0,
        st_known INTEGER NOT NULL DEFAULT 0,
        spec_version TEXT NOT NULL DEFAULT '{SPEC_VERSION}',
        source_tag TEXT NOT NULL DEFAULT 'derived_local',
        PRIMARY KEY (code, trade_date)
    )""",
    f"CREATE INDEX IF NOT EXISTS idx_{TABLE}_date ON {TABLE}(trade_date)",
    f"CREATE INDEX IF NOT EXISTS idx_{TABLE}_buysell ON {TABLE}(trade_date, tradable_buy, tradable_sell)",
)

INSERT_SQL = f"""INSERT OR REPLACE INTO {TABLE} (
    code, trade_date, is_suspended, suspend_basis, prev_close, limit_pct,
    limit_up_price, limit_down_price, is_limit_up, is_limit_down,
    tradable_buy, tradable_sell, first_day, st_known, spec_version, source_tag)
    VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)"""


def log_setup(name: str) -> logging.Logger:
    d = ROOT / "scripts" / "logs"
    d.mkdir(parents=True, exist_ok=True)
    lg = logging.getLogger(name)
    lg.setLevel(logging.INFO)
    if not lg.handlers:
        h = logging.FileHandler(d / f"{name}_{date.today().isoformat()}.log", encoding="utf-8")
        h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        lg.addHandler(h)
        s = logging.StreamHandler()
        s.setFormatter(logging.Formatter("%(message)s"))
        lg.addHandler(s)
    return lg


def sql_whitelist_scan() -> list[str]:
    """自扫描本文件真实的 execute/executemany 写语句，断言只触碰白名单一表。"""
    srcs = ast.walk(ast.parse(Path(__file__).read_text(encoding="utf-8")))
    writes = []
    for node in srcs:
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) \
                and node.func.attr in ("execute", "executemany") and node.args:
            a = node.args[0]
            s = None
            if isinstance(a, ast.Constant) and isinstance(a.value, str):
                s = a.value
            elif isinstance(a, ast.Name) and a.id == "INSERT_SQL":
                s = INSERT_SQL
            elif isinstance(a, ast.Name) and a.id == "DDL_STMTS":
                continue  # DDL 单独在 write_table 内逐条白名单断言
            if s and any(k in s.strip().upper() for k in ("INSERT", "UPDATE", "DELETE", "REPLACE")):
                writes.append(s.split("(")[0].strip())
    bad = [w for w in writes if not (w.upper().startswith("INSERT OR REPLACE INTO") and TABLE in w)]
    if bad:
        raise SystemExit(f"[whitelist] 非白名单写语句: {bad}")
    return writes


# ---------------------------------------------------------------- 口径规则

def board_of(code: str) -> str:
    if code.startswith("bj."):
        return "bse"
    body = code[3:]
    if body.startswith("30"):
        return "chinext"
    if body.startswith("68"):
        return "star"
    if body.startswith("60") or body.startswith("00"):
        return "main"
    return "other"


BASE_PCT = {"main": "0.10", "chinext": "0.20", "star": "0.20", "bse": "0.30"}


def limit_pct_of(code: str, is_st: int) -> Decimal:
    b = board_of(code)
    if is_st:
        return Decimal("0.05")
    return Decimal(BASE_PCT.get(b, "0.10"))


def q2(x: Decimal) -> float:
    return float(x.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def limit_prices(prev_close: float, pct: Decimal) -> tuple[float, float]:
    pc = Decimal(str(prev_close))
    return q2(pc * (1 + pct)), q2(pc * (1 - pct))


# ---------------------------------------------------------------- 数据装载

def load_calendar(con: sqlite3.Connection) -> list[str]:
    rows = con.execute("SELECT trade_date FROM trade_calendar WHERE is_open=1 ORDER BY trade_date").fetchall()
    return [r[0] for r in rows]


def load_meta(con: sqlite3.Connection) -> dict[str, tuple[str | None, str | None]]:
    rows = con.execute("SELECT code, ipo_date, out_date FROM stock_meta").fetchall()
    return {c: (ipo, out) for c, ipo, out in rows}


def load_st(con: sqlite3.Connection) -> dict[str, dict[str, int]]:
    """code -> {trade_date: is_st}；stock_st_history 只覆盖 2024-11-04 起。"""
    out: dict[str, dict[str, int]] = {}
    for c, d, v in con.execute("SELECT code, trade_date, is_st FROM stock_st_history"):
        out.setdefault(c, {})[d] = int(v)
    return out


def iter_codes(con: sqlite3.Connection, codes: list[str] | None = None):
    """按 code 顺序产出待处理股票（断点续跑只处理给定 codes）。

    先 fetchall 再产出：SELECT 游标若跨 yield 持有，会把读事务钉住整轮，
    WAL 无法 checkpoint（首轮 24.5G / 二轮 4.3G 的根因）。"""
    if codes:
        yield from codes
        return
    all_codes = [r[0] for r in con.execute(
        "SELECT DISTINCT code FROM stock_daily ORDER BY code").fetchall()]
    yield from all_codes


# ---------------------------------------------------------------- 推导

def derive(con: sqlite3.Connection, lg: logging.Logger, dry_run: bool = True,
           codes: list[str] | None = None) -> dict:
    cal = load_calendar(con)
    cal_set = set(cal)
    # 暂停股整段只在库里出现一次时，本股首行没有「本股上一行」；用全库该日之前最近一条日线补核昨收
    last_close_in_db = dict(con.execute(
        "SELECT d.code, (SELECT close FROM stock_daily p WHERE p.code=d.code AND p.trade_date<d.trade_date "
        "ORDER BY p.trade_date DESC LIMIT 1) FROM stock_daily d WHERE d.volume=0").fetchall())
    meta = load_meta(con)
    st_map = load_st(con)
    stats = dict(codes=0, rows=0, emitted=0, suspended_missing_row=0, suspended_zero_vol=0,
                 not_listed=0, delisted=0, limit_up=0, limit_down=0,
                 st_known_rows=0, st_prior_known_rows=0, unknown_pct_rows=0,
                 stale_close_confirmed_first=0,
                 first_day=0, board_mismatch=0, stale_close_confirmed=0, stale_close_violated=0)

    def gen():
        # 逐股短事务读取：每只股票 fetchall 后游标即耗尽，读事务结束，
        # 写连接可在批次间 checkpoint，避免长读事务把 -wal 撑大（首轮 24.5G 的根因）。
        for code in iter_codes(con, codes):
            rows = con.execute(
                "SELECT trade_date, close, volume FROM stock_daily WHERE code=? ORDER BY trade_date",
                (code,)).fetchall()
            if not rows:
                continue
            stats["codes"] += 1
            ipo, out = meta.get(code, (None, None))
            first_seen, last_seen = rows[0][0], rows[-1][0]
            start = first_seen
            if ipo and ipo > start:
                start = ipo
            end = out if out else last_seen
            end = min(end, last_seen) if end else last_seen
            seen_dates: set[str] = set()
            prev_close = None
            for d, close, vol in rows:
                seen_dates.add(d)
                stats["rows"] += 1
                if d < start:
                    stats["not_listed"] += 1
                    prev_close = close
                    continue
                if d > end:
                    stats["delisted"] += 1
                    prev_close = close
                    continue
                first_day = 1 if (d == ipo) else 0
                if first_day:
                    stats["first_day"] += 1
                st_d = st_map.get(code, {})
                is_st = st_d.get(d)
                st_known = 1 if is_st is not None else 0
                if st_known:
                    stats["st_known_rows"] += 1
                    if d < "2024-11-04":
                        stats["st_prior_known_rows"] += 1
                pct = limit_pct_of(code, is_st or 0) if not first_day else None
                if vol is not None and vol <= 0:
                    stats["suspended_zero_vol"] += 1
                    # 首行无昨收：与库里同日「上一可用行」比不到，由 --zero-vol-audit 补核
                    if prev_close is not None:
                        if abs(close - prev_close) < 1e-9:
                            stats["stale_close_confirmed"] += 1
                        else:
                            stats["stale_close_violated"] += 1
                    elif last_close_in_db.get(code) is not None and abs(close - last_close_in_db[code]) < 1e-9:
                        stats["stale_close_confirmed_first"] += 1
                    # 零成交也给达价标记：区分「封板零量」与「停牌零量」
                    if prev_close is not None and pct is not None:
                        up, dn = limit_prices(prev_close, pct)
                        c = Decimal(str(close))
                        is_up = 1 if c >= Decimal(str(up)) - Decimal("1e-9") else 0
                        is_dn = 1 if c <= Decimal(str(dn)) + Decimal("1e-9") else 0
                    else:
                        up = dn = None
                        is_up = is_dn = None
                    yield _susp_row(code, d, "zero_volume", prev_close, is_st, st_known,
                                    first_day, pct, is_up, is_dn)
                    prev_close = close
                    continue
                if prev_close is None:
                    # 上市首日或数据起点：无昨收
                    yield _tail(code, d, 0, "listed", None, None, None, None, None, None, 1, 1,
                                first_day, st_known)
                    prev_close = close
                    continue
                if pct is None:  # 首日：仅给参考价，不作限幅判据
                    stats["unknown_pct_rows"] += 1
                    up, dn = limit_prices(prev_close, limit_pct_of(code, 0))
                    yield _tail(code, d, 0, "trading", prev_close, None, up, dn, None, None, 1, 1,
                                first_day, st_known)
                else:
                    up, dn = limit_prices(prev_close, pct)
                    # 价格公式法（派单 §三 规则 2 / §五 红线）：涨跌停价 = round_half_up(prev_close×(1±pct), 2)，
                    # close 达价即停；容差 1e-9 吸收浮点（库内 close 为 2 位小数）。ratio 法在边界价会漏判
                    # （如 10.01→11.01 涨幅 9.99% < 10% 但已达涨停价），故弃用。
                    c = Decimal(str(close))
                    is_up = 1 if c >= Decimal(str(up)) - Decimal("1e-9") else 0
                    is_dn = 1 if c <= Decimal(str(dn)) + Decimal("1e-9") else 0
                    if board_of(code) == "other":
                        stats["board_mismatch"] += 1
                    stats["limit_up"] += is_up
                    stats["limit_down"] += is_dn
                    yield _tail(code, d, 0, "trading", prev_close, float(pct), up, dn, is_up, is_dn,
                                1 - is_up, 1 - is_dn, first_day, st_known)
                prev_close = close
            # 缺行：数据覆盖窗口 [first_seen, last_seen] 内按停牌推导；窗口外不写行（上市前/退市后不计停牌）
            for cd in cal:
                if start <= cd <= end and cd not in seen_dates:
                    stats["suspended_missing_row"] += 1
                    yield _susp_row(code, cd, "missing_row", None)

    if dry_run:
        n = 0
        for row in gen():
            assert len(row) == 16, f"行宽 {len(row)}≠16: {row[:4]}"
            n += 1
        stats["emitted"] = n
        return stats
    return {"gen": gen(), "stats": stats}


def _susp_row(code, d, basis, prev_close, is_st=None, st_known=None, first_day=0, pct=None,
              is_up=None, is_dn=None):
    # 停牌/零成交：不可买不可卖；零成交保留达价标记（区分封板零量与停牌零量），缺行时涨跌停列置 NULL
    if st_known is None:
        # 只靠缺行推导时 ST / 首日未知
        res = (code, d, 1, basis, prev_close, None, None, None, None, None, 0, 0, 0, 0)
    else:
        up = dn = None
        if prev_close is not None and pct is not None:
            up, dn = limit_prices(prev_close, pct)
        res = (code, d, 1, basis, prev_close, float(pct) if pct is not None else None,
               up, dn, is_up, is_dn, 0, 0, first_day, st_known)
    return _tail(*res)


def _tail(*head) -> tuple:
    """14 个业务列 + 版本/来源两列 = 16 列（INSERT_SQL 占位符数）。"""
    assert len(head) == 14, len(head)
    return tuple(head) + (SPEC_VERSION, "derived_local")


# ---------------------------------------------------------------- 写库

def table_fingerprint(con: sqlite3.Connection, table: str) -> str:
    """现役表内容指纹：行数 + 逐行内容 sha256（按主键顺序流式，不建临时副本）。"""
    h = hashlib.sha256()
    n = 0
    order = {"stock_daily": ("code", "trade_date"), "trade_calendar": ("trade_date",)}[table]
    cur = con.execute(f"SELECT * FROM {table} ORDER BY {','.join(order)}")
    for row in cur:
        h.update(repr(row).encode())
        n += 1
    return f"{n}:{h.hexdigest()}"


def md5_of(path: Path) -> str:
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def write_table(con: sqlite3.Connection, con_ro: sqlite3.Connection, lg: logging.Logger,
                snapshot_db: str, checkpoint_every: int = 500000,
                codes: list[str] | None = None) -> dict:
    snap = Path(snapshot_db)
    if not snap.exists():
        raise SystemExit(f"[write] 写前快照不存在: {snap}")
    snap_md5 = md5_of(snap)
    lg.info("写前快照 %s md5=%s size=%d", snap, snap_md5, snap.stat().st_size)
    pre_md5 = {t: table_fingerprint(con_ro, t) for t in ("stock_daily", "trade_calendar")}
    pre_counts = {t: con_ro.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
                  for t in ("stock_daily", "trade_calendar")}
    for ddl in DDL_STMTS:
        u = ddl.strip().upper()
        ok = u.startswith(f"CREATE TABLE IF NOT EXISTS {TABLE.upper()} (") or \
            (u.startswith("CREATE INDEX IF NOT EXISTS") and f" ON {TABLE.upper()}(" in u)
        if not ok or "STOCK_DAILY" in u or "TRADE_CALENDAR" in u:
            raise SystemExit(f"[write] DDL 非白名单: {ddl}")
        con.execute(ddl)
    con.commit()
    der = derive(con_ro, lg, dry_run=False, codes=codes)
    gen = der["gen"]
    stats = der["stats"]
    t0 = time.time()
    batch = []
    n = 0
    for row in gen:
        assert len(row) == 16, f"行宽 {len(row)}≠16: {row[:4]}"
        batch.append(row)
        if len(batch) >= 50000:
            con.executemany(INSERT_SQL, batch)
            con.commit()
            n += len(batch)
            batch = []
            lg.info("已写入 %d 行 (%.1fs)", n, time.time() - t0)
            if checkpoint_every and n % checkpoint_every < 50000:
                try:
                    ck = con.execute("PRAGMA wal_checkpoint(PASSIVE)").fetchone()
                    wal = os.path.getsize(DB + "-wal") if os.path.exists(DB + "-wal") else 0
                    lg.info("checkpoint(PASSIVE)=%s wal=%d B", ck, wal)
                except Exception as e:  # checkpoint 被读事务挡住不阻断写库
                    lg.warning("checkpoint 跳过: %s", e)
    if batch:
        con.executemany(INSERT_SQL, batch)
        con.commit()
        n += len(batch)
    lg.info("写入完成 共 %d 行 (%.1fs)", n, time.time() - t0)
    post_md5 = {t: table_fingerprint(con_ro, t) for t in ("stock_daily", "trade_calendar")}
    post_counts = {t: con_ro.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
                   for t in ("stock_daily", "trade_calendar")}
    report = {"snapshot_db": str(snap), "snapshot_md5": snap_md5, "written": n,
              "stats": stats, "pre_md5": pre_md5, "post_md5": post_md5,
              "pre_counts": pre_counts, "post_counts": post_counts,
              "count": con.execute(f"SELECT count(*) FROM {TABLE}").fetchone()[0]}
    return report


def connect_rw() -> sqlite3.Connection:
    con = sqlite3.connect(DB, timeout=BUSY_TIMEOUT_MS / 1000.0)
    con.execute(f"PRAGMA busy_timeout={BUSY_TIMEOUT_MS}")
    bt = con.execute("PRAGMA busy_timeout").fetchone()[0]
    assert bt == BUSY_TIMEOUT_MS, f"busy_timeout={bt}"
    return con


def connect_ro() -> sqlite3.Connection:
    # 不用 immutable=1：写库期要看到最新已提交数据（immutable 会忽略 -wal）
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=BUSY_TIMEOUT_MS / 1000.0)
    con.execute(f"PRAGMA busy_timeout={BUSY_TIMEOUT_MS}")
    return con


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--snapshot-db", default=None, help="scripts/db_snapshot.py 产物（--write 必填）")
    ap.add_argument("--code", action="append", default=None, help="仅推导指定代码（抽样/自测）")
    ap.add_argument("--codes-file", default=None, help="每行一个 code，断点续跑只处理这些代码")
    ap.add_argument("--checkpoint-every", type=int, default=500000,
                    help="每写多少行做一次 PASSIVE checkpoint（0=不自动 checkpoint）")
    ap.add_argument("--json-out", default=None)
    a = ap.parse_args()
    if not (a.write or a.dry_run):
        ap.error("需 --dry-run 或 --write")
    lg = log_setup(f"slde149_tradability_{'write' if a.write else 'dryrun'}")
    writes = sql_whitelist_scan()
    lg.info("白名单写语句自检: %s", writes)
    if a.write and not a.snapshot_db:
        lg.error("--write 必须传 --snapshot-db（写前安全快照）")
        return 2
    codes = a.code
    if a.codes_file:
        codes = [ln.strip() for ln in Path(a.codes_file).read_text(encoding="utf-8").splitlines()
                 if ln.strip()]
        lg.info("codes-file %s → %d 只", a.codes_file, len(codes))
    if a.write:
        attempts = [0, 2, 4, 8]
        for i, wait in enumerate(attempts):
            try:
                con = connect_rw()
                con_ro = connect_ro()
                rep = write_table(con, con_ro, lg, a.snapshot_db, a.checkpoint_every, codes)
                con_ro.close()
                con.close()
                break
            except sqlite3.OperationalError as e:
                if "locked" not in str(e).lower() or i == len(attempts) - 1:
                    lg.error("写库失败（锁冲突耗尽或其它）: %s", e)
                    return 3
                lg.warning("database is locked，%ds 后退避重试 (%d/3)", wait, i + 1)
                time.sleep(wait)
        rep["busy_timeout_ms"] = BUSY_TIMEOUT_MS
    else:
        con = connect_ro()
        rep = {"dry_run": True, "code": codes,
               "stats": derive(con, lg, dry_run=True, codes=codes)}
        con.close()
    lg.info("结果: %s", json.dumps(rep, ensure_ascii=False)[:2000])
    if a.json_out:
        Path(a.json_out).write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in rep.items() if k not in ("gen",)}, ensure_ascii=False)[:4000])
    return 0


if __name__ == "__main__":
    sys.exit(main())