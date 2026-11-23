#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""长任务产出守卫（DS-DE-044 · P1-5 旁路机制，非重写抓取主流程）。

解决的事故共性：长任务失败/零产出被当成正常，靠人工检查才发现（DE-037 崩溃循环、
假 no_data 等四次事故均无自报）。本模块提供三件旁路增强，对抓取主流程零侵入：

1. 期望下限写入：启动时把本次运行期望产出下限记入进度文件 expected_min_* 字段；
2. 结束断言：进程退出（正常 or 崩溃，经 atexit 兜底）时断言 实际产出 >= 期望下限，
   不满足 -> 非零退出 + 写告警文件；
3. 告警文件：data/_alerts/<task>_<ts>.alert.json，含任务名/PID/起止/期望/实际/原因六要素，
   供 PM 例行检查与监督者 grep 机械判定，不依赖人工读日志。

用法（在长任务脚本 main() 最前 + 进度落盘处各加一行，崩溃路径由 atexit 兜底）：
    from task_guard import guard_start, guard_snapshot
    guard_start("DE037", progress_json="data/de037/progress_seat.json",
                metric="rows", expected_min=<本次窗口下限>)
    ...主流程循环里定期：
    guard_snapshot("DE037", progress_json=..., metric="rows")   # 刷新实际产出缓存
    # 进程退出时 atexit 自动断言；也可显式 guard_finish("DE037", ok=True/False, reason=...)

