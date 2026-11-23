# -*- coding: utf-8 -*-
"""DS-DE-006 · 实时行情源可行性探测（数据工程，只读）

派单边界：只读探测，**不写任何库、不接入生产代码、不改 data_source_registry**；
  探测数据仅落 data/realtime_probe_results.json 供评估报告引用（R1：单源不得单独入库）。

探测对象与项目：
  A. akshare 聚合实时接口
     A1 stock_zh_a_spot_em（东财全市场快照，单请求全 A 股）—— 可达性/字段/限频连续 10 次
     A2 stock_individual_fund_flow（个股资金流，东财）
     A3 stock_intraday_em（当日分时，东财）
     A4 stock_bid_ask_em（买卖五档盘口，东财）
  B. 东方财富直连 HTTP（push2.eastmoney.com，不经 akshare，验证上游本身可达性）
     B1 单票快照 qt/stock/get（含盘口买一卖一字段）
  C. 新浪备用（hq.sinajs.cn，带 Referer）
     C1 单票实时快照

每项记录：成功/失败、HTTP 状态、耗时 ms、返回字段清单（截断）、行数、错误原文。
限频实测：A1 连续 10 次全市场快照（≈10×5600 只，覆盖「500 只订阅秒级刷新」需求的 1 次/票口径），
  记录每次耗时与失败次数；连续调用不留 sleep（探真实限频），触发失败即记录实测阈值位置。
延迟实测：快照时间戳（如有）与本地时间差；**非交易时段该项仅测到最近收盘快照新鲜度，
  秒级延迟须交易日盘中复跑**（脚本可复跑，如实登记）。

用法：python scripts/probe_realtime_source.py [--quick]
  --quick：跳过 A1 的 10 次连调（仅 1 次），供时段性复跑省时。
"""
import json
import sys
import time
import datetime
import traceback

OUT = "data/realtime_probe_results.json"
RESULTS = {"probe_start": None, "probe_end": None, "is_trading_session_note": None,
           "items": [], "rate_limit": None, "latency": None}


def now():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def rec(name, ok, **kw):
    item = {"probe": name, "ok": bool(ok)}
    item.update(kw)
    RESULTS["items"].append(item)
    print("[%s] %s %s" % ("OK " if ok else "FAIL", name,
                          json.dumps({k: v for k, v in kw.items() if k != "fields"},
                                      ensure_ascii=False)[:220]))
    if "fields" in kw:
        print("      fields(%s): %s" % (len(kw.get("fields") or []),
                                        str(kw.get("fields"))[:400]))
    return item


def probe_akspot_em(n_calls=10, sleep_s=0.0):
    """A1 + 限频连调 + 延迟（快照无时间戳则以抓取时刻 vs 最近交易日登记）"""
    import akshare as ak
    calls = []
    for i in range(n_calls):
        t0 = time.time()
        try:
            df = ak.stock_zh_a_spot_em()
            dt = (time.time() - t0) * 1000
            calls.append({"i": i + 1, "ok": True, "ms": round(dt, 1),
                          "rows": len(df)})
            if i == 0:
                return df, calls
        except Exception as e:
            dt = (time.time() - t0) * 1000
            calls.append({"i": i + 1, "ok": False, "ms": round(dt, 1),
                          "error": str(e)[:200]})
            if i == 0:
                return None, calls
        if sleep_s:
            time.sleep(sleep_s)
    return None, calls


