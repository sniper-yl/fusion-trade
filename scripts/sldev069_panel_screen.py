#!/usr/bin/env python
"""SL-2 panel 检验管线 · 过筛唯一入口（SL-DEV-069）。

子命令：
  sl1-regression   A1：复跑 SL-1 锁定算例（F-1/F-6 取自 061 is_matrix per_period；
                   limit_streak 取自 factor_validation_results is_latest=1 截面行）
  repro            A3：同输入同代码同配置两次运行 → 产物哈希对拍
  counter          R1–R5 反例（R6 文案门禁见 tests/test_sl2_copy_gate.py）
  pit-probe        B1 取证：双表取交 / 零成交剔除 / 行业 as-of（命令+输出+rc）
  adj-probe        B2 取证：_apply_adj 比值口径 vs 唯一入口 apply_hfq（22 日探针）
  align-a4         A4 统计标签 vs 可执行收益分列
  m-correction     多重检验分母修正（m_cum 只从 trials_ledger 读，缺则 fail-closed）
  screen           A2 全量过筛：必须有守门人预注册冻结 m_batch；无 → fail-closed rc=2

约束：
- 只读 URI（file:...?mode=ro&immutable=1）；本脚本无任何 INSERT/UPDATE/DELETE/REPLACE；
- 解释器一律 .venv/bin/python；
- 全量过筛在预注册前拒绝起跑（SL-1 §四 / 派单 §三）。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
import sys

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from src.factors import validation, testing, cost_model  # noqa: E402

DB = os.path.join(_ROOT, "data", "fusiontrader.db")
IS_MATRIX = os.path.join(_ROOT, "data", "sldev061", "is_matrix_20261224_085521.json")
LEDGER = os.path.join(_ROOT, "data", "trials_ledger.json")

SL1_EXAMPLES = [
    ("F-1", "m_intraday_rev_20d", 0.0357, 0.0729, 1.72, 2.34),
    ("F-6", "m_amihud_20d", 0.0316, 0.0527, 2.28, 3.11),
]


def _ro_conn(db_path=DB):
    return sqlite3.connect(f"file:{db_path}?mode=ro&immutable=1", uri=True)


def _num(x):
    return None if x is None or (isinstance(x, float) and np.isnan(x)) else float(x)


def _gate_report(gates):
    return {k: {"value": v["value"], "passed": v["passed"]} for k, v in gates.items()}


def a1_regression():
    """A1：SL-1 锁定算例逐门预期/实值/原因对照表。"""
    d = json.load(open(IS_MATRIX, encoding="utf-8"))
    rows = []
    for fid, name, exp_ic, exp_ric, exp_icir_ann, exp_teff in SL1_EXAMPLES:
        r = d["results"][name]
        per = r["per_period"]
        ics = [float(p["ic"]) for p in per]
        rics = [float(p["rankic"]) for p in per]
        ic = float(np.mean(ics))
        rankic = float(np.mean(rics))
        icir_p = validation.icir(ics)
        t_v = validation.t_value(ics)
        icir_ann = validation.icir_annualized(icir_p, validation.SL1_PERIODS_PER_YEAR["daily"])
        t_eff = validation.t_effective(t_v, horizon=5)
        decay = r.get("ic_decay")
        gates = validation.evaluate_sl1_gates(
            ic=ic, rankic=rankic, icir_period=icir_p, t_value=t_v, horizon=5,
            periods_per_year=validation.SL1_PERIODS_PER_YEAR["daily"], decay=decay)
        expected = {
            "IC": exp_ic, "RankIC": exp_ric,
            "ICIR_ann": exp_icir_ann, "t_eff": exp_teff,
            "G1": True, "G2": True, "G3": True, "G6": True,
        }
        actual = {
            "IC": round(ic, 4), "RankIC": round(rankic, 4),
            "ICIR_ann": round(icir_ann, 4), "t_eff": round(t_eff, 4),
            "G1": gates["G1"]["passed"], "G2": gates["G2"]["passed"],
            "G3": gates["G3"]["passed"], "G6": gates["G6"]["passed"],
        }
        ok = (abs(ic - exp_ic) < 5e-4 and abs(rankic - exp_ric) < 5e-4
              and abs(icir_ann - exp_icir_ann) < 5e-2 and abs(t_eff - exp_teff) < 5e-2
              and gates["G1"]["passed"] and gates["G2"]["passed"] and gates["G3"]["passed"])
        rows.append({
            "factor_id": fid, "factor": name, "source": "061_is_matrix.per_period",
            "periods": len(per), "expected": expected, "actual": actual,
            "match": bool(ok),
            "reason": "G1/G2/G3 全过（ICIR_ann=ICIR_period*sqrt(50)，t_eff=t/sqrt(5)）"
            if ok else "回归不符（先查管线实现，不得改预期）",
        })

    # limit_streak：全量（194 期 / 313,984 样本）截面行
    con = _ro_conn()
    try:
        row = con.execute(
            "SELECT ic, rankic, icir, t_value, n_samples, cross_section_periods "
            "FROM factor_validation_results WHERE factor='limit_streak' "
            "AND is_latest=1 AND evaluation_method='CALIBRATED_CROSS_SECTIONAL' "
            "AND code='CROSS_SECTION' ORDER BY id DESC LIMIT 1").fetchone()
    finally:
        con.close()
    if row is None:
        raise SystemExit("limit_streak 全量截面行不存在（fail-closed）")
    ic, rankic, icir_p, t_v, n_samples, n_periods = row
    icir_ann = validation.icir_annualized(icir_p, validation.SL1_PERIODS_PER_YEAR["monthly"])
    gates = validation.evaluate_sl1_gates(
        ic=ic, rankic=rankic, icir_period=icir_p, t_value=t_v, horizon=5,
        periods_per_year=validation.SL1_PERIODS_PER_YEAR["monthly"])
    flip_ok = validation.flip_allowed(ic, rankic, econ_justified=True)
    ls_ok = (not gates["G1"]["passed"]) and abs(ic - 0.0361) < 5e-4 \
        and abs(rankic - (-0.0011)) < 5e-4 and not flip_ok
    rows.append({
        "factor_id": "limit_streak", "factor": "limit_streak",
        "source": "factor_validation_results is_latest=1 CROSS_SECTION",
        "periods": n_periods, "n_samples": n_samples,
        "expected": {"IC": 0.0361, "RankIC": -0.0011, "G1": False, "flip_allowed": False},
        "actual": {"IC": round(ic, 4), "RankIC": round(rankic, 4),
                   "ICIR_ann": round(icir_ann, 4),
                   "G1": gates["G1"]["passed"], "G2": gates["G2"]["passed"],
                   "G3": gates["G3"]["passed"], "flip_allowed": flip_ok},
        "match": bool(ls_ok),
        "reason": "G1 RankIC 否决（异号且 <0.03）；G2/G3 过亦不得救活；翻转入口拒绝",
    })
    return {"mode": "sl1-regression", "rows": rows,
            "all_match": all(r["match"] for r in rows)}


def _stable_digest(obj):
    return hashlib.md5(json.dumps(obj, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def repro():
    """A3：同输入两次运行逐值一致（哈希对拍）。"""
    a = a1_regression()
    b = a1_regression()
    ha, hb = _stable_digest(a), _stable_digest(b)
    return {"mode": "repro", "run1_md5": ha, "run2_md5": hb, "identical": ha == hb,
            "all_match": a["all_match"] and b["all_match"]}


def counter():
    """R1–R5 反例（R6 见 copy gate 测试）。

    SL-QA-167 N2 加固：R1 验**新管线接线**（不只验选择器）、R4 扫**全部新增/改动
    文件**（不只本脚本）、R5 用真实库行为对拍（不用 hasattr）。
    """
    out = {}
    from src.data import pit_snapshot
    from src.factors import panel_engine, pit_filters

    # R1：未来快照必须拒绝 —— 既验 step-function 选择器，也验 industry_asof /
    #     load_universe 的真实接线不得取 `snapshot_date > as_of` 的行
    con = _ro_conn()
    con.row_factory = sqlite3.Row
    try:
        r_before = pit_snapshot.select_stock_industry(con, "sh.600000", "2000-01-01")

        # ① 管线接线：as_of 之前只准用 <= as_of 的最近快照
        as_of = "2026-11-12"  # 首个快照日 2026-11-11 之后、次快照 2026-12-06 之前
        sample = [r[0] for r in con.execute(
            "SELECT DISTINCT code FROM stock_industry LIMIT 40").fetchall()]
        _ind, ind_stats = pit_filters.industry_asof(con, sample, as_of)
        future_rows = [d for d in ind_stats["snapshot_dates"] if d > as_of]

        # ② 真实接线对拍：load_universe 必须等于 pit_filters.pit_universe，
        #    且必须**不等于**旧的非 PIT universe_snapshot 口径
        reb = "2026-11-20"
        lu = panel_engine.load_universe(con, reb)
        pi, pi_stats = pit_filters.pit_universe(reb, DB, conn=con)
        nonpit = [r[0] for r in con.execute(
            "SELECT code FROM universe_snapshot WHERE rebalance_date=? "
            "AND rule_version=? AND included=1",
            (reb, panel_engine.RULE_VERSION)).fetchall()]
    finally:
        con.close()
    out["R1"] = {
        "selector_future_rejected": not bool(r_before.get("available", True)),
        "selector_result": {k: r_before.get(k) for k in
                            ("available", "as_of", "snapshot_date")},
        "pipeline_asof": as_of,
        "pipeline_snapshot_dates": ind_stats["snapshot_dates"],
        "pipeline_future_rows": future_rows,
        "pipeline_available": ind_stats["available"],
        "pipeline_missing": ind_stats["missing"],
        "load_universe_eq_pit_universe": lu == pi,
        "load_universe_n": len(lu),
        "pit_universe_stats": pi_stats,
        "nonpit_universe_snapshot_n": len(nonpit),
        "nonpit_differs_from_pit": sorted(nonpit) != sorted(pi),
        "pass": (not bool(r_before.get("available", True)))
                and not future_rows and lu == pi,
    }

    # R2：limit_streak 异号禁翻；翻转不救活 G1
    flip_ok = validation.flip_allowed(0.0361, -0.0011, econ_justified=True)
    out["R2"] = {"flip_allowed": flip_ok, "rejected": not flip_ok}

    # R3：缺账本 / 未预注册 / 超冻结格数 → fail-closed
    r3 = {}
    try:
        testing.resolve_m(10, ledger_path="/tmp/no_such_ledger_sl2.json", frozen_m_batch=10)
        r3["missing_ledger"] = "NO_RAISE"
    except testing.CorrectionInputError as e:
        r3["missing_ledger"] = "raised: " + str(e)[:80]
    try:
        testing.resolve_m(None, ledger_path=LEDGER)
        r3["no_prereg"] = "NO_RAISE"
    except testing.CorrectionInputError as e:
        r3["no_prereg"] = "raised: " + str(e)[:80]
    try:
        testing.resolve_m(999, ledger_path=LEDGER, frozen_m_batch=10)
        r3["over_frozen"] = "NO_RAISE"
    except testing.CorrectionInputError as e:
        r3["over_frozen"] = "raised: " + str(e)[:80]
    ok = testing.resolve_m(6, ledger_path=LEDGER, frozen_m_batch=6)
    r3["ok_case"] = {"m_cum": ok["m_cum"], "m_batch": ok["m_batch"], "m": ok["m"],
                     "alpha_bonf": ok["alpha_bonf"]}
    out["R3"] = r3

    # R4：**全部新增/改动代码文件**静态扫描无写库语句；连接只准只读 URI
    import re
    files = [
        "src/factors/pit_filters.py",
        "src/factors/panel_engine.py",
        "src/factors/preprocess.py",
        "src/factors/validation.py",
        "src/factors/testing.py",
        "src/factors/deflated_sharpe.py",
        "src/factors/cost_model.py",
        "scripts/sldev069_panel_screen.py",
        "src/factors/sl2_screen_engine.py",
        "src/data/pit_snapshot.py",
        "src/data/adjust.py",
    ]
    write_re = re.compile(
        r"\b(INSERT\s+INTO|UPDATE\s+\w+\s+SET|DELETE\s+FROM|REPLACE\s+INTO"
        r"|CREATE\s+TABLE|DROP\s+TABLE|ATTACH\s+DATABASE)\b", re.I)
    per_file = {}
    for rel in files:
        p = os.path.join(_ROOT, rel)
        src_txt = open(p, encoding="utf-8").read()
        hits = sorted({m.group(0) for m in write_re.finditer(src_txt)})
        connects = re.findall(r"sqlite3\.connect\((.{0,120}?)\)", src_txt)
        ro_ok = all(("mode=ro" in c) or ("get_conn" in c) for c in connects)
        per_file[rel] = {"write_sql_hits": hits,
                         "connect_calls": len(connects),
                         "read_only_only": ro_ok}
    total_hits = sum(len(v["write_sql_hits"]) for v in per_file.values())
    out["R4"] = {
        "files_scanned": len(files),
        "per_file": per_file,
        "total_write_sql_hits": total_hits,
        "read_only_all": all(v["read_only_only"] for v in per_file.values()),
        "pass": total_hits == 0
                and all(v["read_only_only"] for v in per_file.values()),
    }

    # R5：不可成交样本不得计入可成交收益（顺延 ≤2 / 逾期弃单）
    #     + 复权比值口径与唯一入口 apply_hfq 真实库对拍（B2 交叉验证）
    out["R5"] = r5_counter()
    return {"mode": "counter", "results": out}


def _calendar_tail(con, n: int = 60, anchor: str | None = None) -> list[str]:
    """取 anchor（缺省=stock_tradability 最新日）往前 n 个开市交易日，升序返回。

    注意：trade_calendar 覆盖到未来（2027），直接取尾部会落到无行情/无停牌数据的
    未来区间，故以真实数据末日为锚。
    """
    if anchor is None:
        row = con.execute("SELECT MAX(trade_date) FROM stock_tradability").fetchone()
        anchor = row[0] if row and row[0] else None
    if not anchor:
        return []
    rows = con.execute(
        "SELECT trade_date FROM trade_calendar WHERE is_open=1 AND trade_date<=? "
        "ORDER BY trade_date DESC LIMIT ?", (anchor, n)).fetchall()
    return [r[0] for r in rows][::-1]


def r5_counter():
    """R5 反例（真实库样本）：入场日停牌 → 顺延；顺延耗尽 → 弃单留痕，不计可成交收益。

    SL-QA-167 N2 加固：改为**真实行为对拍**（不再用 `hasattr` 当证据）——
      ① 真实停牌样本（stock_tradability is_suspended=1）驱动 align_entry_exit；
      ② 零成交剔除的真实库行为（pit_universe 在 2013-02-28 的 zero_volume 计数）；
      ③ 复权比值口径与唯一入口 `apply_hfq` 在 sh.600000 真实 22 日窗口逐点一致。
    纯读，不写库。
    """
    from src.data.adjust import apply_hfq
    from src.factors import panel_engine, pit_filters

    con = _ro_conn()
    try:
        sus = con.execute(
            "SELECT code, trade_date FROM stock_tradability "
            "WHERE is_suspended=1 AND trade_date=(SELECT MAX(trade_date) "
            "  FROM stock_tradability WHERE is_suspended=1) LIMIT 3").fetchall()
        cal = _calendar_tail(con, 60)
        # 真实停牌样本：以真实可买性构造 buy_ok 闭包（不是 hasattr）
        real_case = None
        if sus and cal:
            code0, t0 = sus[0]
            rows0 = con.execute(
                "SELECT trade_date, is_suspended, tradable_buy FROM stock_tradability "
                "WHERE code=? AND trade_date<=? ORDER BY trade_date", (code0, t0)).fetchall()
            buy_ok_map = {r[0]: bool(r[2]) for r in rows0}
            real_aligned = validation.align_entry_exit(
                t0, cal, horizon=2,
                buy_ok=lambda d: buy_ok_map.get(d, True), sell_ok=lambda d: True)
            real_case = {
                "code": code0, "signal_date": t0,
                "entry_defer_days": real_aligned["entry_defer_days"],
                "entry_deferred": real_aligned["entry_deferred"],
                "dropped": real_aligned["dropped"],
                "exec_dates": real_aligned["exec"],
            }
        # B2：22 日探针，_apply_adj vs apply_hfq 逐点一致
        adj_rows = con.execute(
            "SELECT trade_date, close, adj_factor FROM stock_daily "
            "WHERE code=? AND trade_date BETWEEN ? AND ? ORDER BY trade_date",
            ("sh.600000", "2026-11-01", "2026-12-01")).fetchall()
        base_map = panel_engine._latest_adj_map(con, ["sh.600000"])
    finally:
        con.close()

    # 零成交剔除的真实库行为（B1：该 reb 日确有 zero_volume 行）
    _kept_zv, zv_stats = pit_filters.pit_universe("2013-02-28", DB)

    if not cal:
        return {"error": "trade_calendar 无数据"}
    # 合成连续 3 个停牌日（相对日历尾部），验证顺延耗尽的弃单口径
    cal_synth = list(cal)
    susp = {cal_synth[-3], cal_synth[-2], cal_synth[-1]}
    dropped = validation.align_entry_exit(
        cal_synth[-4], cal_synth, horizon=2,
        buy_ok=lambda d: d not in susp, sell_ok=lambda d: d not in susp)
    deferred_ok = validation.align_entry_exit(
        cal_synth[-4], cal_synth, horizon=2,
        buy_ok=lambda d: d != cal_synth[-3], sell_ok=lambda d: True)

    res = {
        "real_suspended_samples": [{"code": c, "trade_date": d} for c, d in sus],
        "real_suspended_align": real_case,
        "real_zero_volume_filter": {
            "reb": "2013-02-28",
            "zero_volume_excluded": zv_stats["zero_volume"],
            "kept": zv_stats["kept"],
            "total": zv_stats["total"],
        },
        "synth_drop_case": {
            "signal_date": cal_synth[-4], "entry_defer_days": dropped["entry_defer_days"],
            "dropped": dropped["dropped"], "drop_reason": dropped["drop_reason"],
            "exec_available": dropped["exec_available"],
            "exec_dates": dropped["exec"],
        },
        "synth_defer_ok_case": {
            "signal_date": cal_synth[-4], "entry_defer_days": deferred_ok["entry_defer_days"],
            "entry_deferred": deferred_ok["entry_deferred"],
            "exec_dates": deferred_ok["exec"], "exec_available": deferred_ok["exec_available"],
        },
    }

    # B2 真实库对拍：_apply_adj(close, base) 必须逐点等于 apply_hfq(..., base_factor=base)
    adj_check = {"rows": len(adj_rows)}
    if adj_rows:
        dfp = pd.DataFrame(adj_rows, columns=["trade_date", "close", "adj_factor"])
        base = base_map.get("sh.600000")
        new_vals = panel_engine._apply_adj(dfp, base)
        ref = apply_hfq(dfp.copy(), price_cols=["close"], base_factor=base)
        ref_vals = ref["close"].to_numpy(dtype=float)
        rel = float(np.max(np.abs(new_vals - ref_vals) / np.maximum(np.abs(ref_vals), 1e-12)))
        adj_arr = dfp["adj_factor"].to_numpy(dtype=float)
        mult = np.cumprod(adj_arr)
        old_vals = dfp["close"].to_numpy(dtype=float) * mult / mult[-1]
        adj_check.update({
            "base_factor": base,
            "first_trade_date": dfp["trade_date"].iloc[0],
            "last_trade_date": dfp["trade_date"].iloc[-1],
            "new_first_hfq": float(new_vals[0]),
            "new_last_hfq": float(new_vals[-1]),
            "apply_hfq_first": float(ref_vals[0]),
            "apply_hfq_last": float(ref_vals[-1]),
            "max_rel_diff_vs_apply_hfq": rel,
            "old_cumprod_first_hfq": float(old_vals[0]),
            "old_cumprod_last_hfq": float(old_vals[-1]),
            "old_cumprod_max_rel_diff_vs_apply_hfq": float(
                np.max(np.abs(old_vals - ref_vals) / np.maximum(np.abs(ref_vals), 1e-12))),
        })
        adj_check["pass"] = rel < 1e-9
    else:
        adj_check["pass"] = False
        adj_check["reason"] = "sh.600000 22 日窗口无数据"
    res["adj_ratio_vs_apply_hfq"] = adj_check

    # 判据：弃单样本必须 dropped 且 exec_available=False（不计可成交收益）
    #       零成交分支不在 reb 日触发（日频数据事实），由单测覆盖，见
    #       tests/test_sl2_pipeline.py::test_pit_universe_zero_volume_excluded
    res["pass"] = bool(
        dropped["dropped"] and not dropped["exec_available"]
        and deferred_ok["entry_deferred"] and deferred_ok["exec_available"]
        and adj_check["pass"])
    return res


def align_a4():
    """A4：截面执行对齐对拍（真实日历 + 真实可交易性 + 真实行情，只读）。

    覆盖三类样本：①正常 t+1 开盘入 / t+1+H 开盘出；②入场日停牌 → 顺延 ≤2；
    ③顺延耗尽 → 弃单留痕。统计标签收益与可执行收益分列（真实 open/close 对拍）。

    日历锚点取 stock_tradability 最新日（trade_calendar 覆盖到未来，不能取尾部）。
    """
    con = _ro_conn()
    try:
        cal = _calendar_tail(con, 60)
        # 真实停牌样本：窗口内有停牌记录的股票（停牌日通常无日线行，故 join 用区间而非同日）
        cands = con.execute(
            "SELECT DISTINCT t.code FROM stock_tradability t "
            "WHERE t.is_suspended=1 AND t.trade_date BETWEEN ? AND ? "
            "  AND t.code NOT LIKE 'bj.%' "
            "ORDER BY t.code", (cal[0], cal[-1])).fetchall()
        code = None
        px: dict = {}
        sus_days: set[str] = set()
        for (c,) in cands:
            p = {r[0]: (r[1], r[2]) for r in con.execute(
                "SELECT trade_date, open, close FROM stock_daily "
                "WHERE code=? AND trade_date BETWEEN ? AND ?",
                (c, cal[0], cal[-1])).fetchall()}
            if len(p) < len(cal) - 5:   # 行情覆盖不足则换下一只
                continue
            code = c
            px = p
            sus_days = {r[0] for r in con.execute(
                "SELECT trade_date FROM stock_tradability "
                "WHERE code=? AND is_suspended=1 AND trade_date BETWEEN ? AND ?",
                (c, cal[0], cal[-1])).fetchall()}
            break
    finally:
        con.close()

    open_price = lambda d: (px.get(d) or (None, None))[0]

    rows = []
    # 信号日取窗口中段，确保 t+1+H 及顺延窗口都在日历内
    for sig in (cal[-12], cal[-9]):
        i = cal.index(sig)
        # ①正常样本（无不可成交）
        a = validation.align_entry_exit(sig, cal, horizon=5)
        ra = validation.compute_exec_returns(a, open_price=open_price)
        # ②入场日停牌 1 日 → 顺延 1 日
        suspend_entry = {cal[i + 1]} if i + 1 < len(cal) else set()
        b = validation.align_entry_exit(
            sig, cal, horizon=5, buy_ok=lambda d: d not in suspend_entry,
            sell_ok=lambda d: True)
        rb = validation.compute_exec_returns(b, open_price=open_price)
        # ③顺延耗尽弃单（连续 3 日不可买，超过 max_defer=2）
        susp3 = set(cal[i + 1:i + 4]) if i + 4 <= len(cal) else set()
        c = validation.align_entry_exit(
            sig, cal, horizon=5, buy_ok=lambda d: d not in susp3,
            sell_ok=lambda d: d not in susp3)
        rc = validation.compute_exec_returns(c, open_price=open_price)
        # B3：统计标签锚点独立复算（open(t+1) → open(t+1+H)），与实现对拍
        _o0 = open_price(a["stat"]["entry_date"])
        _o1 = open_price(a["stat"]["exit_date"])
        stat_recomputed = (float(_o1) / float(_o0) - 1.0) if (_o0 and _o1) else None
        rows.append({
            "signal_date": sig,
            "normal": {
                "stat_entry": a["stat"]["entry_date"], "stat_exit": a["stat"]["exit_date"],
                "exec_entry": a["exec"]["entry_date"], "exec_exit": a["exec"]["exit_date"],
                "stat_anchor": ra["stat_anchor"],
                "entry_defer_days": a["entry_defer_days"], "exec_available": a["exec_available"],
                "stat_label_return": ra["stat_label_return"],
                "stat_label_return_recomputed": stat_recomputed,
                "stat_t_plus_1_anchor_ok": (ra["stat_label_return"] == stat_recomputed),
                "exec_return": ra["exec_return"],
                "stat_equals_exec_dates": a["stat"] == a["exec"],
            },
            "suspended_entry_defer": {
                "exec_entry": b["exec"]["entry_date"], "exec_exit": b["exec"]["exit_date"],
                "entry_defer_days": b["entry_defer_days"], "entry_deferred": b["entry_deferred"],
                "exec_available": b["exec_available"], "exec_return": rb["exec_return"],
            },
            "suspended_drop": {
                "dropped": c["dropped"], "drop_reason": c["drop_reason"],
                "entry_defer_days": c["entry_defer_days"], "exec_available": c["exec_available"],
                "exec_return": rc["exec_return"],
            },
        })

    # 对齐不变式
    ok = True
    reasons = []
    for r in rows:
        n = r["normal"]
        if not (n["exec_entry"] and n["exec_entry"] > r["signal_date"]):
            ok = False; reasons.append(f"{r['signal_date']} 入场日未晚于信号日")
        if n["entry_defer_days"] > 2:
            ok = False; reasons.append("顺延超过 2 个交易日")
        if not n["stat_equals_exec_dates"]:
            ok = False; reasons.append("无停牌时统计窗口与执行窗口应一致")
        if not n["stat_t_plus_1_anchor_ok"]:
            ok = False; reasons.append("统计标签收益与 open(t+1)→open(t+1+H) 复算不一致")
        sd = r["suspended_entry_defer"]
        if not (sd["entry_defer_days"] == 1 and sd["exec_available"]):
            ok = False; reasons.append("停牌 1 日样本未按顺延 1 日对齐")
        s = r["suspended_drop"]
        if not (s["dropped"] and s["exec_available"] is False):
            ok = False; reasons.append("弃单样本未被标记为 dropped")
        if s["exec_return"] is not None:
            ok = False; reasons.append("弃单样本不得产出可执行收益")
    return {
        "mode": "align-a4",
        "sample_code": code,
        "calendar_window": [cal[0], cal[-1]],
        "rows": rows,
        "suspended_days_in_window": sorted(sus_days)[:5],
        "pass": ok,
        "reasons": reasons,
        "stat_vs_exec": "stat=统计标签窗口（t+1 开盘→t+1+H 开盘，SL-1 §5.1；不受可交易性影响）；"
                        "exec=顺延后可成交窗口（顺延后开盘入/开盘出）",
    }


def pit_probe(reb="2026-11-20", zero_reb="2013-02-28", as_of="2026-11-20"):
    """B1 取证：双表取交（PIT 两表）+ 零成交剔除 + 行业 as-of（真实库，只读）。"""
    from src.data import pit_snapshot
    from src.factors import panel_engine, pit_filters

    con = _ro_conn()
    try:
        snap = pit_filters.snapshot_included(con, reb)
        trad = pit_filters.tradable_pit(con, reb)
        inter = set(snap) & set(trad)
        kept, stats = pit_filters.pit_universe(reb, DB, conn=con)
        zv_kept, zv_stats = pit_filters.pit_universe(zero_reb, DB, conn=con)
        zv_codes = [r[0] for r in con.execute(
            "SELECT code FROM stock_tradability "
            "WHERE trade_date=? AND suspend_basis='zero_volume' ORDER BY code",
            (zero_reb,)).fetchall()]
        # 行业 as-of：取有 >=2 个快照日的票，验证只取 <= as_of 的最近快照
        multi_codes = [r[0] for r in con.execute(
            "SELECT code FROM stock_industry GROUP BY code "
            "HAVING COUNT(DISTINCT snapshot_date)>=2 ORDER BY code LIMIT 3").fetchall()]
        _ind, ind_stats = pit_filters.industry_asof(con, multi_codes, as_of)
        per_code = []
        for c in multi_codes:
            r = pit_snapshot.select_stock_industry(con, c, as_of)
            all_dates = [x[0] for x in con.execute(
                "SELECT snapshot_date FROM stock_industry WHERE code=? "
                "ORDER BY snapshot_date", (c,)).fetchall()]
            chosen = r.get("snapshot_date")
            per_code.append({
                "code": c,
                "all_snapshot_dates": all_dates,
                "chosen_snapshot_date": chosen,
                "chosen_industry": (r.get("industry") or {}).get("sw_l1"),
                "available": bool(r.get("available")),
                "future_rows_used": bool(chosen and str(chosen) > as_of),
            })
        # 真实接线：load_universe 必须逐票等于 pit_filters.pit_universe
        load_universe_codes = panel_engine.load_universe(con, reb)
        # 旧口径对照（非 PIT universe_snapshot），证明已切换
        nonpit = [r[0] for r in con.execute(
            "SELECT code FROM universe_snapshot WHERE rebalance_date=? "
            "AND rule_version=? AND included=1",
            (reb, panel_engine.RULE_VERSION)).fetchall()]
    finally:
        con.close()

    excluded = {k: stats[k] for k in
                ("not_in_snapshot", "not_tradable_at_t", "north", "st",
                 "zero_volume", "suspended", "limit_buy", "limit_sell",
                 "no_tradability")}
    excl = sum(excluded.values())
    # 零成交分支的真实库数据事实：stock_tradability 的 zero_volume 行是**日频**，
    # 当前库 204 个 rebalance 日上 0 行（故该分支在真实 reb 日不触发，
    # 由 tests/test_sl2_pipeline.py::test_pit_universe_zero_volume_excluded 用真实行值沙箱覆盖）
    zv_rows_total = 0
    con2 = _ro_conn()
    try:
        zv_rows_total = con2.execute(
            "SELECT COUNT(*) FROM stock_tradability WHERE suspend_basis='zero_volume'"
        ).fetchone()[0]
        zv_rows_on_reb = con2.execute(
            "SELECT COUNT(*) FROM stock_tradability "
            "WHERE suspend_basis='zero_volume' AND trade_date IN "
            "  (SELECT DISTINCT rebalance_date FROM universe_snapshot_pit)"
        ).fetchone()[0]
    finally:
        con2.close()
    ok = (
        set(kept) <= inter
        and len(kept) == (stats["snapshot_included"] - excl)
        and all(not p["future_rows_used"] for p in per_code)
        and load_universe_codes == kept
        and sorted(nonpit) != sorted(kept)
    )
    return {
        "mode": "pit-probe",
        "reb": reb,
        "snapshot_pit_included": stats["snapshot_included"],
        "tradable_pit_tradable": len(trad),
        "dual_table_intersection": len(inter),
        "kept": stats["kept"],
        "excluded": excluded,
        "source": stats["source"],
        "caveats": stats["caveats"],
        "zero_volume_data_fact": {
            "stock_tradability_zero_volume_rows": zv_rows_total,
            "zero_volume_rows_on_rebalance_dates": zv_rows_on_reb,
            "branch_coverage": (
                "tests/test_sl2_pipeline.py::test_pit_universe_zero_volume_excluded"
                "（真实行值沙箱：sz.000805 @ 2013-02-28 suspend_basis=zero_volume）"),
        },
        "zero_volume_case": {
            "reb": zero_reb,
            "zero_volume_codes_in_tradability": zv_codes,
            "zero_volume_excluded": zv_stats["zero_volume"],
            "kept_overlaps_zero_volume": sorted(set(zv_kept) & set(zv_codes)),
        },
        "industry_asof": {"as_of": as_of, "stats": ind_stats, "per_code": per_code},
        "load_universe": {"n": len(load_universe_codes),
                          "equals_pit_universe": load_universe_codes == kept},
        "legacy_non_pit_snapshot": {"n": len(nonpit),
                                    "differs_from_pit": sorted(nonpit) != sorted(kept)},
        "pass": ok,
    }


def adj_probe(code="sh.600000", start="2026-11-01", end="2026-12-01"):
    """B2 取证：`_apply_adj` 比值口径 vs 唯一入口 `apply_hfq`（真实库 22 日探针）。"""
    from src.data.adjust import apply_hfq
    from src.factors import panel_engine

    con = _ro_conn()
    try:
        rows = con.execute(
            "SELECT trade_date, close, adj_factor FROM stock_daily WHERE code=? "
            "AND trade_date BETWEEN ? AND ? ORDER BY trade_date",
            (code, start, end)).fetchall()
        base_map = panel_engine._latest_adj_map(con, [code])
    finally:
        con.close()
    if not rows:
        return {"mode": "adj-probe", "code": code, "rows": 0, "pass": False,
                "reason": "窗口无数据"}

    df = pd.DataFrame(rows, columns=["trade_date", "close", "adj_factor"])
    base = base_map.get(code)
    new_vals = panel_engine._apply_adj(df, base)
    ref = apply_hfq(df.copy(), price_cols=["close"], base_factor=base)
    ref_vals = ref["close"].to_numpy(dtype=float)
    adj = df["adj_factor"].to_numpy(dtype=float)
    mult = np.cumprod(adj)
    old_vals = df["close"].to_numpy(dtype=float) * mult / mult[-1]
    rel = np.abs(new_vals - ref_vals) / np.maximum(np.abs(ref_vals), 1e-12)
    old_rel = np.abs(old_vals - ref_vals) / np.maximum(np.abs(ref_vals), 1e-12)

    series = [{
        "trade_date": r.trade_date,
        "close": float(r.close),
        "adj_factor": float(r.adj_factor),
        "hfq_ratio_new": float(nv),
        "hfq_ratio_apply_hfq": float(rv),
        "hfq_cumprod_old": float(ov),
    } for r, nv, rv, ov in zip(df.itertuples(index=False), new_vals, ref_vals, old_vals)]

    ok = bool(len(rows) == 22 and float(np.max(rel)) < 1e-9)
    return {
        "mode": "adj-probe",
        "code": code,
        "window": [start, end],
        "rows": len(rows),
        "base_factor": base,
        "semantics": "hfq = close * adj_factor / base_factor",
        "first_day": {"date": series[0]["trade_date"],
                      "close": series[0]["close"],
                      "old_cumprod": series[0]["hfq_cumprod_old"],
                      "new_ratio": series[0]["hfq_ratio_new"],
                      "apply_hfq": series[0]["hfq_ratio_apply_hfq"]},
        "last_day": {"date": series[-1]["trade_date"],
                     "close": series[-1]["close"],
                     "old_cumprod": series[-1]["hfq_cumprod_old"],
                     "new_ratio": series[-1]["hfq_ratio_new"],
                     "apply_hfq": series[-1]["hfq_ratio_apply_hfq"]},
        "max_rel_diff_new_vs_apply_hfq": float(np.max(rel)),
        "max_rel_diff_old_vs_apply_hfq": float(np.max(old_rel)),
        "series": series,
        "pass": ok,
    }


def m_correction(m_batch=None, frozen_m_batch=None):
    """A6/N2：多重检验分母修正（m_cum 只从 trials_ledger 读，缺账本/未冻结 fail-closed）。"""
    out = {"mode": "m-correction", "ledger": LEDGER, "cases": {}}
    cases = {
        "no_prereg": dict(m_batch=None, ledger_path=LEDGER, frozen_m_batch=None),
        "missing_ledger": dict(m_batch=10, ledger_path="/tmp/no_such_ledger_sl2.json",
                               frozen_m_batch=10),
        "over_frozen": dict(m_batch=999, ledger_path=LEDGER, frozen_m_batch=10),
        "ok_m_batch_6": dict(m_batch=6, ledger_path=LEDGER, frozen_m_batch=6),
    }
    if m_batch is not None:
        cases["cli_m_batch"] = dict(m_batch=m_batch, ledger_path=LEDGER,
                                    frozen_m_batch=frozen_m_batch)
    for name, kw in cases.items():
        try:
            r = testing.resolve_m(**kw)
            out["cases"][name] = {"raised": False, "result": r}
        except testing.CorrectionInputError as e:
            out["cases"][name] = {"raised": True, "error": str(e)}
    ok = (out["cases"]["no_prereg"]["raised"]
          and out["cases"]["missing_ledger"]["raised"]
          and out["cases"]["over_frozen"]["raised"]
          and not out["cases"]["ok_m_batch_6"]["raised"]
          and out["cases"]["ok_m_batch_6"]["result"]["m_cum"] == 170
          and out["cases"]["ok_m_batch_6"]["result"]["m_batch"] == 6)
    out["pass"] = ok
    return out


def screen(args):
    """A2：全量过筛。预注册未冻结 m_batch → fail-closed rc=2；冻结值不符 → rc=2。"""
    if not args.frozen_m_batch:
        print("[screen] 拒绝起跑：守门人预注册未冻结 m_batch（SL-1 §四 / 派单 §三）。")
        return 2
    if args.frozen_m_batch != 473:
        print(f"[screen] 拒绝起跑：--frozen-m-batch={args.frozen_m_batch} != 冻结 473（R6）。")
        return 2
    if args.m_batch is not None and args.m_batch != args.frozen_m_batch:
        print(f"[screen] 拒绝起跑：--m-batch={args.m_batch} != --frozen-m-batch={args.frozen_m_batch}（R6）。")
        return 2
    m = testing.resolve_m(args.m_batch or args.frozen_m_batch,
                          ledger_path=LEDGER, frozen_m_batch=args.frozen_m_batch)
    if m["m"] != 643 or abs(m["alpha_bonf"] - 0.05 / 643) > 1e-12:
        print(f"[screen] 拒绝起跑：分母漂移 m={m['m']} α={m['alpha_bonf']:.6g}（冻结 643）。")
        return 2
    from src.factors.sl2_screen_engine import run_screen
    out = run_screen()
    print(f"[screen] m={m['m']} alpha_bonf={m['alpha_bonf']:.6g} "
          f"cells={out['total_cells']} passed={out['passed_count']} "
          f"rejected={out['rejected_count']} artifacts={out['artifacts']}")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="SL-2 panel 检验管线 · 过筛唯一入口")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("sl1-regression")
    sub.add_parser("repro")
    sub.add_parser("counter")
    sp_pit = sub.add_parser("pit-probe")
    sp_pit.add_argument("--reb", default="2026-11-20")
    sp_pit.add_argument("--zero-reb", default="2013-02-28")
    sp_pit.add_argument("--as-of", default="2026-11-20")
    sp_adj = sub.add_parser("adj-probe")
    sp_adj.add_argument("--code", default="sh.600000")
    sp_adj.add_argument("--start", default="2026-11-01")
    sp_adj.add_argument("--end", default="2026-12-01")
    sub.add_parser("align-a4")
    sp_m = sub.add_parser("m-correction")
    sp_m.add_argument("--m-batch", type=int, default=None)
    sp_m.add_argument("--frozen-m-batch", type=int, default=None)
    sp = sub.add_parser("screen")
    sp.add_argument("--m-batch", type=int, default=None)
    sp.add_argument("--frozen-m-batch", type=int, default=None)
    args = ap.parse_args(argv)

    if args.cmd == "sl1-regression":
        out = a1_regression()
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return 0 if out["all_match"] else 1
    if args.cmd == "repro":
        out = repro()
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return 0 if out["identical"] and out["all_match"] else 1
    if args.cmd == "counter":
        out = counter()
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return 0 if out["results"]["R5"].get("pass", False) else 1
    if args.cmd == "pit-probe":
        out = pit_probe(reb=args.reb, zero_reb=args.zero_reb, as_of=args.as_of)
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return 0 if out["pass"] else 1
    if args.cmd == "adj-probe":
        out = adj_probe(code=args.code, start=args.start, end=args.end)
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return 0 if out["pass"] else 1
    if args.cmd == "align-a4":
        out = align_a4()
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return 0 if out["pass"] else 1
    if args.cmd == "m-correction":
        out = m_correction(args.m_batch, args.frozen_m_batch)
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return 0 if out["pass"] else 1
    if args.cmd == "screen":
        return screen(args)
    return 2


if __name__ == "__main__":
    sys.exit(main())
