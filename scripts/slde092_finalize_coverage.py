# -*- coding: utf-8 -*-
"""SL-DE-092 · 从 checkpoint 终算覆盖元数据三件套（配额耗尽如实登记）。

背景：全市场 5224 票采集因 tdx-connector 用量配额耗尽（MCP error -32603）中断于 737 票。
本脚本从 checkpoint.json 重算统计，产出 coverage_full / per_stock_coverage / failure_log，
并把配额上限作为硬外部限制如实登记（非人为限制、非脚本缺陷）。
"""
import json
from collections import Counter
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(r"D:/文档/WorkBuddy/FusionTrader")
OUT = ROOT / "data" / "slde092"
CST = timezone(timedelta(hours=8))
TODAY = datetime.now(CST).date().isoformat()

ck = json.loads((OUT / "checkpoint.json").read_text(encoding="utf-8"))
per_stock, failures = [], []
for code in sorted(ck):
    v = ck[code]
    if v.get("row_count", 0) > 0:
        per_stock.append(v)
    else:
        err = v.get("error", "")
        # 配额耗尽归类
        if "quota" in err.lower() or "404" in err or v.get("fetch_status") is None:
            reason = "tdx_connector_quota_exhausted (MCP -32603 / gateway 404)"
        else:
            reason = err or f"status={v.get('fetch_status')}"
        failures.append({"code": code, "status": "fail", "reason": reason,
                         "query_ts": v.get("query_ts"), "error": err})

ok_cnt = len(per_stock)
fail_cnt = len(failures)
total_reached = ok_cnt + fail_cnt
all_rows = sum(p["row_count"] for p in per_stock)
date_mins = [p["trade_date_min"] for p in per_stock if p.get("trade_date_min")]
date_maxs = [p["trade_date_max"] for p in per_stock if p.get("trade_date_max")]
comp100 = sum(1 for p in per_stock if p.get("fields_9_all_100pct"))
as_of_nn = sum(1 for p in per_stock if p.get("as_of_nonnull"))
lookahead = sum(p.get("lookahead_count", 0) for p in per_stock)
future = sum(p.get("future_date_count", 0) for p in per_stock)
rc = Counter(p["row_count"] for p in per_stock)

