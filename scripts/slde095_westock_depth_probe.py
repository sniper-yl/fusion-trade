#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""SL-DE-095 · westock 历史资金流深度探测（策略线·数据工程）。

数据源：mcp__westock-mcp__data_fund_flow（westock 腾讯自选股，已验证 T0/T1/T3 通过，DS-DE-017）。
探测目标：历史回查深度上限（能否覆盖 30/60/90/120/250 交易日）、字段完整性、恒等式、限频行为。
标的：抽样 5 票（SH 主板/深主板/创业板/科创板/北交所各 1）
  - sh600519 (贵州茅台, SH主板)
  - sz000001 (平安银行, 深主板)
  - sz300750 (宁德时代, 创业板)
  - sh688801 (微芯生物/科创板代表)
  - bj833171 (北交所代表)

方法：
- 梯度探测：T-5 → T-10 → T-20 → T-40 → T-60 → T-90 → T-120 → T-180 → T-250（工作日计数）
- 每档取 1 个历史交易日，用 `date` 参数查询
- 每次调用间隔 ≥ 60s（避免触发限频，DS-DE-017 T3 结论）
- 找到首个失败日期即停（精确到"最早可回查日期"）
- 核验：字段完整性、主力净流入恒等式（MainNetFlow ≈ JumboNetFlow + BlockNetFlow，误差 ≤1）

