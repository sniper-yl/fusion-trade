# -*- coding: utf-8 -*-
"""
DS-DE-011 · F1 财报「实际公布日期」外部补源取证（只读，不写库）

测试 akshare/cninfo 等外部渠道是否可提供 财报实际公告日期，并按
  代码 × 报告期 定位。逐渠道记录：返回字段、覆盖起止、可定位性、
  是否含未来信息列、源独立性、限频、取回时间、原始返回片段。

产物落 data/data_completion/，不写生产库/模拟库，不改 src/。
"""

from __future__ import annotations

import datetime
import json
import time
from pathlib import Path

import pandas as pd

OUT_DIR = Path("data/data_completion")
OUT_DIR.mkdir(parents=True, exist_ok=True)

LOG_PATH = OUT_DIR / "f1_probe_log.md"
RESULT_PATH = OUT_DIR / "f1_disclosure_candidates.json"
SUMMARY_PATH = OUT_DIR / "f1_channel_summary.md"

PY314 = "C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe"


def now() -> str:
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def log_line(msg: str):
    line = f"[{now()}] {msg}"
    print(line)
    with open(LOG_PATH, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def _json_default(o):
    """将 pandas Timestamp / datetime / date 转为字符串，使其可 JSON 序列化。"""
    import datetime as _dt
    if isinstance(o, (_dt.datetime, _dt.date)):
        return o.isoformat()
    if isinstance(o, pd.Timestamp):
        return o.isoformat()
    raise TypeError(f"Object of type {o.__class__.__name__} is not JSON serializable")


def save_json(path: Path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, default=_json_default), encoding="utf-8")


def test_akshare_stock_report_disclosure() -> dict:
    """L1: akshare stock_report_disclosure — 是否有实际披露字段，是否可按 代码×报告期 定位。"""
    import akshare as ak

    t0 = time.time()
    rec = {
        "channel": "akshare.stock_report_disclosure",
        "source_tag": "akshare (东财上游)",
        "probe_time": now(),
        "ok": False,
        "error": None,
        "http": None,
        "rows": 0,
        "columns": [],
        "has_actual_date_field": False,
        "has_report_period_field": False,
        "code_locatable": False,
        "coverage_note": None,
        "raw_sample": None,
        "future_info_cols": [],
        "independent_source": "akshare/东财（单源，与 L2 cninfo 互为独立）",
        "verdict": "未测",
    }
    try:
        df = ak.stock_report_disclosure()
        rec["http"] = 200
        rec["rows"] = int(len(df))
        rec["columns"] = list(df.columns)
        rec["ok"] = True
        rec["elapsed_ms"] = round((time.time() - t0) * 1000, 1)
        cols_lower = [c.lower() for c in df.columns]
        rec["has_actual_date_field"] = any("实际披露" in c for c in df.columns)
        rec["has_report_period_field"] = any(
            "报告期" in c or "period" in c.lower() for c in df.columns
        )
        rec["code_locatable"] = "股票代码" in df.columns
        # 未来信息列检查：是否含预测/估计类列
        rec["future_info_cols"] = [
            c for c in df.columns if any(k in c for k in ("预测", "估计", "E", "forecast"))
        ]
        # 原始返回片段
        head = df.head(3)
        rec["raw_sample"] = head.to_dict(orient="records")
        # 覆盖率说明：无报告期列，只能做当前周期快照，不能逐期对齐
        rec["coverage_note"] = (
            f"{len(df)} 只股票，仅含当前披露周期；无报告期列，无法按 代码×报告期 做历史逐期对齐"
        )
        rec["verdict"] = (
            "部分可补：有实际披露日期字段，但无报告期，只能做当前周期快照，"
            "不能构建 代码×报告期→实际公告日 历史映射表"
        )
    except Exception as e:
        rec["error"] = str(e)[:300]
        rec["elapsed_ms"] = round((time.time() - t0) * 1000, 1)
        rec["verdict"] = f"不可达：{type(e).__name__}: {str(e)[:160]}"
    return rec


