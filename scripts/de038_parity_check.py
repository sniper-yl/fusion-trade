#!/usr/bin/env python3
"""
DS-DE-038 · 双管线口径对齐校验执行体（数据工程）
独立 CLI · 盘后 T+1 批跑 · 不挂实时链路
输出：data/de038/parity_report_<ran_at>.json

DS-DE-108 改造（AR-049 §四）：
  * 第 1~4 项改为真实跨源对账：A 侧 store_sys_realtime.db.realtime_daily_snapshot（source=realtime）
    vs B 侧生产库 stock_daily（post_close）当日 close + adj_factor。
  * 四项阈值直采 R5，不得放宽（close 0.1% / indicator 0.5% / adj 0.1% / 信号零容忍）。
  * 状态集合 = PASS / MISMATCH / NOT_RUN / EXPECTED_GAP。
  * EXEMPTED_N1 自本单起冻结：N-1 单管线豁免期已随 S9 实时通道放行退出（索引 #235），
    不得再产出；既有历史报告（2026-11-13 批次）存档留痕、不改原文，引用须带"豁免期历史"限定词。
  * 当日 realtime_daily_snapshot 无数据（作业未跑/源不可用）→ 4 项跨源对账 = NOT_RUN，
    报告显式写明原因，禁标 PASS、禁标豁免。
  * 第 5/6/7 项不动，仍按原口径实测（EXPECTED_N1 统一改为 EXPECTED_GAP）。
"""
import json
import os
import sys
import sqlite3
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Dict, List, Tuple, Optional

ROOT = Path(r"D:/文档/WorkBuddy/FusionTrader")
DB = ROOT / "data" / "fusiontrader.db"
RT_DB = ROOT / "data" / "store_sys_realtime.db"
OUT_DIR = ROOT / "data" / "de038"
OUT_DIR.mkdir(parents=True, exist_ok=True)
CST = timezone(timedelta(hours=8))
RAN_AT = datetime.now(CST).isoformat(timespec="seconds")

# === 阈值（R5 直采，不可自行放宽）===
THRESH = {
    "close_price_rel": 0.001,    # 0.1%
    "indicator_rel": 0.005,      # 0.5%（AR-049 契约原值，保留供追溯）
    "indicator_rel_parity": 0.001,  # DS-DE-115 §3.2：第2项对拍阈值取严 0.1%（比契约 0.005 严，不放宽）
    "adj_factor_rel": 0.001,     # 0.1%
    # 信号不一致：零容忍（同标的同日方向不同即报警）
    "row_coverage_min": 0.95,
}

# === 冻结声明（AR-049 §四.3）===
EXEMPTION_NOTE = (
    "EXEMPTED_N1 自 DS-DE-108 起冻结（AR-049 §四.3）：N-1 单管线豁免期已随 S9 实时通道放行退出"
    "（索引 #235），不得再产出。既有历史报告（2026-11-13 批次）存档留痕、不改原文，"
    "引用时须带『豁免期历史』限定词。当前状态集合 = PASS/MISMATCH/NOT_RUN/EXPECTED_GAP。"
)

VALID_STATES = {"PASS", "MISMATCH", "NOT_RUN", "EXPECTED_GAP"}


def connect_ro():
    return sqlite3.connect(f"file:{DB}?mode=ro", uri=True)


def load_snapshot_by_date(rt_conn) -> Dict[str, Dict[str, dict]]:
    """A 侧：realtime_daily_snapshot 按 trade_date → {code: row}。"""
    try:
        rows = rt_conn.execute(
            "SELECT code, trade_date, open, high, low, close, volume, amount, quote_ts, "
            "adj_factor, factor_json, signal_direction, source, level_tag, vendor "
            "FROM realtime_daily_snapshot").fetchall()
    except sqlite3.OperationalError as e:
        print(f"[warn] realtime_daily_snapshot 不可读: {e}")
        return {}
    out: Dict[str, Dict[str, dict]] = {}
    for r in rows:
        code, td = r[0], r[1]
        out.setdefault(td, {})[code] = {
            "code": code, "trade_date": td, "open": r[2], "high": r[3], "low": r[4],
            "close": r[5], "volume": r[6], "amount": r[7], "quote_ts": r[8],
            "adj_factor": r[9], "factor_json": r[10], "signal_direction": r[11],
            "source": r[12], "level_tag": r[13], "vendor": r[14],
        }
    return out


