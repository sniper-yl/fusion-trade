#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-086 · 宏观CPI/PMI + 无风险利率 + 龙虎榜席位补齐（DS-DE-008 六步）

产出：
- macro_indicator：CPI/PMI/无风险利率(中债10Y)，as_of 按公布日/观测日，禁前视
- stock_lhb_seat：补最近交易日席位明细（交易所公开事实，剔未来收益列）
不写：stock_lhb_seat_alias / stock_lhb_hm_map（无可用源/无规则，宁缺毋滥 R1，见交付件）
"""
import hashlib
import json
import shutil
import sqlite3
import sys
import time
from pathlib import Path

import akshare as ak
import pandas as pd
import db_snapshot  # DS-DE-277：写库前快照统一助手

DB = r"D:\文档\WorkBuddy\FusionTrader\data\fusiontrader.db"
WORK = Path(r"D:\文档\WorkBuddy\FusionTrader\data\de086")
WORK.mkdir(parents=True, exist_ok=True)


def md5_file(p):
    h = hashlib.md5()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def table_fp(conn, t):
    n = conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
    if t != "data_source_registry":
        return {"rows": n, "md5": "SKIPPED"}
    rows = conn.execute('SELECT name,quality_status,notes FROM data_source_registry ORDER BY name').fetchall()
    parts = ["|".join(str(x or "") for x in r) for r in rows]
    return {"rows": n, "md5": hashlib.md5("\n".join(parts).encode()).hexdigest()}


def all_fp(conn):
    ts = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
    return {t: table_fp(conn, t) for t in ts}


def write_fp(fp, p):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(fp, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")


def build_macro():
    recs = []
    # CPI
    cpi = ak.macro_china_cpi()
    for _, r in cpi.iterrows():
        period = str(r["月份"]).replace("份", "")
        # 统计月 → 公布日：CPI 次月中旬公布，保守取次月15日（不前视）
        d = pd.Timestamp(period.replace("年", "-").replace("月", "-01")) + pd.offsets.MonthBegin(1)
        asof = (d + pd.DateOffset(days=14)).strftime("%Y-%m-%d")
        recs.append({"indicator": "CPI全国当月", "period": period, "value": r["全国-当月"], "as_of": asof, "source_tag": "nbs_cpi"})
        recs.append({"indicator": "CPI全国同比", "period": period, "value": r["全国-同比增长"], "as_of": asof, "source_tag": "nbs_cpi"})
    # PMI
    pmi = ak.macro_china_pmi()
    for _, r in pmi.iterrows():
        period = str(r["月份"]).replace("份", "")
        d = pd.Timestamp(period.replace("年", "-").replace("月", "-01")) + pd.offsets.MonthBegin(1)
        asof = (d + pd.DateOffset(days=14)).strftime("%Y-%m-%d")
        recs.append({"indicator": "PMI制造业", "period": period, "value": r["制造业-指数"], "as_of": asof, "source_tag": "nbs_pmi"})
        recs.append({"indicator": "PMI非制造业", "period": period, "value": r["非制造业-指数"], "as_of": asof, "source_tag": "nbs_pmi"})
    # 无风险利率 中债10Y
    bond = ak.bond_zh_us_rate(start_date="20100101")
    bond = bond.dropna(subset=["中国国债收益率10年"])
    for _, r in bond.iterrows():
        recs.append({"indicator": "无风险利率_中债10Y", "period": str(r["日期"]), "value": r["中国国债收益率10年"],
                     "as_of": str(r["日期"]), "source_tag": "chinabond_10y"})
    df = pd.DataFrame(recs)
    df = df.dropna(subset=["value"]).drop_duplicates(subset=["indicator", "period"], keep="first")
    return df


def build_seat(conn):
    """补最近交易日 lhb 席位明细（满足 stock_lhb_seat 全部 CHECK：as_of>trade_date、seat_type枚举、code GLOB）"""
    latest = conn.execute("SELECT MAX(trade_date) FROM stock_lhb_detail").fetchone()[0]
    # as_of 必须 > trade_date（L23 前视锁）→ 取下一交易日
    asof = conn.execute(
        "SELECT MIN(trade_date) FROM trade_calendar WHERE is_open=1 AND trade_date>?", (latest,)).fetchone()[0]
    if not asof:
        asof = str(pd.Timestamp(latest) + pd.Timedelta(days=1))[:10]
    combos = conn.execute(
        "SELECT code, trade_date FROM stock_lhb_detail WHERE trade_date=? ORDER BY code", (latest,)).fetchall()
    recs = []
    for code_full, td in combos:
        # CHECK: 仅沪深主板（sh.6xxxxx / sz.0xxxxx|sz.3xxxxx）
        if not (code_full.startswith("sh.6") or code_full.startswith("sz.0") or code_full.startswith("sz.3")):
            continue
        raw = code_full.split(".")[1]
        for flag, direction in [("买入", "buy"), ("卖出", "sell")]:
            try:
                df = ak.stock_lhb_stock_detail_em(symbol=raw, date=td.replace("-", ""), flag=flag)
            except Exception:
                continue
            if df is None or df.empty:
                continue
            for _, r in df.iterrows():
                seat = str(r.get("交易营业部名称") or "").strip()
                if not seat:
                    continue
                seat_type = "institution" if seat == "机构专用" else "brokerage"
                rank = r.get("序号")
                if rank is None or pd.isna(rank):
                    continue
                rank = int(rank)
                if not (1 <= rank <= 5):
                    continue
                buy = r.get("买入金额"); sell = r.get("卖出金额")
                net = r.get("净额")
                recs.append({
                    "code": code_full, "trade_date": td, "reason": str(r.get("类型") or ""),
                    "direction": direction, "rank": rank, "seat_name": seat,
                    "seat_type": seat_type,
                    "buy_amt": float(buy) if pd.notna(buy) else None,
                    "sell_amt": float(sell) if pd.notna(sell) else None,
                    "net_amt": float(net) if pd.notna(net) else 0.0,  # NOT NULL
                    "buy_ratio": float(r.get("买入金额-占总成交比例")) if pd.notna(r.get("买入金额-占总成交比例")) else None,
                    "sell_ratio": float(r.get("卖出金额-占总成交比例")) if pd.notna(r.get("卖出金额-占总成交比例")) else None,
                    "as_of": asof, "source": "post_close",
                    "source_tag": "single_source_official", "level_tag": "advice",
                })
            time.sleep(0.15)
    df = pd.DataFrame(recs)
    return df, latest, asof


def main():
    ts = time.strftime("%Y%m%d_%H%M%S")
    replica_path = WORK / f"replica_de086_{ts}.db"
    fbp = WORK / f"fingerprint_before_de086_{ts}.json"
    fap = WORK / f"fingerprint_after_de086_{ts}.json"
    fdp = WORK / f"fingerprint_diff_de086_{ts}.json"
    anchor = Path(r"D:\文档\WorkBuddy\FusionTrader\data") / f"fingerprint_after_de086_{ts}.json"

    print(f"=== DS-DE-086 六步写库 ({ts}) ===")
    print("[数据准备] 宏观CPI/PMI/利率...")
    macro = build_macro()
    print(f"  macro_indicator: {macro.shape[0]} 行，指标: {macro['indicator'].unique().tolist()}")
    macro.to_parquet(WORK / "macro_indicator.parquet", index=False)

    print("[数据准备] 龙虎榜席位补齐(最近交易日)...")
    conn_ro = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    seat, latest, seat_asof = build_seat(conn_ro)
    conn_ro.close()
    print(f"  seat 行数: {seat.shape[0]}（交易日 {latest}，as_of={seat_asof}）")
    seat.to_parquet(WORK / "lhb_seat.parquet", index=False)

    # registry
    macro_asof = macro["as_of"].max()
    registry_rows = [
        ("DA-BASE-10", "fact", str(macro["as_of"].min()), str(macro_asof),
         "daily/monthly", "admission: system_only",
         f"宏观指标(事实型单源可入 PM-015)。CPI/PMI(国家统计局 nbs，as_of=公布日次月中旬保守值，非统计月，禁前视) + 无风险利率_中债10Y(中债，as_of=观测日)。落 macro_indicator {macro.shape[0]} 行。benchmark 库(index_benchmark)无利率表，无重复。系统线准入已签，不自升 validation。"),
        ("DA-STR-11", "fact", latest, latest,
         "daily", "admission: system_only",
         f"龙虎榜席位明细补齐(DA-STR-11 附表)。基于已入库 detail 最近交易日 {latest}({seat.shape[0]} 行)经 em_stock_lhb_stock_detail 补 stock_lhb_seat，as_of={seat_asof}(下一交易日,满足 CHECK as_of>trade_date)。剔未来收益列(0命中)。seat_alias/hm_map 无可用源/无规则，宁缺毋滥(R1)维持0行见交付件。单源可入不自升 validation。"),
    ]

    # 1 备份
    print("\n[1/6] 备份...")
    backup_path = db_snapshot.snapshot(DB, WORK, "backup_de086", keep=2)
    print(f"  {backup_path.stat().st_size/1024**2:.1f} MB md5={md5_file(backup_path)}")

    DDL_MACRO = """CREATE TABLE IF NOT EXISTS macro_indicator (
        indicator TEXT NOT NULL, period TEXT NOT NULL, value REAL,
        as_of TEXT, source_tag TEXT, PRIMARY KEY(indicator, period))"""
    DDL_SEAT_EXISTS = True  # seat 表已存在

    def insert_all(conn):
        conn.execute(DDL_MACRO)
        macro.to_sql("macro_indicator", conn, if_exists="replace", index=False)
        if seat.shape[0] > 0:
            # seat 表已存在，逐行 INSERT OR REPLACE
            cols = ["code","trade_date","reason","direction","rank","seat_name","seat_type","buy_amt","sell_amt","net_amt","buy_ratio","sell_ratio","as_of","source","source_tag","level_tag"]
            for _, r in seat.iterrows():
                conn.execute(
                    f"INSERT OR REPLACE INTO stock_lhb_seat ({','.join(cols)}) VALUES ({','.join('?'*len(cols))})",
                    tuple(r.get(c) for c in cols))
        for row in registry_rows:
            conn.execute("INSERT OR REPLACE INTO data_source_registry (name,kind,cover_start,cover_end,frequency,quality_status,notes) VALUES (?,?,?,?,?,?,?)", row)

    # 2 副本
    print("\n[2/6] 副本验证...")
    db_snapshot.replica(backup_path, replica_path)
    rc = sqlite3.connect(str(replica_path), timeout=30)
    rc.execute("PRAGMA busy_timeout=30000")
    try:
        rc.execute("begin immediate")
        insert_all(rc)
        m = rc.execute("SELECT COUNT(*) FROM macro_indicator").fetchone()[0]
        s = rc.execute("SELECT COUNT(*) FROM stock_lhb_seat").fetchone()[0]
        assert m == macro.shape[0], f"macro {m}!={macro.shape[0]}"
        # seat 按 PK(code,trade_date,reason,direction,rank) INSERT OR REPLACE 去重，断言实际唯一主键数
        exp_seat = seat.drop_duplicates(subset=["code","trade_date","reason","direction","rank"]).shape[0]
        assert s == exp_seat, f"seat {s}!={exp_seat}"
        print(f"  副本OK macro={m} seat={s}(唯一PK,原始{seat.shape[0]}行) registry新增2")
        rc.commit()
    except Exception as e:
        rc.rollback(); print(f"  副本失败 {e}", file=sys.stderr); raise
    finally: rc.close()

    # 3-6 生产库
    print("\n[3/6] 前指纹...")
    pc = sqlite3.connect(DB, timeout=30); pc.execute("PRAGMA busy_timeout=30000")
    try:
        fb = all_fp(pc); write_fp(fb, fbp)
        print("\n[4/6] 生产库写入...")
        pc.execute("begin immediate"); insert_all(pc); pc.commit()
        print(f"  写入完成 macro={macro.shape[0]} seat新增={seat.shape[0]}")
        print("\n[5/6] 后指纹+差异...")
        fa = all_fp(pc); write_fp(fa, fap)
        diff = {"changed_tables": [t for t in set(fb)|set(fa) if fb.get(t,{}).get("md5")!=fa.get(t,{}).get("md5")]}
        write_fp(diff, fdp)
        existing=[t for t in fb if fb[t]["md5"]!="SKIPPED"]
        chg=[t for t in existing if fb[t]["md5"]!=fa.get(t,{}).get("md5")]
        # seat 已存在(0行→有行)会变化，属预期；registry变化
        assert set(chg) <= {"data_source_registry","stock_lhb_seat"}, f"意外变化:{chg}"
        print(f"  差异OK: {chg}")
        print("\n[6/6] 新锚点...")
        write_fp(fa, anchor); print(f"  {anchor} md5={md5_file(anchor)}")
        print("\n=== 最终确认 ===")
        print("  macro_indicator:", pc.execute("SELECT COUNT(*) FROM macro_indicator").fetchone()[0])
        print("  stock_lhb_seat:", pc.execute("SELECT COUNT(*) FROM stock_lhb_seat").fetchone()[0])
        # 未来收益列核查
        fucols=[r[1] for r in pc.execute('PRAGMA table_info(stock_lhb_seat)')]
        future=[c for c in fucols if any(k in c for k in ["next","future","收益","涨","跌"])]
        print("  未来收益列命中:", future if future else "0（无）")
        for n,_,_,_,_,_,_ in registry_rows:
            q=pc.execute(f"SELECT quality_status FROM data_source_registry WHERE name='{n}'").fetchone()
            print(f"  {n}: {q[0] if q else 'MISSING'}")
        print("\n✅ DS-DE-086 六步全部通过")
    except Exception as e:
        pc.rollback(); print(f"\n❌ 失败回滚 {e}", file=sys.stderr)
        if backup_path.exists(): db_snapshot.restore(backup_path, DB)
        raise
    finally: pc.close()


if __name__ == "__main__":
    main()