#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DS-DE-161 R-1 退出兜底日志可复跑验证（不采样、不写业务库）。

验证三件事：
  1) write_exit_log 落盘 JSON 含退出码/时间/堆栈/PID/账号；
  2) 异常路径（BaseException）能带堆栈落 reason=exception；
  3) --loop 的信号 handler 已注册（SIGINT/SIGTERM，Windows 含 SIGBREAK）。
"""
import importlib.util
import json
import signal
import sys
from pathlib import Path

ROOT = Path(r"D:/文档/WorkBuddy/FusionTrader")
spec = importlib.util.spec_from_file_location("rt", ROOT / "scripts" / "rt_realtime_poll.py")
rt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rt)

results = {}

# 1) 正常路径落盘
r1 = rt.write_exit_log("normal", 0)
results["normal_logged"] = r1["logged"]
if r1["logged"]:
    d = json.loads(Path(r1["path"]).read_text(encoding="utf-8"))
    results["normal_fields"] = all(k in d for k in
        ("event", "reason", "exit_code", "exited_at", "pid", "user", "mode"))
    results["normal_reason"] = d["reason"]
    results["normal_code"] = d["exit_code"]
    Path(r1["path"]).unlink(missing_ok=True)  # 清理测试产生的 exit 日志，避免污染实证

# 2) 异常路径带堆栈
try:
    raise RuntimeError("DS-DE-161 退出兜底验证-模拟异常")
except RuntimeError as e:
    r2 = rt.write_exit_log("exception", 1, e)
    results["exception_logged"] = r2["logged"]
    if r2["logged"]:
        d2 = json.loads(Path(r2["path"]).read_text(encoding="utf-8"))
        results["exception_has_traceback"] = bool(d2.get("traceback")) and \
            "RuntimeError" in d2["traceback"]
        results["exception_type"] = d2.get("exception_type")
        Path(r2["path"]).unlink(missing_ok=True)

# 3) 信号 handler 注册能力（直接调用，记录已安装信号）
installed = rt._install_exit_signals()   # 返回信号编号字符串: SIGINT=2, SIGTERM=15, SIGBREAK=21
results["signals_installed"] = installed
results["sigterm_registered"] = ("15" in installed) or ("SIGTERM" in installed)

print(json.dumps(results, ensure_ascii=False, indent=2))
ok = all([results["normal_logged"], results["normal_fields"],
          results["normal_reason"] == "normal", results["normal_code"] == 0,
          results["exception_logged"], results["exception_has_traceback"],
          results["sigterm_registered"]])
print("VERIFY=", "PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