def _parse_factor_json(s):
    if not s:
        return {}
    try:
        v = json.loads(s)
        return v if isinstance(v, dict) else {}
    except Exception:
        return {}


def compare_factor_maps(A_fac: Dict[str, dict], B_fac: Dict[str, dict], thresh: float,
                        mm_cap: int = 10) -> Dict:
    """第2项对拍核心（DS-DE-115 提取为模块级函数，供 run_checks 调用 + 单测复跑，逻辑单一来源）。

    A_fac/B_fac: {code: {factor_key: value|None}}。
    规则（AR-049 §四 / DS-DE-115 §3.2）：仅共同 code 的共同键且双侧非 NULL 才比对；
    单侧缺失 code → codes_not_run；rel = |A-B|/|A|（A≈0 时退用 |B|，双侧 0 视为一致），
    rel > thresh 记 mismatch。
    返回纯计算统计，不含状态判定（状态由调用方按契约组装）。
    """
    pair_pass = pair_mismatch = pair_nan = 0
    codes_mismatch = codes_not_run = 0
    max_rel = None
    max_rel_key = None
    mm_samples = []
    for code, af in A_fac.items():
        bf = B_fac.get(code)
        if not bf:
            codes_not_run += 1
            continue
        code_mm = 0
        for k, av in af.items():
            if k not in bf:
                continue
            bv = bf[k]
            if av is None or bv is None:
                pair_nan += 1
                continue
            avf, bvf = float(av), float(bv)
            den = abs(avf) if abs(avf) > 1e-12 else (abs(bvf) if abs(bvf) > 1e-12 else 0.0)
            if den == 0.0:
                pair_pass += 1
                continue
            rel = abs(avf - bvf) / den
            if max_rel is None or rel > max_rel:
                max_rel, max_rel_key = rel, f"{code}:{k}"
            if rel > thresh:
                pair_mismatch += 1
                code_mm += 1
                if len(mm_samples) < mm_cap:
                    mm_samples.append({"code": code, "factor": k, "A": avf, "B": bvf,
                                       "rel": round(rel, 6)})
            else:
                pair_pass += 1
        if code_mm:
            codes_mismatch += 1
    return {"pair_pass": pair_pass, "pair_mismatch": pair_mismatch, "pair_nan": pair_nan,
            "codes_mismatch": codes_mismatch, "codes_not_run": codes_not_run,
            "max_rel": max_rel, "max_rel_key": max_rel_key, "mismatch_samples": mm_samples}


