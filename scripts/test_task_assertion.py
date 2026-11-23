#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-044 自测 · 验证守卫能真实触发告警且正常场景不误报。

三个用例（全部用临时进度文件 + 临时告警目录，不碰真实进度/真实 _alerts）：
  T1 触发告警：期望下限设为不可能达到的高值 -> 断言失败 -> 告警文件落盘（六要素齐全）+ 非零退出
  T2 正常不误报：实际 >= 期望下限 -> 断言通过、无告警
  T3 连续 2 次零产出自动停：check_consecutive_zero 连续判定 -> 返回 True（应停）
自测结果写入 data/de044/selftest_result.json 并打印摘要。退出码 0=全过。

用法：python scripts/test_task_assertion.py
"""
import json
import os
import sys
import tempfile
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import task_guard  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "de044")
results = []


def _mk_progress(rows_value, path):
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"rows": rows_value}, f)
    return path


def case_t1_alert_triggered():
    """期望下限不可能达到 -> 断言失败 -> 告警落盘 + 非零退出。"""
    with tempfile.TemporaryDirectory() as td:
        prog = _mk_progress(5, os.path.join(td, "p.json"))
        task_guard.ALERT_DIR = os.path.join(td, "alerts")
        task_guard._REGISTRY.clear()
        task_guard._EXITING = False
        task_guard.guard_start("SELFTEST_T1", progress_json=prog,
                               metric="rows", expected_min=999999)
        passed = task_guard._assert_and_alert("SELFTEST_T1", ok=True, reason="selftest")
        alerts = os.listdir(task_guard.ALERT_DIR) if os.path.isdir(task_guard.ALERT_DIR) else []
        alert_path = os.path.join(task_guard.ALERT_DIR, alerts[0]) if alerts else None
        six_fields = None
        if alert_path:
            a = json.load(open(alert_path, encoding="utf-8"))
            six_fields = all(k in a for k in
                             ["task", "pid", "end_time", "expected_min", "actual", "reason"])
        ok = (passed is False) and (len(alerts) == 1) and six_fields
        results.append({
            "case": "T1_alert_triggered", "passed": ok,
            "detail": {"assert_passed": passed, "alert_files": len(alerts),
                       "six_fields_present": six_fields,
                       "alert": json.load(open(alert_path, encoding="utf-8")) if alert_path else None},
        })


def case_t2_normal_no_alert():
    """实际 >= 期望下限 -> 断言通过、无告警（不误报）。"""
    with tempfile.TemporaryDirectory() as td:
        prog = _mk_progress(500, os.path.join(td, "p.json"))
        task_guard.ALERT_DIR = os.path.join(td, "alerts")
        task_guard._REGISTRY.clear()
        task_guard._EXITING = False
        task_guard.guard_start("SELFTEST_T2", progress_json=prog,
                               metric="rows", expected_min=100)
        passed = task_guard._assert_and_alert("SELFTEST_T2", ok=True, reason="selftest")
        alerts = os.listdir(task_guard.ALERT_DIR) if os.path.isdir(task_guard.ALERT_DIR) else []
        ok = (passed is True) and (len(alerts) == 0)
        results.append({
            "case": "T2_normal_no_alert", "passed": ok,
            "detail": {"assert_passed": passed, "alert_files": len(alerts)},
        })


def case_t3_consecutive_zero():
    """连续 2 次零产出 -> check_consecutive_zero 返回 True（应停任务）。"""
    with tempfile.TemporaryDirectory() as td:
        prog = _mk_progress(1000, os.path.join(td, "p.json"))
        task_guard.ALERT_DIR = os.path.join(td, "alerts")
        # 第一次：actual 与上次(None)比较 -> 计数归 0
        stop1 = task_guard.check_consecutive_zero("SELFTEST_T3", prog, "rows",
                                                  alert_on_stop=False)
        # 第二次：actual 仍 1000（零产出）-> 计数 1
        stop2 = task_guard.check_consecutive_zero("SELFTEST_T3", prog, "rows",
                                                  alert_on_stop=False)
        # 第三次：仍 1000 -> 计数 2 -> 应停
        stop3 = task_guard.check_consecutive_zero("SELFTEST_T3", prog, "rows",
                                                  alert_on_stop=False)
        ok = (stop1 is False) and (stop2 is False) and (stop3 is True)
        results.append({
            "case": "T3_consecutive_zero_autostop", "passed": ok,
            "detail": {"stop1": stop1, "stop2": stop2, "stop3_should_stop": stop3},
        })


def main():
    os.makedirs(OUT, exist_ok=True)
    for fn in (case_t1_alert_triggered, case_t2_normal_no_alert, case_t3_consecutive_zero):
        try:
            fn()
        except Exception as e:
            results.append({"case": fn.__name__, "passed": False,
                            "detail": {"error": repr(e),
                                       "tb": traceback.format_exc()[-400:]}})
    all_pass = all(r["passed"] for r in results)
    out = {"as_of": task_guard.now_ts(), "all_pass": all_pass, "results": results}
    with open(os.path.join(OUT, "selftest_result.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print("[selftest] all_pass=%s" % all_pass)
    for r in results:
        print("  %-32s %s" % (r["case"], "PASS" if r["passed"] else "FAIL"))
    sys.exit(0 if all_pass else 1)


if __name__ == "__main__":
    main()