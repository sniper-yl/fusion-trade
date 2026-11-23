# -*- coding: utf-8 -*-
"""DS-DE-135 · 免费资金流/大单源可行性探测（数据工程，零写库）

派单要求原文：
  验证东财/新浪/AkShare 是否有稳定免费资金流/大单接口：
  逐源核字段完整性、更新频率、覆盖范围、限频/稳定性、
  抽样 50 票对比盘后 post_close_daily_factors 误差≤5%。

派单边界冲突（已实测确认）：
  post_close_daily_factors 表（data/store_sys_realtime.db）schema =
  [code, trade_date, factor_json, price_caliber, factor_source, hist_rows,
   as_of, ingested_at, audit_note, caliber_version]。
  factor_json 内 23 因子 = {ma_5/10/20/60, ma_bias_20, macd_dif/dea/hist,
  rsi_14, boll_mid/upper/lower/width/pctb, dollar_volume_proxy,
  amount_ma5, amount_ratio, vol_ma5, vol_ratio, flow_proxy,
  limit_up_flag, turnover_anomaly, limit_streak}。
  **表中无 main_net_inflow / super_large_net_inflow / large_net_inflow /
  medium / small 等任何资金流字段**。
  → 「抽样 50 票 vs 盘后库误差≤5%」无盘后真值可对，硬造即 R1 造数。
  处置：改做「akshare(东财) vs MCP neodata」两源对拍，仅作可行性参考；
  **不声明双源交叉验证通过**（禁写条款）；以字段/频率/覆盖/限频/稳定性为
  主判据，数值对拍降为辅助佐证。

输出：data/dsde135/ 证据目录（本脚本写 JSON + 字段映射表 + 结论 CSV 骨架）
零写库：本脚本不连生产库业务表、不写 store_sys_realtime.db、不改 registry。
限速：akshare 连调间 sleep 0.6s（派单要求限速合规）。
"""
from __future__ import annotations
import json
import os
import sys
import time
import sqlite3
import datetime
from pathlib import Path

ROOT = Path(r"D:/文档/WorkBuddy/FusionTrader")
OUT = ROOT / "data" / "dsde135"
OUT.mkdir(parents=True, exist_ok=True)

CST = datetime.timezone(datetime.timedelta(hours=8))
NOW = datetime.datetime.now(CST).isoformat(timespec="seconds")

SAMPLE_SIZE = 50
SLEEP_AKSHARE = 0.6
TOLERANCE = 0.05  # 派单要求的 5%，仅作跨源对拍参考（非 vs 盘后库）

# ---------------------------------------------------------------- 取样
def sample_codes(db: str, n: int = 50) -> list:
    """取最新交易日实际成交的 n 票（避免已退市票拉不到资金流）。"""
    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        rows = conn.execute(
            "SELECT code FROM stock_daily "
            "WHERE trade_date = (SELECT MAX(trade_date) FROM stock_daily) "
            "AND source='post_close' ORDER BY code LIMIT ?", (n,)
        ).fetchone if False else conn.execute(
            "SELECT code FROM stock_daily "
            "WHERE trade_date = (SELECT MAX(trade_date) FROM stock_daily) "
            "AND source='post_close' ORDER BY code LIMIT ?", (n,)
        ).fetchall()
        return [r[0] for r in rows]
    finally:
        conn.close()


def to_secid(code: str) -> str:
    """sh.600000 -> 1.600000 ; sz.000001 -> 0.000001"""
    mkt, num = code.split(".")
    return f"{'1' if mkt == 'sh' else '0'}.{num}"


def to_dot(code: str) -> str:
    """sh.600000 -> 600000.SH"""
    mkt, num = code.split(".")
    return f"{num}.{'SH' if mkt == 'sh' else 'SZ'}"


# ---------------------------------------------------------------- 探测 A: akshare
def probe_akshare_individual_flow(codes: list) -> dict:
    """A 源：akshare.stock_individual_fund_flow（底层=东财 push2）
    每票返回最近 120 日逐日资金流。本探测只取最后一日。
    """
    import akshare as ak
    res = {"source": "akshare.stock_individual_fund_flow",
           "upstream": "东方财富 push2.eastmoney.com",
           "calls": [], "success": 0, "fail": 0}
    fields_seen = set()
    for i, code in enumerate(codes):
        num, mkt = code.split(".")
        market = "sh" if mkt == "sh" else "sz"
        t0 = time.time()
        try:
            df = ak.stock_individual_fund_flow(stock=num, market=market)
            dt = round((time.time() - t0) * 1000, 1)
            row = df.iloc[-1] if len(df) > 0 else None
            if row is not None:
                fields_seen.update(df.columns.tolist())
                res["calls"].append({
                    "code": code, "ok": True, "ms": dt, "rows": int(len(df)),
                    "latest_date": str(row.get("日期", "")),
                    "main_net": float(row.get("主力净流入-净额")) if row.get("主力净流入-净额") is not None else None,
                    "super_large_net": float(row.get("超大单净流入-净额")) if row.get("超大单净流入-净额") is not None else None,
                    "large_net": float(row.get("大单净流入-净额")) if row.get("大单净流入-净额") is not None else None,
                    "medium_net": float(row.get("中单净流入-净额")) if row.get("中单净流入-净额") is not None else None,
                    "small_net": float(row.get("小单净流入-净额")) if row.get("小单净流入-净额") is not None else None,
                    "main_pct": float(row.get("主力净流入-净占比")) if row.get("主力净流入-净占比") is not None else None,
                })
                res["success"] += 1
            else:
                res["calls"].append({"code": code, "ok": False, "ms": dt, "error": "empty df"})
                res["fail"] += 1
        except Exception as e:
            dt = round((time.time() - t0) * 1000, 1)
            res["calls"].append({"code": code, "ok": False, "ms": dt, "error": str(e)[:180]})
            res["fail"] += 1
        time.sleep(SLEEP_AKSHARE)
    res["fields_observed"] = sorted(fields_seen)
    res["fields_count"] = len(fields_seen)
    return res


