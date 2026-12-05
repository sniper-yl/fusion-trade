#!/usr/bin/env python3
"""fundflow-daily ExecStopPost 告警通知（独立脚本，避免 systemd unit 内嵌套引号）。"""
import os, subprocess

exit_code = os.environ.get("EXIT_CODE", "?")
result = os.environ.get("SERVICE_RESULT", "?")
if exit_code != "0" and result == "exit-code":
    msg = f"fundflow service failed: exit_code={exit_code}, result={result}"
    subprocess.run(
        ["notify-send", "-a", "fusiontrader-monitor", "-u", "critical", "-t", "12000",
         "fundflow 告警", msg],
        capture_output=True,
    )
