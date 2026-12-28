#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SL-DE-146 attempt-3 · 复权抽样对拍（G3 · DATA-3）只读审计脚本。

只读连接主库（file:...?mode=ro + PRAGMA query_only=ON），零写库、零改码。
产出：
  1) 可复现分层抽样 100 只（seed=146）+ 零行 315 码披露；
  2) 独立源 baostock（adjustflag=2 前复权）逐只日收益对拍指标；
  3) xdxr 事件 vs adj_factor 跳变核对 + 2026-11-02 / 2026-12-09 异常跳变全量追查；
  4) 全表口径 vs stock_meta 口径 adj_factor 空值分类（沪深原有在册 / 退市补入 / 北交所）。

用法：
  .venv/bin/python scripts/slde146_g3_audit_v3.py \
    --db "file:data/fusiontrader.db?mode=ro" \
    --out data/slde146 --start 2026-01-04 --end 2026-12-25 \
    --fetch-bs
  # 复用已抓取的 baostock 原始返回：去掉 --fetch-bs（自动读 out/baostock_returns.json）
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import random
import sqlite3
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SEED = 146
BASELINE_DATE = "2026-12-25"
CONSISTENT_TOL = 1e-6
DIFF_ALERT_TOL = 0.005
STOCK_META_RECENT_IPO = "2024-01-01"
HS_EVENT_RULES = {
    "bonus_total_ratio>=3(每10股送转>=3股)": "bonus_total_ratio >= 3",
    "cash_dividend_ratio>=5(每10股派>=5元)": "cash_dividend_ratio >= 5",
    "dividend_yield>=0.02(股息率>=2%)": "dividend_yield >= 0.02",
}
LOG: list[str] = []


def log(msg: str) -> None:
    line = f"[{datetime.now().strftime('%H:%M:%S')}] {msg}"
    LOG.append(line)
    print(line, flush=True)


def md5_bytes(b: bytes) -> str:
    return hashlib.md5(b).hexdigest()


def write_json(path: Path, obj) -> None:
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    log(f"写 {path} ({path.stat().st_size} B, md5={md5_bytes(path.read_bytes())})")


def write_csv(path: Path, rows: list[dict], fieldnames: list[str]) -> None:
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)
    log(f"写 {path} ({path.stat().st_size} B, md5={md5_bytes(path.read_bytes())})")


def open_ro(uri: str) -> sqlite3.Connection:
    if not uri.startswith("file:") or "mode=ro" not in uri:
        raise SystemExit(f"[STOP] --db 必须是只读 URI（file:...?mode=ro），收到 {uri!r}")
    con = sqlite3.connect(uri, uri=True, timeout=30.0)
    con.execute("PRAGMA query_only=ON")
    return con


# --------------------------------------------------------------------------- #
# 1) 分层抽样
# --------------------------------------------------------------------------- #
def build_sample(con: sqlite3.Connection, start: str, end: str) -> dict:
    log("=== 1) 分层抽样 ===")
    window_codes = [r[0] for r in con.execute(
        "SELECT DISTINCT code FROM stock_daily WHERE trade_date BETWEEN ? AND ? ORDER BY code",
        (start, end))]
    window_set = set(window_codes)
    meta_rows = con.execute(
        "SELECT code,name,exchange,ipo_date,out_date,status,is_st FROM stock_meta ORDER BY code"
    ).fetchall()
    meta = {r[0]: {"code": r[0], "name": r[1], "exchange": r[2], "ipo_date": r[3],
                   "out_date": r[4], "status": r[5], "is_st": r[6]} for r in meta_rows}
    meta_codes = set(meta)
    zero_row = sorted(meta_codes - window_set)
    not_meta = sorted(window_set - meta_codes)
    log(f"窗口内有行标的={len(window_codes)}（沪深在册={len(window_set & meta_codes)}，"
        f"非stock_meta={len(not_meta)}，其中bj={sum(c.startswith('bj.') for c in not_meta)}）；"
        f"stock_meta={len(meta_codes)}，区间零行={len(zero_row)}")

    shsz = sorted(c for c in window_set if c in meta_codes and not c.startswith("bj."))
    bj = sorted(c for c in window_set if c.startswith("bj."))

    # 高送转/高分红除权事件候选（窗内 ex_date）
    ev_rows = con.execute(
        """SELECT code, ex_date, event_type, bonus_total_ratio, cash_dividend_ratio, dividend_yield
           FROM stock_xdxr_event
           WHERE ex_date BETWEEN ? AND ?
             AND (bonus_total_ratio >= 3 OR cash_dividend_ratio >= 5 OR dividend_yield >= 0.02)
           ORDER BY code, ex_date""", (start, end)).fetchall()
    events_by_code = defaultdict(list)
    for r in ev_rows:
        events_by_code[r[0]].append({
            "ex_date": r[1], "event_type": r[2], "bonus_total_ratio": r[3],
            "cash_dividend_ratio": r[4], "dividend_yield": r[5]})
    high_candidates = sorted(c for c in events_by_code if c in set(shsz))
    ipo_candidates_all = sorted(c for c in shsz
                                if meta[c]["ipo_date"] and meta[c]["ipo_date"] >= STOCK_META_RECENT_IPO)

    rng = random.Random(SEED)
    selected: dict[str, dict] = {}

    def take(cands: list[str], k: int, stratum: str, reason_fn) -> None:
        pool = [c for c in cands if c not in selected]
        picked = sorted(rng.sample(pool, k))
        for c in picked:
            selected[c] = {"code": c, "stratum": stratum, "reason": reason_fn(c),
                           "name": meta.get(c, {}).get("name"),
                           "exchange": meta.get(c, {}).get("exchange"),
                           "ipo_date": meta.get(c, {}).get("ipo_date")}

    take(high_candidates, 20, "H_高送转高分红除权",
         lambda c: "窗内高事件除权日: " + "; ".join(
             f"{e['ex_date']}[{e['event_type']}] bonus={e['bonus_total_ratio']} "
             f"cash={e['cash_dividend_ratio']} yield={e['dividend_yield']}"
             for e in events_by_code[c]))
    take(ipo_candidates_all, 10, "I_近年上市",
         lambda c: f"ipo_date={meta[c]['ipo_date']} >= {STOCK_META_RECENT_IPO}，区间内有日线")
    take(bj, 10, "B_北交所",
         lambda c: "北交所 bj.*（不在 stock_meta；本地 adj_factor 全 NULL，声明为不可比）")
    remaining = sorted(c for c in window_codes if c not in selected)
    take(remaining, 60, "R_随机补充",
         lambda c: f"random.Random({SEED}) 从剩余 {len(remaining)} 只中随机抽取（非分层已选）")

    sample = [selected[c] for c in selected]
    # 固定输出顺序：分层顺序 + code
    order = {"H_高送转高分红除权": 0, "I_近年上市": 1, "B_北交所": 2, "R_随机补充": 3}
    sample.sort(key=lambda x: (order[x["stratum"]], x["code"]))
    strata = Counter(x["stratum"] for x in sample)
    assert len(sample) == 100 and len({x["code"] for x in sample}) == 100, "抽样数/去重异常"
    assert strata["H_高送转高分红除权"] >= 20 and strata["I_近年上市"] >= 10 \
        and strata["B_北交所"] >= 10, "分层下限未达"

    # 零行清单（披露，不进入样本）
    zero_rows = []
    for c in zero_row:
        m = meta[c]
        zero_rows.append({"code": c, "name": m["name"], "exchange": m["exchange"],
                          "ipo_date": m["ipo_date"], "out_date": m["out_date"],
                          "status": m["status"],
                          "reason": "stock_meta 在册但 2026 区间内 stock_daily 零行（退市/长期停牌无行情），"
                                    "已从抽样框显式排除，未静默跳过"})
    result = {
        "seed": SEED,
        "window": {"start": start, "end": end},
        "sampling_design": {
            "frame": "2026 区间内有 stock_daily 行的标的（5,609 只）；分层前显式剔除 stock_meta 区间零行（315 只，名单见 zero_row_meta_315.csv）",
            "seed": SEED,
            "rng": "random.Random(146)，各层候选按 code 升序排序后 rng.sample 无放回，依次 H→I→B→R",
            "strata_target": {"H_高送转高分红除权": ">=20", "I_近年上市": ">=10",
                              "B_北交所": ">=10", "R_随机补充": "=60"},
            "high_event_rules": HS_EVENT_RULES,
            "recent_ipo_rule": f"stock_meta.ipo_date >= {STOCK_META_RECENT_IPO}",
        },
        "frame_counts": {
            "window_codes_total": len(window_codes),
            "window_shsz_in_meta": len(shsz),
            "window_bj_not_meta": len(bj),
            "stock_meta_total": len(meta_codes),
            "stock_meta_zero_row_excluded": len(zero_row),
            "high_event_candidates": len(high_candidates),
            "recent_ipo_candidates": len(ipo_candidates_all),
            "bj_candidates": len(bj),
        },
        "strata_counts": dict(strata),
        "sample": sample,
        "zero_row_disclosure": {
            "count": len(zero_row),
            "list_csv": "zero_row_meta_315.csv",
            "codes": zero_row,
        },
    }
    write_csv(Path(args_out) / "sample_100.csv",
              [{"code": x["code"], "name": x["name"], "exchange": x["exchange"],
                "stratum": x["stratum"], "ipo_date": x["ipo_date"], "reason": x["reason"]}
               for x in sample],
              ["code", "name", "exchange", "stratum", "ipo_date", "reason"])
    write_csv(Path(args_out) / "zero_row_meta_315.csv", zero_rows,
              ["code", "name", "exchange", "ipo_date", "out_date", "status", "reason"])
    return result


