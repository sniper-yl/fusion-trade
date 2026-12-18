#!/bin/bash
# DS-DEV-330 · advance_cron.sh —— 自流转适配层 M3 定时唤醒（P1-3）
#
# 职责（PM-1388 切换执行后按 A 方案修正，2026-12-15）：
#   作为 crontab 每 repeat_sec 秒调用一次的唯一入口，串联两件事：
#     1) advance —— 推进骨架状态机（状态与索引自动对齐），产出 hold 卡片；
#     2) wakeup —— 扫 state/hold/*.md，按角色投递指针消息到对方会话。
#
# ⚠ 2026-12-15 修正（PM 自查，PM-1388 切换缺陷）：
#   PM-1388 把 crontab 第 4 行从旧脚本 ~/.orca/wb-sign-notify/advance_cron.sh
#   改指本脚本时，本脚本当时**只跑 wakeup、不跑 advance**；而旧脚本是
#   advance + 轮转 + last_rc 探活三合一。切换结果 = **advance 推进器被一并关停**
#   （实测 advance_cron.log 停在 2026-12-15 15:15:25，此后无 "advance begin"）。
#   后果：hold 卡片永不新增 → wakeup 无卡片可扫 → 开发/测试侧收不到任何唤醒。
#   本次补回 advance 调用，并保留轮转与 last_rc 探活语义与旧脚本一致。
#
# 设计依据：wakeup.py 采用 --once 单次模式（不自带 while 循环），需外部 cron 驱动。
#           本脚本只做参数组装和环境准备，实际调度由 crontab 完成。
#
# 使用方式：
#   1. 安装 crontab：
#      crontab -e
#      */15 * * * * /home/super/workbuddy/fusion-trade/scripts/advance_cron.sh
#
#   2. 或手动测试：
#      /home/super/workbuddy/fusion-trade/scripts/advance_cron.sh
#
# 环境变量（均可选）：
#   WAKEUP_CONFIG      agents.yaml 路径（默认仓库内 config/agents.yaml）
#   WAKEUP_RUNTIME     运行时注册表文件路径（默认仓库内 state/agents_runtime.json）
#                      ⚠ 此处是**文件**路径，不是 state/ 目录；传目录会让加载器读注册表
#                      失败（Is a directory），回落 yaml 后真适配器 session 全丢。
#   WAKEUP_PYTHON      Python 解释器（默认 python3）
#   WAKEUP_SCRIPT      wakeup.py 路径（默认仓库内 orchestrator/v1/wakeup.py）
#   ADVANCE_SCRIPT     orchestrator.py 路径（默认仓库内 orchestrator/v1/orchestrator.py）
#   ADVANCE_LOG        advance 日志路径（默认仓库内 state/advance_cron.log）
#   ADVANCE_LAST_RC    last_rc 探活文件路径（默认仓库内 state/advance_cron.last_rc）
#   ADVANCE_TIMEOUT    advance 超时秒数（默认 300）
#   ZCODE_BIN / ZCODE_APP_BIN  zcode 可执行（真适配器用；缺省回落 fs_queue）
#   ORCA_BIN            orca-ide 可执行（真适配器用；缺省回落 fs_queue）

set -uo pipefail

# PM-1463 方案A-4：cron 每 5 分钟一跳，上一跳若仍在跑（长任务/慢通道），
#   本跳非阻塞抢锁失败即退出，避免 advance/wakeup 双跑竞态（台账 SL-277/278 先例）。
#   配合下方 wakeup 的 timeout 上限，保证锁必然会被释放（不会永久持锁）。
LOCK_FILE="${ADVANCE_CRON_LOCK:-/tmp/fusion-trade-advance-cron.lock}"
exec 9>"$LOCK_FILE" || { echo "advance_cron: cannot open lock file: $LOCK_FILE" >&2; exit 1; }
if ! flock -n 9; then
  echo "advance_cron: 上一跳仍在跑（lock busy），本跳退出 $(date '+%F %T')" >&2
  exit 0
fi

REPO_ROOT="/home/super/workbuddy/fusion-trade"

