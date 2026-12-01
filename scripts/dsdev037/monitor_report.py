#!/usr/bin/env python3
"""DS-DEV-037 R-4：最近 10 交易日红黄绿报告生成器

用法：
  python3 scripts/dsdev037/monitor_report.py                     # 生成最近 10 交易日报告
  python3 scripts/dsdev037/monitor_report.py --days 5            # 最近 5 交易日
  python3 scripts/dsdev037/monitor_report.py --date 2026-11-30   # 指定结束日

功能：
  - 读 data/monitor/logs/monitor_<date>.jsonl（8 checker 落盘记录）
  - 按日聚合 passed/warning/critical 计数
  - 生成红黄绿汇总（JSON + Markdown）落 data/monitor/report/

红黄绿判定：
  - 绿色（passed）：当日无 warning/critical 记录
  - 黄色（warning）：当日有 warning 记录但无 critical
  - 红色（critical）：当日有 critical 记录

输出：
  data/monitor/report/report_<end_date>.json
  data/monitor/report/report_<end_date>.md
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LOG_DIR = os.path.join(ROOT, "data", "monitor", "logs")
REPORT_DIR = os.path.join(ROOT, "data", "monitor", "report")
PROD_DB = os.path.join(ROOT, "data", "fusiontrader.db")


def get_recent_trade_dates(days: int) -> list[str]:
    """从 PROD stock_daily 取最近 N 个交易日（只读）"""
    conn = sqlite3.connect(f"file:{PROD_DB}?mode=ro", uri=True)
    conn.execute("PRAGMA query_only=ON")
    try:
        rows = conn.execute(
            "SELECT DISTINCT trade_date FROM stock_daily ORDER BY trade_date DESC LIMIT ?",
            (days,),
        ).fetchall()
        return [r[0] for r in rows]
    finally:
        conn.close()


def read_day_records(date_str: str) -> list[dict]:
    """读取某日全部监控 jsonl 记录"""
    compact = date_str.replace("-", "")
    log_path = os.path.join(LOG_DIR, f"monitor_{compact}.jsonl")
    if not os.path.exists(log_path):
        return []
    records = []
    with open(log_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                records.append(json.loads(line))
            except Exception:
                continue
    return records


def aggregate_day(date_str: str, records: list[dict]) -> dict:
    """聚合某日的 checker 状态"""
    if not records:
        return {
            "date": date_str,
            "total": 0,
            "passed": 0,
            "warning": 0,
            "critical": 0,
            "overall_level": "no_data",
            "checkers": {},
        }

    by_task: dict[str, dict] = defaultdict(lambda: {"passed": 0, "warning": 0, "critical": 0})
    for r in records:
        task = r.get("task_name", "unknown")
        level = r.get("level", "info")
        if r.get("passed") is True:
            by_task[task]["passed"] += 1
        elif level == "critical":
            by_task[task]["critical"] += 1
        else:
            by_task[task]["warning"] += 1

    total_critical = sum(v["critical"] for v in by_task.values())
    total_warning = sum(v["warning"] for v in by_task.values())
    total_passed = sum(v["passed"] for v in by_task.values())

    if total_critical > 0:
        overall = "critical"
    elif total_warning > 0:
        overall = "warning"
    else:
        overall = "passed"

    return {
        "date": date_str,
        "total": len(records),
        "passed": total_passed,
        "warning": total_warning,
        "critical": total_critical,
        "overall_level": overall,
        "checkers": dict(by_task),
    }


def generate_report(days: int, end_date: str | None = None) -> dict:
    """生成最近 N 交易日报告"""
    if end_date:
        dates = [end_date]
    else:
        dates = get_recent_trade_dates(days)

    report = {
        "generated_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "days": days,
        "summary": {
            "total_days": len(dates),
            "green_days": 0,
            "warning_days": 0,
            "critical_days": 0,
        },
        "daily": [],
    }

    for date in dates:
        records = read_day_records(date)
        day_data = aggregate_day(date, records)
        report["daily"].append(day_data)
        level = day_data["overall_level"]
        if level == "passed":
            report["summary"]["green_days"] += 1
        elif level == "warning":
            report["summary"]["warning_days"] += 1
        elif level == "critical":
            report["summary"]["critical_days"] += 1

    return report


def render_markdown(report: dict) -> str:
    """渲染 Markdown 报告"""
    lines = [
        f"# 监控报告 · 生成于 {report['generated_at']}",
        "",
        f"**统计范围：最近 {report['days']} 交易日**",
        "",
        "## 汇总",
        "",
        f"- 🟢 绿色（passed）：{report['summary']['green_days']} 天",
        f"- 🟡 黄色（warning）：{report['summary']['warning_days']} 天",
        f"- 🔴 红色（critical）：{report['summary']['critical_days']} 天",
        "",
        "## 逐日明细",
        "",
        "| 日期 | 总记录 | 通过 | 警告 | 严重 | 级别 |",
        "|------|--------|------|------|------|------|",
    ]

    for day in report["daily"]:
        lines.append(
            f"| {day['date']} | {day['total']} | {day['passed']} | "
            f"{day['warning']} | {day['critical']} | {day['overall_level']} |"
        )

    lines.append("")
    lines.append("## 各日检查器明细")
    lines.append("")

    for day in report["daily"]:
        lines.append(f"### {day['date']}")
        lines.append("")
        if day["overall_level"] == "no_data":
            lines.append("_该日无数据_")
            lines.append("")
            continue

        lines.append("| 检查器 | 通过 | 警告 | 严重 |")
        lines.append("|--------|------|------|------|")
        for task, counts in day["checkers"].items():
            lines.append(
                f"| {task} | {counts['passed']} | {counts['warning']} | {counts['critical']} |"
            )
        lines.append("")

    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description="生成最近 N 交易日监控报告")
    ap.add_argument("--days", type=int, default=10, help="最近 N 交易日（默认 10）")
    ap.add_argument("--date", default="", help="指定结束日 YYYY-MM-DD（可选）")
    ap.add_argument("--out-dir", default=REPORT_DIR, help="输出目录（默认 data/monitor/report/）")
    args = ap.parse_args()

    report_dir = Path(args.out_dir)
    report_dir.mkdir(parents=True, exist_ok=True)

    print(f"[report] 生成最近 {args.days} 交易日报告...")
    report = generate_report(args.days, args.date or None)

    end_date = report["daily"][0]["date"] if report["daily"] else "unknown"
    json_path = report_dir / f"report_{end_date}.json"
    md_path = report_dir / f"report_{end_date}.md"

    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(f"[report] JSON 落盘 {json_path}")

    md_content = render_markdown(report)
    with open(md_path, "w", encoding="utf-8") as f:
        f.write(md_content)
    print(f"[report] Markdown 落盘 {md_path}")

    print(
        f"[report] 汇总：绿 {report['summary']['green_days']} / 黄 "
        f"{report['summary']['warning_days']} / 红 {report['summary']['critical_days']}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
