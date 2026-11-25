#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────
# DS-DE-155 · 在 Ubuntu 上安装 systemd timer（系统级）
#   sudo bash install_dsde155_timer.sh            # 安装并启用
#   sudo bash install_dsde155_timer.sh --check    # 仅预检，不安装
#   sudo bash install_dsde155_timer.sh --uninstall
# 对应 Windows 侧 scripts/dsde155/register_dsde155_task.ps1
# ─────────────────────────────────────────────────────────────
set -euo pipefail

REPO="/home/kelvin/workbuddy/fusion-trade"
RUN_USER="kelvin"
RUN_GROUP="kelvin"
UNIT_DIR="/etc/systemd/system"
SVC="fusiontrader-dsde155.service"
TMR="fusiontrader-dsde155.timer"
LOGDIR="$REPO/data/dsde155/schedule"
PY="$REPO/.venv/bin/python"
MODE="${1:-install}"

say() { printf '\033[36m[INFO]\033[0m %s\n' "$*"; }
warn() { printf '\033[33m[WARN]\033[0m %s\n' "$*"; }
die() { printf '\033[31m[ERR ]\033[0m %s\n' "$*" >&2; exit 1; }

# --check 允许非 root（纯只读预检）
if [ "$MODE" != "--check" ]; then
  [ "$(id -u)" -eq 0 ] || die "需要 root 权限：sudo bash $0 ${MODE}"
fi

# ── 卸载 ──
if [ "$MODE" = "--uninstall" ]; then
  systemctl disable --now "$TMR" 2>/dev/null || true
  rm -f "$UNIT_DIR/$TMR" "$UNIT_DIR/$SVC"
  systemctl daemon-reload
  say "已卸载 $SVC / $TMR（未删除任何数据与日志）"
  exit 0
fi

# ── 预检 ──
say "预检开始（REPO=$REPO）"
[ -d "$REPO" ]                    || die "仓库不存在：$REPO"
[ -f "$REPO/scripts/dsde155/dsde155_main.py" ] || die "入口脚本缺失"
[ -x "$PY" ]                      || die "venv 解释器缺失：$PY"
"$PY" -c "import pandas, yaml, numpy" >/dev/null 2>&1 \
  || die "venv 依赖不完整（pandas/yaml/numpy）"
say "  ✓ 解释器 $("$PY" -V 2>&1)"

# 代码集：缺失则告警（不阻断安装，但明确指出首次运行会失败）
if [ -f "$REPO/data/.a_list_cache.txt" ]; then
  N=$(wc -l < "$REPO/data/.a_list_cache.txt")
  say "  ✓ 代码集 data/.a_list_cache.txt（$N 行）"
else
  warn "  ✗ 代码集 data/.a_list_cache.txt 缺失 —— R-1 将立即失败（FileNotFoundError）"
  warn "    补齐命令: cd $REPO && .venv/bin/python scripts/dsde155/gen_code_set.py"
  warn "    未补齐前，本 timer 每个交易日 16:30 都会在 R-1 第一步失败"
fi

# 通达信目录
TDX="${TDX_DIR:-/home/kelvin/tdx_data/new_tdx}"
[ -d "$TDX/vipdoc" ] || warn "  ✗ 通达信目录异常：$TDX/vipdoc"
say "  ✓ TDX_DIR=$TDX"

if systemctl cat "$TMR" >/dev/null 2>&1; then
  warn "  ! 已存在同名 timer，将被覆盖"
fi

if [ "$MODE" = "--check" ]; then
  say "预检结束（--check 模式，未做任何变更）"
  exit 0
fi

# ── 安装 ──
say "创建日志目录 $LOGDIR"
install -d -o "$RUN_USER" -g "$RUN_GROUP" -m 755 "$LOGDIR"

say "安装 unit 文件到 $UNIT_DIR"
install -o root -g root -m 644 "$REPO/scripts/dsde155/$SVC" "$UNIT_DIR/$SVC"
install -o root -g root -m 644 "$REPO/scripts/dsde155/$TMR" "$UNIT_DIR/$TMR"

systemctl daemon-reload
say "启用并立即启动 timer"
systemctl enable --now "$TMR"

echo
say "===== 安装结果 ====="
systemctl --no-pager --full status "$TMR" | head -12 || true
echo
systemctl --no-pager list-timers "$TMR" --all || true
echo
say "验证命令："
echo "  systemctl list-timers fusiontrader-dsde155.timer"
echo "  systemctl start fusiontrader-dsde155.service      # 立即手动跑一次"
echo "  journalctl -u fusiontrader-dsde155.service -n 50  # 看 systemd 记录"
echo "  tail -f $LOGDIR/dsde155.log                       # 看脚本输出"
exit 0
