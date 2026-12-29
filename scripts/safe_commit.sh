#!/usr/bin/env bash
# safe_commit.sh —— 共享工作区安全提交入口（纲领/05 §二）
# 背景：多会话共用同一工作区与暂存区，裸 git commit 会把并行会话暂存的文件一并带走。
# 本脚本：flock 串行锁 + 强制显式文件列表 + 提交前打印暂存清单 + 只推 gitea。
#
# 用法：
#   scripts/safe_commit.sh -m "PM-xxxx 说明" [--push] [--dry-run] -- <文件1> [文件2 ...]
#   scripts/safe_commit.sh --help
#
# 纪律：
#   - 禁止 git add -A / git add . / 裸 git commit；文件必须逐个点名。
#   - 双线各自结案提交：PM 提交系统线（PM-xxx），守门人提交策略线（SL-xxx）；
#     不存在「PM 统一提交」。
#   - 推送只准 gitea：--push 时执行 git push gitea master（pre-push hook 亦拦截其他远端）。
set -euo pipefail

usage() {
  cat <<'EOF'
用法: scripts/safe_commit.sh -m "PM-xxxx 说明" [--push] [--dry-run] -- <文件1> [文件2 ...]

  -m <msg>    提交信息，须带编号前缀（系统线 PM-xxx / 策略线 SL-xxx）
  --push      提交后 git push gitea master（唯一推送远端）
  --dry-run   只打印将提交的文件清单与暂存区现状，不暂存、不提交
  --          其后逐个点名要提交的文件（禁止 -A / . / 目录通配全量）

示例:
  scripts/safe_commit.sh -m "PM-1673 规范条文" -- 虚拟团队/纲领/05-公共条款.md scripts/safe_commit.sh
  scripts/safe_commit.sh -m "SL-362 结案" --push -- 虚拟团队/05-台账.md
EOF
}

msg="" push=0 dry=0 files=()
while [ $# -gt 0 ]; do
  case "$1" in
    -h|--help) usage; exit 0 ;;
    -m) msg="${2:-}"; shift 2 ;;
    --push) push=1; shift ;;
    --dry-run) dry=1; shift ;;
    --) shift; files=("$@"); break ;;
    *) echo "⛔ 未知参数: $1（文件列表须放在 -- 之后逐个点名）" >&2; usage >&2; exit 2 ;;
  esac
done

[ -n "$msg" ] || { echo "⛔ 缺 -m 提交信息" >&2; usage >&2; exit 2; }
case "$msg" in
  PM-*|SL-*) ;;
  *) echo "⚠️ 提交信息未带 PM-/SL- 编号前缀，请确认归属线：$msg" >&2 ;;
esac
[ "${#files[@]}" -gt 0 ] || { echo "⛔ 未点名任何文件：禁止裸 git commit，须逐文件点名" >&2; usage >&2; exit 2; }
for f in "${files[@]}"; do
  case "$f" in
    -A|--all|.|./|"*")
      echo "⛔ 禁止全量暂存参数: $f（禁止 git add -A / git add .）" >&2; exit 2 ;;
    data/*|config/*_connector.json)
      echo "⛔ 红线路径永不入 git: $f" >&2; exit 2 ;;
  esac
done

cd "$(git rev-parse --show-toplevel)"

# flock 串行锁：同一时间只有一个会话能走提交入口（参照 queue_monitor flock 先例）
exec 9>/tmp/fusion-trade-safe-commit.lock
if ! flock -w 120 9; then
  echo "⛔ 等待提交锁超时（120s）：可能有并行会话正在提交，稍后重试" >&2; exit 1
fi

echo "== 本次点名文件（${#files[@]}）=="
printf '  %s\n' "${files[@]}"
echo "== 当前暂存区（git diff --cached --name-status）=="
# 临时覆盖 core.quotepath=false：防止用户/仓库开启 quotepath 时，
# git diff --cached --name-status 对中文路径输出 octal 转义（如 "\344\270..."），
# 导致与显式点名文件的逐行比对失效、误拦截正当提交（R7 #1）。
staged="$(git -c core.quotepath=false diff --cached --name-status)"
if [ -n "$staged" ]; then echo "$staged"; else echo "  （空）"; fi

# 暂存区若含未点名文件，说明有并行会话的暂存混入，停手防带走
extra=0
while IFS=$'\t' read -r _st path; do
  [ -n "${path:-}" ] || continue
  found=0
  for f in "${files[@]}"; do [ "$f" = "$path" ] && found=1 && break; done
  if [ "$found" -eq 0 ]; then
    echo "⛔ 暂存区含未点名文件（疑似并行会话暂存）: $path" >&2; extra=1
  fi
done <<EOF
$staged
EOF
if [ "$extra" -eq 1 ]; then
  echo "   已停手：请核对暂存区归属，或等并行会话提交后再试。不要用 git reset 动别人的暂存。" >&2
  exit 1
fi

if [ "$dry" -eq 1 ]; then
  echo "== dry-run：未暂存、未提交 =="
  exit 0
fi

git add -- "${files[@]}"
echo "== 提交前暂存清单核对 =="
git diff --cached --name-status
FT_SAFE_COMMIT=1 git commit -m "$msg" -- "${files[@]}"
echo "== 已提交：$(git log -1 --oneline) =="

if [ "$push" -eq 1 ]; then
  git push gitea master
  echo "== 已推送 gitea master =="
fi
