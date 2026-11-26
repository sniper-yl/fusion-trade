#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DEV-020 单测：L2 dsde116 断链判据（样本日==今天）。

补 monitor_tasks.py _dsde116 新增的 stale 前置判据：
  交易日且已过当日采样点（>09:31）+ 最新样本日≠今天 → critical l2:dsde116_stale
  非交易日 / 未到采样点 → 不误报
  样本日==今天 → 走原零样本/覆盖率逻辑

mock 时间（scripts.monitor_tasks.datetime.now）+ 样本目录，不依赖真实运行时刻。
红线：不写库、不碰业务代码、不装包。样本文件写独立临时目录。
"""
import sys
import tempfile
from pathlib import Path
from datetime import datetime as _real_datetime
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

PASS, FAIL = [], []


def _assert(cond, name):
    (PASS if cond else FAIL).append(name)
    print(f"  {'✅' if cond else '❌'} {name}")


class FakeDT(_real_datetime):
    """可控 now() 的 datetime 子类（保留原类型用于构造时间）。"""
    _fixed = _real_datetime(2026, 11, 26, 10, 0, 0)  # 周四 10:00，交易日

    @classmethod
    def now(cls, tz=None):
        return cls._fixed


def _mk_samples(tmp, sample_date, rows_per_file=2, codes=("000933", "600519")):
    d = Path(tmp) / "d116"
    d.mkdir()
    for c in codes:
        (d / f"samples_{sample_date}_{c}.jsonl").write_text(
            '{"a":1}\n' * rows_per_file, encoding="utf-8")
    return d


def _run_checker(tmp, d116, fake_now):
    from scripts.monitor_tasks import L2BusinessMetricsChecker, StateManager
    FakeDT._fixed = fake_now
    sm = StateManager(Path(tmp))
    cfg = {"name": "l2", "type": "l2_business_metrics",
           "params": {"dsde116_dir": str(d116), "dsde116_expected_stocks": 2},
           "thresholds": {"coverage_min_ratio": 1.0}}
    with mock.patch("scripts.monitor_tasks.datetime", FakeDT):
        return L2BusinessMetricsChecker("l2", cfg, sm)._dsde116()


def test_stale_break_chain():
    """① 交易日 10:00 + 最新样本日=昨日 → critical l2:dsde116_stale（断链）。"""
    print("\n=== DEV020-①: 断链日 → stale critical ===")
    with tempfile.TemporaryDirectory() as tmp:
        # 样本目录只有昨日样本（今天无新样本）
        d116 = _mk_samples(tmp, "2026-11-25")
        FakeDT._fixed = _real_datetime(2026, 11, 26, 10, 0, 0)  # 周四 10:00
        res = _run_checker(tmp, d116, FakeDT._fixed)
        stale = [r for r in res if r.details.get("metric") == "l2:dsde116_stale"]
        _assert(len(stale) == 1 and stale[0].level == "critical" and not stale[0].passed,
                "断链日报出 l2:dsde116_stale critical")
        _assert(stale and stale[0].details.get("sample_date") == "2026-11-25"
                and stale[0].details.get("today") == "2026-11-26",
                "stale 详情含 sample_date/today")


def test_sample_today_normal():
    """② 样本日=今天 + 行数>0 + 覆盖齐 → 全 info（不误报 stale，回归不破坏）。"""
    print("\n=== DEV020-②: 样本日=今天 → 正常（无 stale）===")
    with tempfile.TemporaryDirectory() as tmp:
        d116 = _mk_samples(tmp, "2026-11-26")  # 今天样本
        FakeDT._fixed = _real_datetime(2026, 11, 26, 10, 0, 0)
        res = _run_checker(tmp, d116, FakeDT._fixed)
        stale = [r for r in res if r.details.get("metric") == "l2:dsde116_stale"]
        _assert(not stale, "今日有样本 → 不报 stale")
        _assert(all(r.passed for r in res), "样本日=今天 → 原逻辑全通过（info）")


def test_non_trading_day_no_stale():
    """③ 非交易日（周六）+ 样本日=周五 → 不报 stale（不误报）。"""
    print("\n=== DEV020-③: 非交易日 → 不报 stale ===")
    with tempfile.TemporaryDirectory() as tmp:
        d116 = _mk_samples(tmp, "2026-11-27")  # 周五样本
        FakeDT._fixed = _real_datetime(2026, 11, 28, 10, 0, 0)  # 周六
        res = _run_checker(tmp, d116, FakeDT._fixed)
        stale = [r for r in res if r.details.get("metric") == "l2:dsde116_stale"]
        _assert(not stale, "非交易日不报 stale（不误报）")


def test_before_cutoff_no_stale():
    """④ 交易日 09:00（未到 09:31 采样点）+ 样本日=昨日 → 不报 stale。"""
    print("\n=== DEV020-④: 交易日未到采样点 → 不报 stale ===")
    with tempfile.TemporaryDirectory() as tmp:
        d116 = _mk_samples(tmp, "2026-11-25")
        FakeDT._fixed = _real_datetime(2026, 11, 26, 9, 0, 0)  # 周四 09:00
        res = _run_checker(tmp, d116, FakeDT._fixed)
        stale = [r for r in res if r.details.get("metric") == "l2:dsde116_stale"]
        _assert(not stale, "未到采样点不报 stale（不误报）")


def main():
    print("=" * 50)
    print("DS-DEV-020 · dsde116 断链判据单测")
    print("=" * 50)
    test_stale_break_chain()
    test_sample_today_normal()
    test_non_trading_day_no_stale()
    test_before_cutoff_no_stale()
    print("\n" + "=" * 50)
    print(f"结果: ✅ {len(PASS)} 通过 | ❌ {len(FAIL)} 失败")
    print("=" * 50)
    if FAIL:
        print(f"失败项: {FAIL}")
        sys.exit(1)
    sys.exit(0)


if __name__ == "__main__":
    main()
