# -*- coding: utf-8 -*-
"""SL-DE-155 A7 故障注入：S3b_minute_archive 失败 → S4/S5 仍执行 + critical 告警落盘。

只对临时 --config 副本注入故障（不改正式 config/daily_chain.yaml、不伪造告警）。
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
FI_CONFIG = Path("/tmp/slde155_fi_config.yaml")
FI_ALERTS = Path("/tmp/slde155_fi_alerts.jsonl")
FI_ALERTS.unlink(missing_ok=True)

# 1) 复制正式 config 到临时副本
shutil.copy(ROOT / "config" / "daily_chain.yaml", FI_CONFIG)
text = FI_CONFIG.read_text(encoding="utf-8")

# 2) 故障注入：S3b.cmd → 确定性非 0 退出（用 .venv/bin/python 保持解释器口径）
lines = text.splitlines()
out = []
in_s3b = False
for ln in lines:
    if 'id: "S3b_minute_archive"' in ln:
        in_s3b = True
    if in_s3b and ln.strip().startswith("cmd:"):
        out.append('    cmd: ".venv/bin/python -c \'import sys;sys.exit(7)\'"')
        in_s3b = False
        continue
    out.append(ln)
text = "\n".join(out)

# 3) notify.fallback_file → 临时告警文件
text = text.replace(
    "fallback_file:",  # 原行
    "fallback_file:",
)
# 精确替换 fallback_file 路径行
import re
text = re.sub(r'(fallback_file:\s*).*', r'\1' + f'"{FI_ALERTS}"', text, count=1)
FI_CONFIG.write_text(text, encoding="utf-8")
print("故障注入配置:", FI_CONFIG)

# 4) 隔离实跑
cmd = [
    str(ROOT / ".venv/bin/python"), "scripts/run_daily_chain.py", "run",
    "--config", str(FI_CONFIG),
    "--only-steps", "S3b_minute_archive,S4_health_report,S5_failure_alert",
]
r = subprocess.run(cmd, capture_output=True, text=True, cwd=str(ROOT), timeout=1800)
print("rc:", r.returncode)
print("STDOUT:")
print(r.stdout[-4000:])
print("STDERR:")
print(r.stderr[-2000:])

# 5) 断言：S3b failed 出现在日志；告警文件有 critical
ok_failed = "S3b_minute_archive" in r.stdout and ("failed" in r.stdout.lower())
alerts = []
if FI_ALERTS.exists():
    for line in FI_ALERTS.read_text(encoding="utf-8").splitlines():
        try:
            alerts.append(json.loads(line))
        except Exception:
            pass
ok_alert = any("critical" in str(a.get("level", "")).lower() and
               "S3b_minute_archive" in str(a.get("message", "")) for a in alerts)
print("== 断言 ==")
print("S3b failed 出现在输出:", ok_failed)
print("critical 告警含 S3b_minute_archive:", ok_alert)
print("告警条数:", len(alerts))
for a in alerts:
    print("  ", a.get("level"), "|", a.get("title"), "|", a.get("message", "")[:100])
sys.exit(0 if (ok_failed and ok_alert) else 1)