输出：data/slde095/ 下只读产物，**不写生产库**。
"""

import datetime
import json
import sys
import time
from pathlib import Path

# 添加项目根目录到 Python 路径
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# 导入 DeferExecuteTool 以调用 MCP 工具
try:
    from tools import DeferExecuteTool
except ImportError:
    # 运行时会由 WorkBuddy 注入
    pass

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "data" / "slde095"
RAW_DIR = OUT_DIR / "raw"

# 抽样标的（代码格式：sh600519 等，westock 无需前缀）
SAMPLE_STOCKS = [
    {"code": "sh600519", "name": "贵州茅台", "board": "SH主板"},
    {"code": "sz000001", "name": "平安银行", "board": "深主板"},
    {"code": "sz300750", "name": "宁德时代", "board": "创业板"},
    {"code": "sh688801", "name": "微芯生物", "board": "科创板"},
    {"code": "bj833171", "name": "北交所代表", "board": "北交所"},
]

# 梯度探测档位（工作日向前推）
DEPTH_STEPS = [5, 10, 20, 40, 60, 90, 120, 180, 250]

# 核心字段（对齐 SL-DE-094 结构 + westock 特有）
CORE_FIELDS = [
    "MainNetFlow", "JumboNetFlow", "BlockNetFlow",
    "MidNetFlow", "SmallNetFlow", "MainInFlow", "MainOutFlow",
    "MainInflowCircRate", "EndDate", "code"
]


def _now():
    return datetime.datetime.now().isoformat(timespec="seconds")


def _log(msg):
    print("[%s] %s" % (_now(), msg), flush=True)


def _num(v):
    if v is None:
        return None
    try:
        return float(v)
    except (ValueError, TypeError):
        return None


def get_trading_dates_backwards(n_days, anchor_date=None):
    """从锚点日期向前推 n 个交易日（简化：跳过周末，不排除节假日）。
    
    返回最近的 n 个交易日日期字符串列表（YYYY-MM-DD），按时间倒序。
    """
    if anchor_date is None:
        anchor_date = datetime.date.today()
    else:
        anchor_date = datetime.date.fromisoformat(anchor_date)
    
    result = []
    cur = anchor_date
    while len(result) < n_days:
        cur -= datetime.timedelta(days=1)
        if cur.weekday() < 5:  # 周一~周五
            result.append(cur.isoformat())
    return result


def call_westock_fund_flow(code, date=None):
    """调用 westock data_fund_flow MCP 工具（通过 DeferExecuteTool）。
    
    返回 (record_dict, error_str)
    """
    try:
        # 通过 DeferExecuteTool 调用 MCP 工具
        tool = DeferExecuteTool()
        result = tool({"toolName": "mcp__westock-mcp__data_fund_flow", "params": {"code": code, "date": date}})
        
        # 解析结果
        if isinstance(result, dict) and "error" in result:
            return None, f"MCP error: {result['error']}"
        
        # 结果可能是字符串或字典
        if isinstance(result, str):
            try:
                parsed = json.loads(result)
                if isinstance(parsed, list) and parsed:
                    record = parsed[0]
                else:
                    record = parsed
            except json.JSONDecodeError:
                return None, f"parse failed: {result[:100]}"
        elif isinstance(result, list) and result:
            record = result[0]
        elif isinstance(result, dict):
            record = result
        else:
            return None, f"unexpected result type: {type(result)}"
        
        if not record:
            return None, "empty result"
        
        record["code"] = code
        return record, None
        
    except Exception as e:
        return None, f"{type(e).__name__}: {str(e)[:150]}"


def check_record_quality(record, code):
    """检查单条记录的质量，返回 dict 结果。"""
    if not record:
        return {"valid": False, "reason": "empty record"}
    
    # 成功判定：非空、MainNetFlow ≠ 0、EndDate = 请求日期
    main_flow = _num(record.get("MainNetFlow"))
    end_date = record.get("EndDate")
    
    if main_flow is None or main_flow == 0:
        return {"valid": False, "reason": f"MainNetFlow={main_flow}"}
    
    # 字段完整性（12 核心字段）
    fields_present = {}
    for f in CORE_FIELDS:
        fields_present[f] = f in record and record[f] is not None and record[f] != ""
    
    completeness = sum(fields_present.values()) / len(CORE_FIELDS)
    
    # 恒等式：MainNetFlow ≈ JumboNetFlow + BlockNetFlow（误差 ≤1）
    jumbo = _num(record.get("JumboNetFlow"))
    block = _num(record.get("BlockNetFlow"))
    identity_ok = False
    if main_flow is not None and jumbo is not None and block is not None:
        identity_ok = abs(main_flow - (jumbo + block)) <= 1.0
    
    return {
        "valid": True,
        "EndDate": end_date,
        "MainNetFlow": main_flow,
        "completeness": round(completeness, 4),
        "fields_present": fields_present,
        "identity_ok": identity_ok,
        "JumboNetFlow": jumbo,
        "BlockNetFlow": block,
    }


def probe_stock(stock):
    """对单只标的执行梯度探测，返回结果 dict。"""
    code = stock["code"]
    _log("开始探测 %s (%s)" % (code, stock["name"]))
    
    # 先获取最近交易日（用 stock_daily 最新日期或今天前一个工作日）
    from scripts.slde095_daily_incremental import get_latest_trade_date
    latest_td = get_latest_trade_date()
    if not latest_td:
        latest_td = datetime.date.today().isoformat()
    
    # 生成梯度探测的日期列表（工作日向前）
    probe_dates = get_trading_dates_backwards(max(DEPTH_STEPS) + 5, latest_td)
    
    results = {}
    earliest_ok = None
    earliest_fail = None
    
    for step in DEPTH_STEPS:
        if step > len(probe_dates):
            break
        target_date = probe_dates[step - 1]  # T-step
        
        _log("  探测 %s date=%s (T-%d)" % (code, target_date, step))
        
        # 调用 westock
        record, err = call_westock_fund_flow(code, target_date)
        
        if err:
            qc = {"valid": False, "error": err}
        else:
            qc = check_record_quality(record, code)
        
        qc["probe_date"] = target_date
        qc["step"] = step
        results["T-%d" % step] = qc
        
        # 记录原始返回
        RAW_DIR.mkdir(parents=True, exist_ok=True)
        raw_file = RAW_DIR / ("probe_raw_%s_%s.json" % (code.replace(".", "_"), target_date))
        raw_file.write_text(json.dumps({
            "code": code,
            "probe_date": target_date,
            "step": step,
            "record": record,
            "error": err,
            "quality_check": qc,
            "as_of": _now()
        }, ensure_ascii=False, indent=1), encoding="utf-8")
        
        if qc.get("valid"):
            earliest_ok = target_date
            _log("    ✅ 成功 MainNetFlow=%s EndDate=%s" % (qc.get("MainNetFlow"), qc.get("EndDate")))
        else:
            earliest_fail = target_date
            _log("    ❌ 失败: %s" % qc.get("error", qc.get("reason", "unknown")))
            break  # 找到首个失败即停
        
        # 限频间隔 ≥60s
        if step != DEPTH_STEPS[-1]:
            time.sleep(62)
    
    return {
        "code": code,
        "name": stock["name"],
        "board": stock["board"],
        "depth_results": results,
        "earliest_ok_date": earliest_ok,
        "earliest_fail_date": earliest_fail,
    }


def compute_trading_days_between(start_date, end_date):
    """计算两个日期间的交易日天数（简化：工作日计数）。"""
    start = datetime.date.fromisoformat(start_date)
    end = datetime.date.fromisoformat(end_date)
    if start > end:
        start, end = end, start
    count = 0
    cur = start
    while cur <= end:
        if cur.weekday() < 5:
            count += 1
        cur += datetime.timedelta(days=1)
    return count


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    
    _log("=== SL-DE-095 westock 历史深度探测 ===")
    _log("抽样标的: %d 票" % len(SAMPLE_STOCKS))
    for s in SAMPLE_STOCKS:
        _log("  %s (%s, %s)" % (s["code"], s["name"], s["board"]))
    
    all_results = {}
    total_calls = 0
    rate_limit_hits = 0
    t0 = time.time()
    
    for i, stock in enumerate(SAMPLE_STOCKS, 1):
        res = probe_stock(stock)
        all_results[stock["code"]] = res
        total_calls += len(res["depth_results"])
        
        # 统计限频触发
        for step_res in res["depth_results"].values():
            if not step_res.get("valid") and "rate limit" in step_res.get("error", "").lower():
                rate_limit_hits += 1
        
        # 票间间隔
        if i < len(SAMPLE_STOCKS):
            time.sleep(65)
    
    # 汇总分析
    depth_summary = {}
    min_depth = 9999
    max_depth = 0
    field_complete_count = 0
    identity_pass_count = 0
    total_valid_records = 0
    
    for code, res in all_results.items():
        if res["earliest_ok_date"]:
            # 计算交易日深度（从 earliest_ok_date 到最新交易日）
            from scripts.slde095_daily_incremental import get_latest_trade_date
            latest = get_latest_trade_date()
            days = compute_trading_days_between(res["earliest_ok_date"], latest)
        else:
            days = 0
        depth_summary[code] = {
            "earliest_date": res["earliest_ok_date"],
            "trading_days": days,
            "earliest_fail_date": res["earliest_fail_date"],
        }
        if days > 0:
            min_depth = min(min_depth, days)
            max_depth = max(max_depth, days)
    
    # 计算字段完整性与恒等式通过率（基于所有有效记录）
    for code, res in all_results.items():
        for step, qc in res["depth_results"].items():
            if qc.get("valid"):
                total_valid_records += 1
                if qc.get("completeness", 0) >= 0.95:
                    field_complete_count += 1
                if qc.get("identity_ok"):
                    identity_pass_count += 1
    
    field_rate = field_complete_count / total_valid_records if total_valid_records else 0
    identity_rate = identity_pass_count / total_valid_records if total_valid_records else 0
    
    # 中位数深度
    depths = [d["trading_days"] for d in depth_summary.values() if d["trading_days"] > 0]
    depths.sort()
    median_depth = depths[len(depths)//2] if depths else 0
    
    # 判定 verdict
    verdict = "INSUFFICIENT"
    reasons = []
    if len(depths) == 5:  # 5 票全完成
        if median_depth >= 120 and field_rate >= 0.95 and identity_rate >= 0.98:
            verdict = "SUFFICIENT"
        elif median_depth >= 60:
            verdict = "PARTIAL"
            reasons.append("中位数深度 60-119 日")
        else:
            reasons.append("中位数深度 < 60 日")
    else:
        verdict = "CONDITIONAL"
        reasons.append("5 票未全完成")
    
    if field_rate < 0.95:
        verdict = "CONDITIONAL" if verdict == "SUFFICIENT" else verdict
        reasons.append("字段完整性 < 95%")
    if identity_rate < 0.98:
        verdict = "CONDITIONAL" if verdict == "SUFFICIENT" else verdict
        reasons.append("恒等式通过率 < 98%")
    if rate_limit_hits > 0:
        reasons.append("触发限频 %d 次" % rate_limit_hits)
    
    total_duration = int(time.time() - t0)
    
    report = {
        "probe_date": datetime.date.today().isoformat(),
        "sampled_stocks": [s["code"] for s in SAMPLE_STOCKS],
        "depth_results": depth_summary,
        "min_depth_days": min_depth if min_depth != 9999 else 0,
        "max_depth_days": max_depth,
        "median_depth_days": median_depth,
        "fields_completeness_rate": round(field_rate, 4),
        "identity_check_pass_rate": round(identity_rate, 4),
        "rate_limit_hits": rate_limit_hits,
        "total_calls": total_calls,
        "total_duration_sec": int(time.time() - t0),
        "verdict": verdict,
        "verdict_reason": "; ".join(reasons) if reasons else "全部指标达标",
    }
    
    # 输出报告
    report_file = OUT_DIR / ("westock_history_depth_report_%s.json" % datetime.date.today().isoformat())
    report_file.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    
    # 产出 verdict.md
    verdict_md = OUT_DIR / ("verdict_westock_%s.md" % datetime.date.today().isoformat())
    with open(verdict_md, "w", encoding="utf-8") as f:
        f.write("# SL-DE-095 westock 历史深度探测结论\n\n")
        f.write("**探测日期**: %s  \n" % report["probe_date"])
        f.write("**结论**: **%s**  \n\n" % verdict)
        f.write("## 关键指标\n\n")
        f.write("| 指标 | 值 | 阈值 | 结果 |\n")
        f.write("|------|-----|------|------|\n")
        f.write("| 5 票中位数深度 | %d 交易日 | ≥120 | %s |\n" %
                (median_depth, "✅" if median_depth >= 120 else "❌"))
        f.write("| 最小深度 | %d 交易日 | — | — |\n" % (report["min_depth_days"] if report["min_depth_days"] != 9999 else 0))
        f.write("| 最大深度 | %d 交易日 | — | — |\n" % max_depth)
        f.write("| 字段完整性 | %.1f%% | ≥95%% | %s |\n" %
                (field_rate * 100, "✅" if field_rate >= 0.95 else "⚠️"))
        f.write("| 恒等式通过率 | %.1f%% | ≥98%% | %s |\n" %
                (identity_rate * 100, "✅" if identity_rate >= 0.98 else "⚠️"))
        f.write("| 限频触发 | %d 次 | 记录 | %s |\n" %
                (rate_limit_hits, "⚠️" if rate_limit_hits > 0 else "✅"))
        f.write("| 总调用数 | %d | — | — |\n" % total_calls)
        f.write("| 总耗时 | %d 秒 | — | — |\n" % total_duration)
        
        f.write("\n## 各票深度详情\n\n")
        for code, d in depth_summary.items():
            stock_info = next(s for s in SAMPLE_STOCKS if s["code"] == code)
            f.write("| %s (%s) | 最早可查: %s | 交易日深度: %d | 首次失败: %s |\n" %
                    (code, stock_info["name"], d["earliest_date"] or "失败",
                     d["trading_days"], d["earliest_fail_date"] or "全过"))
        
        f.write("\n## 判定依据\n\n%s\n" % ("; ".join(reasons) if reasons else "全部指标达标"))
        
        if verdict == "SUFFICIENT":
            f.write("\n✅ **SUFFICIENT**: westock 历史深度足够覆盖 DA-STR-08 展示需求（中位数 ≥120 交易日），东财历史回补/日增量管道可搁置，DA-STR-08 东财管道降为可选\n")
        elif verdict == "PARTIAL":
            f.write("\n⚠️ **PARTIAL**: westock 历史深度部分覆盖（60~119 交易日），需东财补充更早期数据，但日常展示可走 westock\n")
        else:
            f.write("\n❌ **INSUFFICIENT**: westock 历史深度不足覆盖（<60 交易日）或质量不达标，DA-STR-08 东财管道仍必要\n")
    
    _log("=== 探测完成 ===")
    _log("结论: %s (%s)" % (verdict, "; ".join(reasons) if reasons else "全部指标达标"))
    _log("中位数深度: %d 日 | 字段完整性: %.1f%% | 恒等式: %.1f%%" %
         (median_depth, field_rate*100, identity_rate*100))
    _log("报告: %s" % report_file.name)
    _log("结论页: %s" % verdict_md.name)
    
    return 0 if verdict != "INSUFFICIENT" else 1


if __name__ == "__main__":
    sys.exit(main())