连续 2 次零产出自动停任务：见 check_consecutive_zero()（由调度包装层在启动前调用）。
"""
import atexit
import datetime
import json
import os
import sys
import traceback

CST = datetime.timezone(datetime.timedelta(hours=8))
now_ts = lambda: datetime.datetime.now(CST).isoformat(timespec="seconds")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ALERT_DIR = os.path.join(ROOT, "data", "_alerts")

# 运行期注册表：task -> state dict
_REGISTRY = {}
_EXITING = False


def _read_metric(progress_json, metric):
    """从进度文件读实际产出指标。返回 (value, ok)。文件缺失/字段缺失 -> (None, False)。"""
    try:
        with open(progress_json, encoding="utf-8") as f:
            prog = json.load(f)
    except Exception:
        return None, False
    # 支持 "a.b" 点路径（如 stats.rows）
    cur = prog
    for part in metric.split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            return None, False
    return cur, True


def _write_expected_min(task, progress_json, metric, expected_min):
    """把期望下限写进进度文件 expected_min_* 字段（不覆盖其他字段）。"""
    try:
        prog = {}
        if os.path.exists(progress_json):
            with open(progress_json, encoding="utf-8") as f:
                prog = json.load(f)
        prog["expected_min_metric"] = metric
        prog["expected_min_value"] = expected_min
        prog["expected_min_set_at"] = now_ts()
        tmp = progress_json + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(prog, f, ensure_ascii=False)
        os.replace(tmp, progress_json)
        return True
    except Exception:
        return False


def _write_alert(task, reason, expected, actual, extra=None):
    """写告警文件（六要素），返回告警路径。"""
    os.makedirs(ALERT_DIR, exist_ok=True)
    ts = datetime.datetime.now(CST).strftime("%Y%m%d_%H%M%S")
    path = os.path.join(ALERT_DIR, "%s_%s.alert.json" % (task, ts))
    alert = {
        "task": task,
        "pid": os.getpid(),
        "start_time": _REGISTRY.get(task, {}).get("start"),
        "end_time": now_ts(),
        "metric": _REGISTRY.get(task, {}).get("metric"),
        "expected_min": expected,
        "actual": actual,
        "reason": reason,
        "extra": extra or {},
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(alert, f, ensure_ascii=False, indent=2)
    return path


def guard_start(task, progress_json, metric, expected_min):
    """启动守卫：记录期望下限 + 注册 atexit 兜底断言。"""
    abs_progress = progress_json if os.path.isabs(progress_json) \
        else os.path.join(ROOT, progress_json)
    _REGISTRY[task] = {
        "start": now_ts(), "progress_json": abs_progress, "metric": metric,
        "expected_min": expected_min, "last_actual": None,
    }
    _write_expected_min(task, abs_progress, metric, expected_min)
    atexit.register(_atexit_assert, task)
    print("[guard:%s] start expected_min(%s)>=%s progress=%s"
          % (task, metric, expected_min, abs_progress), flush=True)


def guard_snapshot(task, progress_json=None, metric=None):
    """刷新实际产出缓存（主流程循环里定期调，供退出断言用最新值）。"""
    st = _REGISTRY.get(task)
    if not st:
        return None
    pj = progress_json or st["progress_json"]
    mt = metric or st["metric"]
    val, ok = _read_metric(pj, mt)
    if ok:
        st["last_actual"] = val
    return val


def guard_finish(task, ok=True, reason="normal"):
    """显式结束守卫：执行断言（正常结束路径调用；崩溃路径由 atexit 兜底）。"""
    global _EXITING
    st = _REGISTRY.get(task)
    if not st:
        return True
    _EXITING = True  # 让 atexit 不重复告警
    return _assert_and_alert(task, ok=ok, reason=reason)


def _assert_and_alert(task, ok, reason):
    st = _REGISTRY[task]
    if st.get("asserted"):
        return True  # 已断言过（防重复，per-task 标志）
    st["asserted"] = True
    expected = st["expected_min"]
    actual, read_ok = _read_metric(st["progress_json"], st["metric"])
    if not read_ok:
        actual = st.get("last_actual")
    passed = ok is not False and actual is not None and actual >= expected
    if passed:
        print("[guard:%s] PASS actual(%s)=%s >= expected_min=%s"
              % (task, st["metric"], actual, expected), flush=True)
        return True
    path = _write_alert(task, reason=reason or "assert_failed",
                        expected=expected, actual=actual,
                        extra={"metric": st["metric"], "progress": st["progress_json"]})
    print("[guard:%s] FAIL actual(%s)=%s < expected_min=%s reason=%s alert=%s"
          % (task, st["metric"], actual, expected, reason, path), flush=True)
    return False


def _atexit_assert(task):
    """atexit 兜底：崩溃/未显式 finish 的退出路径也执行断言。

    正常结束/已显式断言（st['asserted']=True）-> 直接返回不重复。
    崩溃路径在此断言失败 -> os._exit(3) 真正置非零退出码（sys.exit 在 atexit 内无效）。
    """
    global _EXITING
    st = _REGISTRY.get(task)
    if _EXITING or not st or st.get("asserted"):
        return
    _EXITING = True
    # 刷新一次实际产出再断言
    guard_snapshot(task)
    passed = _assert_and_alert(task, ok=True, reason="atexit_assert")
    if not passed:
        # atexit 内 sys.exit 无效，用 os._exit 真正置非零退出码
        os._exit(3)


def check_consecutive_zero(task, progress_json, metric, alert_on_stop=True):
    """调度包装层启动前调用：检查是否连续 2 次零产出，是则停任务 + 告警。

    依据进度文件的 consecutive_zero_runs 计数（由本函数维护）。返回 True=应停止。
    """
    prog = {}
    if os.path.exists(progress_json):
        with open(progress_json, encoding="utf-8") as f:
            prog = json.load(f)
    prev_actual = prog.get("_guard_last_actual")
    prev_count = prog.get("consecutive_zero_runs", 0)
    cur_actual, _ = _read_metric(progress_json, metric)
    is_zero = (cur_actual is not None and prev_actual is not None
               and cur_actual == prev_actual)
    new_count = prev_count + 1 if is_zero else 0
    prog["consecutive_zero_runs"] = new_count
    prog["_guard_last_actual"] = cur_actual
    try:
        with open(progress_json, "w", encoding="utf-8") as f:
            json.dump(prog, f, ensure_ascii=False)
    except Exception:
        pass
    if new_count >= 2:
        reason = ("consecutive_zero_runs=%d (actual %s -> %s, metric=%s)"
                  % (new_count, prev_actual, cur_actual, metric))
        if alert_on_stop:
            _REGISTRY[task] = {"start": now_ts(), "progress_json": progress_json,
                               "metric": metric, "expected_min": prev_actual}
            _write_alert(task, reason="auto_stop_" + reason,
                         expected=">0 increment", actual=0,
                         extra={"action": "Disable-ScheduledTask recommended"})
        print("[guard:%s] AUTO-STOP %s" % (task, reason), flush=True)
        return True
    return False


def panic_hook(task):
    """可选：注册 sys.excepthook，崩溃路径先写告警再退出。与 atexit 二选一或叠加。"""
    prev = sys.excepthook

    def _hook(tp, val, tb):
        st = _REGISTRY.get(task)
        if st:
            guard_snapshot(task)
            _assert_and_alert(task, ok=False,
                              reason="crash:" + "".join(
                                  traceback.format_exception_only(tp, val)).strip()[:200])
        if prev:
            prev(tp, val, tb)
    sys.excepthook = _hook