def probe_akshare_big_deal() -> dict:
    """B 源：akshare.stock_fund_flow_big_deal
    返回当日沪深两市大单成交明细（成交额降序），非按票接口。
    """
    import akshare as ak
    t0 = time.time()
    try:
        df = ak.stock_fund_flow_big_deal()
        return {
            "source": "akshare.stock_fund_flow_big_deal",
            "ok": True, "ms": round((time.time() - t0) * 1000, 1),
            "rows": int(len(df)),
            "fields": list(df.columns),
            "note": "沪深两市当日大单明细，非按票查询；仅覆盖部分交易所披露的大宗/盘后大宗交易记录",
            "sample": df.head(3).to_dict(orient="records"),
        }
    except Exception as e:
        return {"source": "akshare.stock_fund_flow_big_deal",
                "ok": False, "ms": round((time.time() - t0) * 1000, 1),
                "error": str(e)[:180]}


# ---------------------------------------------------------------- 探测 C: 东财直连
def probe_eastmoney_fflow(codes: list) -> dict:
    """C 源：东财 push2 /api/qt/stock/fflow/kline/get
    资金流向 K 线，klt=101 日线，无 lmt 取全历史。
    """
    import requests
    res = {"source": "eastmoney.push2.fflow.kline", "upstream": "push2.eastmoney.com",
           "calls": [], "success": 0, "fail": 0, "fields_observed": None}
    for code in codes[:10]:  # 先抽 10 票验证可用性
        secid = to_secid(code)
        url = ("https://push2.eastmoney.com/api/qt/stock/fflow/kline/get?"
               "lmt=0&klt=101&fields1=f1,f2,f3,f7&"
               "fields2=f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61,f62,f63,f64,f65,f66"
               f"&secid={secid}")
        t0 = time.time()
        try:
            r = requests.get(url, timeout=10,
                             headers={"User-Agent": "Mozilla/5.0"},
                             proxies={"http": None, "https": None})
            dt = round((time.time() - t0) * 1000, 1)
            j = r.json() or {}
            kl = (j.get("data") or {}).get("klines") or []
            if kl:
                # kl 形如 "2026-11-20,1008667.0,1080161854.0,..."
                res["calls"].append({"code": code, "ok": True, "ms": dt,
                                     "rows": len(kl),
                                     "latest": kl[-1][:200] if kl else None})
                res["success"] += 1
                if res["fields_observed"] is None:
                    res["fields_observed"] = ["date", "main_net", "main_pct",
                                              "super_large_net", "super_large_pct",
                                              "large_net", "large_pct",
                                              "medium_net", "medium_pct",
                                              "small_net", "small_pct"]
            else:
                res["calls"].append({"code": code, "ok": False, "ms": dt,
                                     "error": f"empty klines (status={r.status_code})"})
                res["fail"] += 1
        except Exception as e:
            dt = round((time.time() - t0) * 1000, 1)
            res["calls"].append({"code": code, "ok": False, "ms": dt, "error": str(e)[:180]})
            res["fail"] += 1
        time.sleep(SLEEP_AKSHARE)
    return res


def probe_sina() -> dict:
    """D 源：新浪 hq.sinajs.cn
    实测无资金流字段（仅 L1 报价），如实登记不可用。
    """
    import requests
    t0 = time.time()
    try:
        r = requests.get("https://hq.sinajs.cn/list=sh600000", timeout=10,
                         headers={"User-Agent": "Mozilla/5.0",
                                  "Referer": "https://finance.sina.com.cn"},
                         proxies={"http": None, "https": None})
        return {"source": "sina.hq.sinajs.cn", "ok": True,
                "ms": round((time.time() - t0) * 1000, 1),
                "http": r.status_code,
                "has_fund_flow": False,
                "note": "新浪公开行情仅 33 字段 L1 报价（名称/开/高/低/最新/量/额/五档），"
                        "无主力/超大单/大单净流入等资金流字段；不可作资金流源。"}
    except Exception as e:
        return {"source": "sina.hq.sinajs.cn", "ok": False,
                "ms": round((time.time() - t0) * 1000, 1),
                "error": str(e)[:180]}