CONFIG_PATH="${WAKEUP_CONFIG:-$REPO_ROOT/orchestrator/v1/config/agents.yaml}"
RUNTIME_PATH="${WAKEUP_RUNTIME:-$REPO_ROOT/orchestrator/v1/state/agents_runtime.json}"
PYTHON="${WAKEUP_PYTHON:-python3}"
WAKEUP_SCRIPT="${WAKEUP_SCRIPT:-$REPO_ROOT/orchestrator/v1/wakeup.py}"
ADVANCE_SCRIPT="${ADVANCE_SCRIPT:-$REPO_ROOT/orchestrator/v1/orchestrator.py}"
ADVANCE_LOG="${ADVANCE_LOG:-$REPO_ROOT/orchestrator/v1/state/advance_cron.log}"
ADVANCE_LAST_RC="${ADVANCE_LAST_RC:-$REPO_ROOT/orchestrator/v1/state/advance_cron.last_rc}"
ADVANCE_TIMEOUT="${ADVANCE_TIMEOUT:-300}"

# 日志轮转：超 1MB 截存一代（与旧脚本一致，保留 .1）
LOG_MAX=$((1024*1024))
if [ -f "$ADVANCE_LOG" ] && [ "$(stat -c%s "$ADVANCE_LOG")" -gt "$LOG_MAX" ]; then
  mv "$ADVANCE_LOG" "$ADVANCE_LOG.1"
fi

ts() { date "+%F %T"; }
ts_utc() { date -u +%Y-%m-%dT%H:%M:%SZ; }

# ---------- 第 1 步：advance（推进状态机 + 产出 hold 卡片）----------
if [[ ! -f "$ADVANCE_SCRIPT" ]]; then
    echo "advance_cron: orchestrator.py not found: $ADVANCE_SCRIPT" >&2
    exit 1
fi

echo "===== $(ts) advance begin =====" >> "$ADVANCE_LOG"
timeout "$ADVANCE_TIMEOUT" "$PYTHON" "$ADVANCE_SCRIPT" advance >> "$ADVANCE_LOG" 2>&1
rc=$?
case $rc in
  0)   echo "===== $(ts) advance clean =====" >> "$ADVANCE_LOG" ;;
  3)   echo "===== $(ts) advance OK-with-hold(待签字/待DONE,正常) =====" >> "$ADVANCE_LOG" ;;
  2)   echo "===== $(ts) advance DRIFT-REFUSED(rc=2 需人工核 state_map) =====" >> "$ADVANCE_LOG" ;;
  124) echo "===== $(ts) advance TIMEOUT(${ADVANCE_TIMEOUT}s) =====" >> "$ADVANCE_LOG" ;;
  *)   echo "===== $(ts) advance rc=$rc(异常,需查) =====" >> "$ADVANCE_LOG" ;;
esac

# last_rc 探活：让看门狗能区分「真没跑」vs「跑失败」vs「被锁挡」
rc_norm=$rc
[ "$rc" = "0" ] && rc_norm="clean"
[ "$rc" = "3" ] && rc_norm="ok_with_hold"
printf '{"ts":"%s","rc":%s,"rc_human":"%s"}\n' "$(ts_utc)" "$rc" "$rc_norm" > "$ADVANCE_LAST_RC"
# 看门狗 orcad_watchdog.py 固定读 ~/.orca/wb-sign-notify/advance_cron.last_rc → 同步写一份，
# 否则看门狗会误报「last_rc 不存在(advance_cron 可能还没跑过)」。
WATCHDOG_LASTRC="/home/super/.orca/wb-sign-notify/advance_cron.last_rc"
if [ "$ADVANCE_LAST_RC" != "$WATCHDOG_LASTRC" ]; then
  cp "$ADVANCE_LAST_RC" "$WATCHDOG_LASTRC" 2>/dev/null || true
fi

# ---------- 第 2 步：wakeup（扫 hold 卡片 → 投递指针）----------
# 前置检查
if [[ ! -f "$CONFIG_PATH" ]]; then
    echo "advance_cron: CONFIG not found: $CONFIG_PATH" >&2
    exit 1
fi
if [[ ! -f "$WAKEUP_SCRIPT" ]]; then
    echo "advance_cron: wakeup.py not found: $WAKEUP_SCRIPT" >&2
    exit 1
fi

# PM-1463 方案A-4：wakeup 加 timeout 上限——一次性通道下正常 <10s；上限保证
#   flock 不会被挂死的 wakeup 永久持有（advance 已有 timeout 300）。
WAKEUP_TIMEOUT="${WAKEUP_TIMEOUT:-600}"
timeout "$WAKEUP_TIMEOUT" "$PYTHON" "$WAKEUP_SCRIPT" --once --config "$CONFIG_PATH" --runtime "$RUNTIME_PATH" >> "$ADVANCE_LOG" 2>&1
wake_rc=$?
echo "===== $(ts) wakeup done rc=$wake_rc =====" >> "$ADVANCE_LOG"

exit 0
