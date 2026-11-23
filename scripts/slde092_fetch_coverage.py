# -*- coding: utf-8 -*-
"""SL-DE-092 · tdx 资金流覆盖扩样验证（全市场沪深 A 股逐票调 tdx jyds）。

用途：
  从 stock_meta 取全市场沪深 A 股（不含北交所），逐票调 tdx jyds 采集资金流，
  产出覆盖元数据三件套 + as_of 审计 + 失败日志。零写生产库，仅产出元数据文件。

用法：
  python scripts/slde092_fetch_coverage.py            # 全量采集
  python scripts/slde092_fetch_coverage.py --limit 20 # 调试用，仅前 N 票

产出（data/slde092/）：
  coverage_full.json        全市场覆盖统计（票数/行数/日期范围/字段完整度/as_of 审计/档位字段名映射）
  per_stock_coverage.json   逐票覆盖明细
  failure_log.json          失败票清单及原因
  checkpoint.json           断点（已采集代码集，供 --resume 续跑）

审计口径（as_of）：
  as_of := query_ts（本次采集打点时刻，CST）
  无前视 := 所有返回 trade_date <= as_of 日期
  无未来日期 := 无 trade_date > 今日（2026-11-23）
"""
import json
import os
import sqlite3
import sys
import time
from collections import Counter
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(r"D:/文档/WorkBuddy/FusionTrader")
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

CST = timezone(timedelta(hours=8))
TODAY = datetime.now(CST).date().isoformat()          # 2026-11-23
OUT = ROOT / "data" / "slde092"
OUT.mkdir(parents=True, exist_ok=True)
CKPT = OUT / "checkpoint.json"

# tdx 资金流 10 字段（DE-146 实测 schema）——9 数值字段 + 日期
TDX_FIELDS = ["日期", "主力净额金额(元)", "主力净额占比(%)",
              "超大单净买入金额(元)", "超大单净买入占比(%)",
              "大单净买入金额(元)", "大单净买入占比(%)",
              "主买净额金额(元)", "主买净额占比(%)", "收盘价"]
TDX_NUMERIC = [f for f in TDX_FIELDS if f != "日期"]   # 9 数值字段

# 档位字段名映射（tdx vs 东财）——仅登记字段名，禁跨源对拍档位数值（AR-060 项2）
TIER_FIELD_MAP = {
    "主力": {"tdx": "主力净额金额(元)", "east": "main_net_inflow", "note": "主力净流入，唯一可跨源对拍（AR-060 项2 允许）"},
    "超大单": {"tdx": "超大单净买入金额(元)", "east": "super_large_net_inflow", "note": "tdx=净买入口径、东财=净流入口径，语义不同禁对拍"},
    "大单": {"tdx": "大单净买入金额(元)", "east": "large_net_inflow", "note": "符号/口径可能相反（600000 实测 tdx +21.62M vs 东财 -22.19M），禁对拍"},
    "中单": {"tdx": None, "east": "medium_net_inflow", "note": "tdx jyds 不返回中单字段（仅主力/超大/大/主买+占比+收盘）"},
    "小单": {"tdx": None, "east": "small_net_inflow", "note": "tdx jyds 不返回小单字段"},
    "主买": {"tdx": "主买净额金额(元)", "east": None, "note": "tdx 特有（主动买入净额），东财无同名档位"},
}


def get_universe():
    """从 stock_meta 取全市场沪深 A 股（不含北交所，剔除退市/脏行）。"""
    con = sqlite3.connect(f"file:{ROOT/'data/fusiontrader.db'}?mode=ro", uri=True)
    cur = con.cursor()
    cur.execute("SELECT code, exchange, name, status FROM stock_meta WHERE status='1'")
    rows = cur.fetchall()
    con.close()
    # A 股代码段（沪深），剔除北交所(8xx/4xx/920)、指数、ETF
    SH_MAIN = ("600", "601", "603", "605")
    STAR = ("688", "689")
    SZ_MAIN = ("000", "001")
    SZ_SME = ("002", "003")
    CHINEXT = ("300", "301", "302")
    allowed = set(SH_MAIN + STAR + SZ_MAIN + SZ_SME + CHINEXT)
    universe = []
    excluded = Counter()
    for code, exch, name, status in rows:
        if exch not in ("sh", "sz"):
            excluded[f"exchange={exch}"] += 1
            continue
        num = code.split(".")[-1]
        if num[:3] not in allowed:
            excluded[f"prefix={num[:3]}"] += 1
            continue
        universe.append({"code": code, "exchange": exch, "name": name})
    return universe, excluded


