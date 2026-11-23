#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""PM-082 探测：退市票股本 / 公告日 / 退市票历史市值 三源可达性实测

只读探测，不写生产库、不写 data/ 以外任何位置。
候选名单（均为库内有日线、无股本记录的退市票）：
  sh.600003 白云机场? -> 实际 2010-02-26 退市（原 PT 水仙/申能系）
  sh.600005 武钢股份 2017-02-14 退市（宝武合并）
  sh.600068 葛洲坝   2021-09-13 退市（中国能建吸收合并）
  sz.000748 长城信息 2017-01-18 退市
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

OUT = Path("data/probe_pm082")
OUT.mkdir(parents=True, exist_ok=True)

RESULTS = {}


def rec(key, payload):
    RESULTS[key] = payload
    print(f"\n{'='*70}\n[{key}]\n{'='*70}")
    print(json.dumps(payload, ensure_ascii=False, indent=2, default=str)[:3000])


# ---------------------------------------------------------------- 探测 1
def probe_gbjg_em(symbols):
    """东财 RPT_F10_EH_EQUITY（= akshare stock_zh_a_gbjg_em 底层）
    问题：退市票能不能查到历史股本？"""
    import requests

    url = "https://datacenter.eastmoney.com/securities/api/data/v1/get"
    out = {}
    for sym in symbols:
        params = {
            "reportName": "RPT_F10_EH_EQUITY",
            "columns": "SECUCODE,SECURITY_CODE,END_DATE,TOTAL_SHARES,LISTED_A_SHARES,"
                       "FREE_SHARES,CHANGE_REASON",
            "filter": f'(SECUCODE="{sym}")',
            "pageNumber": "1",
            "pageSize": "500",
            "sortTypes": "-1",
            "sortColumns": "END_DATE",
            "source": "HSF10",
            "client": "PC",
        }
        try:
            r = requests.get(url, params=params, timeout=25)
            j = r.json()
            data = (j.get("result") or {}).get("data") or []
            pages = (j.get("result") or {}).get("pages") or 0
            out[sym] = {
                "http": r.status_code,
                "rows": len(data),
                "pages": pages,
                "first": data[0] if data else None,
                "last": data[-1] if data else None,
                "msg": j.get("message"),
            }
        except Exception as e:  # noqa: BLE001
            out[sym] = {"error": f"{type(e).__name__}: {e}"}
        time.sleep(0.4)
    rec("P1_东财股本结构_退市票", out)


# ---------------------------------------------------------------- 探测 2
def probe_disclosure():
    """巨潮预约披露表（akshare stock_report_disclosure）
    问题：能不能拿到「实际披露日 actual」？覆盖到哪一年？"""
    import akshare as ak

    out = {}
    for period in ["2024年报", "2020年报", "2018年报", "2016年报"]:
        try:
            df = ak.stock_report_disclosure(market="沪深京", period=period)
            cols = list(df.columns)
            out[period] = {
                "rows": len(df),
                "columns": cols,
                "has_actual": "实际披露时间" in "".join(cols) or any("实际" in c for c in cols),
                "sample": df.head(3).to_dict("records") if len(df) else [],
            }
        except Exception as e:  # noqa: BLE001
            out[period] = {"error": f"{type(e).__name__}: {e}"}
    rec("P2_巨潮预约披露表", out)


# ---------------------------------------------------------------- 探测 3
def probe_baostock_delisted():
    """baostock query_stock_basic：退市票能否返回、有无 outDate / 股本"""
    import baostock as bs

    lg = bs.login()
    out = {"login": {"code": lg.error_code, "msg": lg.error_msg}}

    # 3a 单票基本资料
    single = {}
    for code in ["sh.600003", "sh.600005", "sh.600068", "sz.000748", "sh.600000"]:
        try:
            rs = bs.query_stock_basic(code=code)
            rows = []
            while (rs.error_code == "0") and rs.next():
                rows.append(rs.get_row_data())
            single[code] = {
                "fields": rs.fields,
                "rows": rows,
            }
        except Exception as e:  # noqa: BLE001
            single[code] = {"error": f"{type(e).__name__}: {e}"}
    out["query_stock_basic"] = single

    # 3b 盈利能力接口是否返回 totalShare / liqaShare（季频，可作股本序列）
    prof = {}
    for code in ["sh.600005", "sh.600000"]:
        try:
            rs = bs.query_profit_data(code=code, year=2016, quarter=4)
            rows = []
            while (rs.error_code == "0") and rs.next():
                rows.append(rs.get_row_data())
            prof[code] = {"fields": rs.fields, "rows": rows[:2]}
        except Exception as e:  # noqa: BLE001
            prof[code] = {"error": f"{type(e).__name__}: {e}"}
    out["query_profit_data_2016Q4"] = prof

    bs.logout()
    rec("P3_baostock_退市票与股本字段", out)


# ---------------------------------------------------------------- 探测 4
def probe_baostock_daily_delisted():
    """baostock 日线：退市票能不能取到退市前的日线（含 isST / 不复权价）"""
    import baostock as bs

    lg = bs.login()
    out = {"login": {"code": lg.error_code}}
    for code in ["sh.600005", "sz.000748"]:
        try:
            rs = bs.query_history_k_data_plus(
                code,
                "date,code,open,high,low,close,volume,amount,tradestatus,isST",
                start_date="2015-01-01", end_date="2018-12-31",
                frequency="d", adjustflag="3",
            )
            rows = []
            while (rs.error_code == "0") and rs.next():
                rows.append(rs.get_row_data())
            out[code] = {
                "fields": rs.fields,
                "rows": len(rows),
                "first": rows[0] if rows else None,
                "last": rows[-1] if rows else None,
            }
        except Exception as e:  # noqa: BLE001
            out[code] = {"error": f"{type(e).__name__}: {e}"}
    bs.logout()
    rec("P4_baostock_退市票日线与isST", out)


# ---------------------------------------------------------------- 探测 5
def probe_tdx_block_files():
    """通达信 T0002/hq_cache 板块文件是否在本地、可否解析"""
    from pathlib import Path as P

    base = P(r"D:/new_tdx/T0002/hq_cache")
    out = {"base_exists": base.exists()}
    if base.exists():
        files = {}
        for f in sorted(base.iterdir()):
            if f.is_file():
                files[f.name] = f.stat().st_size
        out["files"] = files
    # incon.dat / tdxhy.cfg 在安装根目录
    for cand in [P(r"D:/new_tdx/incon.dat"), P(r"D:/new_tdx/T0002/hq_cache/tdxhy.cfg")]:
        out[str(cand)] = {"exists": cand.exists(), "size": cand.stat().st_size if cand.exists() else 0}
    rec("P5_通达信板块与行业文件", out)


if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    try:
        if which in ("all", "1"):
            probe_gbjg_em(["600003.SH", "600005.SH", "600068.SH", "000748.SZ", "600000.SH"])
        if which in ("all", "2"):
            probe_disclosure()
        if which in ("all", "3", "4"):
            probe_baostock_delisted()
        if which in ("all", "4"):
            probe_baostock_daily_delisted()
        if which in ("all", "5"):
            probe_tdx_block_files()
    finally:
        (OUT / "result.json").write_text(
            json.dumps(RESULTS, ensure_ascii=False, indent=2, default=str), encoding="utf-8"
        )
        print(f"\n[saved] {OUT/'result.json'}")
