#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DS-DE-241 · 市场大盘研判事实行·日更薄壳（收敛市场研判端点）

用法：
  python scripts/dsde227_market_judgement_daily.py [--date YYYY-MM-DD]
    --date 指定交易日；缺省取最近一个已收盘交易日（读 trade_calendar，非 stock_daily）

职责：
  - 只把「当日事实行」收敛为幂等日更入口（trade_date PRIMARY KEY，INSERT OR REPLACE）
  - 不重写 dsde222 研判逻辑：阶梯/规则口径沿用 dsde222_round2_realdata.daily_facts 的
    确定性 stage 规则；basis/risk 采用 dsde222 格式（TDX 本地 .day 指数文件 + stock_daily 实测）
  - 非交易日 → SKIP（零读零写，不造数）；index 行情若本地无则如实 0 行 + note（R1 禁造数）
  - 六步写库（备份→副本→主库→前后指纹→差异核对→新锚点），仅写 market_judgement/etl_run_log

R1 红线：缺数据（index 行情缺失等）如实登记，不填 0/NULL 占位，不造数。
"""
from __future__ import annotations

import json
import sqlite3
import struct
import sys
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.dsde222_ui_tables_and_indices import (  # noqa: E402
    PROD_DB, TDX, log, parse_day_file, six_step)

Q = chr(39)


def sq(s: str) -> str:
    return s.replace(Q, Q * 2)


def load_trade_days(start: str = "2026-11-12") -> list[str]:
    con = sqlite3.connect(f"file:{PROD_DB}?mode=ro", uri=True)
    con.execute("PRAGMA query_only=1")
    try:
        rows = con.execute(
            "SELECT trade_date FROM trade_calendar "
            "WHERE trade_date>=? ORDER BY trade_date", (start,)).fetchall()
    finally:
        con.close()
    return [r[0] for r in rows]


def last_closed_trading_day(today: str, cal: list[str], now_hm: str = "",
                           close_ready: str = "15:00") -> str | None:
    """最近一个已收盘交易日（镜像 slde094 口径）。
    交易日且当前已过收盘就绪时刻（默认 15:00）→ 当日；否则取日历上早于今日的最近开市日。"""
    if today in cal and (not now_hm or now_hm >= close_ready):
        return today
    prev = [d for d in cal if d < today]
    return prev[-1] if prev else None


def build_fact(d: str, cal: list[str]) -> dict:
    """单日事实行：复用 dsde222 确定性口径（索引从 TDX .day，家数/金额从 stock_daily）。"""
    di = int(d.replace("-", ""))
    sh_path = TDX / "vipdoc" / "sh" / "lday" / "sh000001.day"
    sz_path = TDX / "vipdoc" / "sz" / "lday" / "sz399001.day"
    sh = {r[0]: r for r in parse_day_file(sh_path)}
    sz = {r[0]: r for r in parse_day_file(sz_path)}
    missing_index = []
    if di not in sh:
        missing_index.append("sh000001")
    if di not in sz:
        missing_index.append("sz399001")

    prev_d = cal[cal.index(d) - 1] if d in cal and cal.index(d) > 0 else None
    con = sqlite3.connect(f"file:{PROD_DB}?mode=ro", uri=True)
    con.execute("PRAGMA query_only=1")
    try:
        amt = con.execute(
            "SELECT ROUND(SUM(amount)/1e8,1) FROM stock_daily WHERE trade_date=?", (d,)).fetchone()[0]
        amt_prev = con.execute(
            "SELECT ROUND(SUM(amount)/1e8,1) FROM stock_daily WHERE trade_date=?", (prev_d,)).fetchone()[0] \
            if prev_d else None
        br = con.execute(
            "SELECT SUM(CASE WHEN a.close>b.close THEN 1 ELSE 0 END),"
            "SUM(CASE WHEN a.close<b.close THEN 1 ELSE 0 END),"
            "SUM(CASE WHEN a.close=b.close THEN 1 ELSE 0 END), COUNT(*) "
            "FROM stock_daily a JOIN stock_daily b ON a.code=b.code AND b.trade_date=? "
            "WHERE a.trade_date=?", (prev_d, d)).fetchone() if prev_d else (None,) * 4
    finally:
        con.close()
    a, dc_, f_, tot = (br or (None,) * 4)

    shc = sh[di][4] if di in sh else None
    szc = sz[di][4] if di in sz else None
    shp = sh[int(prev_d.replace("-", ""))][4] if (prev_d and int(prev_d.replace("-", "")) in sh) else None
    shchg = round(100 * (shc / shp - 1), 2) if (shc is not None and shp) else None

    ratio = round(amt / amt_prev, 2) if (amt is not None and amt_prev) else None

    if missing_index:
        stage = "数据缺失（索引行情缺：" + ",".join(missing_index) + "）"
    elif a is not None and dc_ is not None and ratio is not None and shchg is not None:
        if a > dc_ and ratio >= 1.1:
            stage = "放量普涨"
        elif a > dc_:
            stage = "普涨"
        elif a < dc_ and ratio >= 1.1:
            stage = "放量下跌"
        elif a < dc_:
            stage = "普跌"
        else:
            stage = "震荡分化"
    else:
        stage = "数据缺失（指数/家数行情缺失）"

    amt3 = []
    c1 = c2 = False
    if amt is not None and prev_d:
        idx = cal.index(d) if d in cal else -1
        amt3_days = cal[max(0, idx - 2):idx + 1] if idx >= 0 else []
        amt3 = [con_amt(x) for x in amt3_days]
        c1 = len(amt3) == 3 and all(x < 9000 for x in amt3)
        c2 = abs(shchg) > 2 if shchg is not None else False

    basis = (f"{d} 收盘事实（来源：TDX 本地 .day 指数文件 + 生产库 stock_daily 实测，as_of={d}）："
             f"上证指数 {shc if shc is not None else '缺'}"
             + (f"（较前交易日 {prev_d} +{shchg}%）" if shchg is not None else "")
             + f"；深证成指 {szc if szc is not None else '缺'}"
             + f"；沪深两市成交额 {amt} 亿元"
             + (f"（前日 {amt_prev} 亿，量比 {ratio}）" if amt_prev is not None else "")
             + f"；全市场涨/跌/平 {a if a is not None else '缺'}/{dc_ if dc_ is not None else '缺'}/{f_ if f_ is not None else '缺'}"
             + f"（双日有行 {tot if tot is not None else '缺'} 只）。")
    risk = ("预声明条件规则（示例阈值，待定版——AR-066 §九.2，非当期操作指令）："
            "①若沪深两市成交额连续 3 日 <9000 亿元 → 触发流动性风险提示；"
            "②若上证指数单日涨跌幅绝对值 >2% → 触发波动风险提示。"
            f"以 {d} 收盘实测：①{'触发' if c1 else '未触发'}"
            + (f"（滚动 3 日 {'、'.join(str(x) for x in amt3)} 亿元）；" if amt3 else "；")
            + f"②{'条件命中' if c2 else '未触发'}"
            + (f"（+{shchg}%）" if shchg is not None else "").replace("（）", "")
            + "。规则状态事实陈述。")

    return {"trade_date": d, "stage": stage, "basis": basis, "risk": risk,
            "missing_index": missing_index, "sh_close": shc, "sz_close": szc,
            "amount": amt, "adv": a, "dec": dc_, "flat": f_}


def con_amt(d: str) -> float | None:
    con = sqlite3.connect(f"file:{PROD_DB}?mode=ro", uri=True)
    con.execute("PRAGMA query_only=1")
    try:
        return con.execute(
            "SELECT ROUND(SUM(amount)/1e8,1) FROM stock_daily WHERE trade_date=?", (d,)).fetchone()[0]
    finally:
        con.close()


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--date", default=None, help="目标交易日 YYYY-MM-DD（缺省最近已收盘交易日）")
    args = ap.parse_args()

    cal = load_trade_days()
    today = date.today().isoformat()
    now_hm = datetime.now().strftime("%H:%M")
    target = args.date or last_closed_trading_day(today, cal, now_hm=now_hm)
    if not target:
        log("无法确定目标交易日，退出")
        return 1
    if target not in cal:
        log(f"{target} 非交易日 → SKIP（零读零写，不造数）")
        return 0

    fact = build_fact(target, cal)
    if fact["missing_index"]:
        log(f"目标日 {target} 索引行情缺失：{fact['missing_index']} → 如实登记，不造数（R1）")

    ts = datetime.now().isoformat(timespec="seconds")
    stmts = []
    stmts.append(
        f"INSERT OR REPLACE INTO market_judgement "
        f"(trade_date, stage, basis, risk, source) VALUES "
        f"('{target}', '{sq(fact['stage'])}', '{sq(fact['basis'])}', '{sq(fact['risk'])}', "
        f"'dsde227_market_judgement_daily')")
    etl_detail = f"DS-DE-241 日更 {target} stage={fact['stage']} missing_index={fact['missing_index']}"
    stmts.append(
        f"INSERT INTO etl_run_log (ts, action, dataset, mode, files, bytes, status, detail) VALUES "
        f"('{ts}','ingest','market_judgement','daily',1,0,'ok','{sq(etl_detail)}')")

    def verify_fn(rc, base_counts):
        n = rc.execute("SELECT COUNT(*) FROM market_judgement WHERE trade_date=?", (target,)).fetchone()[0]
        if n != 1:
            raise RuntimeError(f"market_judgement target row missing for {target}: n={n}")
        if rc.execute("SELECT COUNT(*) FROM market_judgement").fetchone()[0] < base_counts["market_judgement"]:
            raise RuntimeError("market_judgement 行数未增，中止")

    from scripts.dsde222_ui_tables_and_indices import six_step  # noqa: E402
    rc = six_step(
        db_path=PROD_DB,
        tag="dsde227_market_judgement_daily",
        statements=stmts,
        expected_new=[],
        expected_append=["market_judgement", "etl_run_log"],
        verify_fn=verify_fn,
    )
    log(f"写库完成：changed={rc.get('changed')} unexpected={rc.get('unexpected')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
