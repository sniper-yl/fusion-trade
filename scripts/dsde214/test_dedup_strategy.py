#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-214 · 告警去重策略反例自测（离线可跑，测真实实现）

直接 import scripts/monitor_tasks.py 的 AlertDedup（生产代码本体，非复制品），
时钟通过 now_fn 注入、状态目录注入 /tmp 沙箱，不 mock datetime 模块。

反例门槛（派单 §四-B）：
  R1: 同一 CRITICAL 持续 3 小时 → 不得永久静默，须按心跳（1h）告警
  R2: WARNING 后 20 分钟内升级 CRITICAL → CRITICAL 立即放行（不被吞）
  R3: 恢复后 10 分钟内复发 → 复发被识别为独立事件（不静默）
附加: WARNING 30 分钟窗口去重语义保持（不退化）
返工补充（DS-QA-128 打回缺陷 1/2 + O-3）：
  R4: 快速摆动 WARNING@0 → CRITICAL@5 → WARNING@10 → CRITICAL@15 → 第二次升级不得被吞
  R5: WARNING@0 → 恢复@5 → WARNING@10 复发 → 复发不得被 30min 窗口吞
  R6: 状态文件损坏 → fail-open 放行（补覆盖缺口 O-3）

运行：python3 scripts/dsde214/test_dedup_strategy.py
"""
from __future__ import annotations

import shutil
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

# psutil 是 monitor_tasks.py 的导入依赖，本环境未必安装（去重逻辑不依赖它）→ stub 掉。
import types
if 'psutil' not in sys.modules:
    _psutil_stub = types.ModuleType('psutil')
    _psutil_stub.process_iter = lambda *a, **k: iter([])
    _psutil_stub.NoSuchProcess = type('NoSuchProcess', (Exception,), {})
    _psutil_stub.AccessDenied = type('AccessDenied', (Exception,), {})
    sys.modules['psutil'] = _psutil_stub

from scripts.monitor_tasks import AlertDedup, CheckResult  # noqa: E402  ← 真实生产实现


class StaticClock:
    """可控时钟：AlertDedup 的 now_fn 注入点，不污染 datetime 模块。"""

    def __init__(self, t: datetime):
        self.t = t

    def __call__(self) -> datetime:
        return self.t


class StaticConfig:
    """静态配置（模拟 ConfigWatcher.get()）。"""

    def __init__(self, dedup: dict):
        self._dedup = dedup

    def get(self) -> dict:
        return {'global': {'alert_dedup': dict(self._dedup)}}


def make_engine(state_dir: Path, clock: StaticClock) -> AlertDedup:
    cfg = StaticConfig({
        'warning_minutes': 30,
        'critical_heartbeat_hours': 1,
        'resolve_notify': True,
        'state_dir': str(state_dir),
    })
    return AlertDedup(cfg, state_dir=state_dir, now_fn=clock)


def make_result(level: str, metric: str, passed: bool,
                task: str = 'test_task') -> CheckResult:
    return CheckResult(
        task_name=task, check_type='TestChecker',
        timestamp=datetime.now().isoformat(timespec='seconds'),
        level=level, message=f'{level} event',
        details={'metric': metric}, passed=passed,
    )


def test_r1_critical_persistent_3h(state_dir: Path) -> bool:
    """R1: 同一 CRITICAL 持续 3 小时 → t=0/1h/2h/3h 全部放行（心跳 1h）。"""
    print("\n== R1: CRITICAL 持续 3 小时（心跳 1h）==")
    clock = StaticClock(datetime(2026, 11, 27, 10, 0, 0))
    engine = make_engine(state_dir, clock)
    metric = 'l2:dsde116_stale'

    alerts = []
    for i in range(4):
        clock.t = datetime(2026, 11, 27, 10, 0, 0) + timedelta(hours=i)
        r = make_result('critical', metric, passed=False)
        allowed = engine.should_alert(r)
        alerts.append(allowed)
        print(f"  t={clock.t:%H:%M} critical#{i+1} -> "
              f"{'ALERT' if allowed else 'SUPPRESS'} (heartbeat_count={r.details.get('heartbeat_count')})")

    # 30 分钟处补一次抑制（心跳间隔内），证明不是"每次都放行"而是按心跳
    clock.t = datetime(2026, 11, 27, 10, 30, 0)
    r_mid = make_result('critical', metric, passed=False)
    mid = engine.should_alert(r_mid)
    print(f"  t=10:30 critical@30min(间隔内) -> {'ALERT' if mid else 'SUPPRESS'}"
          f"（应 SUPPRESS，证明有心跳节流而非无脑放行）")

    expected = [True, True, True, True]
    ok = alerts == expected and mid is False
    print(f"  => {'PASS' if ok else 'FAIL'}  (got={alerts}+mid={mid}, exp={expected}+False)")
    return ok


def test_r2_warning_then_critical(state_dir: Path) -> bool:
    """R2: WARNING 后 20 分钟升级 CRITICAL → CRITICAL 立即放行（不被 WARNING 窗口吞）。"""
    print("\n== R2: WARNING→CRITICAL 升级（20min 内）==")
    clock = StaticClock(datetime(2026, 11, 27, 10, 0, 0))
    engine = make_engine(state_dir, clock)
    metric = 'l2:dsde116_coverage'

    clock.t = datetime(2026, 11, 27, 10, 0, 0)
    r1 = make_result('warning', metric, passed=False)
    a1 = engine.should_alert(r1)
    print(f"  t=10:00 WARNING   -> {'ALERT' if a1 else 'SUPPRESS'}")

    clock.t = datetime(2026, 11, 27, 10, 20, 0)   # WARNING 去重窗口(30min)内
    r2 = make_result('critical', metric, passed=False)
    a2 = engine.should_alert(r2)
    print(f"  t=10:20 CRITICAL  -> {'ALERT' if a2 else 'SUPPRESS'} "
          f"(heartbeat_count={r2.details.get('heartbeat_count')})")

    actual, expected = [a1, a2], [True, True]
    ok = actual == expected
    print(f"  => {'PASS' if ok else 'FAIL'}  (got={actual}, exp={expected})")
    return ok


def test_r3_resolve_then_recur(state_dir: Path) -> bool:
    """R3: 恢复后 10 分钟内复发 → resolved 推送 + 复发独立放行（不静默）。"""
    print("\n== R3: 恢复后 10 分钟复发 ==")
    clock = StaticClock(datetime(2026, 11, 27, 10, 0, 0))
    engine = make_engine(state_dir, clock)
    metric = 'l2:rt_poll_coverage'

    clock.t = datetime(2026, 11, 27, 10, 0, 0)
    r1 = make_result('critical', metric, passed=False)
    a1 = engine.should_alert(r1)
    print(f"  t=10:00 CRITICAL#1 -> {'ALERT' if a1 else 'SUPPRESS'}")

    clock.t = datetime(2026, 11, 27, 10, 5, 0)
    r2 = make_result('info', metric, passed=True)
    a2 = engine.should_alert(r2)
    print(f"  t=10:05 RESOLVED    -> {'ALERT(resolved)' if a2 else 'SUPPRESS'} "
          f"(resolved={r2.details.get('resolved')}, prev={r2.details.get('previous_level')})")

    clock.t = datetime(2026, 11, 27, 10, 15, 0)   # 恢复后 10min 复发
    r3 = make_result('critical', metric, passed=False)
    a3 = engine.should_alert(r3)
    print(f"  t=10:15 CRITICAL#2  -> {'ALERT' if a3 else 'SUPPRESS'} "
          f"(heartbeat_count={r3.details.get('heartbeat_count')})")

    actual, expected = [a1, a2, a3], [True, True, True]
    ok = actual == expected and r2.details.get('resolved') is True
    print(f"  => {'PASS' if ok else 'FAIL'}  (got={actual}, exp={expected})")
    return ok


def test_extra_warning_window(state_dir: Path) -> bool:
    """附加: WARNING 30 分钟去重语义保持（20min 吞、35min 放）。"""
    print("\n== 附加: WARNING 30min 窗口去重（回归）==")
    clock = StaticClock(datetime(2026, 11, 27, 10, 0, 0))
    engine = make_engine(state_dir, clock)
    metric = 'disk:/data'

    steps = [(0, 'WARNING#1'), (20, 'WARNING#2'), (35, 'WARNING#3')]
    alerts = []
    for minutes, tag in steps:
        clock.t = datetime(2026, 11, 27, 10, 0, 0) + timedelta(minutes=minutes)
        r = make_result('warning', metric, passed=False)
        allowed = engine.should_alert(r)
        alerts.append(allowed)
        print(f"  t=+{minutes:>2}min {tag} -> {'ALERT' if allowed else 'SUPPRESS'}")

    expected = [True, False, True]
    ok = alerts == expected
    print(f"  => {'PASS' if ok else 'FAIL'}  (got={alerts}, exp={expected})")
    return ok


def test_r4_fast_oscillation(state_dir: Path) -> bool:
    """R4（返工）: WARNING@0 → CRITICAL@5 → WARNING@10 → CRITICAL@15。

    第二次升到 CRITICAL 必须放行：+10 被窗口抑制的 WARNING 仍要写入 last_level，
    否则 +15 会误按"持续 CRITICAL 心跳"抑制（DS-QA-128 缺陷 1）。
    """
    print("\n== R4: 快速摆动（第二次升 CRITICAL 不得被吞）==")
    clock = StaticClock(datetime(2026, 11, 27, 10, 0, 0))
    engine = make_engine(state_dir, clock)
    metric = 'qa128:oscillation'
    seq = [(0, 'warning'), (5, 'critical'), (10, 'warning'), (15, 'critical')]

    got = []
    for m, lv in seq:
        clock.t = datetime(2026, 11, 27, 10, 0, 0) + timedelta(minutes=m)
        r = make_result(lv, metric, passed=False)
        allowed = engine.should_alert(r)
        got.append(allowed)
        print(f"  t=+{m:>2}min {lv:<8} -> {'ALERT' if allowed else 'SUPPRESS'}")

    expected = [True, True, False, True]
    ok = got == expected
    print(f"  => {'PASS' if ok else 'FAIL'}  (got={got}, exp={expected})")
    return ok


def test_r5_warning_resolve_recur(state_dir: Path) -> bool:
    """R5（返工）: WARNING@0 → 恢复@5 → WARNING@10 复发。

    恢复不得把恢复时刻当作下一次 WARNING 的去重锚点，否则 10min 复发被吞
    （DS-QA-128 缺陷 2）。
    """
    print("\n== R5: WARNING 恢复后 10min 复发（不得被吞）==")
    clock = StaticClock(datetime(2026, 11, 27, 10, 0, 0))
    engine = make_engine(state_dir, clock)
    metric = 'qa128:warning_recur'

    clock.t = datetime(2026, 11, 27, 10, 0, 0)
    r1 = make_result('warning', metric, passed=False)
    a1 = engine.should_alert(r1)
    print(f"  t=10:00 WARNING#1 -> {'ALERT' if a1 else 'SUPPRESS'}")

    clock.t = datetime(2026, 11, 27, 10, 5, 0)
    r2 = make_result('info', metric, passed=True)
    a2 = engine.should_alert(r2)
    print(f"  t=10:05 RESOLVED   -> {'ALERT(resolved)' if a2 else 'SUPPRESS'} "
          f"(resolved={r2.details.get('resolved')}, prev={r2.details.get('previous_level')})")

    clock.t = datetime(2026, 11, 27, 10, 10, 0)
    r3 = make_result('warning', metric, passed=False)
    a3 = engine.should_alert(r3)
    print(f"  t=10:10 WARNING#2  -> {'ALERT' if a3 else 'SUPPRESS'}")

    actual, expected = [a1, a2, a3], [True, True, True]
    ok = actual == expected and r2.details.get('resolved') is True
    print(f"  => {'PASS' if ok else 'FAIL'}  (got={actual}, exp={expected})")
    return ok


def test_r6_state_corruption_fail_open(state_dir: Path) -> bool:
    """R6（返工/补 O-3）: 状态文件损坏 → 按无状态处理并放行（宁可多报）。"""
    print("\n== R6: 状态文件损坏 → fail-open 放行 ==")
    clock = StaticClock(datetime(2026, 11, 27, 10, 0, 0))
    engine = make_engine(state_dir, clock)
    metric = 'qa128:corrupt'
    r1 = make_result('critical', metric, passed=False)
    a1 = engine.should_alert(r1)
    print(f"  t=10:00 CRITICAL#1 -> {'ALERT' if a1 else 'SUPPRESS'}（先造状态）")

    files = list(state_dir.glob('alert_state_*.json'))
    files[0].write_text('{"last_level": "critical", "last_alert_ti', encoding='utf-8')
    print(f"  已截断状态文件: {files[0].name}")

    clock.t = datetime(2026, 11, 27, 10, 1, 0)
    r2 = make_result('critical', metric, passed=False)
    a2 = engine.should_alert(r2)
    print(f"  t=10:01 CRITICAL#2 -> {'ALERT' if a2 else 'SUPPRESS'}（期望 ALERT）")

    ok = bool(a1) and bool(a2)
    print(f"  => {'PASS' if ok else 'FAIL'}  (got={[a1, a2]}, exp=[True, True])")
    return ok


def main() -> int:
    print("=" * 64)
    print("DS-DE-214 告警去重策略 · 反例自测（离线，import 真实 AlertDedup）")
    print("=" * 64)
    base = Path(tempfile.mkdtemp(prefix='dsde214_dedup_'))
    results = []
    try:
        for i, fn in enumerate((test_r1_critical_persistent_3h,
                                test_r2_warning_then_critical,
                                test_r3_resolve_then_recur,
                                test_extra_warning_window,
                                test_r4_fast_oscillation,
                                test_r5_warning_resolve_recur,
                                test_r6_state_corruption_fail_open), 1):
            # 每例独立沙箱状态目录，避免串扰
            case_dir = base / f"case{i}"
            case_dir.mkdir(parents=True, exist_ok=True)
            results.append((fn.__name__, fn(case_dir)))
    finally:
        shutil.rmtree(base, ignore_errors=True)

    print("\n" + "=" * 64)
    all_pass = True
    for name, ok in results:
        if not ok:
            all_pass = False
        print(f"  {name}: {'PASS' if ok else 'FAIL'}")
    print(f"\n总计: {'全绿 PASS' if all_pass else '有红 FAIL'}")
    return 0 if all_pass else 1


if __name__ == '__main__':
    sys.exit(main())
