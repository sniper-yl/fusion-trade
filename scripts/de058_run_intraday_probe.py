#!/usr/bin/env python3
"""DS-DE-058 · 任务 2：盘中实跑 probe_realtime_source.py
须在交易日盘中窗口执行（09:30~11:30 / 13:00~15:00），非盘中不得假跑。
"""
import subprocess, sys, os

env = dict(os.environ)
result = subprocess.run(
    [sys.executable, os.path.join(os.path.dirname(__file__), "probe_realtime_source.py")],
    capture_output=True, text=True, timeout=120,
    cwd=os.path.dirname(os.path.dirname(__file__)),
)
print("STDOUT:", result.stdout[-3000:] if result.stdout else "(empty)")
print("STDERR:", result.stderr[-500:] if result.stderr else "(empty)")
print("RETURN:", result.returncode)