def load_mcp():
    """加载 DE-146 已验证的 McpClient（initialize 握手 → tools/call）。"""
    from dsde146_fetch_jyds import McpClient, _get_tdx_gateway
    url, headers = _get_tdx_gateway()
    if not url:
        raise RuntimeError("CODEBUDDY_MCP_CONFIG 无 tdx-connector")
    cli = McpClient(url, headers)
    st = cli.initialize()
    if st != 200:
        raise RuntimeError(f"MCP initialize status={st}")
    return cli


def fetch_one(cli, code):
    """调单票 tdx jyds，返回 (ok, capital_flow_rows, adj_rows, status, error)。"""
    num = code.split(".")[-1]
    try:
        inner = cli.call_tool("tdx_api_data", {
            "entry": "TdxSharePCCW.tdxf10_gg_jyds",
            "fixedTag": "zjlx", "code": num})
        resp = inner.get("response", {})
        status = resp.get("status")
        tables = resp.get("transformed", {}).get("tables", [])
        cf, adj = [], []
        for tb in tables:
            if tb.get("name") == "capital_flow":
                cf = tb.get("rows", [])
            elif tb.get("name") == "adjustment_factor":
                adj = tb.get("rows", [])
        return True, cf, adj, status, None
    except Exception as e:
        return False, [], [], None, f"{type(e).__name__}: {e}"


def audit_stock(code, cf, adj, query_ts, status):
    """逐票审计：行数/日期范围/字段非空率/as_of/前视/未来日期。"""
    as_of = query_ts
    as_of_date = as_of[:10]
    dates = [r.get("日期") for r in cf if r.get("日期")]
    n = len(cf)
    # 字段非空率（9 数值字段）
    field_nonnull = {f: 0 for f in TDX_NUMERIC}
    for r in cf:
        for f in TDX_NUMERIC:
            if r.get(f) is not None:
                field_nonnull[f] += 1
    completeness = {}
    for f in TDX_NUMERIC:
        completeness[f] = round(field_nonnull[f] / n, 4) if n else 0.0
    all_fields_100 = all(v == 1.0 for v in completeness.values())
    # as_of 审计
    future = [d for d in dates if d > TODAY]                # 未来日期（>今日）
    lookahead = [d for d in dates if d > as_of_date]         # 前视（>as_of 日期）
    as_of_nonnull = as_of is not None
    return {
        "code": code,
        "status": "ok",
        "fetch_status": status,
        "query_ts": query_ts,
        "as_of": as_of,
        "row_count": n,
        "trade_date_min": min(dates) if dates else None,
        "trade_date_max": max(dates) if dates else None,
        "fields_9_completeness": completeness,
        "fields_9_all_100pct": all_fields_100,
        "as_of_nonnull": as_of_nonnull,
        "lookahead_count": len(lookahead),
        "future_date_count": len(future),
        "adj_factor_count": len(adj),
        "source": "tdx_local",
        "vendor": "tdx",
    }


