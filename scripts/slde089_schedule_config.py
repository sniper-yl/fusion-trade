#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""SL-DE-090 · 增量管道调度配置（周一/三/五盘后）

本脚本提供两种落地方式：
A) 生成 Windows 计划任务注册命令（推荐，脱离会话）
B) 打印 crontab 等价配置（备用）

不自动注册——注册需用户/守门人拍板，本脚本只生成配置与命令。
"""
import json
import sys
from datetime import datetime
from pathlib import Path

WORK = Path(r"D:\文档\WorkBuddy\FusionTrader\data\slde089")
WORK.mkdir(parents=True, exist_ok=True)

PYEXE = r"C:\Users\Administrator\AppData\Local\Python\pythoncore-3.14-64\python.exe"
SCRIPT = r"D:\文档\WorkBuddy\FusionTrader\scripts\slde089_fetch_incremental.py"
ROOT = r"D:\文档\WorkBuddy\FusionTrader"
TASK_NAME = "FusionTrader-SLDE090-DisclosureIncremental"

PS_COMMAND = f'''# SL-DE-090 财报公告日增量管道 · 周一/三/五 16:00 盘后
$action = New-ScheduledTaskAction -Execute "{PYEXE}" `
  -Argument '-u "{SCRIPT}"' -WorkingDirectory "{ROOT}"
$trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday,Wednesday,Friday -At 4:00PM
$settings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew `
  -ExecutionTimeLimit (New-TimeSpan -Hours 2) -StartWhenAvailable
$principal = New-ScheduledTaskPrincipal -UserId "Administrator" -LogonType InteractiveToken -RunLevel Highest
Register-ScheduledTask -TaskName "{TASK_NAME}" -Action $action -Trigger $trigger `
  -Settings $settings -Principal $principal `
  -Description "SL-DE-090 财报公告日增量更新管道（stock_disclosure_schedule UPSERT）"
'''

CRON_EQUIV = '''# Linux/macOS crontab 等价配置（若迁移环境）
# 周一/三/五 16:00 盘后
0 16 * * 1,3,5  cd /path/to/FusionTrader && python scripts/slde089_fetch_incremental.py >> data/slde089/cron.log 2>&1
'''


def main():
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    cfg = {
        "task_id": "SL-DE-090",
        "task_name": TASK_NAME,
        "schedule": "每周一/三/五 16:00（盘后）",
        "script": SCRIPT,
        "python": PYEXE,
        "working_dir": ROOT,
        "multiple_instances": "IgnoreNew（防双实例）",
        "execution_time_limit": "2 小时",
        "status": "配置已生成，未自动注册（需用户/守门人拍板后执行）",
        "generated_at": datetime.now().isoformat(timespec="seconds"),
    }
    cfg_path = WORK / f"schedule_config_{ts}.json"
    cfg_path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")

    ps_path = WORK / f"register_task_{ts}.ps1"
    ps_path.write_text(PS_COMMAND, encoding="utf-8")

    cron_path = WORK / "crontab_equivalent.txt"
    cron_path.write_text(CRON_EQUIV, encoding="utf-8")

    print("=== SL-DE-090 调度配置已生成 ===")
    print(f"  配置: {cfg_path}")
    print(f"  PowerShell 注册脚本: {ps_path}")
    print(f"  crontab 等价: {cron_path}")
    print("\n--- PowerShell 注册命令（需管理员执行）---")
    print(PS_COMMAND)
    print("注：本脚本不自动注册计划任务，注册须用户/守门人拍板。")


if __name__ == "__main__":
    main()