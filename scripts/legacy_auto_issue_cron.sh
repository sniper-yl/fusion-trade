#!/bin/bash
# 遗留单自动建单 · 调度包装（DS-DEV-746 机制的调度接入）
#
# 职责：每日扫描 orchestrator/v1/state/legacy/*.md，合格登记自动在
# 待办盘 inbox/ 生成恰好 1 张票（机制本体 scripts/legacy_auto_issue.py，
# 幂等键 _state/legacy_issued.jsonl，缺字段不建票只报警落盘）。
#
# 调度（crontab，每日 08:40，独立于 queue_monitor / advance 主流程）：
#   40 8 * * * /home/super/workbuddy/fusion-trade/scripts/legacy_auto_issue_cron.sh
# 选每日而非每轮：遗留单是延期事项；缺字段报警每跑一次追加一条，
# 每轮（分钟级）接入会刷爆 legacy_alerts.jsonl 与日志。急件手动跑本脚本即可。
#
# 失败隔离：本脚本恒 exit 0，失败只把 rc 写进日志，绝不阻断
# queue_monitor / advance 等主流程（与 advance_cron.sh 同语义）。
# 防并发：flock 非阻塞，上一跳未结束则本跳跳过并留痕。
#
# 环境变量（均可选，测试/沙箱用）：
#   LEGACY_AUTO_ISSUE_REPO    仓库根（默认生产路径）
#   LEGACY_AUTO_ISSUE_PYTHON  Python 解释器（默认仓库 .venv）
#   LEGACY_AUTO_ISSUE_LOG     日志路径（默认 state/legacy_auto_issue.log）
#   LEGACY_AUTO_ISSUE_LOCK    锁文件路径（默认 /tmp/...）
# 额外参数原样透传给 legacy_auto_issue.py（如 --legacy-dir/--queue-root/--alerts-file）。

set -uo pipefail

REPO_ROOT="${LEGACY_AUTO_ISSUE_REPO:-/home/super/workbuddy/fusion-trade}"
PYTHON="${LEGACY_AUTO_ISSUE_PYTHON:-$REPO_ROOT/.venv/bin/python}"
LOG_FILE="${LEGACY_AUTO_ISSUE_LOG:-$REPO_ROOT/orchestrator/v1/state/legacy_auto_issue.log}"
LOCK_FILE="${LEGACY_AUTO_ISSUE_LOCK:-/tmp/fusion-trade-legacy-auto-issue.lock}"
TIMEOUT_S="${LEGACY_AUTO_ISSUE_TIMEOUT:-120}"

mkdir -p "$(dirname "$LOG_FILE")" 2>/dev/null || true

ts() { date "+%F %T"; }

exec 9>"$LOCK_FILE" || { echo "[$(ts)] legacy_auto_issue: cannot open lock file: $LOCK_FILE" >> "$LOG_FILE" 2>/dev/null; exit 0; }
if ! flock -n 9; then
  echo "[$(ts)] legacy_auto_issue: 上一跳仍在跑（lock busy），本跳跳过" >> "$LOG_FILE"
  exit 0
fi

# 日志轮转：超 1MB 截存一代（与 advance_cron.sh 一致）
if [ -f "$LOG_FILE" ] && [ "$(stat -c%s "$LOG_FILE" 2>/dev/null || echo 0)" -gt 1048576 ]; then
  mv "$LOG_FILE" "$LOG_FILE.1" 2>/dev/null || true
fi

echo "===== $(ts) legacy_auto_issue begin =====" >> "$LOG_FILE"
cd "$REPO_ROOT" && timeout "$TIMEOUT_S" "$PYTHON" scripts/legacy_auto_issue.py --once "$@" >> "$LOG_FILE" 2>&1
rc=$?
echo "===== $(ts) legacy_auto_issue end rc=$rc =====" >> "$LOG_FILE"

# 失败不阻断：rc 已留痕日志，恒 exit 0（cron 不发噪音、主流程不受影响）
exit 0