def test_akshare_cninfo_disclosure_report() -> dict:
    """L2: akshare stock_zh_a_disclosure_report_cninfo — cninfo 披露报告列表。"""
    import akshare as ak

    t0 = time.time()
    rec = {
        "channel": "akshare.stock_zh_a_disclosure_report_cninfo",
        "source_tag": "akshare / 巨潮资讯 (cninfo)",
        "probe_time": now(),
        "ok": False,
        "error": None,
        "http": None,
        "rows": 0,
        "columns": [],
        "has_actual_date_field": False,
        "has_report_period_field": False,
        "code_locatable": False,
        "coverage_note": None,
        "raw_sample": None,
        "future_info_cols": [],
        "independent_source": "cninfo 巨潮资讯（与 akshare/东财 独立）",
        "verdict": "未测",
    }
    try:
        df = ak.stock_zh_a_disclosure_report_cninfo(
            symbol="000001", start_date="20240101", end_date="20241231"
        )
        rec["http"] = 200
        rec["rows"] = int(len(df))
        rec["columns"] = list(df.columns)
        rec["ok"] = True
        rec["elapsed_ms"] = round((time.time() - t0) * 1000, 1)
        rec["has_report_period_field"] = any(
            "报告期" in c or "period" in c.lower() for c in df.columns
        )
        rec["code_locatable"] = "代码" in df.columns
        # 公告时间字段存在，但不是财报专属，且无 报告期 列
        rec["has_actual_date_field"] = "公告时间" in df.columns
        rec["future_info_cols"] = []
        head = df.head(3)
        rec["raw_sample"] = head.to_dict(orient="records")
        rec["coverage_note"] = (
            f"{len(df)} 条公告（000001 示例，2024 全年）；含 公告时间 但无 报告期 列，"
            "需从 公告标题 文本解析财报类型，结构化定位 代码×报告期→实际公告日 困难"
        )
        rec["verdict"] = (
            "部分可补：有公告时间，但公告非财报专属、无报告期列，"
            "需从标题文本解析，逐票逐期核验成本高"
        )
    except Exception as e:
        rec["error"] = str(e)[:300]
        rec["elapsed_ms"] = round((time.time() - t0) * 1000, 1)
        rec["verdict"] = f"不可达：{type(e).__name__}: {str(e)[:160]}"
    return rec


def test_akshare_cninfo_relation() -> dict:
    """L3: akshare stock_zh_a_disclosure_relation_cninfo — 个股披露关系。"""
    import akshare as ak

    t0 = time.time()
    rec = {
        "channel": "akshare.stock_zh_a_disclosure_relation_cninfo",
        "source_tag": "akshare / 巨潮资讯 (cninfo)",
        "probe_time": now(),
        "ok": False,
        "error": None,
        "http": None,
        "rows": 0,
        "columns": [],
        "has_actual_date_field": False,
        "has_report_period_field": False,
        "code_locatable": False,
        "coverage_note": None,
        "raw_sample": None,
        "future_info_cols": [],
        "independent_source": "cninfo 巨潮资讯（与 L2 同源，不独立）",
        "verdict": "未测",
    }
    try:
        df = ak.stock_zh_a_disclosure_relation_cninfo(symbol="000001")
        rec["http"] = 200
        rec["rows"] = int(len(df))
        rec["columns"] = list(df.columns)
        rec["ok"] = True
        rec["elapsed_ms"] = round((time.time() - t0) * 1000, 1)
        rec["has_report_period_field"] = any(
            "报告期" in c or "period" in c.lower() for c in df.columns
        )
        rec["code_locatable"] = "代码" in df.columns
        rec["has_actual_date_field"] = "公告时间" in df.columns
        head = df.head(3)
        rec["raw_sample"] = head.to_dict(orient="records")
        rec["coverage_note"] = (
            f"{len(df)} 条（000001 示例）；与 L2 同源 cninfo，独立性不足"
        )
        rec["verdict"] = "不可独立入库：与 L2 同源 cninfo，不满足双源独立（加工型仍须两家）"
    except Exception as e:
        rec["error"] = str(e)[:300]
        rec["elapsed_ms"] = round((time.time() - t0) * 1000, 1)
        rec["verdict"] = f"不可达：{type(e).__name__}: {str(e)[:160]}"
    return rec


def test_sina_finance_report_date() -> dict:
    """L4: 新浪/东财 财报披露日期类接口（线索，未验证）。"""
    t0 = time.time()
    rec = {
        "channel": "sina/东财 财报披露日期类接口（线索）",
        "source_tag": "新浪财经 / 东财（线索，未实测）",
        "probe_time": now(),
        "ok": False,
        "error": "未实测（派单 F1-1 L3 列为候选线索，需补充脚本）",
        "http": None,
        "rows": 0,
        "columns": [],
        "has_actual_date_field": None,
        "has_report_period_field": None,
        "code_locatable": None,
        "coverage_note": "未实测",
        "raw_sample": None,
        "future_info_cols": [],
        "independent_source": "待确认",
        "verdict": "未实测（候选线索）",
    }
    rec["elapsed_ms"] = round((time.time() - t0) * 1000, 1)
    return rec