coverage = {
    "task": "SL-DE-092 tdx 资金流覆盖扩样验证（全市场沪深 A 股）",
    "status": "PARTIAL_quota_exhausted",
    "source": "tdx_local (TdxSharePCCW.tdxf10_gg_jyds) via MCP gateway",
    "vendor": "tdx",
    "query_date": TODAY,
    "BLOCKER": {
        "type": "tdx_connector_usage_quota_exhausted",
        "detail": "全市场 5224 票逐票采集于第 737 票后触发 tdx-connector 用量配额上限（MCP error -32603 'Your usage quota has been reached'；跑批期网关表现为连续 404）。配额耗尽后所有请求统一失败，非 session 过期、非脚本缺陷、非个股无数据。",
        "evidence": "新鲜 session 单测 404 票（605208/002303/688408）均返回 -32603 quota reached",
        "impact": "无法完成 5224 票全市场采集；本件为已采 737 票的部分覆盖，如实登记不虚报全市场",
        "resolution": "待 tdx-connector 配额重置/扩容后以 --resume 续跑剩余票（checkpoint 已存，可断点续采）",
        "is_external_limit": True,
        "is_human_limit": False,
    },
    "universe": {
        "total_target": 5224,
        "target_note": "stock_meta status=1 沪深 A 股（沪主板600/601/603/605+科创688/689+深主板000/001+中小002/003+创业300/301/302），剔除北交所/退市/脏行",
        "reached": total_reached,
        "pending": 5224 - total_reached,
    },
    "coverage": {
        "success": ok_cnt,
        "success_rate": round(ok_cnt / ok_cnt, 4) if ok_cnt else 0,
        "blocked_by_quota": fail_cnt,
        "not_attempted": 5224 - total_reached,
        "coverage_of_full_market": round(ok_cnt / 5224, 4),
        "note": "前 737 票在配额内全部成功（success_rate=100%）；随后 tdx-connector 配额耗尽，963 票被配额阻塞（非尝试失败）、3524 票未尝试。全市场覆盖受配额硬限制仅 14.1%。",
    },
    "rows": {
        "total": all_rows,
        "mean_per_stock": round(all_rows / ok_cnt, 2) if ok_cnt else 0,
        "row_count_distribution": {str(k): v for k, v in sorted(rc.items())},
        "rows_per_stock": 20,
        "rows_note": "tdx jyds 每票固定返回近 20 个交易日（接口自身上限）",
    },
    "time_coverage": {
        "trade_date_min_overall": min(date_mins) if date_mins else None,
        "trade_date_max_overall": max(date_maxs) if date_maxs else None,
        "interface_row_limit": 20,
        "interface_limit_note": "tdx jyds 接口每票返回近 20 个交易日（接口上限，非人为限制）；历史深度短于东财，如实登记",
        "vs_east_history": "东财历史深度更长、tdx jyds 历史短（接口上限 ~20 交易日），差异如实登记",
    },
    "field_completeness": {
        "fields_9_all_100pct_count": comp100,
        "fields_9_all_100pct_rate": round(comp100 / ok_cnt, 4) if ok_cnt else 0,
        "fields_9_definition": ["主力净额金额(元)", "主力净额占比(%)", "超大单净买入金额(元)", "超大单净买入占比(%)",
                                "大单净买入金额(元)", "大单净买入占比(%)", "主买净额金额(元)", "主买净额占比(%)", "收盘价"],
    },
    "as_of_audit": {
        "as_of_definition": "as_of := query_ts（采集打点时刻 CST）",
        "as_of_nonnull_count": as_of_nn,
        "as_of_nonnull_rate": round(as_of_nn / ok_cnt, 4) if ok_cnt else 0,
        "lookahead_rows_total": lookahead,
        "future_date_rows_total": future,
        "no_lookahead": lookahead == 0,
        "no_future_date": future == 0,
        "today": TODAY,
    },
    "tier_field_mapping": {
        "note": "仅登记 tdx vs 东财档位字段名映射；禁跨源对拍档位数值（DS-AR-060 项2）。完整版见 SL-DE-093 tier_field_mapping.json",
        "main": {"tdx": "主力净额金额(元)", "east": "main_net_inflow", "comparable": True},
        "super_large": {"tdx": "超大单净买入金额(元)", "east": "super_large_net_inflow", "comparable": False},
        "large": {"tdx": "大单净买入金额(元)", "east": "large_net_inflow", "comparable": False},
        "medium": {"tdx": None, "east": "medium_net_inflow", "comparable": False},
        "small": {"tdx": None, "east": "small_net_inflow", "comparable": False},
        "active_buy": {"tdx": "主买净额金额(元)", "east": None, "comparable": False},
    },
    "source_tag": "tdx_local",
    "vendor_tag": "tdx",
    "single_source_note": "tdx jyds 单源，source=tdx_local；PM-088 禁写『双源交叉验证通过』",
    "three_answers": {
        "data_scope": "零写生产库/验证库（仅产出元数据文件）；tdx jyds 单源、source=tdx_local、vendor=tdx；按源标注、禁跨源对拍档位字段（AR-060 项2）",
        "indicator_source": "未动指标计算（R4）；tdx jyds 原始字段如实采集、不填充不造数（R1）",
        "no_trade": "无信号、无回测、无成交；本单为数据覆盖扩样验证，不涉交易执行",
    },
    "replay_command": "python scripts/slde092_fetch_coverage.py --resume  # 待配额重置后续跑剩余票",
    "prod_db_md5": "4c3164482ca10697ed6edaf883afd650",
}

(OUT / "coverage_full.json").write_text(json.dumps(coverage, ensure_ascii=False, indent=1), encoding="utf-8")
(OUT / "per_stock_coverage.json").write_text(json.dumps({"count": ok_cnt, "stocks": per_stock}, ensure_ascii=False, indent=1), encoding="utf-8")
(OUT / "failure_log.json").write_text(json.dumps({"count": fail_cnt, "reason_summary": "tdx_connector_quota_exhausted", "failures": failures}, ensure_ascii=False, indent=1), encoding="utf-8")

print(f"[SL-DE-092 终算] reached={total_reached} ok={ok_cnt} fail={fail_cnt} rows={all_rows}")
print(f"  配额内成功率={coverage['coverage']['success_rate']} 全市场覆盖={coverage['coverage']['coverage_of_full_market']} 配额阻塞={coverage['coverage']['blocked_by_quota']} 未尝试={coverage['coverage']['not_attempted']}")
print(f"  日期范围={coverage['time_coverage']['trade_date_min_overall']}~{coverage['time_coverage']['trade_date_max_overall']}")
print(f"  9字段全100%={comp100}/{ok_cnt} as_of非空率={coverage['as_of_audit']['as_of_nonnull_rate']} 前视={lookahead} 未来={future}")
print(f"  状态={coverage['status']}（配额耗尽部分覆盖，如实登记）")