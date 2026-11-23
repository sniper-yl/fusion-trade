#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""PM-083 探测：概念属性 + 剩余疑点族（北向/龙虎榜/两融/业绩预告）源可达性

只读，不写生产库。
"""
from __future__ import annotations

import json
from pathlib import Path

OUT = Path("data/probe_pm083")
OUT.mkdir(parents=True, exist_ok=True)
R = {}


def rec(k, v):
    R[k] = v
    print(f"\n{'='*70}\n[{k}]\n{'='*70}")
    print(json.dumps(v, ensure_ascii=False, indent=2, default=str)[:2500])


def p1_concept():
    """概念属性：通达信本地 tdx_blocks.json + akshare 东财概念接口"""
    out = {}
    # 本地
    try:
        d = json.load(open(r"D:/new_tdx/T0002/hq_cache/tdx_blocks.json", encoding="utf-8", errors="ignore"))
        c = d.get("concept", {})
        out["tdx_local"] = {
            "concept_blocks": len(c),
            "member_rows": sum(len(v.get("stocks", [])) for v in c.values()),
            "sample_blocks": list(c)[:10],
            "sample_members": {list(c)[0]: c[list(c)[0]].get("stocks", [])[:5]} if c else {},
        }
    except Exception as e:  # noqa: BLE001
        out["tdx_local"] = {"error": f"{type(e).__name__}: {e}"}

    # akshare 概念列表
    import akshare as ak
    try:
        df = ak.stock_board_concept_name_em()
        out["ak_concept_name_em"] = {
            "rows": len(df), "columns": list(df.columns),
            "sample": df.head(3).to_dict("records"),
        }
    except Exception as e:  # noqa: BLE001
        out["ak_concept_name_em"] = {"error": f"{type(e).__name__}: {e}"}

    # akshare 单概念成分
    try:
        df = ak.stock_board_concept_cons_em(symbol="人工智能")
        out["ak_concept_cons_em"] = {
            "rows": len(df), "columns": list(df.columns),
            "sample": df.head(2).to_dict("records"),
        }
    except Exception as e:  # noqa: BLE001
        out["ak_concept_cons_em"] = {"error": f"{type(e).__name__}: {e}"}

    # 同花顺概念（另一独立源）
    try:
        df = ak.stock_board_concept_name_ths()
        out["ak_concept_name_ths"] = {"rows": len(df), "columns": list(df.columns),
                                      "sample": df.head(2).to_dict("records")}
    except Exception as e:  # noqa: BLE001
        out["ak_concept_name_ths"] = {"error": f"{type(e).__name__}: {e}"}

    rec("P1_概念属性源", out)


def p2_north_money():
    """北向资金（历史跨度是原判卡点）"""
    import akshare as ak
    out = {}
    try:
        df = ak.stock_hsgt_hist_em(symbol="北向资金")
        out["stock_hsgt_hist_em"] = {
            "rows": len(df), "columns": list(df.columns),
            "date_min": str(df.iloc[0, 0]) if len(df) else None,
            "date_max": str(df.iloc[-1, 0]) if len(df) else None,
        }
    except Exception as e:  # noqa: BLE001
        out["stock_hsgt_hist_em"] = {"error": f"{type(e).__name__}: {e}"}

    # 个股北向持股
    try:
        df = ak.stock_hsgt_individual_em(stock="600000")
        out["stock_hsgt_individual_em"] = {
            "rows": len(df), "columns": list(df.columns),
        }
    except Exception as e:  # noqa: BLE001
        out["stock_hsgt_individual_em"] = {"error": f"{type(e).__name__}: {e}"}
    rec("P2_北向资金", out)


def p3_lhb():
    """龙虎榜：as-of 字段是否存在"""
    import akshare as ak
    out = {}
    try:
        df = ak.stock_lhb_detail_em(start_date="20240102", end_date="20240110")
        out["stock_lhb_detail_em"] = {
            "rows": len(df), "columns": list(df.columns),
            "sample": df.head(1).to_dict("records"),
        }
    except Exception as e:  # noqa: BLE001
        out["stock_lhb_detail_em"] = {"error": f"{type(e).__name__}: {e}"}
    rec("P3_龙虎榜", out)


def p4_margin():
    """两融：as-of 字段"""
    import akshare as ak
    out = {}
    for fn, kw in [
        ("stock_margin_detail_sse", {"date": "20240110"}),
        ("stock_margin_detail_szse", {"date": "20240110"}),
    ]:
        try:
            df = getattr(ak, fn)(**kw)
            out[fn] = {"rows": len(df), "columns": list(df.columns)}
        except Exception as e:  # noqa: BLE001
            out[fn] = {"error": f"{type(e).__name__}: {e}"}
    rec("P4_两融", out)


def p5_forecast():
    """业绩预告 / 业绩快报（含公告日）"""
    import akshare as ak
    out = {}
    for fn, kw in [
        ("stock_yjyg_em", {"date": "20240331"}),
        ("stock_yjkb_em", {"date": "20240331"}),
        ("stock_yjbb_em", {"date": "20240331"}),
    ]:
        try:
            df = getattr(ak, fn)(**kw)
            out[fn] = {"rows": len(df), "columns": list(df.columns),
                       "sample": df.head(1).to_dict("records") if len(df) else []}
        except Exception as e:  # noqa: BLE001
            out[fn] = {"error": f"{type(e).__name__}: {e}"}
    rec("P5_业绩预告快报", out)


def p6_baostock_season():
    """baostock 季频：验证 pubDate 覆盖深度（2010 年是否有）"""
    import baostock as bs

    bs.login()
    out = {}
    for year, q in [(2010, 1), (2010, 4), (2015, 2), (2020, 3)]:
        try:
            rs = bs.query_profit_data(code="sh.600000", year=year, quarter=q)
            rows = []
            while (rs.error_code == "0") and rs.next():
                rows.append(dict(zip(rs.fields, rs.get_row_data())))
            out[f"{year}Q{q}"] = rows[0] if rows else None
        except Exception as e:  # noqa: BLE001
            out[f"{year}Q{q}"] = {"error": f"{type(e).__name__}: {e}"}
    bs.logout()
    rec("P6_baostock季频pubDate覆盖深度", out)


def p7_shareholder():
    """股东人数 / 解禁 / 回购（策略线缺项）"""
    import akshare as ak
    out = {}
    tests = [
        ("stock_zh_a_gdhs_detail_em", {"symbol": "600000"}),
        ("stock_restricted_release_queue_em", {"symbol": "600000"}),
        ("stock_repurchase_em", {}),
    ]
    for fn, kw in tests:
        try:
            f = getattr(ak, fn, None)
            if f is None:
                out[fn] = {"error": "接口不存在"}
                continue
            df = f(**kw)
            out[fn] = {"rows": len(df), "columns": list(df.columns)[:12]}
        except Exception as e:  # noqa: BLE001
            out[fn] = {"error": f"{type(e).__name__}: {e}"}
    rec("P7_股东人数解禁回购", out)


if __name__ == "__main__":
    import sys
    w = sys.argv[1] if len(sys.argv) > 1 else "all"
    for i, fn in enumerate([p1_concept, p2_north_money, p3_lhb, p4_margin,
                            p5_forecast, p6_baostock_season, p7_shareholder], 1):
        if w in ("all", str(i)):
            try:
                fn()
            except Exception as e:  # noqa: BLE001
                rec(f"P{i}_FAILED", {"error": f"{type(e).__name__}: {e}"})
    (OUT / f"result_{w}.json").write_text(
        json.dumps(R, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(f"\n[saved] {OUT}/result_{w}.json")