def run_checks(conn, rt_conn) -> Dict:
    """执行 7 项校验，返回结构化结果。第 1~4 项为真实跨源对账。"""
    results = {}
    now_iso = datetime.now(CST).isoformat(timespec="seconds")

    trade_dates = set(r[0] for r in conn.execute("SELECT trade_date FROM trade_calendar"))

    # === A 侧：实时快照 ===
    snap = load_snapshot_by_date(rt_conn)
    snap_dates = sorted(snap.keys())
    snap_total = sum(len(v) for v in snap.values())
    print(f"[check] 实时快照: {len(snap_dates)} 期 / {snap_total} 行 (dates={snap_dates[-3:]})")

    # === B 侧：生产库 stock_daily（post_close）逐日期 ===
    def b_rows(td):
        return dict((r[0], {"close": r[1], "adj_factor": r[2]}) for r in conn.execute(
            "SELECT code, close, adj_factor FROM stock_daily WHERE trade_date=? AND close IS NOT NULL", (td,)))

    # 选对账基准日：A 侧最新快照期（当日快照）
    base_dates = snap_dates[-5:] if snap_dates else []

    # ===== 1) 收盘价一致性（跨源相对差 ≤ 0.1%）=====
    per_day = []
    for td in base_dates:
        A = snap.get(td, {})
        B = b_rows(td)
        if not A:
            per_day.append({"trade_date": td, "status": "NOT_RUN", "reason": "A 侧实时快照无数据"})
            continue
        if not B:
            per_day.append({"trade_date": td, "status": "EXPECTED_GAP",
                            "reason": f"B 侧生产库 post_close 当日无数据（盘后管道 T+1 未入，管道滞后期）",
                            "A_rows": len(A), "B_rows": 0})
            continue
        both = mismatch = not_run = 0
        max_rel = None
        mm_samples = []
        for code, a in A.items():
            b = B.get(code)
            if not b or b["close"] in (None, 0) or a["close"] in (None, 0):
                not_run += 1
                continue
            rel = abs(a["close"] - b["close"]) / b["close"]
            if max_rel is None or rel > max_rel:
                max_rel = rel
            if rel > THRESH["close_price_rel"]:
                mismatch += 1
                if len(mm_samples) < 10:
                    mm_samples.append({"code": code, "A_close": a["close"], "B_close": b["close"],
                                       "rel": round(rel, 6)})
            else:
                both += 1
        status = "MISMATCH" if mismatch else "PASS"
        per_day.append({"trade_date": td, "status": status, "A_rows": len(A), "B_rows": len(B),
                        "pass": both, "mismatch": mismatch, "not_run": not_run,
                        "max_rel": round(max_rel, 6) if max_rel is not None else None,
                        "mismatch_samples": mm_samples})
    # 汇总状态：有 MISMATCH -> MISMATCH；全 NOT_RUN -> NOT_RUN；有 PASS -> PASS；否则 EXPECTED_GAP
    def rollup(items, default_reason):
        sts = [x["status"] for x in items]
        if "MISMATCH" in sts:
            return "MISMATCH"
        if "PASS" in sts:
            return "PASS"
        if all(s == "NOT_RUN" for s in sts) and sts:
            return "NOT_RUN"
        if "EXPECTED_GAP" in sts:
            return "EXPECTED_GAP"
        return "NOT_RUN"

    s1 = rollup(per_day, "")
    results["1_close_price"] = {
        "item": "收盘价一致性（跨源）",
        "threshold": f"跨源相对差 ≤ {THRESH['close_price_rel']*100:.1f}%",
        "status": s1,
        "A_side": "store_sys_realtime.db.realtime_daily_snapshot (source=realtime)",
        "B_side": "fusiontrader.db.stock_daily (source=post_close)",
        "detail": per_day,
        "note": "A=realtime_daily_snapshot vs B=stock_daily post_close，逐标的同 code 同 trade_date 比对",
        "ran_at": now_iso,
    }

    # ===== 2) 指标值一致性（跨源相对差 ≤ 0.1%，仅共同键且双侧非 NULL）=====
    # DS-DE-115：B 侧对拍源 = store_sys_realtime.db.post_close_daily_factors
    #   （盘后 T+1 作业 dsde115_post_close_factors.py 落库：raw 未复权 stock_daily
    #   历史含当日 post_close 行 → src.indicators.compute_all 唯一入口 → 23 因子末值）。
    #   与 A 侧唯一差异 = 当日 bar 来源（A=neodata 实时快照、B=生产库 post_close 入库）
    #   —— 即本项对账要测的跨源真实信号；价格基准两侧严格一致（raw，precheck §4 绑定契约）。
    # 阈值 0.001（派单 DS-DE-115 §3.2/§五.3，比 AR-049 契约 0.005 更严，取严不放宽，不放宽）。
    def b_factors(td):
        """B 侧当日逐票因子向量 {code: dict}；表缺失/无行 → {}（如实 NOT_RUN）。

        DS-DE-124（AR-053 Q1-5）：过滤口径从单条件 price_caliber='raw' 扩展为双条件
        price_caliber='raw' AND caliber_version=1（版本共存下仅取 raw v1 对拍）。
        """
        try:
            rows = rt_conn.execute(
                "SELECT code, factor_json, price_caliber, caliber_version FROM post_close_daily_factors "
                "WHERE trade_date=? AND price_caliber='raw' AND caliber_version=1", (td,)).fetchall()
        except sqlite3.OperationalError:
            return {}
        out = {}
        for code, s, cal, cv in rows:
            # 双条件已在 SQL 层过滤；此处保留防御逻辑（不放松）
            if cal != "raw" or cv != 1:
                continue  # 口径漂移/非 v1 的行不参与对拍（防御，正常不应出现）
            d = _parse_factor_json(s)
            if d:
                out[code] = d
        return out

    per_day2 = []
    for td in base_dates:
        A = snap.get(td, {})
        BF = b_factors(td)
        if not A:
            per_day2.append({"trade_date": td, "status": "NOT_RUN", "reason": "A 侧实时快照无数据", "pass": 0})
            continue
        if not BF:
            per_day2.append({"trade_date": td, "status": "NOT_RUN", "pass": 0,
                             "reason": "B 侧 post_close_daily_factors 当日无数据"
                                       "（盘后管道 T+1 未入库或因子作业未跑）——不补默认、不顶替",
                             "A_rows": len(A), "B_factor_rows": 0})
            continue
        # 统一走模块级 compare_factor_maps（与单测同源，逻辑单一来源）
        A_fac = {code: _parse_factor_json(a["factor_json"]) for code, a in A.items()}
        A_fac = {k: v for k, v in A_fac.items() if v}
        st = compare_factor_maps(A_fac, BF, THRESH["indicator_rel_parity"])
        compared = st["pair_pass"] + st["pair_mismatch"]
        status = "MISMATCH" if st["pair_mismatch"] else ("PASS" if compared else "NOT_RUN")
        per_day2.append({"trade_date": td, "status": status, "A_rows": len(A),
                         "B_factor_rows": len(BF), "compared_pairs": compared,
                         "pass": st["pair_pass"], "mismatch": st["pair_mismatch"],
                         "nan_pairs": st["pair_nan"],
                         "codes_mismatch": st["codes_mismatch"],
                         "codes_not_run": st["codes_not_run"],
                         "max_rel": round(st["max_rel"], 8) if st["max_rel"] is not None else None,
                         "max_rel_key": st["max_rel_key"],
                         "mismatch_samples": st["mismatch_samples"]})
    s2 = rollup(per_day2, "")
    results["2_indicator"] = {
        "item": "指标值一致性（跨源）",
        "threshold": f"逐指标跨源相对差 ≤ {THRESH['indicator_rel_parity']*100:.1f}%（仅共同键且双侧非 NULL；DS-DE-115 取严 0.001）",
        "status": s2,
        "A_side": "realtime_daily_snapshot.factor_json (bridge.compute_realtime_indicators, raw 口径)",
        "B_side": "post_close_daily_factors.factor_json (dsde115_post_close_factors.py, raw 口径, factor_source=post_close_pipeline_raw)",
        "detail": per_day2,
        "note": "DS-DE-115 改造：B 侧真实对拍源=post_close_daily_factors（raw 未复权+compute_all 唯一入口）。"
                "B 侧当日无因子行 → NOT_RUN（不补默认、不顶替）；口径漂移行（price_caliber≠raw）不计。",
        "ran_at": now_iso,
    }

    # ===== 3) 复权一致性（相对差 ≤ 0.1%）=====
    per_day3 = []
    for td in base_dates:
        A = snap.get(td, {})
        B = b_rows(td)
        if not A:
            per_day3.append({"trade_date": td, "status": "NOT_RUN", "reason": "A 侧无数据"})
            continue
        if not B:
            per_day3.append({"trade_date": td, "status": "EXPECTED_GAP",
                             "reason": "B 侧生产库 post_close 当日无数据（盘后管道 T+1 未入）",
                             "A_rows": len(A), "B_rows": 0})
            continue
        both = mismatch = not_run = 0
        max_rel = None
        mm_samples = []
        for code, a in A.items():
            b = B.get(code)
            if not b:
                continue
            aaf, baf = a["adj_factor"], b["adj_factor"]
            if a["close"] in (None, 0) or b["close"] in (None, 0) or aaf is None or baf is None:
                not_run += 1  # adj_factor NULL 侧 → NOT_RUN
                continue
            av = a["close"] * aaf
            bv = b["close"] * baf
            rel = abs(av - bv) / bv
            if max_rel is None or rel > max_rel:
                max_rel = rel
            if rel > THRESH["adj_factor_rel"]:
                mismatch += 1
                if len(mm_samples) < 10:
                    mm_samples.append({"code": code, "A_adj": av, "B_adj": bv, "rel": round(rel, 6)})
            else:
                both += 1
        status = "MISMATCH" if mismatch else ("PASS" if both else "NOT_RUN")
        per_day3.append({"trade_date": td, "status": status, "A_rows": len(A), "B_rows": len(B),
                         "pass": both, "mismatch": mismatch, "not_run": not_run,
                         "max_rel": round(max_rel, 6) if max_rel is not None else None,
                         "mismatch_samples": mm_samples,
                         "note": "A/B adj_factor 当日均 NULL（生产库当日 adj_factor 未回填）→ NOT_RUN"})
    s3 = rollup(per_day3, "")
    results["3_adj_factor"] = {
        "item": "复权一致性（跨源）",
        "threshold": f"|A.close×A.adj − B.close×B.adj|/B 相对差 ≤ {THRESH['adj_factor_rel']*100:.1f}%",
        "status": s3,
        "A_side": "realtime_daily_snapshot (adj_factor 取自生产库当日，只读)",
        "B_side": "stock_daily post_close close × adj_factor",
        "detail": per_day3,
        "note": "adj_factor NULL 侧 → NOT_RUN；当日 A/B adj_factor 均 NULL（未回填）→ NOT_RUN（R1 不造 1.0）",
        "ran_at": now_iso,
    }

    # ===== 4) 信号一致性（零容忍）=====
    per_day4 = []
    for td in base_dates:
        A = snap.get(td, {})
        B = b_rows(td)
        if not A:
            per_day4.append({"trade_date": td, "status": "NOT_RUN", "reason": "A 侧无数据"})
            continue
        if not B:
            per_day4.append({"trade_date": td, "status": "EXPECTED_GAP",
                             "reason": "B 侧生产库 post_close 当日无数据（盘后管道 T+1 未入）",
                             "A_rows": len(A), "B_rows": 0})
            continue
        # A 侧 signal_direction 由快照作业按盘后同口径判定；B 侧盘后信号取自 signals 表
        # DS-DE-127/DE-153：signals 实列 signal_type（无 direction 列、14 行），原 L360 查 direction 报
        # no such column: direction（既有缺陷，DS-QA-055 C-5）；改为 signal_type，并保留表存在性探测。
        b_sig = dict(conn.execute("SELECT code, signal_type FROM signals", ).fetchall()) \
            if conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='signals'").fetchone() else {}
        both = mismatch = not_run = 0
        mm_samples = []
        for code, a in A.items():
            a_sd = a["signal_direction"]
            b_sd = b_sig.get(code)
            if a_sd is None and b_sd is None:
                continue
            if a_sd is None or b_sd is None:
                not_run += 1
                continue
            both += 1
            if a_sd != b_sd:
                mismatch += 1
                if len(mm_samples) < 10:
                    mm_samples.append({"code": code, "A": a_sd, "B": b_sd})
        status = "MISMATCH" if mismatch else ("PASS" if both else "NOT_RUN")
        per_day4.append({"trade_date": td, "status": status, "both": both, "mismatch": mismatch,
                         "not_run": not_run, "mismatch_samples": mm_samples,
                         "note": "A 侧快照 signal_direction 与盘后 signals 同日同标的比对；零容忍"})
    s4 = rollup(per_day4, "")
    results["4_signal"] = {
        "item": "信号一致性（跨源·零容忍）",
        "threshold": "同标的同日方向不同即报警（零容忍）",
        "status": s4,
        "A_side": "realtime_daily_snapshot.signal_direction",
        "B_side": "signals 表 post_close",
        "detail": per_day4,
        "note": "同标的同日方向不同=当日 MISMATCH 并逐票列出；无信号 NULL 不计",
        "ran_at": now_iso,
    }

    # ===== 5) 来源标记完整性（不动）=====
    src_dist = dict(conn.execute(
        "SELECT source, COUNT(*) FROM stock_daily GROUP BY source").fetchall())
    invalid_sources = [s for s in src_dist if s not in ("realtime", "post_close", "simulated")]
    results["5_source_tag"] = {
        "item": "来源标记完整性",
        "threshold": "source ∈ {realtime, post_close, simulated}",
        "status": "PASS" if not invalid_sources else "MISMATCH",
        "detail": {"source_distribution": src_dist, "invalid_sources": invalid_sources},
        "note": "生产库 stock_daily.source 分布",
        "ran_at": now_iso,
    }

    # 6) 交易日对齐（以 trade_calendar 为准）
    # 检查：stock_daily 中非交易日有数据 / 已发生交易日无数据
    from datetime import date
    today = date.today().isoformat()
    total_daily = conn.execute("SELECT COUNT(*) FROM stock_daily").fetchone()[0]
    non_trade_rows = conn.execute(
        "SELECT COUNT(*) FROM stock_daily WHERE trade_date NOT IN (SELECT trade_date FROM trade_calendar)"
    ).fetchone()[0]
    # 仅检查 ≤今天的交易日是否有数据
    recent_dates = [r[0] for r in conn.execute(
        "SELECT trade_date FROM trade_calendar WHERE trade_date <= ? ORDER BY trade_date DESC LIMIT 10", (today,))]
    missing_trade_dates = []
    for td in recent_dates:
        cnt = conn.execute(
            "SELECT COUNT(*) FROM stock_daily WHERE trade_date = ?", (td,)
        ).fetchone()[0]
        if cnt == 0:
            missing_trade_dates.append(td)

    # 判定逻辑：
    # 1. 非交易日有数据 -> MISMATCH
    # 2. 缺失日期中包含历史已过的交易日（非最新几天的数据滞后） -> MISMATCH
    # 3. 缺失仅为最新 1-3 个交易日（数据管道滞后） -> EXPECTED_GAP
    # 4. 缺失仅为未来交易日 -> EXPECTED_GAP
    trade_date_status = "PASS"
    if non_trade_rows > 0:
        trade_date_status = "MISMATCH"
    elif missing_trade_dates:
        # 找最新有数据的交易日
        last_data_date = conn.execute("SELECT MAX(trade_date) FROM stock_daily").fetchone()[0]
        if last_data_date:
            # 计算最后有数据的交易日到最近交易日的差距
            last_idx = recent_dates.index(last_data_date) if last_data_date in recent_dates else -1
            if last_idx >= 0:
                lag_days = last_idx  # 最近交易日是索引 0，滞后天数
            else:
                lag_days = len(recent_dates)
            if lag_days <= 3:
                trade_date_status = "EXPECTED_GAP"
            else:
                trade_date_status = "MISMATCH"
        else:
            trade_date_status = "EXPECTED_GAP"

    results["6_trade_date_align"] = {
        "item": "交易日对齐",
        "threshold": "非交易日无数据 & 已发生交易日全覆盖（允许最新 1-3 个交易日数据管道滞后）",
        "status": trade_date_status,
        "detail": {
            "total_daily_rows": total_daily,
            "non_trade_day_rows": non_trade_rows,
            "missing_recent_trade_dates": missing_trade_dates,
            "lag_days": len(missing_trade_dates) if missing_trade_dates else 0,
        },
        "note": "以 trade_calendar 为准；允许最新 1-3 个交易日数据管道滞后（属 N-1 阶段预期）；非交易日有数据或历史交易日长期缺失为 MISMATCH",
        "ran_at": now_iso,
    }

    # 7) 行数覆盖率（应到 vs 实到，按票×日）
    # 仅统计【已发生且有数据】的交易日窗口
    # 找到最后有数据的交易日，只统计该日往前的窗口
    last_data_date = conn.execute("SELECT MAX(trade_date) FROM stock_daily").fetchone()[0]
    if last_data_date:
        recent_cal = [r[0] for r in conn.execute(
            "SELECT trade_date FROM trade_calendar WHERE trade_date <= ? ORDER BY trade_date DESC LIMIT 30", (last_data_date,))]
    else:
        recent_cal = []

    latest_universe = conn.execute(
        "SELECT rebalance_date FROM universe_snapshot ORDER BY rebalance_date DESC LIMIT 1"
    ).fetchone()

    if latest_universe and recent_cal:
        uni_date = latest_universe[0]
        expected_per_day = conn.execute(
            "SELECT COUNT(*) FROM universe_snapshot WHERE rebalance_date = ? AND included = 1",
            (uni_date,)
        ).fetchone()[0]
        actual_per_day = []
        for td in recent_cal:
            cnt = conn.execute(
                "SELECT COUNT(*) FROM stock_daily WHERE trade_date = ?", (td,)
            ).fetchone()[0]
            actual_per_day.append(cnt)
        avg_actual = sum(actual_per_day) / len(actual_per_day) if actual_per_day else 0
        coverage = avg_actual / expected_per_day if expected_per_day else 0
        
        # 计算实际有数据的交易日占比
        days_with_data = sum(1 for cnt in actual_per_day if cnt > 0)
        days_total = len(actual_per_day)
        data_days_ratio = days_with_data / len(actual_per_day) if actual_per_day else 0
        
        if data_days_ratio >= 0.9:
            row_cov_status = "PASS" if coverage >= THRESH["row_coverage_min"] else "MISMATCH"
        else:
            row_cov_status = "EXPECTED_GAP"  # 数据天数不足 90%，属数据管道滞后预期
    else:
        expected_per_day = 0
        avg_actual = 0
        coverage = 0
        row_cov_status = "MISSING"

    results["7_row_coverage"] = {
        "item": "行数覆盖率",
        "threshold": f"覆盖率 ≥ {THRESH['row_coverage_min']*100:.0f}%（仅统计最后有数据交易日往前 30 日窗口，要求数据天数占比 ≥90%）",
        "status": row_cov_status,
        "detail": {
            "expected_per_day": expected_per_day if 'expected_per_day' in locals() else 0,
            "avg_actual_per_day": round(avg_actual, 1) if 'avg_actual' in locals() else 0,
            "coverage": round(coverage, 4) if 'coverage' in locals() else 0,
            "recent_days_checked": len(recent_cal) if 'recent_cal' in locals() else 0,
            "last_data_date": last_data_date if 'last_data_date' in locals() else None,
        },
        "note": f"以最近一次 universe_snapshot ({uni_date if latest_universe else 'N/A'}) 成分数为基准；统计最后有数据交易日往前 30 日窗口；要求数据天数占比 ≥90% 且覆盖率 ≥95%；数据天数 <90% 属数据管道滞后预期（EXPECTED_GAP）",
        "ran_at": now_iso,
    }

    return results


