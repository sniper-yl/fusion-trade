#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DS-DE-222 续令 · 三表真实数据补全 + 7 指数全覆盖（数据工程，用户当场指令 2026-11-29）

接 DE-222 首轮（三表建成 + 3 新源）。本轮补全：
  A) store_sys_benchmark.db（六步）：
     - sh000300/sh000905/sh000852 gap 补齐：2026-11-14~11-27（TDX 本地，与既有 akshare 序列
       重叠日已证一致 rel≤7.7e-07；只插缺口日期，零重叠零改既有行）
     - csi932000 中证2000 全历史（csindex 官网=指数发布方一手源，vendor=csindex_official；
       首轮登记 blocked_pending → 本轮接入）
     - sync_state ×4（last_synced_date=2026-11-27）
  B) data/fusiontrader.db（六步）：
     - market_judgement 回填 9 个交易日（11-16~11-26，逐日事实重算，确定性 stage 规则；
       11-27/11-29 已有行不动）——「每日真实研判」
     - etl_run_log +2 行真实操作留痕（index ingest @bench锚点ts；SL-DE-130 E-1 回填 @00:43:05）
     - data_source_registry：932000 行 blocked_pending→fact（csindex 覆盖起止）
     - etl_state +1：backtest_equity 暂无历史净值序列登记（引擎内存计算未落盘、9 个已录 run
       仅汇总指标；重跑会因 11-28 后 adj_factor 更新与已录 run 失配——R1 禁造数）
  C) data/fusiontrader_sim.db（六步）：etl_run_log +1 行（E-1 回填留痕，与生产库一致）

