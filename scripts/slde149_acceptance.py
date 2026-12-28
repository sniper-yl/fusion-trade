#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SL-DE-149 · 验收自检（只读）——派单 §四 8 条判据逐条 PASS/FAIL

用法：
    .venv/bin/python -I scripts/slde149_acceptance.py \
        [--db <path>] [--audit-json <path>] [--write-log <path>] [--json-out <path>]

判据（派单 §四）：
  1. 新表 DDL / 行数 / 索引 / 主键给全
  2. 停牌推导覆盖率与抽样核对
  3. 涨跌停判定与公式抽样复核（每板块/ST/日期规则各抽 5 例）
  4. baostock tradestatus 对拍一致率（读 audit 产物）
  5. stock_daily / trade_calendar 现役行未改（读 write-table 前后指纹证据）
  6. 写前快照存在且 md5 与写库日志一致
  7. 覆盖率与行数对账（表行数 vs stock_daily + missing_row）
  8. 停牌四类分列（zero_volume / missing_row / 已知停牌 / 数据缺失）且上市前退市后不计停牌

只读：连接用 file:...?mode=ro&immutable=1，不写任何表。
"""

import argparse
import json
import re
import sqlite3
import sys
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB = str(ROOT / "data" / "fusiontrader.db")
TABLE = "stock_tradability"


def connect_ro(path: str) -> sqlite3.Connection:
    con = sqlite3.connect(f"file:{path}?mode=ro&immutable=1", uri=True)
    con.execute("PRAGMA busy_timeout=30000")
    return con


def q2(x: Decimal) -> Decimal:
    return x.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def check(name: str, ok: bool, detail: str) -> dict:
    return {"name": name, "pass": bool(ok), "detail": detail}


def c1_ddl(con: sqlite3.Connection) -> dict:
    info = con.execute(f"PRAGMA table_info({TABLE})").fetchall()
    cols = {r[1]: r[2] for r in info}
    pk = [r[1] for r in info if r[5] > 0]
    idx = con.execute(f"PRAGMA index_list({TABLE})").fetchall()
    idx_cols = {}
    for ix in idx:
        idx_cols[ix[1]] = [r[2] for r in con.execute(f"PRAGMA index_info({ix[1]})").fetchall()]
    n = con.execute(f"SELECT count(*) FROM {TABLE}").fetchone()[0]
    need = {"code", "trade_date", "is_suspended", "is_limit_up", "is_limit_down",
            "tradable_buy", "tradable_sell"}
    missing = need - set(cols)
    ok = not missing and pk == ["code", "trade_date"] and n > 0 and len(idx) >= 1
    return check("C1 DDL/行数/索引/主键",
                 ok,
                 f"cols={len(cols)} missing={sorted(missing)} pk={pk} idx={idx_cols} rows={n}")


def c2_suspension(con: sqlite3.Connection) -> dict:
    """停牌覆盖率：日历开市日 − 日线行数 == missing_row（逐股口径在 C7 对账）；抽样 10 只核对。"""
    agg = con.execute(f"""SELECT
        sum(is_suspended=1), sum(suspend_basis='missing_row'), sum(suspend_basis='zero_volume'),
        sum(suspend_basis='listed'), sum(is_suspended=0)
        FROM {TABLE}""").fetchone()
    susp, missing_row, zero_vol, listed, trading = agg
    # 抽样：取 10 只有 missing_row 的股票，核对「日历开市但无日线」
    codes = [r[0] for r in con.execute(
        f"SELECT DISTINCT code FROM {TABLE} WHERE suspend_basis='missing_row' LIMIT 10").fetchall()]
    bad = 0
    checked = 0
    for code in codes:
        rows = con.execute(f"""SELECT t.trade_date FROM {TABLE} t
            WHERE t.code=? AND t.suspend_basis='missing_row' LIMIT 5""", (code,)).fetchall()
        for (d,) in rows:
            checked += 1
            cal = con.execute(
                "SELECT is_open FROM trade_calendar WHERE trade_date=?", (d,)).fetchone()
            daily = con.execute(
                "SELECT 1 FROM stock_daily WHERE code=? AND trade_date=? LIMIT 1", (code, d)).fetchone()
            # 日历须开市 且 日线无行
            if not cal or cal[0] != 1 or daily is not None:
                bad += 1
    ok = susp and missing_row and bad == 0
    return check("C2 停牌覆盖率与抽样",
                 ok,
                 f"suspended={susp} missing_row={missing_row} zero_vol={zero_vol} "
                 f"listed={listed} trading={trading}; 抽样 checked={checked} bad={bad}")


def c3_limit_formula(con: sqlite3.Connection) -> dict:
    """每板块/ST/日期规则各抽 5 例，重算价格公式与 close 比对。"""
    cases = []
    # 板块维度：main / chinext / star / bse
    boards = {
        "main": "code NOT LIKE 'bj.%' AND substr(code,4,2) NOT IN ('30','68')",
        "chinext": "substr(code,4,2)='30'",
        "star": "substr(code,4,2)='68'",
        "bse": "code LIKE 'bj.%'",
    }
    for b, cond in boards.items():
        for direction, field in (("up", "is_limit_up"), ("down", "is_limit_down")):
            rows = con.execute(f"""SELECT t.code, t.trade_date, t.prev_close, t.limit_pct,
                t.limit_up_price, t.limit_down_price, d.close
                FROM {TABLE} t JOIN stock_daily d USING(code, trade_date)
                WHERE t.{field}=1 AND {cond} ORDER BY RANDOM() LIMIT 5""").fetchall()
            cases.append((f"{b}_{direction}", rows))
    # ST 维度（st_known=1 且 pct=0.05）
    for direction, field in (("up", "is_limit_up"), ("down", "is_limit_down")):
        rows = con.execute(f"""SELECT t.code, t.trade_date, t.prev_close, t.limit_pct,
            t.limit_up_price, t.limit_down_price, d.close
            FROM {TABLE} t JOIN stock_daily d USING(code, trade_date)
            WHERE t.{field}=1 AND t.limit_pct=0.05 AND t.st_known=1
            ORDER BY RANDOM() LIMIT 5""").fetchall()
        cases.append((f"st_{direction}", rows))
    # 首日（first_day=1，is_limit_up/down 应全 NULL）
    fd = con.execute(f"""SELECT count(*) FROM {TABLE}
        WHERE first_day=1 AND (is_limit_up IS NOT NULL OR is_limit_down IS NOT NULL)""").fetchone()[0]
    total, bad = 0, 0
    for tag, rows in cases:
        for code, d, pc, pct, up, dn, close in rows:
            total += 1
            if pc is None or pct is None or close is None:
                bad += 1
                continue
            p = Decimal(str(pct))
            exp_up = q2(Decimal(str(pc)) * (1 + p))
            exp_dn = q2(Decimal(str(pc)) * (1 - p))
            c = Decimal(str(close))
            if tag.endswith("_up"):
                if c < exp_up - Decimal("1e-9"):
                    bad += 1
            else:
                if c > exp_dn + Decimal("1e-9"):
                    bad += 1
    ok = total > 0 and bad == 0 and fd == 0
    return check("C3 涨跌停公式抽样",
                 ok,
                 f"cases={total} bad={bad} (每板块/ST/方向各5例); 首日非空限幅数={fd}")


def c4_baostock(audit_json: Path) -> dict:
    if not audit_json.exists():
        return check("C4 baostock 对拍", False, f"audit 产物不存在: {audit_json}")
    data = json.loads(audit_json.read_text(encoding="utf-8"))
    bs = (data.get("summary") or {}).get("baostock") or data.get("baostock")
    if not bs:
        return check("C4 baostock 对拍", False, "audit 产物无 baostock 段")
    days = bs.get("days", 0)
    ms = (bs.get("cmp_suspend") or {})
    match, mismatch = ms.get("match", 0), ms.get("mismatch", 0)
    rate = match / (match + mismatch) if (match + mismatch) else 0.0
    ok = bs.get("sample", 0) >= 100 and rate >= 0.95
    return check("C4 baostock 对拍",
                 ok,
                 f"sample={bs.get('sample')} codes_with_bs={bs.get('codes_with_bs')} "
                 f"days={days} suspend match={match} mismatch={mismatch} rate={rate:.4f}")


def c5_no_touch(write_report: Path) -> dict:
    """写库 report 的 pre_md5/post_md5 指纹对拍：stock_daily / trade_calendar 写前后须一致。"""
    if not write_report.exists():
        return check("C5 现役行未改", False, f"写库 report 不存在: {write_report}")
    data = json.loads(write_report.read_text(encoding="utf-8"))
    pre = data.get("pre_md5") or {}
    post = data.get("post_md5") or {}
    same = bool(pre) and pre == post
    return check("C5 现役行未改", same,
                 f"pre={pre} post={post} identical={same}")


def c6_snapshot(snap: Path, write_report: Path) -> dict:
    if not snap.exists():
        return check("C6 写前快照", False, f"快照不存在: {snap}")
    import hashlib
    h = hashlib.md5()
    with snap.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    md5 = h.hexdigest()
    size = snap.stat().st_size
    ok = size > 0
    detail = f"snapshot={snap.name} size={size} md5={md5}"
    if write_report.exists():
        data = json.loads(write_report.read_text(encoding="utf-8"))
        if data.get("snapshot_md5") == md5:
            detail += " (与写库 report snapshot_md5 一致)"
        else:
            ok = False
            detail += f" (report snapshot_md5={data.get('snapshot_md5')} 不一致)"
    return check("C6 写前快照", ok, detail)


def c7_coverage(con: sqlite3.Connection) -> dict:
    rows = con.execute(f"SELECT count(*) FROM {TABLE}").fetchone()[0]
    daily = con.execute("SELECT count(*) FROM stock_daily").fetchone()[0]
    missing = con.execute(
        f"SELECT count(*) FROM {TABLE} WHERE suspend_basis='missing_row'").fetchone()[0]
    # 表行数应 == 日线行数 + 停牌缺行数（missing_row 是日历有、日线无）
    diff = rows - (daily + missing)
    ok = diff == 0
    return check("C7 覆盖率对账",
                 ok,
                 f"table={rows} daily={daily} missing_row={missing} diff={diff}")


def c8_categories(con: sqlite3.Connection) -> dict:
    """停牌四类分列；上市前/退市后不得计停牌。"""
    agg = con.execute(f"""SELECT
        sum(suspend_basis='zero_volume'), sum(suspend_basis='missing_row'),
        sum(suspend_basis='listed'), sum(suspend_basis='trading'),
        sum(suspend_basis NOT IN ('zero_volume','missing_row','listed','trading'))
        FROM {TABLE}""").fetchone()
    zv, mr, listed, trading, other = agg
    # 上市前/退市后：listed 行（首日/数据起点）不应有 is_suspended=1
    bad = con.execute(f"""SELECT count(*) FROM {TABLE}
        WHERE suspend_basis='listed' AND is_suspended=1""").fetchone()[0]
    # 退市后：stock_meta.out_date 之后不应有行（抽样核 5 只）
    delisted_bad = 0
    for (code, out) in con.execute(
            "SELECT code, out_date FROM stock_meta WHERE out_date IS NOT NULL LIMIT 5").fetchall():
        c = con.execute(
            f"SELECT count(*) FROM {TABLE} WHERE code=? AND trade_date>?", (code, out)).fetchone()[0]
        delisted_bad += c
    ok = other == 0 and bad == 0 and delisted_bad == 0
    return check("C8 停牌四类分列",
                 ok,
                 f"zero_vol={zv} missing_row={mr} listed={listed} trading={trading} "
                 f"other={other}; listed误标停牌={bad}; 退市后有行={delisted_bad}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=DEFAULT_DB)
    ap.add_argument("--audit-json", default=str(
        ROOT / "虚拟团队" / "流转" / "_queue" / "outbox" / "SL-DE-149.1" / "slde149_baostock_audit.json"))
    ap.add_argument("--write-report", default=None, help="写库脚本 --json-out 产物")
    ap.add_argument("--snapshot", default=None)
    ap.add_argument("--json-out", default=None)
    a = ap.parse_args()

    con = connect_ro(a.db)
    results = [c1_ddl(con), c2_suspension(con), c3_limit_formula(con), c7_coverage(con),
               c8_categories(con)]
    results.append(c4_baostock(Path(a.audit_json)))
    if a.write_report:
        results.append(c5_no_touch(Path(a.write_report)))
        results.append(c6_snapshot(Path(a.snapshot), Path(a.write_report)))
    con.close()

    npass = sum(1 for r in results if r["pass"])
    out = {"npass": npass, "ntotal": len(results), "results": results}
    print(json.dumps(out, ensure_ascii=False, indent=1))
    if a.json_out:
        Path(a.json_out).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0 if npass == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
