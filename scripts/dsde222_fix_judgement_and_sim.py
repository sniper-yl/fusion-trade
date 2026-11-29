#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DS-DE-222 修正脚本（两处执行期缺陷，均由六步守卫/自查发现，透明修正）

① 生产库 market_judgement 两行研判文本数字错误：compute_facts 取 .day 元组 r[3]（LOW）
   误作 CLOSE（写入 3467.41/10075.83 = 最低价；真实收盘 3606.49/10814.02，+3.73%/+7.24%）。
   → 六步 UPDATE 更正两行 stage/basis/risk（期望 changed=[market_judgement]）。
② fusiontrader_sim.db C 阶段首次执行超范围：DDL 全量带入 SIM，多建了空表 market_judgement/
   backtest_equity（端点只读生产库），指纹守卫写后拦截（unexpected）。
   → 六步 DROP 两张多余空表（期望 changed=[market_judgement, backtest_equity]），
     仅保留 etl_run_log（1 行真实操作留痕）。

取证续记 data/dsde222/{prod_fix,sim_fix}/。
"""
from __future__ import annotations

import json
import sqlite3
import struct
from datetime import datetime
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from dsde222_ui_tables_and_indices import (  # noqa: E402
    BENCH_DB, OUT, PROD_DB, SIM_DB, TDX, all_table_fp, log, md5sum, parse_day_file, six_step)

RISK_TEXT = ("预声明条件规则（示例阈值，待定版——AR-066 §九.2，非当期操作指令）："
             "①若沪深两市成交额连续 3 日 <9000 亿元 → 触发流动性风险提示；"
             "②若上证指数单日涨跌幅绝对值 >2% → 触发波动风险提示。"
             "以 2026-11-27 收盘实测：①未触发（单日 {amt} 亿元）；②条件命中（+{shchg}%，绝对值>2%）"
             "——波动提示处于触发状态，此为规则状态事实陈述。")


def compute_facts_v2() -> dict:
    """2026-11-27 市场事实（v2：收盘 = r[4]，v1 误取 r[3] 最低价——本修正即为更正该项）。"""
    sh = parse_day_file(TDX / "vipdoc/sh/lday/sh000001.day")
    sz = parse_day_file(TDX / "vipdoc/sz/lday/sz399001.day")
    shc = {r[0]: r[4] for r in sh}   # r[4]=close（v1 错取 r[3]=low）
    szc = {r[0]: r[4] for r in sz}
    con = sqlite3.connect(f"file:{PROD_DB}?mode=ro", uri=True)
    con.execute("PRAGMA query_only=1")
    amt = con.execute("SELECT ROUND(SUM(amount)/1e8,1) FROM stock_daily WHERE trade_date='2026-11-27'").fetchone()[0]
    amt26 = con.execute("SELECT ROUND(SUM(amount)/1e8,1) FROM stock_daily WHERE trade_date='2026-11-26'").fetchone()[0]
    adv, dec, flat, tot = con.execute(
        "SELECT SUM(CASE WHEN a.close>b.close THEN 1 ELSE 0 END),"
        "SUM(CASE WHEN a.close<b.close THEN 1 ELSE 0 END),"
        "SUM(CASE WHEN a.close=b.close THEN 1 ELSE 0 END), COUNT(*) "
        "FROM stock_daily a JOIN stock_daily b ON a.code=b.code AND b.trade_date='2026-11-26' "
        "WHERE a.trade_date='2026-11-27'").fetchone()
    con.close()
    facts = {
        "trade_date": "2026-11-27",
        "sh_close": shc[20261127], "sh_prev": shc[20261126],
        "sh_chg_pct": round(100 * (shc[20261127] / shc[20261126] - 1), 2),
        "sz_close": szc[20261127], "sz_chg_pct": round(100 * (szc[20261127] / szc[20261126] - 1), 2),
        "amount_yi": amt, "amount_prev_yi": amt26,
        "amount_chg_pct": round(100 * (amt / amt26 - 1), 1),
        "adv": adv, "dec": dec, "flat": flat, "paired": tot,
        "v2_note": "close 取 r[4]（v1 误取 r[3]=low 已更正）；沪/深收盘已与 .day OHLC 逐位核对",
    }
    (OUT / "judgement_facts.json").write_text(json.dumps(facts, ensure_ascii=False, indent=1),
                                              encoding="utf-8")
    return facts


def prod_fix_statements(facts: dict):
    basis = (f"{facts['trade_date']} 收盘事实（来源：TDX 本地 .day 指数文件 + 生产库 stock_daily 实测，"
             f"as_of={facts['trade_date']}；收盘值经 OHLC 逐位核对 v2）："
             f"上证指数 {facts['sh_close']}（较前日 +{facts['sh_chg_pct']}%）；"
             f"深证成指 {facts['sz_close']}（+{facts['sz_chg_pct']}%）；"
             f"沪深两市成交额 {facts['amount_yi']} 亿元（前日 {facts['amount_prev_yi']} 亿，"
             f"+{facts['amount_chg_pct']}%）；全市场涨/跌/平 {facts['adv']}/{facts['dec']}/{facts['flat']}"
             f"（较前收盘，双日有行 {facts['paired']} 只）。")
    risk = RISK_TEXT.format(amt=facts["amount_yi"], shchg=facts["sh_chg_pct"])
    stmts = []
    for td, stage, src in (("2026-11-27", "放量普涨", "dsde222_post_close_facts_v2"),
                           ("2026-11-29", "放量普涨（11-27 事实视图）", "dsde222_nontrading_day_view_v2")):
        stmts.append(
            f"UPDATE market_judgement SET stage='{stage}', "
            f"basis='{basis.replace(chr(39), chr(39) * 2)}', "
            f"risk='{risk.replace(chr(39), chr(39) * 2)}', source='{src}' WHERE trade_date='{td}'")
    return stmts, ["market_judgement"]


def prod_fix_verify(rc: sqlite3.Connection, base_counts: dict):
    rows = rc.execute("SELECT trade_date, basis, risk, position_advice, allow_action, forbid_action "
                      "FROM market_judgement ORDER BY trade_date").fetchall()
    if len(rows) != 2:
        raise SystemExit(f"[prod_fix] 行数 {len(rows)} != 2")
    for td, basis, risk, pa, aa, fa in rows:
        for c in (pa, aa, fa):
            if c is not None:
                raise SystemExit("[prod_fix] 三禁字段非 NULL")
        if "3606.49" not in basis or "+3.73%" not in basis or "10814.02" not in basis:
            raise SystemExit(f"[prod_fix] {td} basis 数字未更正: {basis[:120]}")
        if "+3.73%" not in risk:
            raise SystemExit(f"[prod_fix] {td} risk 数字未更正")
        if "3467.41" in basis or "10075.83" in basis or "+0.36%" in basis:
            raise SystemExit(f"[prod_fix] {td} 仍含 v1 错误数字")
    log("[prod_fix] 副本验证：两行数字更正 + 三禁字段 NULL + 无 v1 残留 全过")


def sim_fix_statements():
    return ["DROP TABLE IF EXISTS market_judgement",
            "DROP TABLE IF EXISTS backtest_equity"], ["market_judgement", "backtest_equity"]


def sim_fix_verify(rc: sqlite3.Connection, base_counts: dict):
    tabs = {r[0] for r in rc.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    for t in ("market_judgement", "backtest_equity"):
        if t in tabs:
            raise SystemExit(f"[sim_fix] 多余表 {t} 未删除")
    if "etl_run_log" not in tabs:
        raise SystemExit("[sim_fix] etl_run_log 丢失")
    n = rc.execute("SELECT COUNT(*) FROM etl_run_log").fetchone()[0]
    if n != 1:
        raise SystemExit(f"[sim_fix] etl_run_log 行数 {n} != 1")
    log("[sim_fix] 副本验证：多余空表已删、etl_run_log(1 行)保留 全过")


def main():
    facts = compute_facts_v2()
    log(f"v2 事实：sh {facts['sh_close']} (+{facts['sh_chg_pct']}%) / sz {facts['sz_close']} "
        f"(+{facts['sz_chg_pct']}%) / 成交额 {facts['amount_yi']} 亿 (+{facts['amount_chg_pct']}%)")
    stmts, exp = prod_fix_statements(facts)
    six_step(PROD_DB, "prod_fix", stmts, [], exp, prod_fix_verify)
    stmts_s, exp_s = sim_fix_statements()
    six_step(SIM_DB, "sim_fix", stmts_s, [], exp_s, sim_fix_verify)
    (OUT / "fix_run_log.txt").write_text("\n".join(log_lines), encoding="utf-8")
    log("修正完成")


if __name__ == "__main__":
    main()