取证 data/dsde222/round2/。R11 复核单另落（DS-QA-139）。
"""
from __future__ import annotations

import json
import sqlite3
import struct
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dsde222_ui_tables_and_indices import (  # noqa: E402
    BENCH_DB, OUT, PROD_DB, SIM_DB, TDX, log, parse_day_file, six_step)

R2 = OUT / "round2"
R2.mkdir(parents=True, exist_ok=True)
NOW = datetime.now().isoformat(timespec="seconds")
Q = chr(39)


def sq(s: str) -> str:
    return s.replace(Q, Q * 2)


# ------------------------------------------------------------------
# A) benchmark：3 gap + csi932000
# ------------------------------------------------------------------
def fetch_csi2000() -> tuple[list[dict], int]:
    """csindex 官方全历史。OHLC 任一缺失 → 跳过该行并计数（R1：缺就缺，不补不插值）；
    仅成交量缺失 → NULL（诚实留空）。返回 (rows, skipped_ohlc)。"""
    import math
    import akshare as ak
    df = ak.index_hist_csindex(symbol='932000', start_date='20130101', end_date='20261129')
    df = df.sort_values('日期')
    rows, skipped = [], 0
    for _, r in df.iterrows():
        d = r['日期']
        td = f"{d.year:04d}-{d.month:02d}-{d.day:02d}"
        o, h, l, c = (r[k] for k in ('开盘', '最高', '最低', '收盘'))
        if any(v is None or (isinstance(v, float) and math.isnan(v)) for v in (o, h, l, c)):
            skipped += 1
            continue
        v = r['成交量']
        v = None if v is None or (isinstance(v, float) and math.isnan(v)) else int(float(v))
        rows.append({"td": td, "o": round(float(o), 4), "h": round(float(h), 4),
                     "l": round(float(l), 4), "c": round(float(c), 4), "v": v})
    return rows, skipped


def bench_statements() -> tuple[list[str], dict]:
    stmts: list[str] = []
    meta: dict = {}
    con = sqlite3.connect(f"file:{BENCH_DB}?mode=ro", uri=True)
    con.execute("PRAGMA query_only=1")
    for code in ("sh000300", "sh000905", "sh000852"):
        mx = con.execute("SELECT MAX(trade_date) FROM index_benchmark WHERE index_code=?",
                         (code,)).fetchone()[0]
        bars = parse_day_file(TDX / f"vipdoc/sh/lday/{code}.day")
        gap = [r for r in bars if r[0] > int(mx.replace("-", ""))]
        assert gap, f"{code} 无缺口？"
        cover_start = f"{bars[0][0]//10000:04d}-{bars[0][0]//100%100:02d}-{bars[0][0]%100:02d}"
        cover_end = f"{bars[-1][0]//10000:04d}-{bars[-1][0]//100%100:02d}-{bars[-1][0]%100:02d}"
        name = con.execute("SELECT index_name FROM index_benchmark WHERE index_code=? LIMIT 1",
                           (code,)).fetchone()[0]
        vals = []
        for d, o, h, l, c, v in gap:
            td = f"{d//10000:04d}-{d//100%100:02d}-{d%100:02d}"
            vals.append(f"('{code}','{sq(name)}','{td}',{o},{h},{l},{c},{v},"
                        f"'tdx_local','post_close','validation','{cover_start}','{cover_end}',"
                        f"'{td} 15:00:00','{NOW}')")
        stmts.append("INSERT INTO index_benchmark (index_code,index_name,trade_date,open,high,low,"
                     "close,volume,vendor,source,level_tag,cover_start,cover_end,as_of,ingest_at) "
                     "VALUES " + ",".join(vals))
        stmts.append("INSERT OR REPLACE INTO sync_state (index_code,last_synced_date,last_synced_at,"
                     f"rows_total) VALUES ('{code}','{cover_end}','{NOW}',"
                     f"{con.execute('SELECT COUNT(*) FROM index_benchmark WHERE index_code=?', (code,)).fetchone()[0] + len(gap)})")
        meta[code] = {"gap_rows": len(gap), "gap_range": [f"{gap[0][0]}", f"{gap[-1][0]}"],
                      "akshare_prev_end": mx, "tdx_file_range": [cover_start, cover_end]}
    con.close()
    # csi932000 全历史（csindex 官方一手源）
    csi, csi_skipped = fetch_csi2000()
    vals = []
    for r in csi:
        v = "NULL" if r["v"] is None else str(r["v"])
        vals.append(f"('csi932000','中证2000','{r['td']}',{r['o']},{r['h']},{r['l']},{r['c']},{v},"
                    f"'csindex_official','post_close','validation','{csi[0]['td']}','{csi[-1]['td']}',"
                    f"'{r['td']} 15:00:00','{NOW}')")
    stmts.append("INSERT INTO index_benchmark (index_code,index_name,trade_date,open,high,low,"
                 "close,volume,vendor,source,level_tag,cover_start,cover_end,as_of,ingest_at) "
                 "VALUES " + ",".join(vals))
    stmts.append("INSERT OR REPLACE INTO sync_state (index_code,last_synced_date,last_synced_at,"
                 f"rows_total) VALUES ('csi932000','{csi[-1]['td']}','{NOW}',{len(csi)})")
    meta["csi932000"] = {"rows": len(csi), "skipped_ohlc_null": csi_skipped,
                         "range": [csi[0]['td'], csi[-1]['td']],
                         "vendor": "csindex_official", "src": "akshare.index_hist_csindex(932000)"}
    return stmts, meta


def bench_verify(rc: sqlite3.Connection, base_counts: dict):
    for code, plus in (("sh000300", 10), ("sh000905", 10), ("sh000852", 10)):
        got = rc.execute("SELECT COUNT(*), MAX(trade_date) FROM index_benchmark WHERE index_code=?",
                         (code,)).fetchone()
        if got[1] != "2026-11-27":
            raise SystemExit(f"[r2bench] {code} 未到 11-27: {got}")
    dup = rc.execute("SELECT COUNT(*) FROM (SELECT index_code,trade_date,COUNT(*) c "
                     "FROM index_benchmark GROUP BY index_code,trade_date HAVING c>1)").fetchone()[0]
    if dup:
        raise SystemExit(f"[r2bench] 出现重复 (index_code,trade_date) {dup} 组")
    ak = rc.execute("SELECT COUNT(*) FROM index_benchmark WHERE vendor='akshare'").fetchone()[0]
    if ak != 4094 + 4094 + 2936:
        raise SystemExit(f"[r2bench] 既有 akshare 行数被改 {ak}")
    n = rc.execute("SELECT COUNT(*), MIN(trade_date), MAX(trade_date) FROM index_benchmark "
                   "WHERE index_code='csi932000'").fetchone()
    if n[0] < 1000:
        raise SystemExit(f"[r2bench] csi932000 行数异常 {n}")
    log(f"[r2bench] 副本验证：gap 到位/零重复/akshare 零改动/csi932000 {n[0]} 行({n[1]}~{n[2]}) 全过")


# ------------------------------------------------------------------
# B/C) 研判回填 + etl 留痕 + 登记
# ------------------------------------------------------------------
BACKFILL_DAYS = ["2026-11-16", "2026-11-17", "2026-11-18", "2026-11-19", "2026-11-20",
                 "2026-11-23", "2026-11-24", "2026-11-25", "2026-11-26"]  # 11-27 已有行


def daily_facts() -> dict:
    sh = {r[0]: r for r in parse_day_file(TDX / "vipdoc/sh/lday/sh000001.day")}
    sz = {r[0]: r for r in parse_day_file(TDX / "vipdoc/sz/lday/sz399001.day")}
    con = sqlite3.connect(f"file:{PROD_DB}?mode=ro", uri=True)
    con.execute("PRAGMA query_only=1")
    days = sorted({r[0] for r in con.execute(
        "SELECT DISTINCT trade_date FROM stock_daily WHERE trade_date>='2026-11-12' "
        "AND trade_date<='2026-11-27'")})
    amt = dict(con.execute("SELECT trade_date, ROUND(SUM(amount)/1e8,1) FROM stock_daily "
                           "WHERE trade_date>='2026-11-12' AND trade_date<='2026-11-27' GROUP BY trade_date"))
    br = {}
    for i, d in enumerate(days):
        if i == 0:
            continue
        prev = days[i - 1]
        br[d] = con.execute(
            "SELECT SUM(CASE WHEN a.close>b.close THEN 1 ELSE 0 END),"
            "SUM(CASE WHEN a.close<b.close THEN 1 ELSE 0 END),"
            "SUM(CASE WHEN a.close=b.close THEN 1 ELSE 0 END), COUNT(*) "
            "FROM stock_daily a JOIN stock_daily b ON a.code=b.code AND b.trade_date=? "
            "WHERE a.trade_date=?", (prev, d)).fetchone()
    con.close()
    out = {}
    for d in BACKFILL_DAYS:
        di = int(d.replace("-", ""))
        prev_d = days[days.index(d) - 1]
        shc, shp = sh[di][4], sh[int(prev_d.replace("-", ""))][4]
        szc = sz[di][4]
        shchg = round(100 * (shc / shp - 1), 2)
        a, dc_, f_, tot = br[d]
        ratio = round(amt[d] / amt[prev_d], 2)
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
        amt3 = [amt[x] for x in days[max(0, days.index(d) - 2):days.index(d) + 1]]
        c1 = len(amt3) == 3 and all(x < 9000 for x in amt3)
        c2 = abs(shchg) > 2
        out[d] = {"sh_close": shc, "sh_chg": shchg, "sz_close": szc, "amount": amt[d],
                  "amount_prev": amt[prev_d], "ratio": ratio, "adv": a, "dec": dc_, "flat": f_,
                  "paired": tot, "stage": stage, "cond1_3d_lt9000": c1, "cond2_abs2pct": c2,
                  "prev_day": prev_d, "amt3": amt3, "amt3_days": days[max(0, days.index(d) - 2):days.index(d) + 1]}
    (R2 / "backfill_facts.json").write_text(json.dumps(out, ensure_ascii=False, indent=1),
                                            encoding="utf-8")
    return out


def prod_statements(facts: dict) -> tuple[list[str], list[str], dict]:
    stmts: list[str] = []
    bench_anchor = json.loads((OUT / "bench" / "anchor.json").read_text())
    ingest_ts = bench_anchor["ts"]
    for d, f in facts.items():
        basis = (f"{d} 收盘事实（来源：TDX 本地 .day 指数文件 + 生产库 stock_daily 实测，"
                 f"as_of={d}）：上证指数 {f['sh_close']}（较前交易日 {f['prev_day']} +{f['sh_chg']}%）；"
                 f"深证成指 {f['sz_close']}；沪深两市成交额 {f['amount']} 亿元"
                 f"（前日 {f['amount_prev']} 亿，量比 {f['ratio']}）；"
                 f"全市场涨/跌/平 {f['adv']}/{f['dec']}/{f['flat']}（双日有行 {f['paired']} 只）。")
        risk = ("预声明条件规则（示例阈值，待定版——AR-066 §九.2，非当期操作指令）："
                "①若沪深两市成交额连续 3 日 <9000 亿元 → 触发流动性风险提示；"
                "②若上证指数单日涨跌幅绝对值 >2% → 触发波动风险提示。"
                f"以 {d} 收盘实测：①{'触发' if f['cond1_3d_lt9000'] else '未触发'}"
                f"（滚动 3 日 {'、'.join(str(x) for x in f['amt3'])} 亿元）；"
                f"②{'条件命中' if f['cond2_abs2pct'] else '未触发'}"
                f"（+{f['sh_chg']}%）。规则状态事实陈述。")
        stmts.append("INSERT INTO market_judgement (trade_date, stage, basis, risk, source) VALUES ("
                     f"'{d}', '{sq(f['stage'])}', '{sq(basis)}', '{sq(risk)}', "
                     f"'dsde222_backfill_facts')")
    detail_ingest = ("DS-DE-222 指数补源：sh000001/sz399001/bj899050 全历史日线入库 "
                     "store_sys_benchmark.db（覆盖至 2026-11-27）；中证2000(932000) 暂无数据源"
                     "（TDX 本地无文件、akshare 无可用接口、csindex ReadTimeout）；六步留痕 data/dsde222/。"
                     "（生产库镜像记录，SIM 库同文）")
    stmts.append("INSERT INTO etl_run_log (ts,action,dataset,mode,files,bytes,status,detail) VALUES ("
                 f"'{ingest_ts}','ingest','index_benchmark','append',3,595584,'ok','{sq(detail_ingest)}')")
    detail_e1 = ("SL-DE-130 E-1：637 只 × 11-26/11-27 = 1274 行库内锚点续算填充（六步写库，"
                 "裁定 SL-AR-026 (A)；台账 DE-221；取证 data/slde130/）。")
    stmts.append("INSERT INTO etl_run_log (ts,action,dataset,mode,files,bytes,status,detail) VALUES ("
                 f"'2026-11-29T00:43:05','backfill','stock_daily.adj_factor','append',0,0,'ok',"
                 f"'{sq(detail_e1)}')")
    stmts.append("INSERT INTO etl_state (task,last_code,updated_at,note,level_tag) VALUES ("
                 f"'backtest_equity_seed','ALL','{NOW}','暂无历史净值序列可入库：回测引擎"
                 f"（src/backtest/engine.py）equity_curve 仅内存计算未落盘，prod backtest_results 9 个"
                 f" run 仅汇总指标；重跑将因 11-28 后 adj_factor 更新与已录 run 失配——按 R1 不造数，"
                 f"登记待回测任务写入侧落盘（另单）。','advice')")
    stmts.append("UPDATE data_source_registry SET kind='fact', cover_start='"
                 + meta_csi["range"][0] + "', cover_end='" + meta_csi["range"][1]
                 + "', quality_status='declared_unverified', notes='"
                 + sq("中证2000（932000）日线：csindex 官网（指数发布方一手源）经 akshare "
                      "index_hist_csindex 接入（续令 DE-223；首轮三因受阻，本轮网络恢复）；"
                      "vendor=csindex_official/source=post_close/level_tag=validation；"
                      "事实型单源+来源标注（§九 9.1）。"
                      "原登记 blocked_pending 原因（TDX 无文件/akshare 无接口/csindex 超时）已消除。")
                 + "' WHERE name='index_daily_932000_csi2000'")
    expected_append = ["market_judgement", "etl_run_log", "etl_state", "data_source_registry"]
    return stmts, expected_append, {"ingest_ts": ingest_ts}


def prod_verify(rc: sqlite3.Connection, base_counts: dict):
    n = rc.execute("SELECT COUNT(*) FROM market_judgement").fetchone()[0]
    if n != 2 + 9:
        raise SystemExit(f"[r2prod] market_judgement 行数 {n} != 11")
    bad = rc.execute("SELECT COUNT(*) FROM market_judgement WHERE position_advice IS NOT NULL "
                     "OR allow_action IS NOT NULL OR forbid_action IS NOT NULL").fetchone()[0]
    if bad:
        raise SystemExit(f"[r2prod] 三禁字段非 NULL {bad} 行")
    for d in BACKFILL_DAYS:
        r = rc.execute("SELECT stage, basis, risk FROM market_judgement WHERE trade_date=?", (d,)).fetchone()
        if not r or "收盘事实" not in r[1] or "预声明条件规则" not in r[2]:
            raise SystemExit(f"[r2prod] {d} 行文本缺失")
    e = rc.execute("SELECT COUNT(*) FROM etl_run_log").fetchone()[0]
    if e != 2:
        raise SystemExit(f"[r2prod] etl_run_log 行数 {e} != 2")
    reg = rc.execute("SELECT kind, cover_start, cover_end, quality_status FROM data_source_registry "
                     "WHERE name='index_daily_932000_csi2000'").fetchone()
    if reg[0] != "fact" or reg[3] != "declared_unverified":
        raise SystemExit(f"[r2prod] 932000 登记未更新: {reg}")
    log(f"[r2prod] 副本验证：回填 9 行 + 三禁 NULL + etl 2 行 + 932000 登记更新 全过")


def sim_statements() -> list[str]:
    detail_e1 = ("SL-DE-130 E-1：637 只 × 11-26/11-27 = 1274 行库内锚点续算填充（六步写库，"
                 "裁定 SL-AR-026 (A)；台账 DE-221；取证 data/slde130/）。")
    return ["INSERT INTO etl_run_log (ts,action,dataset,mode,files,bytes,status,detail) VALUES ("
            f"'2026-11-29T00:43:05','backfill','stock_daily.adj_factor','append',0,0,'ok',"
            f"'{sq(detail_e1)}')"]


def sim_verify(rc: sqlite3.Connection, base_counts: dict):
    n = rc.execute("SELECT COUNT(*) FROM etl_run_log").fetchone()[0]
    if n != 2:
        raise SystemExit(f"[r2sim] etl_run_log 行数 {n} != 2")
    log("[r2sim] 副本验证：E-1 留痕补入（共 2 行）全过")


meta_csi = {"range": ["", ""]}


def main():
    global meta_csi
    facts = daily_facts()
    log(f"回填 {len(facts)} 日事实计算完成")
    stmts_b, meta_b = bench_statements()
    meta_csi["range"] = meta_b["csi932000"]["range"]
    log(f"A) bench：3×gap10 行 + csi932000 {meta_b['csi932000']['rows']} 行 "
        f"({meta_b['csi932000']['range'][0]}~{meta_b['csi932000']['range'][1]})")
    a = six_step(BENCH_DB, "round2/bench", stmts_b, [], ["index_benchmark", "sync_state"], bench_verify)
    stmts_p, exp_p, m = prod_statements(facts)
    log("B) prod：研判回填 9 行 + etl_run_log +2 + etl_state +1 + registry 932000 更新")
    six_step(PROD_DB, "round2/prod", stmts_p, [], exp_p, prod_verify)
    log("C) sim：etl_run_log +1（E-1 留痕镜像）")
    six_step(SIM_DB, "round2/sim", sim_statements(), [], ["etl_run_log"], sim_verify)
    (R2 / "round2_summary.json").write_text(json.dumps(
        {"bench": {k: v for k, v in meta_b.items()}, "changed": a["changed"],
         "backfill_days": list(facts.keys()), "ts": NOW}, ensure_ascii=False, indent=1),
        encoding="utf-8")
    log("续令三库六步完成")


if __name__ == "__main__":
    main()
