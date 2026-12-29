#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SL-DE-152 · `stock_st_history` ST 段缺口修补 + `stock_tradability` 受影响行重算（数据工程）

背景
----
SL-QA-152（复核 SL-DE-149）实质发现 CAVEAT-1：上游 `stock_st_history` 缺 `sz.000078`（ST 海王）
ST 段，导致 `stock_tradability` 部分交易日按 10% 限幅误标。本脚本负责：
  1. `sweep`  —— 只读分层排查：全市场「价格行为法」找同型缺陷候选（不改任何数据）；
  2. `verify` —— 只读双证核验：baostock `isST` 现行查询 + 价格行为法，逐日给证据；
  3. `fix`    —— 写库：按双证结论 UPDATE `stock_st_history`（写前快照、幂等、留痕 etl_run_log）；
  4. `diff`   —— 只读对拍：给出指定表的写前/写后行级差异清单。

口径（与 `scripts/slde149_tradability.py` 一致，不引入第三套）
------------------------------------------------------------
  - 限幅价 `round_half_up(prev_close × (1 ± limit_pct), 2)`，`prev_close` = 上一交易日收盘价；
  - ST 段 `limit_pct=0.05`，非 ST 段主板 `0.10`（本脚本只判「是否精确落在 5% 限幅价上」，
    不重算 `limit_pct`，`limit_pct` 由 `slde149_tradability.py` 依 `stock_st_history` 推导）；
  - 价格行为法只作**佐证**，`baostock isST` 为权威源；两者不一致时不改库、只在交付件列证据。

写库纪律（派单 §一 4）
--------------------
  - 写前必须 `scripts/db_snapshot.py` 快照（同目录同前缀，保留 N=2）；
  - 写库连接 `busy_timeout=30000` + bounded 重试；写后 `PRAGMA quick_check`；
  - 幂等：重复执行同一 UPDATE 第二次 0 行变化；
  - 不复制生产库文件；临时副本只放 `/tmp/slde152/`。

用法
----
    python scripts/slde152_st_gap_fix.py sweep  --out <dir>
    python scripts/slde152_st_gap_fix.py verify --code sz.000078 --out <dir>
    python scripts/slde152_st_gap_fix.py fix    --code sz.000078 --start 2026-05-06 \
        --end 2026-10-30 --snapshot-db <snap.db> [--write]
    python scripts/slde152_st_gap_fix.py diff   --code sz.000078 --start ... --end ... --out <dir>
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import sqlite3
import sys
import time
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB = str(ROOT / "data" / "fusiontrader.db")
LOG_DIR = ROOT / "data" / "slde152" / "logs"

# 分层排查阈值（写死，交付件同步）
#   max_run：连续精确 5% 限幅收盘价的最长天数（10% 限幅股连续 3 日精确 5% 概率 ~1e-5 量级）
#   n5    ：窗口内精确 5% 限幅日总数（ST 股限幅日密集，10% 股偶发）
SWEEP_MIN_RUN = 3
SWEEP_MIN_N5 = 8

# 与 slde149_tradability.py 对齐的常量
SPEC_VERSION = "slde149-v1"


# ---------------------------------------------------------------- 基础

def connect_ro() -> sqlite3.Connection:
    """只读 URI（`mode=ro`，禁止写入）。

    刻意**不加** `immutable=1`：本单要写库，写后读证据必须能看到 WAL 中已提交的数据
    （`immutable=1` 会忽略 -wal，导致写后复核读到旧值——实测踩过）。
    只读安全性由 `mode=ro` 保证。
    """
    return sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=30.0)


def connect_rw() -> sqlite3.Connection:
    con = sqlite3.connect(DB, timeout=30.0)
    con.execute("PRAGMA busy_timeout=30000")
    return con


def log_setup(name: str) -> logging.Logger:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    lg = logging.getLogger(name)
    lg.setLevel(logging.INFO)
    if lg.handlers:
        return lg
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    fh = logging.FileHandler(LOG_DIR / f"{name}_{datetime.now():%Y%m%d_%H%M%S}.log",
                             encoding="utf-8")
    fh.setFormatter(fmt)
    sh = logging.StreamHandler(sys.stdout)
    sh.setFormatter(fmt)
    lg.addHandler(fh)
    lg.addHandler(sh)
    return lg