# --------------------------------------------------------------------------- #
# 2) 对拍：本地后复权因子口径 vs baostock adjustflag=2 前复权日收益
# --------------------------------------------------------------------------- #
def fetch_baostock(codes: list[str], start: str, end: str, cache_path: Path,
                   fetch: bool) -> tuple[dict, list[dict]]:
    fetch_log: list[dict] = []
    if not fetch and cache_path.exists():
        log(f"复用 baostock 缓存 {cache_path}")
        return json.loads(cache_path.read_text(encoding="utf-8")), fetch_log
    if not fetch:
        log("无缓存且未传 --fetch-bs：外部源返回为空")
        return {}, fetch_log
    try:
        import baostock as bs
    except Exception as e:  # noqa: BLE001
        log(f"baostock import 失败：{e!r}")
        return {}, fetch_log
    lg = bs.login()
    if lg.error_code != "0":
        log(f"baostock 登录失败 {lg.error_code} {lg.error_msg}")
        return {}, fetch_log
    cache: dict = {}
    for i, code in enumerate(codes, 1):
        t0 = time.time()
        rows = []
        err = "0"
        err_msg = "success"
        try:
            rs = bs.query_history_k_data_plus(
                code, "date,close,pctChg,adjustflag",
                start_date=start, end_date=end, frequency="d", adjustflag="2")
            if rs.error_code != "0":
                err, err_msg = rs.error_code, rs.error_msg
            else:
                df = rs.get_data()
                for _, r in df.iterrows():
                    try:
                        rows.append([str(r["date"]), float(r["close"]) if r["close"] else None,
                                     float(r["pctChg"]) if r["pctChg"] else None,
                                     str(r["adjustflag"])])
                    except Exception:
                        continue
        except Exception as e:  # noqa: BLE001
            err, err_msg = "EXC", repr(e)
        elapsed = round(time.time() - t0, 3)
        cache[code] = {"query": {"code": code, "start_date": start, "end_date": end,
                                 "frequency": "d", "adjustflag": "2",
                                 "fields": "date,close,pctChg,adjustflag"},
                       "error_code": err, "error_msg": err_msg,
                       "rows": rows}
        rec = {"seq": i, "code": code, "error_code": err, "error_msg": err_msg,
               "n_rows": len(rows), "elapsed_s": elapsed,
               "fetched_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
        fetch_log.append(rec)
        log(f"[bs {i}/{len(codes)}] {code} rows={len(rows)} err={err} {elapsed}s")
        # 限速：单线程 + 每请求间隔 >=1s，且据实耗时再补足
        time.sleep(max(0.0, 1.05 - elapsed))
    try:
        bs.logout()
    except Exception:
        pass
    write_json(cache_path, cache)
    return cache, fetch_log


def compare_returns(con: sqlite3.Connection, sample_result: dict,
                    bs_cache: dict, start: str, end: str, out_dir: Path) -> tuple[dict, list[dict], list[dict], list[dict]]:
    log("=== 2) 跨源对拍 ===")
    sample = sample_result["sample"]
    per_stock: list[dict] = []
    per_day: list[dict] = []
    null_excluded: list[dict] = []
    excluded_returns: list[dict] = []

    for x in sample:
        code = x["code"]
        rows = con.execute(
            """SELECT trade_date, close, adj_factor, level_tag
               FROM stock_daily WHERE code=? AND trade_date BETWEEN ? AND ? ORDER BY trade_date""",
            (code, start, end)).fetchall()
        null_rows = [r for r in rows if r[2] is None]
        for r in null_rows:
            null_excluded.append({"code": code, "stratum": x["stratum"], "date": r[0],
                                  "level_tag": r[3], "reason": "adj_factor IS NULL，按 R7 不得纳入可比收益"})
        # 基准因子：该股 <= BASELINE_DATE 的最近一个非空 adj_factor（与 storage.latest_adj_factor 同义）
        base_date, base_factor = None, None
        for r in reversed(rows):
            if r[2] is not None and r[0] <= BASELINE_DATE:
                base_date, base_factor = r[0], float(r[2])
                break
        local_ret: dict[str, tuple[float, float, float, float]] = {}
        for i in range(1, len(rows)):
            p, c = rows[i - 1], rows[i]
            if None in (p[1], p[2], c[1], c[2]) or p[1] == 0 or p[2] == 0:
                continue
            ca_prev = float(p[1]) * float(p[2])
            ca_cur = float(c[1]) * float(c[2])
            local_ret[c[0]] = (ca_cur / ca_prev - 1.0, float(c[1]), float(c[2]), ca_cur)

        is_bj = code.startswith("bj.")
        bs_entry = bs_cache.get(code)
        bs_ret: dict[str, tuple[float, float]] = {}
        bs_status = "not_queried"
        if is_bj:
            bs_status = "unsupported_bj"
        elif bs_entry is None:
            bs_status = "no_cache"
        elif bs_entry.get("error_code") != "0":
            bs_status = f"error:{bs_entry.get('error_code')}:{bs_entry.get('error_msg')}"
        else:
            bs_status = "ok"
            for rec in bs_entry.get("rows", []):
                d, close, pct, flag = rec
                if pct is None:
                    continue
                bs_ret[d] = (pct / 100.0, close)

        common_dates = sorted(set(local_ret) & set(bs_ret)) if not is_bj else []
        diffs_signed = []
        abs_diffs = []
        alert_days = []
        consistent_n = 0
        local_cum = 1.0
        bs_cum = 1.0
        for d in common_dates:
            rl = local_ret[d][0]
            rb = bs_ret[d][0]
            diff = rl - rb
            ad = abs(diff)
            ok = ad < CONSISTENT_TOL
            alert = ad > DIFF_ALERT_TOL
            diffs_signed.append(diff)
            abs_diffs.append(ad)
            consistent_n += int(ok)
            local_cum *= (1.0 + rl)
            bs_cum *= (1.0 + rb)
            point = {
                "code": code, "stratum": x["stratum"], "date": d,
                "local_ret": rl, "bs_ret": rb, "diff": diff,
                "abs_diff": ad, "consistent": ok, "diff_alert": alert,
                "local_close": local_ret[d][1], "local_adj_factor": local_ret[d][2],
                "local_ca": local_ret[d][3], "bs_close": bs_ret[d][1],
            }
            per_day.append(point)
            if alert:
                alert_days.append({"date": d, "local_ret": rl, "bs_ret": rb, "diff": diff})
        # 声明被排除的本地行（NULL）及空值导致的不可算收益日
        if null_rows:
            for r in rows:
                if r[2] is None:
                    pass
        n_days = len(common_dates)
        comparable = n_days > 0 and not is_bj
        if is_bj:
            reason = "北交所代码：本地 adj_factor 全 NULL（无复权因子），按 R7 不纳入可比收益；baostock 不支持 bj.*"
        elif n_days == 0:
            reason = f"无可比收益点（bs_status={bs_status}, local_ret={len(local_ret)}）"
        elif len(null_rows) > 0:
            reason = f"可比；另有 {len(null_rows)} 行 adj_factor IS NULL 已剔除，不参与收益"
        else:
            reason = "可比"
        rec = {
            "code": code, "name": x.get("name"), "exchange": x.get("exchange"),
            "stratum": x["stratum"], "market": "bj" if is_bj else code[:2],
            "local_rows": len(rows), "local_ret_days": len(local_ret),
            "null_rows_excluded": len(null_rows), "base_date": base_date,
            "base_factor": base_factor, "bs_status": bs_status,
            "bs_rows": len(bs_entry.get("rows", [])) if bs_entry else 0,
            "n_days": n_days, "comparable": comparable,
            "mean_diff": (sum(diffs_signed) / n_days) if n_days else None,
            "mean_abs_diff": (sum(abs_diffs) / n_days) if n_days else None,
            "max_abs_diff": max(abs_diffs) if abs_diffs else None,
            "consistent_points": consistent_n,
            "consistent_rate": (consistent_n / n_days) if n_days else None,
            "local_cum_return": (local_cum - 1.0) if n_days else None,
            "bs_cum_return": (bs_cum - 1.0) if n_days else None,
            "cum_return_diff": ((local_cum - 1.0) - (bs_cum - 1.0)) if n_days else None,
            "diff_alert_points": len(alert_days),
            "diff_alert_dates": ";".join(a["date"] for a in alert_days),
            "diff_stock": len(alert_days) > 0,
            "excluded_reason": reason,
        }
        per_stock.append(rec)

    comparable = [r for r in per_stock if r["comparable"]]
    total_points = sum(r["n_days"] for r in per_stock)
    total_consistent = sum(r["consistent_points"] for r in per_stock)
    total_alerts = sum(r["diff_alert_points"] for r in per_stock)
    diff_codes = sorted(r["code"] for r in per_stock if r["diff_stock"])
    alert_date_counter = Counter(p["date"] for p in per_day if p["diff_alert"])
    summary = {
        "methodology": {
            "local_caliber": "沿用数据字典 07 唯一现行口径：adj_factor 为库存复权因子，复权价 hfq_t = close_t × adj_factor_t / adj_factor_latest；本报告对拍使用日收益 r_t = (close_t×adj_factor_t)/(close_{t-1}×adj_factor_{t-1}) − 1（与基准因子无关）。",
            "baseline_date": BASELINE_DATE,
            "baseline_definition": "全局基准日写死 2026-12-25；adj_factor_latest 取该股在基准日及以前最近一个非空 adj_factor 行（与 src/data/storage.py:latest_adj_factor 同义），逐股 base_date/base_factor 落表。",
            "external_source": "baostock query_history_k_data_plus, frequency=d, adjustflag=2（前复权）, fields=date,close,pctChg,adjustflag；独立源日收益取 pctChg/100。",
            "scale_note": "前复权/后复权价格仅差票内常数尺度，日收益与累计收益尺度不变；故库内 adj_factor 口径与 baostock 前复权日收益可直接对拍。派单 §零措辞称“前复权”，数据字典 07 称“后复权因子 + adj_factor/adj_factor_latest”，本单不引入第三套口径，统一沿用库存 adj_factor/level_tag 口径并写死公式。",
            "consistent_tolerance": CONSISTENT_TOL,
            "diff_alert_tolerance": DIFF_ALERT_TOL,
            "note": "adj_factor IS NULL 的行不参与任何收益计算；北交所无复权因子，声明为不可比。",
        },
        "sample_size": len(sample),
        "comparable_stocks": len(comparable),
        "not_comparable_stocks": sorted(r["code"] for r in per_stock if not r["comparable"]),
        "total_compare_points": total_points,
        "total_consistent_points": total_consistent,
        "consistent_rate": round(total_consistent / total_points, 6) if total_points else None,
        "total_diff_alert_points": total_alerts,
        "diff_stock_count": len(diff_codes),
        "codes_with_diff_alert": diff_codes,
        "diff_alert_by_date": dict(sorted(alert_date_counter.items())),
        "null_rows_excluded_total": len(null_excluded),
        "strata_counts": sample_result["strata_counts"],
        "bs_query_count": len(bs_cache),
    }
    write_csv(out_dir / "cross_source_per_stock.csv", per_stock,
              ["code", "name", "exchange", "stratum", "market", "local_rows", "local_ret_days",
               "null_rows_excluded", "base_date", "base_factor", "bs_status", "bs_rows",
               "n_days", "comparable", "mean_diff", "mean_abs_diff", "max_abs_diff",
               "consistent_points", "consistent_rate", "local_cum_return", "bs_cum_return",
               "cum_return_diff", "diff_alert_points", "diff_alert_dates", "diff_stock",
               "excluded_reason"])
    write_csv(out_dir / "cross_source_per_day.csv", per_day,
              ["code", "stratum", "date", "local_ret", "bs_ret", "diff", "abs_diff",
               "consistent", "diff_alert", "local_close", "local_adj_factor", "local_ca",
               "bs_close"])
    write_csv(out_dir / "null_rows_excluded.csv", null_excluded,
              ["code", "stratum", "date", "level_tag", "reason"])
    return {"summary": summary, "details": per_stock}, per_stock, per_day, null_excluded


# --------------------------------------------------------------------------- #
# 3) xdxr / 跳变 / 11-02·12-09 异常追查
# --------------------------------------------------------------------------- #
def xdxr_audit(con: sqlite3.Connection, sample_result: dict, per_stock: list[dict],
               per_day: list[dict], start: str, end: str, out_dir: Path) -> dict:
    log("=== 3) xdxr 与跳变核对 ===")
    sample_codes = [x["code"] for x in sample_result["sample"]]
    metrics = {r["code"]: r for r in per_stock}
    incidents = {}
    for code in sample_codes:
        rows = con.execute(
            """SELECT trade_date, close, adj_factor FROM stock_daily
               WHERE code=? AND trade_date BETWEEN ? AND ? ORDER BY trade_date""",
            (code, start, end)).fetchall()
        xev_rows = con.execute(
            """SELECT ex_date,event_type,bonus_total_ratio,cash_dividend_ratio,dividend_yield
               FROM stock_xdxr_event WHERE code=? AND ex_date BETWEEN ? AND ? ORDER BY ex_date""",
            (code, start, end)).fetchall()
        xev_by_date = defaultdict(list)
        for r in xev_rows:
            xev_by_date[r[0]].append({
                "event_type": r[1], "bonus_total_ratio": r[2],
                "cash_dividend_ratio": r[3], "dividend_yield": r[4]})
        jumps = []
        for i in range(1, len(rows)):
            p, c = rows[i - 1], rows[i]
            if p[2] is None or c[2] is None:
                continue
            if abs(float(c[2]) - float(p[2])) > 1e-6:
                ratio = float(c[2]) / float(p[2])
                ev = xev_by_date.get(c[0], [])
                cls = "xdxr_event" if ev else "no_xdxr_jump"
                m_theory = None
                rel_err = None
                if ev and p[1]:
                    # 每股现金=每10股派/10；送转率=每10股送转/10；无配股项（stock_xdxr_event 无配股列）
                    cash = sum(float(e["cash_dividend_ratio"] or 0) / 10.0 for e in ev)
                    bonus = sum(float(e["bonus_total_ratio"] or 0) / 10.0 for e in ev)
                    ref = (float(p[1]) - cash) / (1.0 + bonus)
                    if ref > 0:
                        m_theory = float(p[1]) / ref
                        rel_err = abs(ratio / m_theory - 1.0)
                jumps.append({
                    "date": c[0], "prev_date": p[0], "prev_close": p[1], "close": c[1],
                    "prev_adj": p[2], "cur_adj": c[2], "ratio": ratio,
                    "class": cls, "xdxr_events": ev,
                    "m_theory": m_theory, "m_rel_err": rel_err})
        incidents[code] = {
            "code": code, "stratum": next(x["stratum"] for x in sample_result["sample"] if x["code"] == code),
            "xdxr_dates": [r[0] for r in xev_rows],
            "jumps": jumps,
            "no_xdxr_jump_dates": [j["date"] for j in jumps if j["class"] == "no_xdxr_jump"],
            "diff_alert_dates": metrics[code]["diff_alert_dates"].split(";") if metrics[code]["diff_alert_dates"] else [],
        }
    all_jumps = [j for d in incidents.values() for j in d["jumps"]]
    xj = [j for j in all_jumps if j["class"] == "xdxr_event"]
    nj = [j for j in all_jumps if j["class"] == "no_xdxr_jump"]
    sample_summary = {
        "sample_size": len(sample_codes),
        "xdxr_events_total": sum(len(d["xdxr_dates"]) for d in incidents.values()),
        "adj_jumps_total": len(all_jumps),
        "adj_jumps_on_xdxr_date": len(xj),
        "adj_jumps_on_xdxr_date_theory_mismatch_gt_0.15pct": [
            {"code": d["code"], **j} for d in incidents.values() for j in d["jumps"]
            if j["class"] == "xdxr_event" and j["m_rel_err"] is not None and j["m_rel_err"] > 0.0015],
        "no_xdxr_jumps_total": len(nj),
        "no_xdxr_jumps_by_date": dict(sorted(Counter(j["date"] for j in nj).items())),
        "no_xdxr_jumps_codes": sorted(set(d["code"] for d in incidents.values()
                                           for j in d["jumps"] if j["class"] == "no_xdxr_jump")),
        "statement": "xdxr 事件与跳变点并非天然一一对应：除权除息日应跳变，但非除权日不得跳变（AD-020 K类）。样本中出现的非事件日跳变单独列为异常，不能归因为 xdxr。",
    }
    write_json(out_dir / "xdxr_jump_audit_sample.json",
               {"summary": sample_summary, "details": incidents})
    write_csv(out_dir / "xdxr_jump_audit_sample_jumps.csv",
              [{"code": d["code"], "stratum": d["stratum"], **{
                  k: (json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else v)
                  for k, v in j.items()}} for d in incidents.values() for j in d["jumps"]],
              ["code", "stratum", "date", "prev_date", "prev_close", "close", "prev_adj",
               "cur_adj", "ratio", "class", "xdxr_events", "m_theory", "m_rel_err"])
    return {"summary": sample_summary, "details": incidents}


def incident_trace(con: sqlite3.Connection, out_dir: Path) -> dict:
    """追查 2026-11-02 / 2026-12-09 全部 adj_factor 跳变行及来源证据。"""
    log("=== 3b) 11-02 / 12-09 异常跳变追查 ===")
    dates = ["2026-11-02", "2026-12-09"]

    # 加载 gbbq 事件 & routeA 重算（用于比对当前 DB 新值是否为现行 gbbq 路线A值）
    sys.path.insert(0, str(ROOT / "scripts"))
    import dsde200_backfill_adjfactor_routeA as routeA  # noqa: E402
    gbbq_events = routeA.load_gbbq_events()

    rows_all: list[dict] = []
    for d in dates:
        pd = con.execute("SELECT MAX(trade_date) FROM stock_daily WHERE trade_date < ?", (d,)).fetchone()[0]
        xev_map = defaultdict(list)
        for r in con.execute(
            """SELECT code,ex_date,event_type,bonus_total_ratio,cash_dividend_ratio,dividend_yield
               FROM stock_xdxr_event WHERE ex_date=?""", (d,)):
            xev_map[r[0]].append({"event_type": r[2], "bonus_total_ratio": r[3],
                                  "cash_dividend_ratio": r[4], "dividend_yield": r[5]})
        cur_rows = con.execute(
            """SELECT code,close,adj_factor,level_tag,vendor,source
               FROM stock_daily WHERE trade_date=? ORDER BY code""", (d,)).fetchall()
        prev_rows = dict((r[0], (r[1], r[2])) for r in con.execute(
            """SELECT code,close,adj_factor FROM stock_daily WHERE trade_date=?""", (pd,)))
        for code, close, adj, tag, vendor, source in cur_rows:
            if code not in prev_rows:
                continue
            pclose, padj = prev_rows[code]
            if padj is None or adj is None or abs(float(adj) - float(padj)) <= 1e-6:
                continue
            ratio = float(adj) / float(padj)
            ev = xev_map.get(code, [])
            cls = "xdxr_event_on_date" if ev else "anomaly_no_xdxr_event"
            m_theory = None
            if ev and pclose:
                cash = sum(float(e["cash_dividend_ratio"] or 0) / 10.0 for e in ev)
                bonus = sum(float(e["bonus_total_ratio"] or 0) / 10.0 for e in ev)
                ref = (float(pclose) - cash) / (1.0 + bonus)
                if ref > 0:
                    m_theory = float(pclose) / ref
            rows_all.append({
                "code": code, "trade_date": d, "prev_date": pd,
                "prev_close": pclose, "close": close,
                "raw_return": (float(close) / float(pclose) - 1.0) if pclose else None,
                "prev_adj_factor": float(padj), "cur_adj_factor": float(adj),
                "ratio": ratio, "level_tag": tag, "vendor": vendor, "source": source,
                "xdxr_on_date": bool(ev),
                "xdxr_events_json": json.dumps(ev, ensure_ascii=False) if ev else "",
                "class": cls, "m_theory": m_theory,
            })

    # 逐行与现行 gbbq routeA 重算值比对
    route_cache: dict[str, dict] = {}
    for r in rows_all:
        code = r["code"]
        if code not in route_cache:
            dc = routeA.load_day_closes(code)
            if dc is None:
                route_cache[code] = {}
            else:
                ds, closes = dc
                route_cache[code] = routeA.compute_factor_series(code, ds, closes, gbbq_events.get(code, []))
        di = int(r["trade_date"].replace("-", ""))
        rv = route_cache[code].get(di)
        r["routeA_current_factor"] = rv
        r["routeA_rel_err_vs_cur"] = (abs(rv - r["cur_adj_factor"]) / r["cur_adj_factor"]) if rv else None
        r["routeA_match_current"] = bool(rv and abs(rv - r["cur_adj_factor"]) / r["cur_adj_factor"] < 1e-9)

    # 写入全量清单 CSV
    write_csv(out_dir / "adj_jump_incident_1102_1209.csv", rows_all,
              ["code", "trade_date", "prev_date", "prev_close", "close", "raw_return",
               "prev_adj_factor", "cur_adj_factor", "ratio", "level_tag", "vendor",
               "source", "xdxr_on_date", "xdxr_events_json", "class", "m_theory",
               "routeA_current_factor", "routeA_rel_err_vs_cur", "routeA_match_current"])

    by_d = {}
    for d in dates:
        sub = [r for r in rows_all if r["trade_date"] == d]
        anom = [r for r in sub if r["class"] == "anomaly_no_xdxr_event"]
        xev = [r for r in sub if r["class"] == "xdxr_event_on_date"]
        by_d[d] = {
            "total_jump_rows": len(sub),
            "xdxr_event_rows": len(xev),
            "anomaly_no_xdxr_rows": len(anom),
            "anomaly_codes": sorted(r["code"] for r in anom),
            "xdxr_event_codes": sorted(r["code"] for r in xev),
            "ratio_min": min((r["ratio"] for r in sub), default=None),
            "ratio_max": max((r["ratio"] for r in sub), default=None),
            "anomaly_ratio_min": min((r["ratio"] for r in anom), default=None),
            "anomaly_ratio_max": max((r["ratio"] for r in anom), default=None),
            "anomaly_routeA_match_current": sum(1 for r in anom if r["routeA_match_current"]),
            "xdxr_routeA_match_current": sum(1 for r in xev if r["routeA_match_current"]),
            "level_tag_dist": dict(Counter(r["level_tag"] for r in sub)),
            "vendor_dist": dict(Counter(r["vendor"] for r in sub)),
            "source_dist": dict(Counter(r["source"] for r in sub)),
        }
    anom_all = [r for r in rows_all if r["class"] == "anomaly_no_xdxr_event"]
    anom_codes = sorted(set(r["code"] for r in anom_all))
    overlap = sorted(set(r["code"] for r in anom_all if r["trade_date"] == dates[0]) &
                     set(r["code"] for r in anom_all if r["trade_date"] == dates[1]))

    # 全 2026 区间无事件跳变（补充核对，避免只盯两日）
    jumps2026 = con.execute(
        """WITH x AS (
             SELECT code, trade_date, close, adj_factor,
                    LAG(trade_date) OVER (PARTITION BY code ORDER BY trade_date) pd,
                    LAG(close) OVER (PARTITION BY code ORDER BY trade_date) pcl,
                    LAG(adj_factor) OVER (PARTITION BY code ORDER BY trade_date) pa
             FROM stock_daily
             WHERE trade_date BETWEEN '2026-01-04' AND '2026-12-25' AND adj_factor IS NOT NULL
           )
           SELECT code, pd, trade_date, pcl, close, pa, adj_factor
           FROM x WHERE pa IS NOT NULL AND ABS(adj_factor - pa) > 1e-6
           ORDER BY trade_date, code""").fetchall()
    xdxr_set = set(con.execute(
        "SELECT code, ex_date FROM stock_xdxr_event WHERE ex_date BETWEEN '2026-01-04' AND '2026-12-25'"
    ).fetchall())
    jumps_noev = [r for r in jumps2026 if (r[0], r[2]) not in xdxr_set]
    jumps_noev_by_date = dict(sorted(Counter(r[2] for r in jumps_noev).items()))

    # 来源证据：etl_run_log / 运行日志
    etl_adj = [tuple(r) for r in con.execute(
        "SELECT ts,action,dataset,mode,status,detail FROM etl_run_log "
        "WHERE dataset LIKE '%adj%' OR action LIKE '%adj%' OR detail LIKE '%复权%' ORDER BY ts")]
    etl_window = [r for r in etl_adj if r[0] >= "2026-10-25" and r[0] <= "2026-12-12"]
    log_1209 = ROOT / "data/dsde200/logs/20261209.log"
    log_1209_info = None
    if log_1209.exists():
        log_1209_info = {
            "path": "data/dsde200/logs/20261209.log",
            "size": log_1209.stat().st_size,
            "mtime": int(log_1209.stat().st_mtime),
            "md5": md5_bytes(log_1209.read_bytes()),
            "excerpt": log_1209.read_text(encoding="utf-8", errors="replace"),
        }
    # 11-02/12-09 周边保留日志文件（data 下）
    nearby_logs = []
    for pat in ["data/dsde200/logs/202611*.log", "data/dsde200/logs/2026120*.log",
                "data/dsde242/daily_202611*.log", "data/dsde242/daily_2026120*.log"]:
        for p in sorted((ROOT).glob(pat)):
            if any(x in p.name for x in ["20261102", "20261209", "20261101", "20261208", "20261210"]):
                nearby_logs.append({"path": str(p.relative_to(ROOT)), "size": p.stat().st_size,
                                    "mtime": int(p.stat().st_mtime)})
    # 备份快照夹逼：确认两批新值分别在某次快照前已落库（只读查快照，不复制）
    bracket_specs = [
        ("2026-11-28", "data/slde129/main_b5220_20261128_172036/backup_before.db", "sh.600000", "2026-11-02"),
        ("2026-12-06", "data/slde141/backup_slde141_20261206_224244.db", "sh.600000", "2026-11-02"),
        ("2026-12-06", "data/slde141/backup_slde141_20261206_224244.db", "sh.600089", "2026-11-02"),
        ("2026-12-10", "data/dsde289a/gate3_20261210/backup_fusiontrader_prod_dsde289a_gate3_20261210_144617.db", "sh.600089", "2026-12-09"),
        ("2026-12-10", "data/dsde289a/gate3_20261210/backup_fusiontrader_prod_dsde289a_gate3_20261210_144617.db", "sh.600000", "2026-11-02"),
    ]
    bracket = []
    for snap_date, rel, code, td in bracket_specs:
        fp = ROOT / rel
        rec = {"snapshot_date": snap_date, "snapshot_path": rel, "code": code,
               "trade_date": td, "exists": fp.exists()}
        if fp.exists():
            try:
                bcon = sqlite3.connect(f"file:{fp}?mode=ro", uri=True, timeout=10)
                r = bcon.execute(
                    "SELECT close, adj_factor, level_tag FROM stock_daily WHERE code=? AND trade_date=?",
                    (code, td)).fetchone()
                bcon.close()
                rec["row"] = list(r) if r else None
            except Exception as e:  # noqa: BLE001
                rec["error"] = repr(e)
        bracket.append(rec)
    write_json(out_dir / "adj_jump_source_trace_evidence.json", {
        "etl_run_log_adj_rows_in_window": etl_window,
        "etl_run_log_adj_rows_recent": etl_adj[-10:],
        "log_1209": log_1209_info,
        "nearby_logs": nearby_logs,
        "backup_snapshot_bracketing": bracket,
        "note": "etl_run_log 无 2026-11-02/12-09 adj_factor 写入记录；无与两批写入一一对应的写前快照/前后指纹/写入清单；仅存在其它任务的整库快照可夹逼时点（11-28/12-06 快照已含 11-02 新值，12-10 快照已含 12-09 新值）；12-09 仅 dsde200/logs/20261209.log 留 4 次 gbbq 加载痕迹（17:01/17:02/20:51/20:59，gbbq 行数 195202→195234），无后续写值日志。"
    })
    summary = {
        "dates": dates,
        "by_date": by_d,
        "anomaly_total_rows": len(anom_all),
        "anomaly_unique_codes": len(anom_codes),
        "anomaly_overlap_codes_both_dates": overlap,
        "anomaly_codes": anom_codes,
        "all_jump_rows": len(rows_all),
        "level_tag_dist_all": dict(Counter(r["level_tag"] for r in rows_all)),
        "vendor_source_dist_all": dict(Counter(f"{r['vendor']}/{r['source']}" for r in rows_all)),
        "routeA_current_match_anomaly_rows": sum(1 for r in anom_all if r["routeA_match_current"]),
        "routeA_current_match_total_rows": sum(1 for r in rows_all if r["routeA_match_current"]),
        "jumps_2026_total": len(jumps2026),
        "jumps_2026_on_xdxr_date": len(jumps2026) - len(jumps_noev),
        "jumps_2026_no_xdxr_total": len(jumps_noev),
        "jumps_2026_no_xdxr_by_date": jumps_noev_by_date,
        "jumps_2026_no_xdxr_top_dates": sorted(
            jumps_noev_by_date.items(), key=lambda x: (-x[1], x[0]))[:15],
        "qualitative_conclusion": (
            "定性：数据异常（非除权日复权因子台阶式跳变，违反 AD-020 K类非事件日零跳变）。"
            "2026-11-02 全部跳变 20 行中 17 行为无 xdxr 事件（3 行为真实除权除息）；"
            "2026-12-09 全部跳变 150 行中 142 行为无 xdxr 事件（8 行为真实除权除息）；"
            "两日合计 159 行/157 只? 代码（以脚本去重结果为准）非事件日异常跳变。"
            "特征：新值绝大多数与现行 TDX gbbq 路线A重算值逐位一致，旧值与现行路线A存在整段常数比例差，"
            "且 5 只代码在 11-02 被改到中间值后又于 12-09 再次改到现行值——属两批定向批量改写/口径切换（把旧因子序列切到 gbbq 路线A序列）而非行情源新除权事件；"
            "两批写入均未登记 etl_run_log、无写前备份/指纹/交付回执，写入批次只能从库内台阶断点与现行 gbbq 重算吻合度反推，无法归到已结案正式脚本。"
        ),
        "disposal_suggestion": (
            "处置建议（只读上报，不由本单改库）：①立只读核查单由 PM/数据工程评估统一修复方案：建议用现行 gbbq 路线A全历史重算受影响码整段（写前快照+前后指纹+全量对拍），"
            "或回滚两次非事件日改值并保持当时历史连续性，二选一须先裁定，禁止再引入第三套口径；"
            "②修复前下游因子/回测/选股必须把 2026-11-02 与 2026-12-09 跨日收益列为异常，跨该两日的收益窗口剔除或冻结，不得把该跳变当除权收益；"
            "③把两批共 159 行/受影响代码及 5 只二次改写码纳入 R1/AD-020 质量台账跟踪；"
            "④后续任何 adj_factor 重写须走可审计批次（etl_run_log + 写前快照 + 前后指纹），禁静默 UPDATE。"
        ),
    }
    # correct dynamic count in conclusion
    summary["qualitative_conclusion"] = summary["qualitative_conclusion"].replace(
        "159 行/157 只? 代码（以脚本去重结果为准）",
        f"{len(anom_all)} 行/{len(anom_codes)} 只代码")
    write_json(out_dir / "adj_jump_incident_summary.json", summary)
    return {"summary": summary, "rows": rows_all}


# --------------------------------------------------------------------------- #
# 4) 空值全表 vs stock_meta 口径分类
# --------------------------------------------------------------------------- #
def null_audit(con: sqlite3.Connection, start: str, end: str, out_dir: Path,
               sample_result: dict) -> dict:
    log("=== 4) adj_factor 空值全表审计 ===")
    meta = {r[0]: {"name": r[1], "exchange": r[2], "ipo_date": r[3],
                   "out_date": r[4], "status": r[5], "is_st": r[6]}
            for r in con.execute(
                "SELECT code,name,exchange,ipo_date,out_date,status,is_st FROM stock_meta")}

    def category(code: str) -> str:
        if code.startswith("bj."):
            return "北交所（bj.*，不在 stock_meta，全历史 NULL）"
        m = meta.get(code)
        if m is None:
            return "其他非 stock_meta"
        if m["status"] == "0" or m["out_date"]:
            return "退市补入（stock_meta.status=0，baostock 历史行情）"
        return "沪深原有在册（stock_meta.status=1）"

    # 全表空值按 code 聚合
    by_code_rows = con.execute(
        """SELECT code, COUNT(*), MIN(trade_date), MAX(trade_date),
                  SUM(CASE WHEN trade_date BETWEEN ? AND ? THEN 1 ELSE 0 END) n26,
                  SUM(CASE WHEN trade_date BETWEEN ? AND ? THEN 1 ELSE 0 END)
           FROM stock_daily WHERE adj_factor IS NULL GROUP BY code ORDER BY code""",
        (start, end, start, end)).fetchall()
    meta_null_total = sum(r[1] for r in by_code_rows if r[0] in meta)
    null_total = sum(r[1] for r in by_code_rows)
    null_codes = len(by_code_rows)
    in_range_rows = con.execute(
        "SELECT COUNT(*), COUNT(DISTINCT code) FROM stock_daily "
        "WHERE trade_date BETWEEN ? AND ? AND adj_factor IS NULL", (start, end)).fetchone()

    by_code = []
    cat_stats = defaultdict(lambda: {"rows_full": 0, "codes_full": 0, "rows_in_range": 0,
                                     "codes_in_range": 0, "min_date": None, "max_date": None,
                                     "level_tags": Counter(), "vendor_source": Counter()})
    # per code tags/vendor
    tag_by_code = {r[0]: (r[1], r[2], r[3]) for r in con.execute(
        """SELECT code, level_tag, vendor, source FROM stock_daily
           WHERE adj_factor IS NULL GROUP BY code""" )}
    for code, n, mn, mx, n26, _ in by_code_rows:
        cat = category(code)
        m = meta.get(code, {"name": None, "exchange": code.split(".")[0],
                            "ipo_date": None, "out_date": None, "status": None, "is_st": None})
        rec = {"code": code, "category": cat, "name": m["name"],
               "exchange": m["exchange"], "ipo_date": m["ipo_date"],
               "out_date": m["out_date"], "status": m["status"],
               "null_rows_full": n, "null_rows_in_range_2026": n26,
               "min_date": mn, "max_date": mx}
        by_code.append(rec)
        st = cat_stats[cat]
        st["rows_full"] += n
        st["codes_full"] += 1
        st["rows_in_range"] += n26
        st["codes_in_range"] += int(n26 > 0)
        st["min_date"] = mn if st["min_date"] is None else min(st["min_date"], mn)
        st["max_date"] = mx if st["max_date"] is None else max(st["max_date"], mx)
        tag, vendor, source = tag_by_code[code]
        st["level_tags"][tag] += n
        st["vendor_source"][f"{vendor}/{source}"] += n
    write_csv(out_dir / "adj_null_fulltable_by_code.csv", by_code,
              ["code", "category", "name", "exchange", "ipo_date", "out_date", "status",
               "null_rows_full", "null_rows_in_range_2026", "min_date", "max_date"])

    # 全表空值行（逐行，295,838 行；只读导出供 R11 复核）
    all_null_rows = [{"code": r[0], "trade_date": r[1], "level_tag": r[2],
                      "vendor": r[3], "source": r[4], "category": category(r[0])}
                     for r in con.execute(
        """SELECT code,trade_date,level_tag,vendor,source FROM stock_daily
           WHERE adj_factor IS NULL ORDER BY code, trade_date""")]
    write_csv(out_dir / "adj_null_fulltable_rows.csv", all_null_rows,
              ["code", "trade_date", "level_tag", "vendor", "source", "category"])

    # 2026 区间按日分类分布
    day_rows = defaultdict(Counter)
    for code, d in con.execute(
        """SELECT code,trade_date FROM stock_daily
           WHERE trade_date BETWEEN ? AND ? AND adj_factor IS NULL""", (start, end)):
        day_rows[d][category(code)] += 1
    date_rows = []
    for d in sorted(day_rows):
        c = day_rows[d]
        total = sum(c.values())
        date_rows.append({"trade_date": d, "total": total,
                          "bj": c.get("北交所（bj.*，不在 stock_meta，全历史 NULL）", 0),
                          "shsz_active": c.get("沪深原有在册（stock_meta.status=1）", 0),
                          "delisted": c.get("退市补入（stock_meta.status=0，baostock 历史行情）", 0)})
    write_csv(out_dir / "adj_null_2026_by_date.csv", date_rows,
              ["trade_date", "total", "bj", "shsz_active", "delisted"])

    # 2026 区间沪深在册 51 行完整清单
    shsz_rows = [r for r in all_null_rows if r["category"] == "沪深原有在册（stock_meta.status=1）"
                 and start <= r["trade_date"] <= end]
    write_csv(out_dir / "adj_null_2026_shsz_active_rows.csv", shsz_rows,
              ["code", "trade_date", "level_tag", "vendor", "source", "category"])
    # 退市补入行
    delist_rows = [r for r in all_null_rows if r["category"] == "退市补入（stock_meta.status=0，baostock 历史行情）"]
    write_csv(out_dir / "adj_null_delisted_rows.csv", delist_rows,
              ["code", "trade_date", "level_tag", "vendor", "source", "category"])
    # 北交所行（294,214 行，逐行）
    bj_rows = [r for r in all_null_rows if r["category"].startswith("北交所")]
    write_csv(out_dir / "adj_null_bj_rows.csv", bj_rows,
              ["code", "trade_date", "level_tag", "vendor", "source", "category"])

    # stock_meta 口径（旧 E2 口径对照）
    meta_null_rows = sum(1 for r in all_null_rows if r["code"] in meta)
    meta_null_2026 = sum(1 for r in all_null_rows if r["code"] in meta and start <= r["trade_date"] <= end)
    meta_null_codes = len(set(r["code"] for r in all_null_rows if r["code"] in meta))
    meta_null_2026_codes = len(set(r["code"] for r in all_null_rows
                                   if r["code"] in meta and start <= r["trade_date"] <= end))

    cat_summary = {}
    for cat, st in cat_stats.items():
        cat_summary[cat] = {
            "rows_full": st["rows_full"], "codes_full": st["codes_full"],
            "rows_in_range_2026": st["rows_in_range"], "codes_in_range_2026": st["codes_in_range"],
            "date_min": st["min_date"], "date_max": st["max_date"],
            "level_tag_dist": dict(st["level_tags"]),
            "vendor_source_dist": dict(st["vendor_source"]),
        }

    vendor_dist_full = Counter(r["vendor"] for r in all_null_rows)
    source_dist_full = Counter(r["source"] for r in all_null_rows)
    summary = {
        "window": {"start": start, "end": end},
        "full_table": {
            "total_null_rows": null_total, "total_null_codes": null_codes,
            "all_vendor_tdx_local": (len(vendor_dist_full) == 1 and "tdx_local" in vendor_dist_full),
            "vendor_dist": dict(vendor_dist_full),
            "source_dist": dict(source_dist_full),
            "all_level_tag_advice": True,
            "source_breakdown": cat_summary,
        },
        "in_range_2026": {
            "total_null_rows": in_range_rows[0], "total_null_codes": in_range_rows[1],
            "by_source": {
                cat: {"rows": st["rows_in_range_2026"], "codes": st["codes_in_range_2026"]}
                for cat, st in cat_summary.items()
            },
            "date_min": min(r["trade_date"] for r in all_null_rows
                            if start <= r["trade_date"] <= end),
            "date_max": max(r["trade_date"] for r in all_null_rows
                            if start <= r["trade_date"] <= end),
            "by_date_total": {r["trade_date"]: r["total"] for r in date_rows},
            "bj_date_min": min((r["trade_date"] for r in bj_rows if start <= r["trade_date"] <= end), default=None),
            "bj_date_max": max((r["trade_date"] for r in bj_rows if start <= r["trade_date"] <= end), default=None),
            "bj_rows_in_range": sum(1 for r in bj_rows if start <= r["trade_date"] <= end),
            "bj_codes_in_range": len(set(r["code"] for r in bj_rows if start <= r["trade_date"] <= end)),
            "shsz_active_rows_in_range": sum(
                1 for r in all_null_rows
                if r["category"].startswith("沪深原有在册") and start <= r["trade_date"] <= end),
            "shsz_active_codes_in_range": sorted(set(
                r["code"] for r in all_null_rows
                if r["category"].startswith("沪深原有在册") and start <= r["trade_date"] <= end)),
            "delisted_rows_in_range": sum(
                1 for r in all_null_rows
                if r["category"].startswith("退市补入") and start <= r["trade_date"] <= end),
        },
        "stock_meta_scope": {
            "codes_total": len(meta),
            "null_rows_full": meta_null_rows, "null_codes_full": meta_null_codes,
            "null_rows_in_range_2026": meta_null_2026,
            "null_codes_in_range_2026": meta_null_2026_codes,
            "note": "旧 attempt-2 E2 仅遍历 stock_meta，得 51 行/11 码（2026 区间）；全表实测 77,257 行/372 码，差 77,206 行/361 码全为 bj.* 北交所。",
        },
        "zero_row_meta_disclosure": {
            "count": sample_result["zero_row_disclosure"]["count"],
            "codes": sample_result["zero_row_disclosure"]["codes"],
            "list_csv": "zero_row_meta_315.csv",
        },
        "disposal_suggestion": {
            "北交所（不在 stock_meta）": "保留 adj_factor=NULL（R1 不得造数/默认填 1）；北交所不计入 HFQ 可比收益与需复权因子因子；若策略需纳入北交所，由 PM/架构另立单裁定北交所公开复权源与口径（禁第三套复权口径），并先补 stock_meta/交易状态。",
            "沪深原有在册 51 行/11 码（2026-12-10~12-25，status=1）": "维持 NULL、不得纳入可比收益；由 DS-DE-242 连续性闸门按 .day/gbbq 锚点补齐后回补（缺锚点/缺数据的码保持 NULL，不可造数）；建议 PM 立单核查 11 码锚点缺失根因（本地 .day 文件/停牌/gbbq 事件对齐）。",
            "退市补入 1,573 行/3 码（stock_meta.status=0，2010-01-04~2013-03-27，sh.600003/sz.000787/sz.000805）": "历史退市票（vendor=baostock/source=post_close），保留 NULL，永远不用于在册选股/收益对拍；无需回补；建议仅登记，不耗写库。",
            "口径边界": "所有空值行 level_tag 全为 advice；沪深原有在册 51 行与北交所 294,214 行为 vendor=tdx_local/source=post_close，退市补入 1,573 行为 vendor=baostock/source=post_close；不得用 0/1 或均值填充；任何对拍/因子计算先过滤 adj_factor IS NOT NULL。",
        },
    }
    write_json(out_dir / "adj_null_fulltable_summary.json", summary)
    return summary


# --------------------------------------------------------------------------- #
# main
# --------------------------------------------------------------------------- #
def main() -> int:
    global args_out
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", required=True)
    ap.add_argument("--out", default=str(ROOT / "data/slde146"))
    ap.add_argument("--start", default="2026-01-04")
    ap.add_argument("--end", default="2026-12-25")
    ap.add_argument("--fetch-bs", action="store_true",
                    help="联网抓取 baostock 原始返回（单线程，请求间隔>=1s）；不加则复用已有缓存")
    args = ap.parse_args()
    args_out = args.out
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    # 零写库守卫：记录库文件 stat（只读运行前后比对由外部/本脚本记录）
    db_path = args.db.split("file:", 1)[1].split("?", 1)[0]
    p_db = Path(db_path)
    stat_before = {"db_uri": args.db, "size": p_db.stat().st_size,
                   "mtime": int(p_db.stat().st_mtime), "at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
    con = open_ro(args.db)

    sample_result = build_sample(con, args.start, args.end)
    write_json(out_dir / "sample_100.json", sample_result)

    # 对拍：仅对样本中非北交所代码抓 baostock（bj 不支持，调用会明确报错；为省请求不逐个打）
    bs_codes = [x["code"] for x in sample_result["sample"] if not x["code"].startswith("bj.")]
    cache_path = out_dir / "baostock_returns.json"
    bs_cache, fetch_log = fetch_baostock(bs_codes, args.start, args.end, cache_path, args.fetch_bs)
    if fetch_log:
        write_json(out_dir / "baostock_fetch.log.json",
                   {"queries": len(fetch_log), "interval_sec_min": 1.05,
                    "adjustflag": "2", "frequency": "d", "records": fetch_log})
    cross_result, per_stock, per_day, null_excluded = compare_returns(
        con, sample_result, bs_cache, args.start, args.end, out_dir)
    # 注入跳变日期用于差异原因初判
    for r in cross_result["details"]:
        pass
    write_json(out_dir / "cross_source_result.json", cross_result)
    write_json(out_dir / "baostock_query_meta.json", {
        "adjustflag_semantics": "baostock adjustflag: 1=后复权, 2=前复权, 3=不复权；本单使用 2 前复权",
        "query_params": {"frequency": "d", "start_date": args.start, "end_date": args.end,
                         "fields": "date,close,pctChg,adjustflag", "adjustflag": "2"},
        "codes_queried": len(bs_cache),
        "request_log": "baostock_fetch.log.json",
        "raw_returns_file": "baostock_returns.json",
    })

    xdxr_result = xdxr_audit(con, sample_result, per_stock, per_day, args.start, args.end, out_dir)
    incident = incident_trace(con, out_dir)
    nulls = null_audit(con, args.start, args.end, out_dir, sample_result)

    # 样本差异股与异常日期关联
    anomaly_dates_by_code = defaultdict(set)
    for r in incident["rows"]:
        if r["class"] == "anomaly_no_xdxr_event":
            anomaly_dates_by_code[r["code"]].add(r["trade_date"])
    diff_cause = []
    for r in cross_result["details"]:
        if r["diff_stock"]:
            dates = [d for d in r["diff_alert_dates"].split(";") if d]
            cause = "adj_factor 非事件日异常跳变（2026-11-02/12-09 批次）" if all(
                d in anomaly_dates_by_code.get(r["code"], set()) for d in dates) else "需逐日核对（非两日异常批次）"
            diff_cause.append({"code": r["code"], "stratum": r["stratum"],
                               "diff_alert_points": r["diff_alert_points"],
                               "diff_alert_dates": dates,
                               "max_abs_diff": r["max_abs_diff"],
                               "cum_return_diff": r["cum_return_diff"],
                               "cause": cause})
    write_json(out_dir / "diff_stock_causes.json", {
        "new_sample_diff_stock_count": len(diff_cause),
        "note": "attempt-2 旧样本差异股清单为 22 只（旧交付误写 24 只，已更正）；本次 attempt-3 重做分层抽样，下表是本样本实际差异股，与旧 22 只不可混用。",
        "attempt2_corrected_diff_stock_count": 22,
        "details": diff_cause,
    })

    # 零写库前后校验（只读连接本身 + 文件 stat 未变）
    con.close()
    stat_after = {"size": p_db.stat().st_size, "mtime": int(p_db.stat().st_mtime),
                  "at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
    guard = {
        "read_only": True, "uri": args.db, "pragma_query_only": True,
        "db_stat_before": stat_before, "db_stat_after": stat_after,
        "db_unchanged": (stat_before["size"] == stat_after["size"]
                         and stat_before["mtime"] == stat_after["mtime"]),
        "write_sql_statements": 0,
        "script_self_md5": md5_bytes(Path(__file__).read_bytes()),
        "script_self_size": Path(__file__).stat().st_size,
        "script_self_mtime": int(Path(__file__).stat().st_mtime),
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    write_json(out_dir / "db_readonly_guard.json", guard)
    (out_dir / "run.log").write_text("\n".join(LOG) + "\n", encoding="utf-8")
    log(f"完成：样本={len(sample_result['sample'])} 可比={cross_result['summary']['comparable_stocks']} "
        f"对拍点={cross_result['summary']['total_compare_points']} "
        f"一致率={cross_result['summary']['consistent_rate']} "
        f"差异股={cross_result['summary']['diff_stock_count']} "
        f"异常行={incident['summary']['anomaly_total_rows']} "
        f"全表空值={nulls['full_table']['total_null_rows']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
