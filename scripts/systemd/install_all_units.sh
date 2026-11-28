#!/usr/bin/env bash
# =============================================================================
# FusionTrader · systemd 单元安装器
#
# 产物构成（原 7 个 Windows 计划任务 + 新增监控自身单元）：
#   常驻 service（2）：fusiontrader-realtime-poll / fusiontrader-de065-bmonitor
#   oneshot service（6）：dsde116-sampler / dsde118-disclosure / dsde119-spotcheck /
#                        dsde122-monthly / dsde125-guard / dsde155
#   timer（6，对应上列 oneshot）
#   监控自身（DS-DEV-018，1 service + 1 timer）：
#                        fusiontrader-de152-monitor（每 5min 跑 monitor_tasks.py --once）
#
# 用法：
#   ./install_all_units.sh --check        # 只读校验（免 root，检查文件与语法）
#   sudo ./install_all_units.sh           # 安装并启动
#   sudo ./install_all_units.sh --uninstall
# =============================================================================
set -euo pipefail

REPO="/home/super/workbuddy/fusion-trade"
UNIT_SRC="$REPO/scripts/systemd"
SYS_UNIT="/etc/systemd/system"
LOG_DIR="$REPO/data/systemd"

SERVICES=(
  fusiontrader-realtime-poll.service
  fusiontrader-de065-bmonitor.service
)
TIMERS=(
  # fusiontrader-dsde116-sampler.timer  ← 2026-11-27 PM-658 退役（由 live-sampler-sina 取代）
  fusiontrader-live-sampler-sina.timer
  fusiontrader-dsde118-disclosure.timer
  fusiontrader-dsde119-spotcheck.timer
  fusiontrader-dsde122-monthly.timer
  fusiontrader-dsde125-guard.timer
  fusiontrader-dsde155.timer              # 2026-11-27 PM-663 补入（原 /etc 孤本）
  fusiontrader-calendar-retry.timer       # 2026-11-27 PM-669 补入（原 dsde213/ 未纳入安装器）
  fusiontrader-fundflow-daily.timer       # 2026-11-28 DS-DE-218 新增（SL-DE-094-D 日更链路）
)
ONESHOOT=(
  # fusiontrader-dsde116-sampler.service  ← 同上退役
  fusiontrader-live-sampler-sina.service
  fusiontrader-dsde118-disclosure.service
  fusiontrader-dsde119-spotcheck.service
  fusiontrader-dsde122-monthly.service
  fusiontrader-dsde125-guard.service
  fusiontrader-dsde155.service            # 同上补入
  fusiontrader-calendar-retry.service     # 同上补入
  fusiontrader-fundflow-daily.service     # 2026-11-28 DS-DE-218 新增（SL-DE-094-D 日更链路）
)
# 监控自身单元（DS-DEV-018）：监控 service（oneshot，跑 monitor_tasks.py --once）
# + 触发 timer（每 5min）。单独分组，安装时随 timer 一起 enable --now。
MONITOR_SERVICE=( fusiontrader-de152-monitor.service )
MONITOR_TIMER=( fusiontrader-de152-monitor.timer )

ALL_UNITS=("${SERVICES[@]}" "${ONESHOOT[@]}" "${TIMERS[@]}" \
           "${MONITOR_SERVICE[@]}" "${MONITOR_TIMER[@]}")

MODE="install"
case "${1:-}" in
  --check)     MODE="check" ;;
  --uninstall) MODE="uninstall" ;;
  "" )         MODE="install" ;;
  *) echo "未知参数：$1（可用：--check / --uninstall）" >&2; exit 2 ;;
esac

say() { printf '%-8s %s\n' "$1" "$2"; }

# ---------------------------------------------------------------- 预检
precheck() {
  local fail=0
  echo "=== 预检 ==="
  if [[ -d "$REPO" ]]; then say "[OK]" "仓库 $REPO"; else say "[FAIL]" "仓库不存在 $REPO"; fail=1; fi
  if [[ -x "$REPO/.venv/bin/python" ]]; then
    say "[OK]" "venv python $("$REPO/.venv/bin/python" -V 2>&1)"
  else
    say "[FAIL]" "venv python 不可执行 $REPO/.venv/bin/python"; fail=1
  fi
  local s
  for s in rt_realtime_poll de065_baostock_monitor dsde116_live_sampler \
           dsde118_disclosure_scheduler dsde119_monthly_spotcheck \
           dsde122_monthly_spotcheck dsde125_integrity_guard \
           dsde155/dsde155_main dsde213/refresh_calendar slde094_daily_ingest; do
    if [[ -f "$REPO/scripts/$s.py" ]]; then say "[OK]" "脚本 scripts/$s.py"; else say "[FAIL]" "缺脚本 scripts/$s.py"; fail=1; fi
  done
  # dsde155 主脚本在子目录 scripts/dsde155/（非 scripts/ 根）
  if [[ -f "$REPO/scripts/dsde155/dsde155_main.py" ]]; then
    say "[OK]" "脚本 scripts/dsde155/dsde155_main.py"
  else
    say "[FAIL]" "缺脚本 scripts/dsde155/dsde155_main.py"; fail=1
  fi
  local u
  for u in "${ALL_UNITS[@]}"; do
    if [[ -f "$UNIT_SRC/$u" ]]; then say "[OK]" "单元 $u"; else say "[FAIL]" "缺单元 $u"; fail=1; fi
  done
  echo
  return $fail
}