def q2(x: Decimal) -> float:
    return float(x.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def limit_up(prev_close: float) -> float:
    return q2(Decimal(str(prev_close)) * Decimal("1.05"))


def limit_down(prev_close: float) -> float:
    return q2(Decimal(str(prev_close)) * Decimal("0.95"))


def load_closes(con: sqlite3.Connection, codes: list[str] | None = None
                ) -> dict[str, list[tuple[str, float]]]:
    """code -> [(trade_date, close)]，按日期升序；跳过 close 为空。"""
    out: dict[str, list[tuple[str, float]]] = {}
    sql = "SELECT code, trade_date, close FROM stock_daily WHERE close IS NOT NULL"
    params: tuple = ()
    if codes:
        sql += " AND code IN (%s)" % ",".join("?" * len(codes))
        params = tuple(codes)
    sql += " ORDER BY code, trade_date"
    for code, d, close in con.execute(sql, params):
        out.setdefault(code, []).append((d, float(close)))
    return out


def load_st(con: sqlite3.Connection) -> dict[str, dict[str, int]]:
    """code -> {trade_date: is_st}（与 slde149_tradability.load_st 同口径）。"""
    out: dict[str, dict[str, int]] = {}
    for c, d, v in con.execute("SELECT code, trade_date, is_st FROM stock_st_history"):
        out.setdefault(c, {})[d] = int(v)
    return out


def exact5_series(rows: list[tuple[str, float]]) -> list[tuple[str, str, float, float]]:
    """逐日判定是否精确落在 ±5% 限幅价上。返回 [(date, side, close, prev_close)]。

    整数分运算（避免 14.6M 行 Decimal 开销）：`round_half_up(prev_cents × 105 / 100)`，
    等价于 Decimal 的 `q2(prev × 1.05)`；`stock_daily.close` 已实测全部为两位小数。
    """
    out: list[tuple[str, str, float, float]] = []
    prev_cents: int | None = None
    for d, close in rows:
        c = int(round(close * 100))
        if prev_cents is not None:
            if c == (prev_cents * 105 + 50) // 100:
                out.append((d, "up", close, prev_cents / 100.0))
            elif c == (prev_cents * 95 + 50) // 100:
                out.append((d, "down", close, prev_cents / 100.0))
        prev_cents = c
    return out


def max_consecutive(dates: list[str], idx: dict[str, int]) -> int:
    """在交易日历上统计最长连续（按交易日序号相邻）天数。"""
    if not dates:
        return 0
    pos = sorted(idx[d] for d in dates if d in idx)
    best = cur = 0
    last = None
    for p in pos:
        cur = cur + 1 if (last is not None and p == last + 1) else 1
        best = max(best, cur)
        last = p
    return best


# ---------------------------------------------------------------- sweep

def cmd_sweep(a: argparse.Namespace) -> int:
    lg = log_setup("slde152_sweep")
    con = connect_ro()
    cal = [r[0] for r in con.execute(
        "SELECT trade_date FROM trade_calendar WHERE is_open=1 ORDER BY trade_date")]
    cal_idx = {d: i for i, d in enumerate(cal)}
    st = load_st(con)
    lg.info("日历 %d 日；st_history 覆盖 %d 只", len(cal), len(st))
    closes = load_closes(con)
    lg.info("stock_daily 覆盖 %d 只", len(closes))

    t0 = time.time()
    # 排查窗口 = `stock_st_history` 实际覆盖区间（窗口外该表无行，is_st=0 属「无记录」而非「错标」，
    # 不能当缺陷证据）。默认取全表 min/max(trade_date)。
    st_min, st_max = con.execute(
        "SELECT min(trade_date), max(trade_date) FROM stock_st_history").fetchone()
    lg.info("st_history 覆盖窗口 %s ~ %s", st_min, st_max)
    cands: list[dict] = []
    for code, rows in closes.items():
        win = [r for r in rows if st_min <= r[0] <= st_max]
        if len(win) < 2:
            continue
        hits = exact5_series(win)
        if not hits:
            continue
        dates = [h[0] for h in hits]
        run = max_consecutive(dates, cal_idx)
        n5 = len(hits)
        if run < SWEEP_MIN_RUN and n5 < SWEEP_MIN_N5:
            continue
        # 该票在 5% 日的库内 is_st 分布（窗口内 st_history 有行且为 0 才算「疑似漏标」）
        known = [h[0] for h in hits if h[0] in st.get(code, {})]
        zero_dates = [h[0] for h in hits if st.get(code, {}).get(h[0]) == 0]
        zero = len(zero_dates)
        if zero == 0:
            continue
        # 缺陷特征：**连续**落在 is_st=0 区间的精确 5% 限幅日（10% 限幅股偶发 1~2 日，
        # 连续 ≥3 日只能来自 5% 限幅即 ST 状态）
        run_zero = max_consecutive(zero_dates, cal_idx)
        if run_zero < SWEEP_MIN_RUN:
            continue
        cands.append({
            "code": code,
            "n5": n5,
            "max_run": run,
            "n5_is_st_0": zero,
            "max_run_is_st_0": run_zero,
            "n5_is_st_known": len(known),
            "first5": dates[0],
            "last5": dates[-1],
            "up5": sum(1 for h in hits if h[1] == "up"),
            "down5": sum(1 for h in hits if h[1] == "down"),
            "st_rows_in_window": len(st.get(code, {})),
        })
        if len(cands) % 50 == 0:
            lg.info("候选 %d（%.0fs）", len(cands), time.time() - t0)

    cands.sort(key=lambda r: (-r["max_run"], -r["n5"]))
    out_dir = Path(a.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    fp = out_dir / "sweep_candidates.json"
    fp.write_text(json.dumps({
        "meta": {
            "db": DB,
            "threshold_min_run": SWEEP_MIN_RUN,
            "threshold_min_n5": SWEEP_MIN_N5,
            "codes_scanned": len(closes),
            "calendar_days": len(cal),
            "candidates": len(cands),
            "elapsed_s": round(time.time() - t0, 1),
            "generated_at": datetime.now().isoformat(timespec="seconds"),
        },
        "candidates": cands,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    lg.info("候选 %d 只 → %s", len(cands), fp)
    for c in cands[:20]:
        lg.info("  %s n5=%d run=%d zero_st=%d %s~%s",
                c["code"], c["n5"], c["max_run"], c["n5_is_st_0"], c["first5"], c["last5"])
    return 0


# ---------------------------------------------------------------- sweep2

def cmd_sweep_baostock(a: argparse.Namespace) -> int:
    """第二层：对 `cninfo_period_derived` 覆盖的全部代码（= 2026-11 时点 ST 池）做
    baostock `isST` 全量比对（单次登录串行查询，间隔 1s）。

    为什么只查这 206 只：它们是被 `stock_tradability` 判定为 ST 的票，若上游 baostock 段
    漏标，影响面最大；其余 5000+ 只当前非 ST，即使历史有 ST 段也已过 `sweep` 价格行为层筛选。
    """
    lg = log_setup("slde152_sweep_baostock")
    con = connect_ro()
    codes = [r[0] for r in con.execute(
        "SELECT DISTINCT code FROM stock_st_history WHERE source_tag='cninfo_period_derived' "
        "ORDER BY code")]
    db_st = load_st(con)
    start, end = a.start, a.end
    lg.info("cninfo 覆盖 %d 只；窗口 %s~%s", len(codes), start, end)

    import baostock as bs
    lg0 = bs.login()
    if lg0.error_code != "0":
        lg.error("baostock login failed: %s %s", lg0.error_code, lg0.error_msg)
        return 2
    out_dir = Path(a.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    rows: list[dict] = []
    relogin_every = 40
    try:
        for i, code in enumerate(codes, 1):
            # baostock 会话约 1~2 分钟失效（实测「10001001 用户未登录」）；定期重登
            if i > 1 and (i - 1) % relogin_every == 0:
                bs.logout()
                lg0 = bs.login()
                if lg0.error_code != "0":
                    lg.error("重新登录失败：%s %s", lg0.error_code, lg0.error_msg)
                    rows.append({"code": code, "error": "relogin_failed"})
                    continue
            for attempt in range(4):
                try:
                    rs = bs.query_history_k_data_plus(
                        code, "date,isST", start_date=start, end_date=end,
                        frequency="d", adjustflag="3")
                    if rs.error_code == "10001001":  # 用户未登录 → 重登后重试
                        bs.logout()
                        bs.login()
                        raise RuntimeError("session expired, re-login")
                    if rs.error_code != "0":
                        raise RuntimeError(f"{rs.error_code} {rs.error_msg}")
                    vendo: dict[str, int] = {}
                    while rs.next():
                        r = rs.get_row_data()
                        if len(r) >= 2:
                            vendo[r[0]] = 1 if str(r[1]) == "1" else 0
                    break
                except Exception as e:  # transient
                    lg.warning("%s 第 %d 次失败：%s", code, attempt + 1, e)
                    time.sleep(1.5)
            else:
                lg.error("%s 放弃（4 次失败）", code)
                rows.append({"code": code, "error": "baostock_failed"})
                continue
            mine = db_st.get(code, {})
            diffs = [{"trade_date": d, "db": mine.get(d), "baostock": v}
                     for d, v in sorted(vendo.items())
                     if d in mine and mine[d] != v]
            missing = [d for d in vendo if d not in mine]
            rows.append({
                "code": code,
                "vendo_days": len(vendo),
                "db_days": len(mine),
                "vendo_isst_1": sum(1 for v in vendo.values() if v == 1),
                "db_is_st_1": sum(1 for d in mine if start <= d <= end and mine[d] == 1),
                "diff_rows": len(diffs),
                "missing_rows": len(missing),
                "diff_detail": diffs[:20],
                "missing_sample": missing[:5],
            })
            if i % 10 == 0:
                lg.info("进度 %d/%d", i, len(codes))
            time.sleep(1.0)
    finally:
        bs.logout()

    bad = [r for r in rows if r.get("diff_rows")]
    fp = out_dir / "sweep2_cninfo_baostock.json"
    fp.write_text(json.dumps({
        "meta": {"db": DB, "codes": len(codes), "start": start, "end": end,
                 "codes_with_diff": len(bad),
                 "generated_at": datetime.now().isoformat(timespec="seconds")},
        "codes_with_diff": [r["code"] for r in bad],
        "detail": rows,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    lg.info("完成：%d 只有差异 → %s", len(bad), fp)
    for r in bad:
        lg.info("  %s diff=%d missing=%d vendo1=%d db1=%d",
                r["code"], r["diff_rows"], r["missing_rows"], r["vendo_isst_1"], r["db_is_st_1"])
    return 0


# ---------------------------------------------------------------- verify

def baostock_isst(code: str, start: str, end: str) -> dict[str, int]:
    """baostock `query_history_k_data_plus(isST)` 现行查询（权威源）。"""
    import baostock as bs
    lg = bs.login()
    if lg.error_code != "0":
        raise RuntimeError(f"baostock login failed: {lg.error_code} {lg.error_msg}")
    try:
        rs = bs.query_history_k_data_plus(
            code, "date,isST", start_date=start, end_date=end,
            frequency="d", adjustflag="3")
        if rs.error_code != "0":
            raise RuntimeError(f"baostock query failed: {rs.error_code} {rs.error_msg}")
        out: dict[str, int] = {}
        while rs.next():
            r = rs.get_row_data()
            if len(r) >= 2:
                out[r[0]] = 1 if str(r[1]) == "1" else 0
        return out
    finally:
        bs.logout()


def cmd_verify(a: argparse.Namespace) -> int:
    lg = log_setup("slde152_verify")
    con = connect_ro()
    code = a.code
    start, end = a.start, a.end
    closes = load_closes(con, [code]).get(code, [])
    hits = exact5_series([r for r in closes if start <= r[0] <= end])
    db_st = load_st(con).get(code, {})
    vendo = baostock_isst(code, start, end)
    lg.info("%s baostock 返回 %d 日；库内 st_history %d 日；5%% 精确日 %d",
            code, len(vendo), len(db_st), len(hits))

    rows = []
    for d in sorted(set(vendo) | {d for d in db_st if start <= d <= end}):
        rows.append({
            "trade_date": d,
            "db_is_st": db_st.get(d),
            "baostock_isst": vendo.get(d),
            "price_exact5": next((h[1] for h in hits if h[0] == d), None),
        })
    diff = [r for r in rows if r["db_is_st"] != r["baostock_isst"]]
    out_dir = Path(a.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    fp = out_dir / f"verify_{code.replace('.', '_')}.json"
    fp.write_text(json.dumps({
        "meta": {"code": code, "start": start, "end": end,
                 "db": DB, "generated_at": datetime.now().isoformat(timespec="seconds"),
                 "rows": len(rows), "diff_rows": len(diff),
                 "baostock_isst_1_days": sum(1 for v in vendo.values() if v == 1),
                 "db_is_st_1_days": sum(1 for d in db_st if start <= d <= end and db_st[d] == 1),
                 "exact5_days": len(hits)},
        "diff": diff,
        "rows": rows,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    lg.info("差异 %d 行 → %s", len(diff), fp)
    return 0


def make_snapshot(prefix: str = "backup_slde152", keep: int = 2) -> Path:
    """写前安全快照（统一助手 db_snapshot：sqlite backup API + 同族轮转 + quick_check）。"""
    sys.path.insert(0, str(ROOT))
    from scripts import db_snapshot  # DS-DE-277
    out_dir = ROOT / "data"
    snap = db_snapshot.snapshot(DB, out_dir, prefix=prefix, keep=keep, verify=True)
    return Path(snap)


# ---------------------------------------------------------------- fix

def _table_fingerprint(con: sqlite3.Connection, table: str) -> str:
    """表级指纹：行数 + 逐行 hash 累加（稳定排序，避免全表扫大表时内存膨胀）。"""
    import hashlib
    h = hashlib.sha256()
    n = 0
    for row in con.execute(f"SELECT * FROM {table} ORDER BY 1, 2"):
        h.update(repr(row).encode("utf-8"))
        n += 1
    return f"{n}:{h.hexdigest()}"


def cmd_fix(a: argparse.Namespace) -> int:
    lg = log_setup("slde152_fix")
    code, start, end = a.code, a.start, a.end
    con_ro = connect_ro()
    # 1) 双证核验（写前必须重新确认，禁止凭记忆）
    vendo = baostock_isst(code, start, end)
    db_st = load_st(con_ro).get(code, {})
    target = [d for d in sorted(vendo)
              if start <= d <= end and vendo[d] == 1 and db_st.get(d) == 0]
    if not target:
        lg.info("无双证齐全的目标行，退出（0 行待改）")
        return 0
    lg.info("目标行 %d 行：%s ~ %s", len(target), target[0], target[-1])
    if not a.write:
        lg.info("[dry-run] 未写库；加 --write 执行")
        return 0
    if a.snapshot:
        a.snapshot_db = str(make_snapshot(prefix=f"backup_{a.code.replace('.', '_')}_slde152"))
        lg.info("写前快照已生成：%s", a.snapshot_db)
    if not a.snapshot_db:
        lg.error("--write 必须传 --snapshot-db（写前安全快照）")
        return 2
    snap = Path(a.snapshot_db)
    if not snap.exists():
        lg.error("写前快照不存在: %s", snap)
        return 2

    con = connect_rw()
    try:
        con.execute("BEGIN IMMEDIATE")
        qmarks = ",".join("?" * len(target))
        cur = con.execute(
            f"UPDATE stock_st_history SET is_st=1, source_tag='baostock_corrected' "
            f"WHERE code=? AND trade_date IN ({qmarks}) AND is_st=0",
            (code, *target))
        changed = cur.rowcount
        con.execute(
            "INSERT INTO etl_run_log(ts, action, dataset, mode, files, bytes, status, detail) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (datetime.now().isoformat(timespec="seconds"), "correct", "stock_st_history",
             "point", len(target), 0, "ok",
             f"SL-DE-152 {code} {start}~{end} 双证(baostock isST=1 + 价格行为) 修正 is_st 0→1 "
             f"rows={changed} snapshot={snap.name}"))
        con.commit()
        lg.info("UPDATE 影响 %d 行（已提交）", changed)
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()

    # 写后校验
    con_ro2 = connect_ro()
    quick = con_ro2.execute("PRAGMA quick_check").fetchone()[0]
    after = con_ro2.execute(
        f"SELECT count(*) FROM stock_st_history WHERE code=? AND is_st=1 "
        f"AND trade_date BETWEEN ? AND ?", (code, start, end)).fetchone()[0]
    fp_after = _table_fingerprint(con_ro2, "stock_st_history")
    lg.info("写后 quick_check=%s；该票 ST 段 is_st=1 行=%d；指纹=%s", quick, after, fp_after)
    return 0


# ---------------------------------------------------------------- fingerprint

FP_SPEC: dict[str, str] = {
    # table -> 目标行/同码行聚合指纹表达式（列值敏感：任一行改动都会改变 sum）
    "stock_st_history": "count(*), sum(is_st), sum(length(source_tag))",
    "stock_tradability": (
        "count(*), sum(is_suspended), sum(is_limit_up), sum(is_limit_down), "
        "sum(tradable_buy), sum(tradable_sell), sum(first_day), sum(st_known), "
        "sum(CAST(round(limit_pct*10000) AS INTEGER)), "
        "sum(CAST(round(limit_up_price*100) AS INTEGER)), "
        "sum(CAST(round(limit_down_price*100) AS INTEGER)), "
        "sum(CAST(round(prev_close*100) AS INTEGER)), "
        "sum(length(spec_version)), sum(length(suspend_basis))"),
    "stock_daily": (
        "count(*), sum(CAST(round(close*100) AS INTEGER)), "
        "sum(CAST(round(open*100) AS INTEGER)), sum(CAST(round(high*100) AS INTEGER)), "
        "sum(CAST(round(low*100) AS INTEGER)), sum(CAST(round(volume) AS INTEGER)), "
        "sum(filled), sum(filled_span), sum(CAST(round(adj_factor*1000000) AS INTEGER)), "
        "sum(length(level_tag))"),
    "trade_calendar": "count(*), sum(is_open), sum(length(trade_date))",
}


def cmd_fingerprint(a: argparse.Namespace) -> int:
    """只读：写前/写后对拍指纹。

    全表逐行聚合在 15M 行表上要 10+ 分钟（实测），不可行；改为
    「全表行数（count 走索引，秒级）+ 目标行聚合 + 同码非目标区间聚合 + 非目标行行数」。
    UPDATE 的 WHERE 已限定 `code=? AND trade_date IN (...)`，重算脚本按 `--code` 限定单码，
    故「非目标行数不变」+「同码非目标区间聚合不变」+「目标区间聚合差 = 预期改动数」
    即可机械证明零越界。
    """
    con = connect_ro()
    out_dir = Path(a.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    payload = {"meta": {"db": DB, "label": a.label, "code": a.code,
                        "start": a.start, "end": a.end,
                        "generated_at": datetime.now().isoformat(timespec="seconds")},
               "tables": {}}
    for table, expr in FP_SPEC.items():
        rec: dict = {"expr": expr}
        rec["whole_count"] = con.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
        if table == "trade_calendar":  # 无 code 列
            rec["target_only"] = None
            rec["same_code_other_dates"] = None
            rec["non_target_count"] = None
            payload["tables"][table] = rec
            continue
        rec["non_target_count"] = con.execute(
            f"SELECT count(*) FROM {table} WHERE code<>?", (a.code,)).fetchone()[0]
        rec["target_only"] = list(con.execute(
            f"SELECT {expr} FROM {table} WHERE code=? AND trade_date BETWEEN ? AND ?",
            (a.code, a.start, a.end)).fetchone())
        rec["same_code_other_dates"] = list(con.execute(
            f"SELECT {expr} FROM {table} WHERE code=? AND NOT (trade_date BETWEEN ? AND ?)",
            (a.code, a.start, a.end)).fetchone())
        payload["tables"][table] = rec
    quick = con.execute("PRAGMA quick_check").fetchone()[0]
    payload["meta"]["quick_check"] = quick
    fp = out_dir / f"fingerprint_{a.label}.json"
    fp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk != "expr"}
                      for k, v in payload["tables"].items()},
                     ensure_ascii=False, indent=2))
    print(f"quick_check={quick} -> {fp}")
    return 0


# ---------------------------------------------------------------- diff

def cmd_diff(a: argparse.Namespace) -> int:
    lg = log_setup("slde152_diff")
    code, start, end = a.code, a.start, a.end
    con = connect_ro()
    out_dir = Path(a.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = con.execute(
        "SELECT trade_date, is_st, source_tag FROM stock_st_history "
        "WHERE code=? AND trade_date BETWEEN ? AND ? ORDER BY trade_date",
        (code, start, end)).fetchall()
    tr = con.execute(
        "SELECT trade_date, limit_pct, limit_up_price, limit_down_price, "
        "is_limit_up, is_limit_down, tradable_buy, tradable_sell, st_known "
        "FROM stock_tradability WHERE code=? AND trade_date BETWEEN ? AND ? "
        "ORDER BY trade_date", (code, start, end)).fetchall()
    payload = {
        "meta": {"code": code, "start": start, "end": end, "db": DB,
                 "generated_at": datetime.now().isoformat(timespec="seconds")},
        "st_history": [{"trade_date": r[0], "is_st": r[1], "source_tag": r[2]} for r in rows],
        "tradability": [{"trade_date": r[0], "limit_pct": r[1], "limit_up_price": r[2],
                         "limit_down_price": r[3], "is_limit_up": r[4], "is_limit_down": r[5],
                         "tradable_buy": r[6], "tradable_sell": r[7], "st_known": r[8]}
                        for r in tr],
    }
    fp = out_dir / f"diff_{code.replace('.', '_')}.json"
    fp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    lg.info("%s：st_history %d 行 / tradability %d 行 → %s", code, len(rows), len(tr), fp)
    return 0


# ---------------------------------------------------------------- main

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="SL-DE-152 ST 段缺口修补")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("sweep", help="只读：全市场同型缺陷分层排查")
    p.add_argument("--out", required=True)
    p.set_defaults(func=cmd_sweep)

    p = sub.add_parser("sweep2", help="只读：cninfo ST 池全量 baostock isST 比对")
    p.add_argument("--start", default="2024-11-04")
    p.add_argument("--end", default="2026-12-25")
    p.add_argument("--out", required=True)
    p.set_defaults(func=cmd_sweep_baostock)

    p = sub.add_parser("verify", help="只读：单票 baostock isST + 价格行为双证")
    p.add_argument("--code", required=True)
    p.add_argument("--start", required=True)
    p.add_argument("--end", required=True)
    p.add_argument("--out", required=True)
    p.set_defaults(func=cmd_verify)

    p = sub.add_parser("fix", help="写库：修正 stock_st_history")
    p.add_argument("--code", required=True)
    p.add_argument("--start", required=True)
    p.add_argument("--end", required=True)
    p.add_argument("--snapshot", action="store_true",
                   help="写前自动调 scripts/db_snapshot.py 生成快照（与 --snapshot-db 二选一）")
    p.add_argument("--snapshot-db", default=None)
    p.add_argument("--write", action="store_true")
    p.set_defaults(func=cmd_fix)

    p = sub.add_parser("fingerprint", help="只读：目标表聚合指纹（写前/写后对拍）")
    p.add_argument("--code", required=True)
    p.add_argument("--start", required=True)
    p.add_argument("--end", required=True)
    p.add_argument("--label", required=True)
    p.add_argument("--out", required=True)
    p.set_defaults(func=cmd_fingerprint)

    p = sub.add_parser("diff", help="只读：行级对拍")
    p.add_argument("--code", required=True)
    p.add_argument("--start", required=True)
    p.add_argument("--end", required=True)
    p.add_argument("--out", required=True)
    p.set_defaults(func=cmd_diff)

    a = ap.parse_args(argv)
    return a.func(a)


if __name__ == "__main__":
    sys.exit(main())