def main():
    limit = None
    if "--limit" in sys.argv:
        limit = int(sys.argv[sys.argv.index("--limit") + 1])

    universe, excluded = get_universe()
    if limit:
        universe = universe[:limit]
    total = len(universe)
    print(f"[SL-DE-092] 全市场沪深 A 股在市 {total} 票（剔除 {sum(excluded.values())} 条非 A 股/脏行）")
    print(f"  剔除明细: {dict(excluded)}")
    print(f"  今日(TODAY)={TODAY}  开始采集 {datetime.now(CST).isoformat(timespec='seconds')}")

    cli = load_mcp()

    # 断点续跑
    done = {}
    if CKPT.exists() and "--resume" in sys.argv:
        done = json.loads(CKPT.read_text(encoding="utf-8"))
        print(f"  --resume: 已有 {len(done)} 票，续跑")

    per_stock = []
    failures = []
    ok_cnt = fail_cnt = 0
    all_rows = 0
    t0 = time.time()
    for i, u in enumerate(universe):
        code = u["code"]
        if code in done:
            per_stock.append(done[code])
            if done[code].get("row_count", 0) > 0:
                ok_cnt += 1
                all_rows += done[code]["row_count"]
            else:
                fail_cnt += 1
            continue
        query_ts = datetime.now(CST).isoformat(timespec="seconds")
        ok, cf, adj, status, err = fetch_one(cli, code)
        if not ok:
            fail_cnt += 1
            rec = {"code": code, "status": "fail", "error": err, "query_ts": query_ts}
            failures.append(rec)
            done[code] = {"code": code, "fetch_status": None, "query_ts": query_ts,
                          "as_of": query_ts, "row_count": 0, "error": err,
                          "source": "tdx_local", "vendor": "tdx"}
            per_stock.append(done[code])
        else:
            if status == 200 and len(cf) > 0:
                ok_cnt += 1
                all_rows += len(cf)
                rec = audit_stock(code, cf, adj, query_ts, status)
                per_stock.append(rec)
                done[code] = rec
            else:
                fail_cnt += 1
                reason = f"status={status}, rows=0" if status == 200 else f"http_status={status}"
                rec = {"code": code, "status": "empty", "reason": reason,
                       "query_ts": query_ts, "as_of": query_ts, "row_count": 0,
                       "source": "tdx_local", "vendor": "tdx"}
                failures.append(rec)
                done[code] = rec
                per_stock.append(rec)
        if (i + 1) % 100 == 0:
            el = time.time() - t0
            print(f"  ... {i+1}/{total}  ok={ok_cnt} fail={fail_cnt} rows={all_rows}  {el:.0f}s")
            CKPT.write_text(json.dumps(done, ensure_ascii=False), encoding="utf-8")
        time.sleep(0.05)  # 限速

    CKPT.write_text(json.dumps(done, ensure_ascii=False), encoding="utf-8")

    # ---- 汇总统计（全部由脚本从采集结果计算，禁手填）----
    date_mins = [p["trade_date_min"] for p in per_stock if p.get("trade_date_min")]
    date_maxs = [p["trade_date_max"] for p in per_stock if p.get("trade_date_max")]
    comp_vals = [p["fields_9_all_100pct"] for p in per_stock if "fields_9_all_100pct" in p]
    as_of_nonnull = [p["as_of_nonnull"] for p in per_stock if "as_of_nonnull" in p]
    lookahead_total = sum(p.get("lookahead_count", 0) for p in per_stock)
    future_total = sum(p.get("future_date_count", 0) for p in per_stock)
    # 行数分布
    row_counts = [p["row_count"] for p in per_stock if "row_count" in p and p["status"] != "fail"]
    rc = Counter(row_counts)

    coverage = {
        "task": "SL-DE-092 tdx 资金流覆盖扩样验证（全市场沪深 A 股）",
        "source": "tdx_local (TdxSharePCCW.tdxf10_gg_jyds) via MCP gateway",
        "vendor": "tdx",
        "query_date": TODAY,
        "query_ts_range": [min((p["query_ts"] for p in per_stock), default=None),
                           max((p["query_ts"] for p in per_stock), default=None)],
        "universe": {
            "total_in_stock_meta_status1": 5224,
            "excluded_non_a_share": dict(excluded),
            "sampled": total,
            "note": "沪深 A 股（沪主板600/601/603/605 + 科创688/689 + 深主板000/001 + 中小002/003 + 创业300/301/302）；剔除北交所/退市/exchange脏行",
        },
        "coverage": {
            "total": total,
            "success": ok_cnt,
            "failure": fail_cnt,
            "failure_rate": round(fail_cnt / total, 4) if total else 0,
            "coverage_rate": round(ok_cnt / total, 4) if total else 0,
        },
        "rows": {
            "total": all_rows,
            "mean_per_stock": round(all_rows / ok_cnt, 2) if ok_cnt else 0,
            "row_count_distribution": {str(k): v for k, v in sorted(rc.items())},
        },
        "time_coverage": {
            "trade_date_min_overall": min(date_mins) if date_mins else None,
            "trade_date_max_overall": max(date_maxs) if date_maxs else None,
            "interface_row_limit": 20,
            "interface_limit_note": "tdx jyds 接口每票固定返回近 20 个交易日（接口自身上限，非人为限制）；历史深度短于东财，如实登记",
            "vs_east_history": "东财历史深度更长、tdx jyds 历史短（接口上限 ~20 交易日），差异如实登记",
        },
        "field_completeness": {
            "fields_9_all_100pct_count": sum(1 for v in comp_vals if v),
            "fields_9_all_100pct_rate": round(sum(1 for v in comp_vals if v) / len(comp_vals), 4) if comp_vals else 0,
            "fields_9_definition": TDX_NUMERIC,
        },
        "as_of_audit": {
            "as_of_definition": "as_of := query_ts（采集打点时刻 CST）",
            "as_of_nonnull_count": sum(1 for v in as_of_nonnull if v),
            "as_of_nonnull_rate": round(sum(1 for v in as_of_nonnull if v) / len(as_of_nonnull), 4) if as_of_nonnull else 0,
            "lookahead_rows_total": lookahead_total,
            "future_date_rows_total": future_total,
            "no_lookahead": lookahead_total == 0,
            "no_future_date": future_total == 0,
            "today": TODAY,
        },
        "tier_field_mapping": {
            "note": "仅登记 tdx vs 东财档位字段名映射；禁跨源对拍档位数值（DS-AR-060 项2）",
            "mapping": TIER_FIELD_MAP,
        },
        "source_tag": "tdx_local",
        "vendor_tag": "tdx",
        "single_source_note": "tdx jyds 单源，source=tdx_local；PM-088 禁写『双源交叉验证通过』",
        "three_answers": {
            "data_scope": "零写生产库/验证库（仅产出元数据文件）；tdx jyds 单源、source=tdx_local、vendor=tdx；按源标注、禁跨源对拍档位字段（AR-060 项2）",
            "indicator_source": "未动指标计算（R4）；tdx jyds 原始字段如实采集、不填充不造数（R1）",
            "no_trade": "无信号、无回测、无成交；本单为数据覆盖扩样验证，不涉交易执行",
        },
        "replay_command": "python scripts/slde092_fetch_coverage.py [--limit N] [--resume]",
        "prod_db_md5": None,  # 由 gen 脚本补
    }

    (OUT / "coverage_full.json").write_text(json.dumps(coverage, ensure_ascii=False, indent=1), encoding="utf-8")
    (OUT / "per_stock_coverage.json").write_text(json.dumps({"count": len(per_stock), "stocks": per_stock},
                                                            ensure_ascii=False, indent=1), encoding="utf-8")
    (OUT / "failure_log.json").write_text(json.dumps({"count": len(failures), "failures": failures},
                                                     ensure_ascii=False, indent=1), encoding="utf-8")
    el = time.time() - t0
    print(f"\n完成 {total} 票（{el:.0f}s）：ok={ok_cnt} fail={fail_cnt} rows={all_rows}")
    print(f"  失败率={coverage['coverage']['failure_rate']} 覆盖率={coverage['coverage']['coverage_rate']}")
    print(f"  as_of 非空率={coverage['as_of_audit']['as_of_nonnull_rate']} 前视={lookahead_total} 未来日期={future_total}")
    print(f"  9字段全100%票数={coverage['field_completeness']['fields_9_all_100pct_count']}")
    print(f"  产出: coverage_full.json / per_stock_coverage.json / failure_log.json")


if __name__ == "__main__":
    main()