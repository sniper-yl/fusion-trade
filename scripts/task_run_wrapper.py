#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""长任务调度包装层（DS-DE-044 · 任务 2 · 调度侧联动）。

职责：在计划任务启动抓取脚本**之前**，检查该任务上次运行是否「连续 2 次零产出」；
若连续 2 次零产出 -> 禁用计划任务（止损，沿用 DE-037 二次事故 PM 手动 Disable 的先例，
将其自动化）+ 写告警文件；否则放行（调用真实抓取脚本，透传退出码）。

**不改计划任务定义本身**（触发频率/参数/动作指向本包装层以外的真实脚本均不动）；
计划任务动作改为指向本包装层、由包装层再调真实脚本，属启动包装层增强。

用法（计划任务动作指向本脚本）：
  python scripts/task_run_wrapper.py --task DE037 \
      --progress data/de037/progress_seat.json --metric rows \
      --real scripts/de037_fetch_seats.py [--real-args ...]
  python scripts/task_run_wrapper.py --task FamilyB \
      --progress data/de024/progress_b.json --metric stats.rows \
      --real scripts/de024_family_b.py

退出码：0=正常放行且真实脚本成功；真实脚本退出码透传；
        42=连续零产出已自动停任务（本包装层不再启动真实脚本）。
"""
import argparse
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from task_guard import check_consecutive_zero  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", required=True, help="任务名（如 DE037 / FamilyB）")
    ap.add_argument("--progress", required=True, help="进度文件（相对 ROOT 或绝对）")
    ap.add_argument("--metric", required=True, help="产出指标（如 rows / stats.rows）")
    ap.add_argument("--real", required=True, help="真实抓取脚本路径")
    ap.add_argument("--real-args", nargs="*", default=[], help="传给真实脚本的额外参数")
    a = ap.parse_args()

    progress = a.progress if os.path.isabs(a.progress) else os.path.join(ROOT, a.progress)
    real = a.real if os.path.isabs(a.real) else os.path.join(ROOT, a.real)

    # 启动前检查：连续 2 次零产出 -> 自动停任务 + 告警，不再启动真实脚本
    should_stop = check_consecutive_zero(a.task, progress, a.metric)
    if should_stop:
        print("[wrapper:%s] 连续 2 次零产出 -> 已写告警，建议 Disable-ScheduledTask；"
              "本包装层不再启动真实脚本（退出码 42）" % a.task, flush=True)
        sys.exit(42)

    # 放行：启动真实抓取脚本，透传退出码
    cmd = [sys.executable, "-u", real] + a.real_args
    print("[wrapper:%s] 放行启动真实脚本：%s" % (a.task, " ".join(cmd)), flush=True)
    rc = subprocess.call(cmd)
    print("[wrapper:%s] 真实脚本退出码=%d" % (a.task, rc), flush=True)
    sys.exit(rc)


if __name__ == "__main__":
    main()