def main():
    print(f"[DS-DE-038] 双管线口径对齐校验执行体启动 · {RAN_AT}")
    print(f"数据库: {DB}")
    print(f"冻结声明: {EXEMPTION_NOTE}")

    conn = connect_ro()
    rt_conn = sqlite3.connect(f"file:{RT_DB}?mode=ro", uri=True)
    results = run_checks(conn, rt_conn)
    conn.close()
    rt_conn.close()

    # 汇总
    summary = {
        "ran_at": RAN_AT,
        "exemption": EXEMPTION_NOTE,
        "thresholds": THRESH,
        "checks": results,
        "summary": {
            "total": len(results),
            "pass": sum(1 for v in results.values() if v["status"] == "PASS"),
            "mismatch": sum(1 for v in results.values() if v["status"] == "MISMATCH"),
            "not_run": sum(1 for v in results.values() if v["status"] == "NOT_RUN"),
            "expected_gap": sum(1 for v in results.values() if v["status"] == "EXPECTED_GAP"),
        },
    }

    # 写报告
    out_file = OUT_DIR / f"parity_report_{RAN_AT.replace(':', '-').replace('+', 'plus')}.json"
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    print(f"\n[完成] 报告已写入: {out_file}")
    print(json.dumps(summary["summary"], ensure_ascii=False, indent=2))

    # 一页人读摘要
    print("\n=== 一页摘要 ===")
    print(f"运行时间: {RAN_AT}")
    print(f"冻结声明: {EXEMPTION_NOTE}")
    for k, v in results.items():
        print(f"  {k}: {v['item']} -> {v['status']}")

    return 0


if __name__ == "__main__":
    sys.exit(main())