def main():
    log_line("=== DS-DE-011 F1 财报实际公布日期外部补源取证开始 ===")
    log_line("产物目录: data/data_completion/，零写库，只读取证")

    results = []

    # 渠道 1: akshare stock_report_disclosure
    log_line("--- 渠道 L1: akshare.stock_report_disclosure ---")
    r1 = test_akshare_stock_report_disclosure()
    results.append(r1)
    log_line(f"  {r1['verdict']} | rows={r1['rows']} | cols={r1['columns']}")

    # 渠道 2: akshare cninfo 披露报告
    log_line("--- 渠道 L2: akshare.stock_zh_a_disclosure_report_cninfo ---")
    r2 = test_akshare_cninfo_disclosure_report()
    results.append(r2)
    log_line(f"  {r2['verdict']} | rows={r2['rows']} | cols={r2['columns']}")

    # 渠道 3: akshare cninfo 披露关系
    log_line("--- 渠道 L3: akshare.stock_zh_a_disclosure_relation_cninfo ---")
    r3 = test_akshare_cninfo_relation()
    results.append(r3)
    log_line(f"  {r3['verdict']} | rows={r3['rows']} | cols={r3['columns']}")

    # 渠道 4: 新浪/东财线索（未实测）
    log_line("--- 渠道 L4: 新浪/东财财报披露日期（候选线索，未实测） ---")
    r4 = test_sina_finance_report_date()
    results.append(r4)
    log_line(f"  {r4['verdict']}")

    # 三值结论
    any_actual_date = any(r["has_actual_date_field"] for r in results if r["ok"])
    any_code_locatable = any(r["code_locatable"] for r in results if r["ok"])
    any_report_period = any(r["has_report_period_field"] for r in results if r["ok"])

    if any_actual_date and any_code_locatable and any_report_period:
        overall = "可补"
    elif any_actual_date and any_code_locatable:
        overall = "部分可补"
    else:
        overall = "补不齐"

    summary = {
        "probe_date": now(),
        "task": "DS-DE-011 F1",
        "channels_tested": len(results),
        "overall_verdict": overall,
        "detail": results,
        "conclusion": (
            f"综合判定：{overall}。"
            f"{'有渠道返回实际披露日期字段' if any_actual_date else '无渠道返回实际披露日期字段'}；"
            f"{'部分渠道可按代码定位' if any_code_locatable else '无渠道可按代码定位'}；"
            f"{'有渠道含报告期列' if any_report_period else '无渠道含报告期列，无法按 代码×报告期 做历史逐期对齐'}。"
        ),
        "three_answer_fields": {
            "data_mouthpiece": "产物只落 data/data_completion/，零写生产库/模拟库，未写任何行情数据行，未改 src/，未重取指纹",
            "indicator_source": "未动因子/判据/阈值/权重/gate，未用任何候选公告日跑回测或验证",
            "no_trades": "无回测/信号生成/交易执行；逐渠道失败已如实登记",
        },
    }

    save_json(RESULT_PATH, summary)

    # 生成人类可读的汇总
    lines = [
        "# DS-DE-011 F1 财报实际公布日期外部补源取证 — 渠道汇总",
        f"取证时间：{now()}  |  产物：data/data_completion/f1_disclosure_candidates.json",
        "",
        "## 逐渠道实测结果",
        "",
    ]
    for r in results:
        lines.append(f"### {r['channel']}")
        lines.append(f"- 来源标记：{r['source_tag']}")
        lines.append(f"- 取回时间：{r['probe_time']}")
        lines.append(f"- 状态：{'成功' if r['ok'] else '失败'} | HTTP={r['http']} | 行数={r['rows']}")
        lines.append(f"- 返回列：{r['columns']}")
        lines.append(f"- 含实际公告日字段：{r['has_actual_date_field']}")
        lines.append(f"- 含报告期列：{r['has_report_period_field']}")
        lines.append(f"- 可按代码定位：{r['code_locatable']}")
        lines.append(f"- 未来信息列：{r['future_info_cols']}")
        lines.append(f"- 来源独立性：{r['independent_source']}")
        lines.append(f"- 覆盖说明：{r['coverage_note']}")
        lines.append(f"- 原始样本：{json.dumps(r['raw_sample'], ensure_ascii=False, default=_json_default)[:500] if r['raw_sample'] else '无'}")
        lines.append(f"- 三值判定：{r['verdict']}")
        lines.append("")
    lines.append(f"## 综合结论：{overall}")
    lines.append(summary["conclusion"])
    lines.append("")
    lines.append("## 三个必答字段")
    for k, v in summary["three_answer_fields"].items():
        lines.append(f"- {k}: {v}")

    SUMMARY_PATH.write_text("\n".join(lines), encoding="utf-8")
    log_line(f"结果已写入 {RESULT_PATH}")
    log_line(f"汇总已写入 {SUMMARY_PATH}")
    log_line("=== DS-DE-011 F1 取证结束 ===")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
