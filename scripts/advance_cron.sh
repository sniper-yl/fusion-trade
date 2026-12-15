#!/bin/bash
# DS-DEV-330 · advance_cron.sh —— 自流转适配层 M3 定时唤醒（P1-3）
#
# 职责：作为 wakeup.py 的 cron 包装器，被 crontab 每 repeat_sec 秒调用一次，
#       以 --once 单次模式运行 wakeup.py，扫描 hold/*.md 并投递指针消息。
#
# 设计依据：wakeup.py 采用 --once 单次模式（不自带 while 循环），需外部 cron 驱动。
#           本脚本只做参数组装和环境准备，实际调度由 crontab 完成。
#
# 使用方式：
#   1. 安装 crontab：
#      crontab -e
#      */15 * * * * /home/super/workbuddy/fusion-trade/scripts/advance_cron.sh >> /tmp/advance_cron.log 2>&1
#
#   2. 或手动测试：
#      /home/super/workbuddy/fusion-trade/scripts/advance_cron.sh
#
# 环境变量（均可选）：
#   WAKEUP_CONFIG      agents.yaml 路径（默认仓库内 config/agents.yaml）
#   WAKEUP_RUNTIME     state 目录路径（默认仓库内 state/）
#   WAKEUP_PYTHON      Python 解释器（默认 python3）
#   WAKEUP_SCRIPT      wakeup.py 路径（默认仓库内 orchestrator/v1/wakeup.py）

set -euo pipefail

CONFIG_PATH="${WAKEUP_CONFIG:-/home/super/workbuddy/fusion-trade/orchestrator/v1/config/agents.yaml}"
RUNTIME_PATH="${WAKEUP_RUNTIME:-/home/super/workbuddy/fusion-trade/orchestrator/v1/state}"
PYTHON="${WAKEUP_PYTHON:-python3}"
WAKEUP_SCRIPT="${WAKEUP_SCRIPT:-/home/super/workbuddy/fusion-trade/orchestrator/v1/wakeup.py}"

# 前置检查
if [[ ! -f "$CONFIG_PATH" ]]; then
    echo "advance_cron: CONFIG not found: $CONFIG_PATH" >&2
    exit 1
fi
if [[ ! -f "$WAKEUP_SCRIPT" ]]; then
    echo "advance_cron: wakeup.py not found: $WAKEUP_SCRIPT" >&2
    exit 1
fi

# 调用 wakeup.py --once（单次模式）
# --once: 只跑一轮即退出（显式声明，cron 调用方明确单次语义）
# --config: agents.yaml 路径（提供角色→适配器链配置）
# --runtime: state 目录路径（提供 hold/、wakeup.jsonl 等运行时路径）
exec "$PYTHON" "$WAKEUP_SCRIPT" --once --config "$CONFIG_PATH" --runtime "$RUNTIME_PATH"