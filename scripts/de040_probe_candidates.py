# -*- coding: utf-8 -*-
"""DS-DE-040 · T1：6 个 candidate 族的覆盖起止实测探测（只读，不写生产库）

输出：data/de040/probe_raw.json
口径：只用实测返回，不写任何估计值；不可测的族给出可复现的探测命令与原始结果。
"""
from __future__ import annotations

import json
import os
import sqlite3
import sys
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
EVID = ROOT / "data" / "de040"
EVID.mkdir(parents=True, exist_ok=True)

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"}
ZT_URL = ("https://push2ex.eastmoney.com/getTopicZTPool?ut=7eea3edcaed734bea9cbfc24409ed989"
          "&dpt=wz.ztzt&Pageindex=0&pagesize=10000&sort=fbt%3Aasc&date={date}")

out: dict = {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"), "probes": {}}


def rec(family: str, probe: str, **kw):
    out["probes"].setdefault(family, []).append({"probe": probe, **kw})
    print(f"[{family}] {probe} -> {json.dumps({k: v for k, v in kw.items() if k != 'raw'}, ensure_ascii=False)}")


# ---------- DATA-034 涨停池：按日期参数，逐日返回 ----------
def probe_zt(dates):
    for d in dates:
        s = time.time()
        try:
            r = requests.get(ZT_URL.format(date=d), headers=UA, timeout=15)
            j = r.json()
            data = (j.get("data") or {})
            pool = data.get("pool") if isinstance(data, dict) else None
            rec("DATA-034", "GET getTopicZTPool date=%s" % d,
                http=r.status_code, rows=(len(pool) if pool is not None else None),
                data_is_null=(j.get("data") is None), rc=j.get("rc"),
                elapsed=round(time.time() - s, 2))
        except Exception as e:
            rec("DATA-034", "GET getTopicZTPool date=%s" % d,
                error=f"{type(e).__name__}: {str(e)[:120]}", elapsed=round(time.time() - s, 2))


# ---------- 其他族：走 akshare ----------
def probe_ak(family, label, fn, note=""):
    s = time.time()
    try:
        df = fn()
        cols = list(df.columns) if df is not None else []
        rec(family, label, ok=True, rows=(len(df) if df is not None else None),
            cols=cols[:12], note=note, elapsed=round(time.time() - s, 2))
        return df
    except Exception as e:
        rec(family, label, ok=False, error=f"{type(e).__name__}: {str(e)[:160]}",
            note=note, elapsed=round(time.time() - s, 2))
        return None


def main():
    import akshare as ak
    which = sys.argv[1] if len(sys.argv) > 1 else "all"

    # DATA-036：两融个股每日明细（已入库，跨库只读实测）
    if which in ("all", "036"):
        p = ROOT / "data" / "store_sys_margin.db"
        con = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
        con.execute("PRAGMA query_only=1")
        for t, d in [("sys_margin_stock_daily_hist", "trade_date"),
                     ("sys_margin_stock_daily", "trade_date"),
                     ("sys_margin_market_daily", "trade_date"),
                     ("sys_margin_account_daily", "account_date")]:
            row = con.execute(f"SELECT COUNT(*), MIN({d}), MAX({d}), COUNT(DISTINCT {d}) FROM {t}").fetchone()
            rec("DATA-036", f"SQL {p.name}:{t}", rows=row[0], first=row[1], last=row[2],
                distinct_dates=row[3], note="跨库只读，库内实测")
        con.close()

    # DATA-034：涨停池（按日事件流）—— 网格探测可回溯起点
    if which in ("all", "034"):
        grid = ["20261112", "20261111", "20261030", "20260602", "20260105",
                "20250102", "20240102", "20230103", "20220104", "20210104",
                "20200102", "20190102", "20180102", "20170103", "20160104",
                "20150105", "20140102", "20120104", "20100104"]
        probe_zt(grid)

    # DATA-033 / DATA-037：实时快照（push2 全市场快照）
    if which in ("all", "033"):
        probe_ak("DATA-033", "ak.stock_zh_a_spot_em()", ak.stock_zh_a_spot_em,
                 note="实时快照类，返回当日截面，无历史覆盖区间")
    if which in ("all", "037"):
        probe_ak("DATA-037", "ak.stock_zh_a_spot_em()（与 DATA-033 共享底层 feed，同一次结果复用）",
                 lambda: None, note="共享 feed，见 DATA-033 探测结果")

    # DATA-035：筹码分布
    if which in ("all", "035"):
        probe_ak("DATA-035", "ak.stock_cyq_em(symbol='000001')",
                 lambda: ak.stock_cyq_em(symbol="000001", adjust=""),
                 note="筹码分布接口，历史区间以返回的日期列为准")

    # DATA-038：股东户数 + 基金持股（两个接口）
    if which in ("all", "038"):
        df1 = probe_ak("DATA-038", "ak.stock_zh_a_gdhs(symbol='最新')",
                       lambda: ak.stock_zh_a_gdhs(symbol="最新"),
                       note="股东户数：截面类（本次/上次两期），非连续时间序列")
        if df1 is not None:
            rec("DATA-038", "gdhs 列名全集", cols=list(df1.columns))
        df2 = probe_ak("DATA-038", "ak.stock_fund_stock_holder(symbol='000001')",
                       lambda: ak.stock_fund_stock_holder(symbol="000001"),
                       note="基金持股：含「截止日期」，单票样本，非全市场")
        if df2 is not None and "截止日期" in df2.columns:
            s = df2["截止日期"].astype(str)
            rec("DATA-038", "fund_holder 单票样本截止日期范围", first=s.min(), last=s.max(), rows=len(df2),
                note="仅 000001 单票样本，不得外推为全市场覆盖")

    p = EVID / "probe_raw.json"
    old = {}
    if p.exists():
        old = json.loads(p.read_text(encoding="utf-8")).get("probes", {})
    for k, v in out["probes"].items():
        old.setdefault(k, []).extend(v)
    p.write_text(json.dumps({"generated_at": out["generated_at"], "probes": old},
                            ensure_ascii=False, indent=2), encoding="utf-8")
    print("written", p)


if __name__ == "__main__":
    main()
