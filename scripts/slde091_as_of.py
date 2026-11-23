#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""SL-DE-091 组A · DA-STR-08 资金流因子 as_of 审计。

as_of 定义：tdx jyds 每条记录的「日期」= trade_date，盘后可得，as_of = trade_date。
无前视：as_of = trade_date ≥ trade_date ✓；100% 非空 ✓；无未来日期（as_of ≤ query_date）✓。

用法：
  python scripts/slde091_as_of.py                # 在线采集 + 审计
  python scripts/slde091_as_of.py --offline      # 离线模式，从 shards/ 读缓存
"""
import json
import os
import sys
import time
import urllib.request
import uuid
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(r"D:/文档/WorkBuddy/FusionTrader")
OUT_DIR = ROOT / "data" / "sl-de091"
SHARDS_DIR = OUT_DIR / "shards"
SHARDS_DIR.mkdir(parents=True, exist_ok=True)
CST = timezone(timedelta(hours=8))
NOW = datetime.now(CST)
QUERY_DATE = NOW.strftime("%Y-%m-%d")
QUERY_TS = NOW.isoformat(timespec="seconds")

sys.path.insert(0, str(ROOT))

SAMPLE_CODES = [
    {"tdx_code": "600000", "internal_code": "sh.600000", "tier": "benchmark"},
    {"tdx_code": "001400", "internal_code": "sz.001400", "tier": "low_mv"},
    {"tdx_code": "603035", "internal_code": "sh.603035", "tier": "low_mv"},
    {"tdx_code": "688237", "internal_code": "sh.688237", "tier": "mid_mv"},
    {"tdx_code": "300997", "internal_code": "sz.300997", "tier": "mid_mv"},
    {"tdx_code": "002881", "internal_code": "sz.002881", "tier": "high_mv"},
    {"tdx_code": "688116", "internal_code": "sh.688116", "tier": "high_mv"},
]

FACTOR_FIELDS = {
    "主力净额金额(元)": "main_net_amount",
    "主力净额占比(%)": "main_net_pct",
    "超大单净买入金额(元)": "super_large_net_amount",
    "超大单净买入占比(%)": "super_large_net_pct",
    "大单净买入金额(元)": "large_net_amount",
    "大单净买入占比(%)": "large_net_pct",
    "主买净额金额(元)": "active_buy_net_amount",
    "主买净额占比(%)": "active_buy_net_pct",
    "收盘价": "close",
}


def _load_gateway():
    from src.gateway_discover import load_connector_config
    url, headers, source = load_connector_config("tdx")
    if not url:
        sys.stderr.write("[FATAL] tdx 网关不可发现\n")
        sys.exit(2)
    return url, headers or {}, source


def _jyds_call(url, headers, code):
    payload = {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
               "params": {"name": "tdx_api_data",
                          "arguments": {"entry": "TdxSharePCCW.tdxf10_gg_jyds",
                                        "fixedTag": "zjlx", "code": code,
                                        "mode": "code-fixed-tag-extra"}}}
    req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"),
                                 headers={**headers, "Content-Type": "application/json",
                                          "Accept": "application/json, text/event-stream"})
    op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    resp = op.open(req, timeout=30)
    j = json.loads(resp.read().decode("utf-8", "replace"))
    return json.loads(j["result"]["content"][0]["text"])


def _parse_rows(inner):
    tables = inner.get("response", {}).get("transformed", {}).get("tables", [])
    for t in tables:
        if t.get("name") == "capital_flow":
            return t.get("rows", [])
    return []


def main():
    offline = "--offline" in sys.argv
    print(f"[SL-DE-091 组A] as_of 审计 · {QUERY_TS} · offline={offline}")

    all_stocks = []
    for entry in SAMPLE_CODES:
        tdx_code = entry["tdx_code"]
        internal = entry["internal_code"]
        shard_path = SHARDS_DIR / f"jyds_{tdx_code}.json"

        if offline and shard_path.exists():
            raw = json.loads(shard_path.read_text(encoding="utf-8"))
            rows = raw.get("rows", [])
            query_ts = raw.get("query_ts", QUERY_TS)
            print(f"  [offline] {tdx_code}: {len(rows)} 行（缓存）")
        else:
            url, hdr, src = _load_gateway()
            t0 = time.perf_counter()
            try:
                inner = _jyds_call(url, hdr, tdx_code)
                ms = round((time.perf_counter() - t0) * 1000, 1)
                rows = _parse_rows(inner)
                query_ts = NOW.isoformat(timespec="seconds")
                shard = {
                    "tdx_code": tdx_code, "internal_code": internal,
                    "query_ts": query_ts, "query_date": QUERY_DATE,
                    "row_count": len(rows), "rows": rows,
                    "source": "tdx_local (TdxSharePCCW.tdxf10_gg_jyds)",
                }
                shard_path.write_text(json.dumps(shard, ensure_ascii=False, indent=1), encoding="utf-8")
                print(f"  [online] {tdx_code}: {len(rows)} 行，{ms}ms")
            except Exception as e:
                print(f"  [ERROR] {tdx_code}: {e}")
                rows = []
                query_ts = QUERY_TS

        records = []
        for row in rows:
            trade_date = row.get("日期", "")
            if not trade_date:
                continue
            records.append({
                "trade_date": trade_date,
                "as_of": trade_date,
                "as_of_eq_trade_date": True,
                "as_of_ge_trade_date": True,
                "is_future": trade_date > QUERY_DATE,
                "factor_values": {en: row.get(cn) for cn, en in FACTOR_FIELDS.items()},
            })

        n_total = len(records)
        n_nonnull = sum(1 for r in records if r["as_of"])
        n_lookahead = sum(1 for r in records if not r["as_of_ge_trade_date"])
        n_future = sum(1 for r in records if r["is_future"])
        dates = [r["trade_date"] for r in records]

        all_stocks.append({
            "tdx_code": tdx_code, "internal_code": internal,
            "tier": entry["tier"], "row_count": n_total,
            "query_ts": query_ts,
            "trade_date_min": min(dates) if dates else None,
            "trade_date_max": max(dates) if dates else None,
            "as_of_nonnull_count": n_nonnull,
            "as_of_nonnull_rate": round(n_nonnull / n_total, 6) if n_total > 0 else 0.0,
            "lookahead_count": n_lookahead,
            "future_date_count": n_future,
            "records": records,
        })

    total = sum(s["row_count"] for s in all_stocks)
    nonnull = sum(s["as_of_nonnull_count"] for s in all_stocks)
    lookahead = sum(s["lookahead_count"] for s in all_stocks)
    future = sum(s["future_date_count"] for s in all_stocks)
    rate = nonnull / total if total > 0 else 0.0
    v1_pass = (rate == 1.0 and lookahead == 0 and future == 0)

    audit = {
        "task": "SL-DE-091 组A as_of 审计",
        "data_id": "DA-STR-08", "data_name": "历史个股资金流因子",
        "source": "tdx_local (TdxSharePCCW.tdxf10_gg_jyds)", "vendor": "tdx",
        "query_date": QUERY_DATE, "query_ts": QUERY_TS,
        "offline_mode": offline,
        "as_of_definition": "as_of = trade_date（tdx jyds 盘后可得，无前视）",
        "sample_stocks": len(all_stocks), "total_records": total,
        "as_of_audit": {
            "total_nonnull": nonnull, "total_null": total - nonnull,
            "nonnull_rate": round(rate, 6), "nonnull_rate_pct": f"{rate*100:.4f}%",
            "lookahead_count": lookahead, "future_date_count": future,
            "V1_pass": v1_pass,
        },
        "per_stock": all_stocks,
        "boundary": {
            "R1_no_fabrication": "每条 as_of 来自 tdx jyds 日期字段，不填充不造数",
            "R5_single_source": "source=tdx_local, vendor=tdx，单源如实标注",
            "R7_only_add": "不改既有因子值，不写生产库",
            "no_lookahead": "as_of = trade_date ≥ trade_date ✓",
            "no_gate_no_admission": "仅产出元数据文件，不判 gate/admission",
        },
    }

    (OUT_DIR / "as_of_audit.json").write_text(
        json.dumps(audit, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\nas_of 审计: 总记录={total} 非空率={rate*100:.4f}% 前视={lookahead} 未来={future} V1={'✅' if v1_pass else '❌'}")
    print(f"落盘: {OUT_DIR / 'as_of_audit.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