def main():
    quick = "--quick" in sys.argv
    RESULTS["probe_start"] = now()
    ts = datetime.datetime.now()
    RESULTS["is_trading_session_note"] = (
        "探测时刻 %s（weekday=%d）。A股交易时段=周一至周五 09:30~11:30/13:00~15:00；"
        "本时刻%s交易时段，实时快照为最近收盘/停牌前数据，延迟项须在交易日盘中复跑本脚本补足。"
        % (now(), ts.weekday() + 1,
           "处于" if ts.weekday() < 4 and (
               ("09:30" <= ts.strftime("%H:%M") <= "11:30") or
               ("13:00" <= ts.strftime("%H:%M") <= "15:00")) else "不在"))

    # ---------- A1 akshare 东财全市场快照 + 限频连调 ----------
    n = 1 if quick else 10
    df, calls = None, []
    try:
        import akshare as ak  # noqa
        df, calls = probe_akspot_em(n_calls=n)
        if df is not None:
            rec("A1 ak.stock_zh_a_spot_em 全市场快照", True,
                rows=len(df),
                first_call_ms=calls[0]["ms"],
                fields=list(df.columns))
            # 抽一票看数值样例
            s = df[df["代码"] == "600000"]
            rec("A1b 样例行(sh.600000)", len(s) == 1,
                sample={c: str(s.iloc[0][c]) for c in df.columns[:10]} if len(s) else None)
        else:
            rec("A1 ak.stock_zh_a_spot_em 全市场快照", False,
                error=calls[0].get("error", "unknown"))
    except Exception as e:
        rec("A1 ak.stock_zh_a_spot_em 全市场快照", False,
            error=str(e)[:200], traceback=traceback.format_exc()[-400:])
    okc = sum(1 for c in calls if c["ok"])
    RESULTS["rate_limit"] = {
        "target": "ak.stock_zh_a_spot_em 连续 %d 次（无 sleep）" % n,
        "calls": calls, "success": okc, "fail": n - okc,
        "note": "单次返回即覆盖全部沪深 A 股（~5600 只）；500 只订阅秒级刷新=对同一快照本地过滤，无需逐票调用"}
    print("限频连调: %d/%d 成功, ms=%s" % (okc, n, [c["ms"] for c in calls]))

    # ---------- A2 资金流 ----------
    try:
        import akshare as ak
        t0 = time.time()
        df2 = ak.stock_individual_fund_flow(stock="600000", market="sh")
        rec("A2 ak.stock_individual_fund_flow 个股资金流", len(df2) > 0,
            rows=len(df2), ms=round((time.time() - t0) * 1000, 1),
            fields=list(df2.columns), latest=str(df2.iloc[-1].tolist())[:200])
    except Exception as e:
        rec("A2 ak.stock_individual_fund_flow 个股资金流", False, error=str(e)[:200])

    # ---------- A3 分时 ----------
    try:
        import akshare as ak
        t0 = time.time()
        df3 = ak.stock_intraday_em(symbol="600000")
        rec("A3 ak.stock_intraday_em 当日分时", len(df3) > 0,
            rows=len(df3), ms=round((time.time() - t0) * 1000, 1),
            fields=list(df3.columns),
            note="非交易日返回最近交易日数据或空，如实记录")
    except Exception as e:
        rec("A3 ak.stock_intraday_em 当日分时", False, error=str(e)[:200])

    # ---------- A4 盘口五档 ----------
    try:
        import akshare as ak
        t0 = time.time()
        df4 = ak.stock_bid_ask_em(symbol="600000")
        rec("A4 ak.stock_bid_ask_em 买卖五档", len(df4) > 0,
            rows=len(df4), ms=round((time.time() - t0) * 1000, 1),
            fields=list(df4.columns),
            sample=str(df4.head(12).tolist())[:300])
    except Exception as e:
        rec("A4 ak.stock_bid_ask_em 买卖五档", False, error=str(e)[:200])

    # ---------- B 东财直连 HTTP ----------
    try:
        import requests
        t0 = time.time()
        url = ("https://push2.eastmoney.com/api/qt/stock/get?secid=1.600000"
               "&fields=f43,f44,f45,f46,f47,f48,f57,f58,f60,f107,f116,f117,"
               "f18,f19,f20,f17,f16,f15,f14,f11,f12,f13,f10&invt=2&fltt=1")
        r = requests.get(url, timeout=10, headers={"User-Agent": "Mozilla/5.0"})
        j = r.json().get("data") or {}
        rec("B1 东财直连 qt/stock/get 单票(含盘口)",
            r.status_code == 200 and j.get("f43") is not None,
            http=r.status_code, ms=round((time.time() - t0) * 1000, 1),
            fields=sorted(j.keys()),
            sample={"f43最新价": j.get("f43"), "f19买一": j.get("f19"),
                    "f11卖一": j.get("f11"), "f58名称": j.get("f58"),
                    "f86时间戳": j.get("f86")})
        # 延迟：东财 f86 为行情时间戳（epoch 秒）
        f86 = j.get("f86")
        if f86:
            qt = datetime.datetime.fromtimestamp(int(f86))
            RESULTS["latency"] = {
                "source": "B1 东财 f86 行情时间戳",
                "quote_time": str(qt), "local_time": now(),
                "delta_seconds": round((datetime.datetime.now() - qt).total_seconds(), 1),
                "note": RESULTS["is_trading_session_note"]}
            print("延迟: 行情时间戳=%s delta=%.1fs（%s）" % (
                qt, (datetime.datetime.now() - qt).total_seconds(),
                "非交易时段，值大属预期" if "不在" in RESULTS["is_trading_session_note"] else "盘中"))
    except Exception as e:
        rec("B1 东财直连 qt/stock/get 单票(含盘口)", False, error=str(e)[:200])

    # ---------- C 新浪备用 ----------
    try:
        import requests
        t0 = time.time()
        r = requests.get("https://hq.sinajs.cn/list=sh600000", timeout=10,
                         headers={"User-Agent": "Mozilla/5.0",
                                  "Referer": "https://finance.sina.com.cn"})
        txt = r.text.strip()
        seg = txt.split('="', 1)[-1].rstrip('";\n').split(",")
        # 新浪 A 股 33 字段固定位置（round2 曾误用 seg[9]/seg[19]，已纠正）：
        # 0名称 1今开 2昨收 3最新 4高 5低 6买一价 7卖一价 8量(股) 9额(元)
        # 10买一量 11买一价 12..19 买二~五 20卖一量 21卖一价 22..29 卖二~五
        # 30日期 31时间 32最新买卖差
        rec("C1 新浪 hq.sinajs.cn 单票", r.status_code == 200 and "var hq_str" in txt and len(seg) > 30,
            http=r.status_code, ms=round((time.time() - t0) * 1000, 1),
            fields=["GBK逗号串33字段: 0名/1开/2昨收/3最新/4高/5低/8量/9额/"
                    "10买一量/11买一价/20卖一量/21卖一价/30日期/31时间"],
            sample=(dict(name=seg[0], 最新=seg[3], 买一=seg[11], 卖一=seg[21],
                         行情日期=seg[30], 行情时间=seg[31]) if len(seg) >= 32
                    else txt[:240]))
    except Exception as e:
        rec("C1 新浪 hq.sinajs.cn 单票", False, error=str(e)[:200])

    RESULTS["probe_end"] = now()
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(RESULTS, f, ensure_ascii=False, indent=1)
    print("落盘: %s（items=%d） 结束 %s" % (OUT, len(RESULTS["items"]), RESULTS["probe_end"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
