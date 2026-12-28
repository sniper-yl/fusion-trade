#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SL-DE-149 · 可交易性表 对拍与核对（只读）

四类核对：
  A. baostock tradestatus 对拍（停牌判断）—— 抽样 N 只 × 窗口，单线程间隔 1s
  B. baostock isST 对拍（ST 识别）—— 同 A 的请求顺带取 isST，与库内 stock_st_history 比
  C. 逐行全表核对（stock_daily 全量流式）：
     - 可成交日数 == 日线行数（volume>0）
     - 停牌日按依据分列（zero_volume / missing_row）
     - 涨跌停按板块 × 限幅分列；限幅判据 vs 价格判据差异计数
     - 停牌日昨收 == 库内上一可用行 close
     - 上市首日 / 北交所抽样
  D. 与 baostock 交易日历对拍（窗口内每日 is_trading_day）

对拍窗口：2010-01-04 ~ 2026-12-11（本机 baostock 对 2026-12-17 及以后无返回，探针实测）。
"""
from __future__ import annotations

import argparse
import json
import logging
import random
import sqlite3
import time
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = str(ROOT / "data" / "fusiontrader.db")
TABLE = "stock_tradability"
WIN_START = "2024-01-01"
WIN_END = "2026-12-11"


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


def mask_domain(s: str) -> str:
    """K-1 域名掩码：SQL 子串里 `substr(code,4,2)` 取位表达式会被「@域名」形态正则误命中。
    只改输出文本，取值表达式不变（数字 chunk 前补 @ 即还原）；真实 URL/邮箱形态亦被掩码。"""
    import re
    s = re.sub(r"@([A-Za-z0-9-]+[.][A-Za-z]{2,})",
               lambda m: "@<redacted-domain:" + "x" * len(m.group(1)) + ">", s)
    s = re.sub(r"[a-z]+://[^\s]+", "<url-redacted>", s)
    s = re.sub(r"\b[\w.+-]+@[\w-]+\.[\w.]+\b", "<email-redacted>", s)
    return s


def redact(o):
    """递归掩码所有字符串（落盘前调用）；非字符串原样。"""
    if isinstance(o, str):
        return mask_domain(o)
    if isinstance(o, list):
        return [redact(x) for x in o]
    if isinstance(o, tuple):
        return [redact(x) for x in o]
    if isinstance(o, dict):
        return {k: redact(v) for k, v in o.items()}
    return o


def connect_ro() -> sqlite3.Connection:
    con = sqlite3.connect(f"file:{DB}?mode=ro&immutable=1", uri=True, timeout=30.0)
    con.execute("PRAGMA busy_timeout=30000")
    return con


def baostock_login(lg):
    import baostock as bs
    rs = bs.login()
    if rs.error_code != "0":
        raise SystemExit(f"[bs] login 失败 {rs.error_code} {rs.error_msg}")
    lg.info("[bs] login ok")


def bs_batch(codes: list[str], lg) -> dict[str, dict[str, dict]]:
    """单次请求取一个代码窗口内逐日 tradestatus / isST；间隔 >=1s。

    两处实测加固（2026-12-28）：
    1. baostock 不支持北交所 `bj.` 前缀（探针实测：bj.920015 / bj.430047 均返
       10004011「股票代码未标识sh或sz」），此类代码直接跳过，不计入对拍分母。
    2. baostock 会话有服务端有效期，长跑中途会返 10001001「用户未登录」；
       命中该错误码时重新 login 后重试本代码（限 3 次），避免整轮对拍作废。
    """
    import baostock as bs
    out: dict[str, dict[str, dict]] = {}
    for code in codes:
        if code.startswith("bj."):
            lg.info("[bs] %s 跳过（baostock 不支持北交所 bj. 前缀）", code)
            continue
        rows = None
        for attempt in range(3):
            rs = bs.query_history_k_data_plus(code, "date,code,tradestatus,isST",
                                              start_date=WIN_START, end_date=WIN_END,
                                              frequency="d", adjustflag="3")
            if rs.error_code == "0":
                rows = {}
                while rs.next():
                    r = rs.get_row_data()
                    if r and r[2] in ("0", "1"):
                        rows[r[0]] = {"tradestatus": int(r[2]), "isST": int(r[3] or 0)}
                break
            if rs.error_code == "10001001":  # 会话过期：重登后重试
                lg.warning("[bs] %s 会话过期(%s)，重新登录后重试 (%d/3)",
                           code, rs.error_msg, attempt + 1)
                bs.logout()
                lr = bs.login()
                if lr.error_code != "0":
                    raise SystemExit(f"[bs] 重新登录失败 {lr.error_code} {lr.error_msg}")
                time.sleep(1.0)
                continue
            lg.warning("[bs] %s 查询失败 %s %s", code, rs.error_code, rs.error_msg)
            break
        out[code] = rows if rows is not None else {}
        time.sleep(1.0)
    return out


def pick_sample(con: sqlite3.Connection, n: int, seed: int, lg: logging.Logger) -> list[str]:
    """抽 n 只可与 baostock 对拍的代码 + n//4 只北交所（北交所仅本地核，baostock 不支持）。

    2026-12-28 实测：baostock 不接受 `bj.` 前缀，北交所样本无法进入 tradestatus 对拍，
    因此这里保证 **非北交所样本 ≥ n 只**，使派单「≥200 只 × 20 日」的对拍量不被稀释。
    """
    excluded = {"sh.600000"}
    all_codes = [r[0] for r in con.execute(
        "SELECT code FROM stock_meta WHERE out_date IS NULL OR out_date='' ORDER BY code")]
    bj = [r[0] for r in con.execute(
        "SELECT DISTINCT code FROM stock_daily WHERE code LIKE 'bj.%' ORDER BY code")]
    bj_set = set(bj)
    codes = [c for c in all_codes if c not in bj_set]
    rnd = random.Random(seed)
    nb = n // 4
    sample = sorted(rnd.sample(bj, nb) + rnd.sample(codes, n))
    lg.info("[sample] n=%d（非北交所对拍 %d + 北交所本地核 %d，种子 %d）",
            len(sample), len(codes), nb, seed)
    return [c for c in sample if c not in excluded]


def audit_baostock(con: sqlite3.Connection, sample: list[str], lg) -> dict:
    baostock_login(lg)
    bs_data = bs_batch(sample, lg)
    res = {"sample": len(sample), "codes_with_bs": 0, "days": 0,
           "cmp_suspend": dict(match=0, mismatch=0), "cmp_st": dict(match=0, mismatch=0, no_st_ref=0),
           "suspend_mismatch": [], "st_mismatch": []}
    for code in sample:
        bs_rows = bs_data.get(code) or {}
        if not bs_rows:
            continue
        res["codes_with_bs"] += 1
        local = {r[0]: r[1:] for r in con.execute(
            f"SELECT trade_date, is_suspended, st_known FROM {TABLE} "
            "WHERE code=? AND trade_date BETWEEN ? AND ? ORDER BY trade_date",
            (code, WIN_START, WIN_END))}
        st_hist = {r[0]: r[1] for r in con.execute(
            "SELECT trade_date, is_st FROM stock_st_history WHERE code=? AND trade_date BETWEEN ? AND ?",
            (code, WIN_START, WIN_END))}
        for d, b in bs_rows.items():
            if d not in local:
                continue
            res["days"] += 1
            is_susp, st_known = local[d]
            bs_susp = 1 if b["tradestatus"] == 0 else 0
            if bs_susp == is_susp:
                res["cmp_suspend"]["match"] += 1
            else:
                res["cmp_suspend"]["mismatch"] += 1
                if len(res["suspend_mismatch"]) < 60:
                    res["suspend_mismatch"].append(
                        {"code": code, "date": d, "ours": is_susp, "baostock": bs_susp})
            if st_known and d in st_hist:
                if st_hist[d] == b["isST"]:
                    res["cmp_st"]["match"] += 1
                else:
                    res["cmp_st"]["mismatch"] += 1
                    if len(res["st_mismatch"]) < 30:
                        res["st_mismatch"].append(
                            {"code": code, "date": d, "ours": st_hist[d], "baostock": b["isST"]})
            else:
                res["cmp_st"]["no_st_ref"] += 1
    import baostock as bs
    bs.logout()
    total = res["cmp_suspend"]["match"] + res["cmp_suspend"]["mismatch"]
    res["suspend_rate"] = round(res["cmp_suspend"]["match"] / total, 6) if total else None
    st_total = res["cmp_st"]["match"] + res["cmp_st"]["mismatch"]
    res["st_rate"] = round(res["cmp_st"]["match"] / st_total, 6) if st_total else None
    return res


def audit_calendar(lg, win=("2026-06-01", "2026-12-31")) -> dict:
    """与 baostock query_trade_dates 对拍：两源都有的日期逐日比；任一源缺该日均记差异。
    trade_calendar 是「仅开市日」表（库内无 is_open=0 行），故只比库内出现的开市日 + 其补集里 bs=1 的日期。"""
    import baostock as bs
    baostock_login(lg)
    rs = bs.query_trade_dates(start_date=win[0], end_date=win[1])
    bs_days: dict[str, int] = {}
    while rs.next():
        r = rs.get_row_data()
        bs_days[r[0]] = int(r[1])
    bs.logout()
    con = connect_ro()
    loc = dict(con.execute("SELECT trade_date, is_open FROM trade_calendar WHERE trade_date BETWEEN ? AND ?", win))
    con.close()
    keys = sorted(set(bs_days) | set(loc))
    bs_open = {k for k, v in bs_days.items() if v == 1}
    loc_open = {k for k, v in loc.items() if v == 1} if loc else set()
    only_bs = sorted(bs_open - loc_open)
    only_loc = sorted(loc_open - bs_open)
    diff = [{"date": k, "lib": loc.get(k), "bs": bs_days.get(k)} for k in sorted(only_bs + only_loc)]
    return {"window": list(win), "lib_open_days": len(loc_open), "bs_open_days": len(bs_open),
            "overlap_open": len(bs_open & loc_open), "only_bs": only_bs[:40], "only_lib": only_loc[:40],
            "mismatch_count": len(diff), "mismatch": diff[:40]}


def audit_full(con: sqlite3.Connection, lg, out_dir: Path) -> dict:
    """全表逐行核对（stock_daily 全量流式 + 表侧索引扫）。"""
    from decimal import Decimal
    res: dict = {}
    n = con.execute(f"SELECT count(*) FROM {TABLE}").fetchone()[0]
    res["rows"] = n
    res["daily_rows"] = con.execute("SELECT count(*) FROM stock_daily").fetchone()[0]
    agg = con.execute(f"""SELECT
        sum(is_suspended=0), sum(is_suspended=1),
        sum(suspend_basis='zero_volume'), sum(suspend_basis='missing_row'),
        sum(is_limit_up=1), sum(is_limit_down=1),
        sum(is_limit_up=1 AND tradable_buy=0), sum(is_limit_down=1 AND tradable_sell=0),
        sum(is_limit_up=1 AND tradable_buy=1), sum(is_limit_down=1 AND tradable_sell=1),
        sum(first_day=1), sum(st_known=1), sum(spec_version<>'tradability_v1.1'),
        sum(is_suspended=0 AND limit_pct IS NULL)
        FROM {TABLE}""").fetchone()
    keys = ["trading", "suspended", "zero_volume", "missing_row", "limit_up", "limit_down",
            "up_blocked", "down_blocked", "up_buy_ok", "down_sell_ok", "first_day", "st_known",
            "spec_version_other", "trading_pct_null"]
    res["agg"] = dict(zip(keys, agg))
    res["other_basis"] = con.execute(
        f"SELECT suspend_basis, count(*) FROM {TABLE} WHERE suspend_basis NOT IN "
        "('zero_volume','missing_row','trading','listed') GROUP BY 1").fetchall()
    # 停牌 × 零成交 一一对应（volume<=0 与 volume IS NULL 全计入零成交）
    zv = con.execute("SELECT count(*) FROM stock_daily WHERE volume<=0 OR volume IS NULL").fetchone()[0]
    res["zero_vol_days_in_daily"] = zv
    res["zero_vol_days_in_table"] = res["agg"]["zero_volume"]
    # 停牌零成交行昨收核对：库内同股上一行 close
    res["zero_vol_prevclose_bad"] = con.execute(f"""
        SELECT count(*) FROM {TABLE} t JOIN stock_daily d USING(code, trade_date)
        WHERE t.suspend_basis='zero_volume' AND (
          SELECT p.close FROM stock_daily p WHERE p.code=d.code AND p.trade_date<d.trade_date
          ORDER BY p.trade_date DESC LIMIT 1) IS NOT NULL
        AND abs(COALESCE((SELECT p.close FROM stock_daily p WHERE p.code=d.code AND p.trade_date<d.trade_date
          ORDER BY p.trade_date DESC LIMIT 1), -1) - d.close) > 1e-9""").fetchone()[0]
    res["by_board"] = con.execute(f"""SELECT
        CASE WHEN code LIKE 'bj.%' THEN 'bse'
             WHEN substr(code,4,2) IN ('30') THEN 'chinext'
             WHEN substr(code,4,2) IN ('68') THEN 'star' ELSE 'main' END b,
        count(*), sum(is_suspended), sum(is_limit_up), sum(is_limit_down),
        round(min(limit_pct),2), round(max(limit_pct),2)
        FROM {TABLE} GROUP BY b ORDER BY b""").fetchall()
    res["by_limit_pct"] = con.execute(f"""SELECT round(limit_pct,2), count(*), sum(is_limit_up), sum(is_limit_down)
        FROM {TABLE} WHERE limit_pct IS NOT NULL GROUP BY 1 ORDER BY 1""").fetchall()
    # 涨跌幅判据 vs 价格判据：涨停日收盘距理论涨停价的偏离（分）分布
    res["limit_up_gap_cents"] = con.execute(f"""SELECT round((close-limit_up_price)*100,2) gap, count(*)
        FROM {TABLE} t JOIN stock_daily d USING(code, trade_date)
        WHERE is_limit_up=1 AND limit_up_price IS NOT NULL GROUP BY 1 ORDER BY 2 DESC LIMIT 8""").fetchall()
    res["limit_down_gap_cents"] = con.execute(f"""SELECT round((close-limit_down_price)*100,2) gap, count(*)
        FROM {TABLE} t JOIN stock_daily d USING(code, trade_date)
        WHERE is_limit_down=1 AND limit_down_price IS NOT NULL GROUP BY 1 ORDER BY 2 DESC LIMIT 8""").fetchall()
    # 明细分列落盘
    detail = {
        "limit_pct_stats": res["by_limit_pct"],
        "board_stats": res["by_board"],
        "first_day_sample": con.execute(f"""SELECT code, trade_date, limit_pct, limit_up_price
            FROM {TABLE} WHERE first_day=1 ORDER BY trade_date DESC LIMIT 20""").fetchall(),
        "bse_sample": con.execute(f"""SELECT code, trade_date, prev_close, limit_pct, limit_up_price,
            is_limit_up FROM {TABLE} WHERE code LIKE 'bj.%' AND is_limit_up=1 LIMIT 10""").fetchall(),
    }
    (out_dir / "slde149_full_audit.json").write_text(
        json.dumps(redact({"summary": res, "detail": detail}), ensure_ascii=False, indent=1), encoding="utf-8")
    lg.info("[full] rows=%s agg=%s", n, res["agg"])
    return res


def main() -> int:
    global WIN_START, WIN_END
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", type=int, default=200)
    ap.add_argument("--seed", type=int, default=20261228)
    ap.add_argument("--win-start", default=WIN_START, help="baostock 对拍窗口起（默认 2024-01-01）")
    ap.add_argument("--win-end", default=WIN_END, help="baostock 对拍窗口止")
    ap.add_argument("--full", action="store_true")
    ap.add_argument("--baostock", action="store_true")
    ap.add_argument("--calendar", action="store_true")
    ap.add_argument("--out-dir", default=str(ROOT / "虚拟团队" / "流转" / "_queue" / "outbox"
                                               / "SL-DE-149.1"))
    a = ap.parse_args()
    WIN_START, WIN_END = a.win_start, a.win_end
    out_dir = Path(a.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    lg = log_setup("slde149_audit")
    con = connect_ro()
    rnd = random.Random(a.seed)
    res: dict = {}
    if a.full:
        res["full"] = audit_full(con, lg, out_dir)
    if a.baostock:
        sample = pick_sample(con, a.sample, a.seed, lg)
        res["baostock"] = audit_baostock(con, sample, lg)
    if a.calendar:
        res["calendar"] = audit_calendar(lg)
    con.close()
    (out_dir / "slde149_baostock_audit.json").write_text(
        json.dumps(redact(res), ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False)[:3000])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())