# ---------------------------------------------------------------- 语法校验
verify_units() {
  echo "=== systemd-analyze verify ==="
  # verify 会抱怨 WantedBy/append: 等运行时才解析的项，只按语法是否报错过滤关键行
  local u rc=0
  for u in "${ALL_UNITS[@]}"; do
    if out=$(systemd-analyze verify "$UNIT_SRC/$u" 2>&1); then
      say "[OK]" "$u"
    else
      say "[FAIL]" "$u"
      printf '%s\n' "$out" | sed 's/^/         /'
      rc=1
    fi
  done
  return $rc
}

case "$MODE" in
  check)
    precheck || exit 1
    verify_units || exit 1
    echo "校验通过。安装请执行：sudo $0"
    ;;

  install)
    if [[ $EUID -ne 0 ]]; then
      echo "安装需要 root：sudo $0" >&2; exit 1
    fi
    precheck || { echo "预检未通过，中止。" >&2; exit 1; }
    verify_units || { echo "单元语法未通过，中止。" >&2; exit 1; }

    echo "=== 准备日志目录 ==="
    install -d -o super -g super "$LOG_DIR"

    echo "=== 安装单元 ==="
    for u in "${ALL_UNITS[@]}"; do
      install -m 644 -o root -g root "$UNIT_SRC/$u" "$SYS_UNIT/$u"
      say "[OK]" "$u -> $SYS_UNIT/"
    done

    systemctl daemon-reload
    say "[OK]" "daemon-reload"

    echo "=== 启用常驻服务 ==="
    # realtime-poll：非交易时段内部 sleep 60s，立即启动无副作用
    systemctl enable --now fusiontrader-realtime-poll.service
    say "[OK]" "enable --now fusiontrader-realtime-poll.service"

    # de065：只设开机自启，不立即启动。
    # 原因：它探测到 baostock 恢复且 B 族抓取未完成时会自动 start_b_family() 拉起大批量抓取，
    # 深夜无人值守启动会与 dsde155 / 回补任务抢网络和 IO。需人工择时 start。
    systemctl enable fusiontrader-de065-bmonitor.service
    say "[HOLD]" "enable（不启动）fusiontrader-de065-bmonitor.service"
    say "[HOLD]" "  → 需择时手动：sudo systemctl start fusiontrader-de065-bmonitor.service"

    echo "=== 启用定时器 ==="
    # 所有 timer 首装均 Persistent=false：见各 .timer 内说明。
    # 若为 true，首次激活会按官方语义把 inactive 期间错过的触发点全部补齐，
    # 4 个 timer 同时 enable 会在同一分钟内并发触发、共同读主库。
    for u in "${TIMERS[@]}" "${MONITOR_TIMER[@]}"; do
      systemctl enable --now "$u"
      say "[OK]" "enable --now $u"
    done

    echo
    echo "=== 结果 ==="
    systemctl list-timers "${TIMERS[@]}" "${MONITOR_TIMER[@]}" --no-pager || true
    echo
    systemctl --no-pager --lines=0 status "${SERVICES[@]}" || true
    echo
    echo "查看日志：journalctl -u <unit> -n 50   或  tail -f $LOG_DIR/*.log"
    ;;

  uninstall)
    if [[ $EUID -ne 0 ]]; then
      echo "卸载需要 root：sudo $0 --uninstall" >&2; exit 1
    fi
    echo "=== 停止并禁用 ==="
    for u in "${TIMERS[@]}" "${MONITOR_TIMER[@]}" "${SERVICES[@]}"; do
      systemctl disable --now "$u" 2>/dev/null && say "[OK]" "已停 $u" || say "[--]" "$u 本来未运行"
    done
    echo "=== 删除单元文件 ==="
    for u in "${ALL_UNITS[@]}"; do
      rm -f "$SYS_UNIT/$u" && say "[OK]" "rm $u"
    done
    systemctl daemon-reload
    systemctl reset-failed 2>/dev/null || true
    say "[OK]" "卸载完成（日志目录保留：$LOG_DIR）"
    ;;
esac
