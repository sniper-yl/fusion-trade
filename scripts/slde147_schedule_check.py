#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SL-DE-147 · 每周快照调度配置校验（F2 交付件）

只读校验 ``config/weekly_snapshot.yaml``：解析 cron、算下次触发与锚点日（上一交易日），
可选调主脚本 ``--dry-run`` 验证锚点日可跑。**不注册任何计划任务、不写生产库、0 网络**。

- cron 解析优先用 ``croniter``（若 ``PYTHONPATH`` 提供，见交付件证据命令），否则用标准库等价实现；
  两者都算出 next_fire 时，报告 ``croniter_agrees`` 供对拍。
- 锚点 = ``trade_calendar`` 中严格早于运行日的最近 ``is_open=1`` 日期（周一跑→上周五）。

用法：
  .venv/bin/python scripts/slde147_schedule_check.py --json-out /tmp/slde147_sched.json
  PYTHONPATH=/tmp/slde147_croniter .venv/bin/python scripts/slde147_schedule_check.py \
      --dry-run-verify --json-out /tmp/slde147_sched_croniter.json
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import subprocess
import sys
from datetime import date, datetime, time, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG = ROOT / "config" / "weekly_snapshot.yaml"
DEFAULT_DB = ROOT / "data" / "fusiontrader.db"
SNAPSHOT_SCRIPT = ROOT / "scripts" / "slde147_weekly_snapshot.py"


def _parse_field(spec: str, lo: int, hi: int) -> set[int]:
    out: set[int] = set()
    for part in spec.split(","):
        part = part.strip()
        step = 1
        if "/" in part:
            part, s = part.split("/", 1)
            step = int(s)
        if part == "*":
            start, end = lo, hi
        elif "-" in part:
            a, b = part.split("-", 1)
            start, end = int(a), int(b)
        else:
            start = end = int(part)
        out.update(range(start, end + 1, step))
    bad = [v for v in out if v < lo or v > hi]
    if bad:
        raise ValueError(f"cron 字段越界 {spec!r}: {bad}")
    return out


def parse_cron(expr: str) -> dict[str, set[int]]:
    """标准 5 字段 cron（分 时 日 月 周；周 0=周日）。"""
    parts = expr.split()
    if len(parts) != 5:
        raise ValueError(f"cron 需 5 字段，收到 {len(parts)}: {expr!r}")
    mi, ho, dom, mon, dow = parts
    return {
        "minute": _parse_field(mi, 0, 59),
        "hour": _parse_field(ho, 0, 23),
        "day": _parse_field(dom, 1, 31),
        "month": _parse_field(mon, 1, 12),
        "dow": _parse_field(dow, 0, 6),
    }


def next_fire(parsed: dict[str, set[int]], after: datetime) -> datetime | None:
    day = after.date()
    for i in range(0, 366 * 2):
        d = day + timedelta(days=i)
        if d.month not in parsed["month"] or d.day not in parsed["day"]:
            continue
        cron_dow = (d.weekday() + 1) % 7  # python 0=周一 → cron 0=周日
        if cron_dow not in parsed["dow"]:
            continue
        for h in sorted(parsed["hour"]):
            for m in sorted(parsed["minute"]):
                dt = datetime.combine(d, time(h, m))
                if dt > after:
                    return dt
    return None


def last_trading_day(db: Path, before: str) -> str | None:
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        row = con.execute(
            "SELECT MAX(trade_date) FROM trade_calendar WHERE is_open=1 AND trade_date < ?",
            (before,)).fetchone()
        return row[0] if row else None
    finally:
        con.close()


def dry_run_verify(anchor: str, log_dir: Path, json_out: Path) -> dict:
    cmd = [sys.executable, str(SNAPSHOT_SCRIPT), "--dry-run",
           "--snapshot-date", anchor, "--log-dir", str(log_dir),
           "--json-out", str(json_out)]
    proc = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT)
    rep: dict = {}
    if json_out.exists():
        rep = json.loads(json_out.read_text(encoding="utf-8"))
    return {"exit": proc.returncode, "stderr_tail": proc.stderr[-500:], "report": rep}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(DEFAULT_CONFIG))
    ap.add_argument("--db", default=str(DEFAULT_DB))
    ap.add_argument("--run-date", default=date.today().isoformat())
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--dry-run-verify", action="store_true")
    a = ap.parse_args()

    import yaml
    cfg = yaml.safe_load(Path(a.config).read_text(encoding="utf-8"))["weekly_snapshot"]
    expr = cfg["cron"]

    try:
        from croniter import croniter  # type: ignore
        croniter_available = True
    except Exception:
        croniter_available = False

    parsed = parse_cron(expr)
    # 从「模拟运行日收尾」起算下一次触发，避免当天已过的触发被当成下一次。
    after = datetime.fromisoformat(a.run_date + "T23:59:59")
    nxt = next_fire(parsed, after)

    report: dict = {
        "config": str(a.config),
        "cron": expr,
        "croniter_available": croniter_available,
        "cron_parsed": {k: sorted(v) for k, v in parsed.items()},
        "run_date": a.run_date,
        "next_fire": nxt.isoformat() if nxt else None,
        "anchor_policy": cfg.get("anchor_policy"),
    }

    if croniter_available:
        it = croniter(expr, start_time=after)  # type: ignore[name-defined]
        cnext = it.get_next(datetime)
        report["croniter_next_fire"] = cnext.isoformat()
        report["croniter_agrees"] = (cnext == nxt)

    # 锚点 = 下次触发日的上一交易日（下一次真正要写入的 PIT 快照日）
    nxt_date = nxt.date().isoformat() if nxt else a.run_date
    anchor = last_trading_day(Path(a.db), nxt_date)
    report["next_fire_date"] = nxt_date
    report["anchor"] = anchor
    report["anchor_basis"] = "下次触发日的上一交易日"
    report["run_date_anchor"] = last_trading_day(Path(a.db), a.run_date)

    if a.dry_run_verify and anchor:
        jd = Path("/tmp") / f"slde147_check_{a.run_date.replace('-', '')}.json"
        report["dry_run"] = dry_run_verify(anchor, Path("/tmp/slde147_check_logs"), jd)

    text = json.dumps(report, ensure_ascii=False, indent=2)
    print(text)
    if a.json_out:
        Path(a.json_out).write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