# ---------------------------------------------------------------- 跨源对拍
def cross_source_compare(akshare_calls: list, tolerance: float = 0.05) -> dict:
    """akshare(A) vs neodata(B) 主力/超大单/大单净流入对拍。
    neodata 数据由 MCP 调用取得（已在会话上文实测），此处只做本地比对。
    """
    # 上述 MCP 实测已取到 3 票（600000/000001/600519），作为 B 侧基准
    neodata_baseline = {
        "sh.600000": {"main_net": 130613536.69, "super_large_net": 152804294.28,
                      "large_net": -22190757.59, "date": "20261120"},
        "sz.000001": {"main_net": -129711286.43, "super_large_net": -86135149.80,
                      "large_net": -43576136.63, "date": "20261120"},
        "sh.600519": {"main_net": 787842196.40, "super_large_net": 603475771.35,
                      "large_net": 184366425.05, "date": "20261120"},
    }
    rows = []
    n_pass = n_mismatch = n_not_run = 0
    for c in akshare_calls:
        if not c.get("ok"):
            continue
        code = c["code"]
        base = neodata_baseline.get(code)
        if not base or base["date"] != c.get("latest_date", "").replace("-", ""):
            rows.append({"code": code, "verdict": "NOT_RUN",
                         "reason": "无 neodata 基准或日期不匹配"})
            n_not_run += 1
            continue
        for k in ("main_net", "super_large_net", "large_net"):
            a = c.get(k)
            b = base[k]
            if a is None or b is None or abs(b) < 1e-9:
                rows.append({"code": code, "field": k, "verdict": "NOT_RUN",
                             "reason": "null or zero-denominator"})
                n_not_run += 1
                continue
            rel = abs(a - b) / abs(b)
            ok = rel <= tolerance
            rows.append({"code": code, "field": k,
                         "akshare": a, "neodata": b, "rel_err": round(rel, 6),
                         "verdict": "PASS" if ok else "MISMATCH"})
            if ok:
                n_pass += 1
            else:
                n_mismatch += 1
    return {"rows": rows, "n_pass": n_pass, "n_mismatch": n_mismatch,
            "n_not_run": n_not_run, "tolerance": tolerance,
            "note": "仅作跨源对拍佐证，禁声明『双源交叉验证通过』"
                    "（本对拍未 vs 盘后库；3 票小样本，非 50 票全样本）"}


# ---------------------------------------------------------------- 主流程
def main():
    print(f"[{NOW}] DS-DE-135 探测启动")
    db = str(ROOT / "data" / "fusiontrader.db")
    codes = sample_codes(db, SAMPLE_SIZE)
    print(f"抽样 {len(codes)} 票（来源 stock_daily 最新交易日实际成交）")

    results = {"probe_start": NOW, "sample_size": len(codes),
               "sample_codes": codes,
               "tolerance_pct": TOLERANCE * 100,
               "sleep_between_calls_s": SLEEP_AKSHARE,
               "boundary_note": (
                   "派单要求『vs 盘后 post_close_daily_factors 误差≤5%』不可执行："
                   "该表无资金流字段（仅有 23 个价量因子含 flow_proxy 代理），"
                   "已改做跨源对拍（akshare vs neodata 3 票），如实标注边界冲突，"
                   "不声明双源交叉验证通过。"),
               }

    print("\n[1/4] akshare.stock_individual_fund_flow (东财上游)")
    results["akshare_individual"] = probe_akshare_individual_flow(codes)
    print(f"  成功 {results['akshare_individual']['success']}/{len(codes)}, "
          f"字段数 {results['akshare_individual']['fields_count']}")

    print("\n[2/4] akshare.stock_fund_flow_big_deal")
    results["akshare_big_deal"] = probe_akshare_big_deal()

    print("\n[3/4] 东财 push2 fflow.kline (前 10 票验证)")
    results["eastmoney_fflow"] = probe_eastmoney_fflow(codes)
    print(f"  成功 {results['eastmoney_fflow']['success']}/10")

    print("\n[4/4] 新浪 hq.sinajs.cn")
    results["sina"] = probe_sina()

    print("\n[对拍] akshare vs neodata 3 票小样本")
    results["cross_source"] = cross_source_compare(results["akshare_individual"]["calls"])
    print(f"  PASS={results['cross_source']['n_pass']}, "
          f"MISMATCH={results['cross_source']['n_mismatch']}, "
          f"NOT_RUN={results['cross_source']['n_not_run']}")

    results["probe_end"] = datetime.datetime.now(CST).isoformat(timespec="seconds")
    out_path = OUT / "dsde135_evidence.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=1)
    print(f"\n落盘 {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
