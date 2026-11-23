#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-118 · Windows 计划任务注册配置生成（参考 slde089 先例，不照抄）

生成 PowerShell 注册命令 + 任务配置 JSON 留痕。实际 Register-ScheduledTask 由
本单在自检全绿后执行（PM-342 §四第4步授权）。
"""
import json
from datetime import datetime
from pathlib import Path

WORK = Path(r"D:\文档\WorkBuddy\FusionTrader\data\dsde118")
WORK.mkdir(parents=True, exist_ok=True)

PYEXE = r"C:\Users\Administrator\AppData\Local\Python\pythoncore-3.14-64\python.exe"
SCRIPT = r"D:\文档\WorkBuddy\FusionTrader\scripts\dsde118_disclosure_scheduler.py"
ROOT = r"D:\文档\WorkBuddy\FusionTrader"
TASK_NAME = "FusionTrader-DSDE118-DisclosureScheduler"

PS_COMMAND = f'''# DS-DE-118 财报公告日增量管道 · 周一/三/五 16:00 盘后（脚本内交易日校验）
$action = New-ScheduledTaskAction -Execute "{PYEXE}" `
  -Argument '-u "{SCRIPT}"' -WorkingDirectory "{ROOT}"
$trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday,Wednesday,Friday -At 4:00PM
$settings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew `
  -ExecutionTimeLimit (New-TimeSpan -Hours 2) -StartWhenAvailable
$principal = New-ScheduledTaskPrincipal -UserId "Administrator" -LogonType InteractiveToken -RunLevel Highest
Register-ScheduledTask -TaskName "{TASK_NAME}" -Action $action -Trigger $trigger `
  -Settings $settings -Principal $principal `
  -Description "DS-DE-118 DA-STR-21 财报公告日增量管道自动调度（stock_disclosure_schedule UPSERT，CNINFO>东财）"
'''


def main():
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    cfg = {
        "task_id": "DS-DE-118",
        "task_name": TASK_NAME,
        "schedule": "每周一/三/五 16:00（盘后）；脚本内交易日校验（周末硬跳过+trade_calendar节假日跳过）",
        "script": SCRIPT,
        "python": PYEXE,
        "working_dir": ROOT,
        "multiple_instances": "IgnoreNew（防双实例）",
        "execution_time_limit": "2 小时（全量 5222 只 CNINFO 逐只覆盖约 31min，限额内）",
        "start_when_available": True,
        "rollback": f"Unregister-ScheduledTask -TaskName '{TASK_NAME}' -Confirm:$false",
        "status": "配置已生成",
        "generated_at": datetime.now().isoformat(timespec="seconds"),
    }
    cfg_path = WORK / f"schedule_config_{ts}.json"
    cfg_path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    ps_path = WORK / f"register_task_{ts}.ps1"
    ps_path.write_text(PS_COMMAND, encoding="utf-8")
    print("=== DS-DE-118 调度配置已生成 ===")
    print(f"  配置: {cfg_path}")
    print(f"  PowerShell 注册脚本: {ps_path}")
    print(PS_COMMAND)


if __name__ == "__main__":
    main()
