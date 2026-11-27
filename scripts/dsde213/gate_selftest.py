#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-213 · 覆盖完整性闸门（A-0/A-1 + 续令① R-1/R-2）逻辑自测

内存构造，不落盘、不入库、不构成日历。仅用于证明闸门会「拒绝半截/挖洞日历」且「不误杀正常日历」。

构造方式只用机械变换，不推算任何节假日：
  * 正常形状：真实历史（1990-2026）+ 把 2026 真实交易日整体平移 364 天（52 周整，星期不变）
    得到 2027 形状并补 2027-12-31 —— 跨年 2026-12-31 → 2027-01-04 衔接 4 天；
  * 反例 1（年内大空档）：2027 形状里挖掉 2027-05 连续 8 个工作日（形成 13 天空档），
    用 2027 未被占用的工作日补齐，总条数保持 240–250 → 只应由「大空档」否决；
  * 反例 2（跨年大空档）：删掉 2027 年 1 月全部日期（跨年空档 32 天），同样补齐到 240–250
    → 只应由「跨年连续性」否决。

这些日期只存在于本进程内存，绝不写入 data/de030/trade_calendar_hist.json，也不进数据库。

可独立运行：python scripts/dsde213/gate_selftest.py
"""
import importlib.util
import json
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location(
    "refresh_calendar", ROOT / "scripts" / "dsde213" / "refresh_calendar.py")
rc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rc)

YEAR = int(rc.TARGET_YEAR)
CAL = json.loads((ROOT / "data" / "de030" / "trade_calendar_hist.json").read_text(encoding="utf-8"))
HISTORY = CAL["trade_dates"]


def _shape_2027():
    """2027 完整形状（243 条）：2026 真实交易日平移 364 天 + 2027-12-31。"""
    return {(datetime.strptime(d, "%Y-%m-%d").date() + timedelta(days=364)).isoformat()
            for d in HISTORY if d.startswith("2026")} | {f"{YEAR}-12-31"}


def _full(d207):
    return sorted(set(HISTORY) | set(d207))


def _weekdays(year):
    d = date(year, 1, 1)
    out = []
    while d.year == year:
        if d.weekday() < 5:
            out.append(d.isoformat())
        d += timedelta(days=1)
    return out


def _unused_weekdays(base):
    return [d for d in _weekdays(YEAR) if d not in set(base)]


def case_real_source_rejected():
    rep = rc.analyze(HISTORY)
    assert rep["complete"] is False
    print(f"  [真实源] max={rep['max']} 2027={rep['count_target_year']} → complete=False")


def case_normal_no_false_kill(full):
    assert full["complete"] is True, f"正常完整日历被误杀：{full['reasons']}"
    assert full["gap_veto"] is False and full["cross_year_veto"] is False
    assert 240 <= full["count_target_year"] <= 250
    print(f"  [正常] 2027={full['count_target_year']} max={full['max']} "
          f"跨年间隔={full['cross_year_gap_days']}天 最大空档="
          f"{max(g['gap_days'] for g in full['long_gaps'])}天 → complete=True（未误杀）")


def case_partial_coverage_rejected(full):
    rep = rc.analyze([d for d in full if d <= f"{YEAR}-06-30"])
    assert rep["complete"] is False
    print(f"  [部分覆盖] max={rep['max']} 2027={rep['count_target_year']} → complete=False")


def case_weekend_rejected(full):
    rep = rc.analyze(sorted(set(full) | {f"{YEAR}-07-03"}))     # 2027-07-03 周六
    assert rep["weekend_count"] >= 1 and rep["complete"] is False
    print(f"  [含周末] weekend_count={rep['weekend_count']} → complete=False")


def case_year_gap_veto(d207):
    """反例 1：年内 13 天空档（条数仍 240–250，只让 gap 规则负责拦截）。"""
    base = set(d207)
    removed = [d for d in sorted(base) if d >= f"{YEAR}-05-07"][:8]   # 连挖 8 个工作日
    added = [d for d in _unused_weekdays(base) if d not in removed][:len(removed)]
    rep = rc.analyze(_full((base - set(removed)) | set(added)))
    biggest = max(g["gap_days"] for g in rep["long_gaps"]) if rep["long_gaps"] else 0
    assert 240 <= rep["count_target_year"] <= 250, f"构造失效：2027 条数 {rep['count_target_year']}"
    assert rep["gap_veto"] is True, f"13 天空档未触发否决（biggest={biggest}）"
    assert rep["complete"] is False, "年内大空档日历被放行"
    assert any("大空档" in r for r in rep["reasons"]), rep["reasons"]
    print(f"  [年内挖洞] 2027={rep['count_target_year']} 最大空档={biggest}天 "
          f"gap_veto=True → complete=False")


def case_cross_year_veto(d207):
    """反例 2：跨年 32 天空档（删 2027 年 1 月，补齐到 240–250 条）。"""
    base = set(d207)
    removed = [d for d in base if d.startswith(f"{YEAR}-01")]
    # 只补 2 月及以后的工作日，避免把 1 月重新填上（否则跨年空档被抹平）
    added = [d for d in _unused_weekdays(base)
             if d not in removed and d >= f"{YEAR}-02-01"]
    rep = rc.analyze(_full((base - set(removed)) | set(added)))
    assert rep["cross_year_gap_days"] is not None and rep["cross_year_gap_days"] > 12, \
        f"构造失效：跨年间隔 {rep['cross_year_gap_days']}"
    assert 240 <= rep["count_target_year"] <= 250, f"构造失效：2027 条数 {rep['count_target_year']}"
    assert rep["cross_year_veto"] is True, "跨年大空档未触发否决"
    assert rep["complete"] is False, "跨年不连续日历被放行"
    assert any("跨年不连续" in r for r in rep["reasons"]), rep["reasons"]
    print(f"  [跨年挖洞] 2027={rep['count_target_year']} 跨年间隔={rep['cross_year_gap_days']}天 "
          f"cross_veto=True → complete=False")


def main() -> int:
    d207 = _shape_2027()
    full = rc.analyze(_full(d207))
    cases = [
        ("真实源无2027", case_real_source_rejected),
        ("正常完整日历不误杀", lambda: case_normal_no_false_kill(full)),
        ("部分覆盖拒绝", lambda: case_partial_coverage_rejected(_full(d207))),
        ("含周末拒绝", lambda: case_weekend_rejected(_full(d207))),
        ("年内13天空档否决", lambda: case_year_gap_veto(d207)),
        ("跨年32天空档否决", lambda: case_cross_year_veto(d207)),
    ]
    failed = 0
    for name, fn in cases:
        try:
            fn()
            print(f"PASS {name}")
        except AssertionError as e:
            failed += 1
            print(f"FAIL {name}: {e}")
    print(f"\n{len(cases) - failed}/{len(cases)} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
