#!/usr/bin/env bash
# safe_commit.sh —— 共享工作区安全提交入口（纲领/05 §二）
# 背景：多会话共用同一工作区与暂存区，裸 git commit 会把并行会话暂存的文件一并带走；
#       旧版虽有 flock+显式路径+暂存区校验，但只要暂存区有别人文件就整单停手，
#       且 `git commit -- <path>` 提交的是工作区版本（add 后别人改同名文件会被夹带）。
# 本版（开发环境项 7·暂存区竞态治本）：
#   · flock 串行锁（/tmp 旧锁 + 仓库内锁双持，与旧版脚本互斥）；
#   · 私有暂存区（GIT_INDEX_FILE 临时文件）：只把点名文件暂存进私有 index，
#     共享暂存区全程不读不写——别人暂存既不夹带、也不再堵住本次提交；
#   · 暂存区校验：私有 index 的 staged 集合必须 ⊆ 点名清单且非空，否则停手；
#   · 原子落头：write-tree + commit-tree + update-ref HEAD <new> <old>（CAS），
#     并发裸提交抢先移动 HEAD 时本次失败退出，绝不覆盖/回滚他人提交；
#   · hooks 不绕过：手动跑 pre-commit / commit-msg（私有 index 环境），失败即停；
#   · 提交后只刷新共享 index 中点名文件条目（且仅当该条目仍是提交前/提交后版本，
#     别人暂存的同名异版原样保留），消除「已提交文件在暂存区显示回滚」的幻影 diff；
#   · 只推 gitea（--push）。
#
# 用法：
#   scripts/safe_commit.sh -m "PM-xxxx 说明" [--push] [--dry-run] -- <文件1> [文件2 ...]
#   scripts/safe_commit.sh --help
#
# 纪律：
#   - 禁止 git add -A / git add . / 裸 git commit；文件必须逐个点名（目录/通配一律拒绝）。
#   - 双线各自结案提交：PM 提交系统线（PM-xxx），守门人提交策略线（SL-xxx）；
#     不存在「PM 统一提交」。
set -euo pipefail

usage() {
  cat <<'EOF'
用法: scripts/safe_commit.sh -m "PM-xxxx 说明" [--push] [--dry-run] -- <文件1> [文件2 ...]

  -m <msg>    提交信息，须带编号前缀（系统线 PM-xxx / 策略线 SL-xxx）
  --push      提交后 git push gitea master（唯一推送远端）
  --dry-run   只在私有暂存区试暂存并打印清单，不提交、不动共享暂存区
  --          其后逐个点名要提交的文件（禁止 -A / . / 目录 / 通配）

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

cd "$(git rev-parse --show-toplevel)"
git_dir="$(git rev-parse --git-dir)"
case "$git_dir" in /*) ;; *) git_dir="$PWD/$git_dir" ;; esac

# ---- 点名清单校验：只接受仓库内相对文件路径（或已跟踪的删除） ----
declare -a named=()
declare -A seen=()
for f in "${files[@]}"; do
  case "$f" in
    -A|--all|.|./|""|/*|../*|*/../*|*/..|..)
      echo "⛔ 非法点名路径: $f（禁止全量/绝对/越界路径）" >&2; exit 2 ;;
    *'*'*|*'?'*|*'['*|:*)
      echo "⛔ 禁止通配/pathspec 魔术路径: $f（须逐文件点名）" >&2; exit 2 ;;
    data/*|config/*_connector.json)
      echo "⛔ 红线路径永不入 git: $f" >&2; exit 2 ;;
  esac
  f="${f#./}"
  if [ -d "$f" ] && [ ! -L "$f" ]; then
    echo "⛔ 点名的是目录: $f（须逐文件点名，目录会夹带整树）" >&2; exit 2
  fi
  if [ ! -e "$f" ] && [ ! -L "$f" ]; then
    # 不存在只允许是已跟踪文件的删除
    if ! git --literal-pathspecs ls-files --error-unmatch -- "$f" >/dev/null 2>&1; then
      echo "⛔ 点名文件不存在且未被跟踪: $f" >&2; exit 2
    fi
  fi
  [ -n "${seen[$f]:-}" ] && continue
  seen[$f]=1
  named+=("$f")
done

# ---- flock 串行锁：/tmp 旧锁（与旧版脚本互斥）+ 仓库内锁 ----
exec 9>/tmp/fusion-trade-safe-commit.lock
if ! flock -w 120 9; then
  echo "⛔ 等待提交锁超时（120s）：可能有并行会话正在提交，稍后重试" >&2; exit 1
fi
exec 8>"$git_dir/safe-commit.lock"
if ! flock -w 120 8; then
  echo "⛔ 等待仓库提交锁超时（120s）" >&2; exit 1
fi

old_head="$(git rev-parse --verify -q HEAD || echo 0000000000000000000000000000000000000000)"

echo "== 本次点名文件（${#named[@]}）=="
printf '  %s\n' "${named[@]}"
echo "== 共享暂存区现状（仅展示，本次不读不写、不夹带）=="
shared_staged="$(git -c core.quotepath=false diff --cached --name-status || true)"
if [ -n "$shared_staged" ]; then echo "$shared_staged"; else echo "  （空）"; fi

# 提交前共享 index 中点名文件的 blob（用于提交后安全刷新判定）
declare -A shared_blob=()
for f in "${named[@]}"; do
  shared_blob[$f]="$(git --literal-pathspecs ls-files -s -- "$f" | awk '{print $2}' | head -n1)"
done

# ---- 私有暂存区：只暂存点名文件 ----
tmpdir="$(mktemp -d "${TMPDIR:-/tmp}/safe-commit.XXXXXX")"
trap 'rm -rf "$tmpdir"' EXIT
export GIT_INDEX_FILE="$tmpdir/index"
if [ "$old_head" != "0000000000000000000000000000000000000000" ]; then
  git read-tree "$old_head"
else
  git read-tree --empty
fi
# -A 仅作用于点名路径（删除也暂存）；--literal-pathspecs 防魔术解释
git --literal-pathspecs add -A -- "${named[@]}"

echo "== 私有暂存区校验（staged 必须 ⊆ 点名清单）=="
staged_names="$(git -c core.quotepath=false diff --cached --name-only "$old_head" 2>/dev/null || \
                git -c core.quotepath=false diff --cached --name-only)"
if [ -z "$staged_names" ]; then
  echo "⛔ 点名文件相对 HEAD 无变更，无可提交内容，已停手" >&2; exit 1
fi
extra=0
while IFS= read -r path; do
  [ -n "$path" ] || continue
  if [ -z "${seen[$path]:-}" ]; then
    echo "⛔ 私有暂存区含未点名文件（异常）: $path" >&2; extra=1
  else
    echo "  staged: $path"
  fi
done <<EOF
$staged_names
EOF
[ "$extra" -eq 0 ] || exit 1

if [ "$dry" -eq 1 ]; then
  echo "== dry-run：私有暂存校验通过，未提交、共享暂存区未动 =="
  exit 0
fi

# ---- hooks 不绕过（私有 index 环境下跑，与 git commit 等价）----
msg_file="$tmpdir/message.txt"
printf '%s\n' "$msg" > "$msg_file"
hooks_dir="$(git rev-parse --git-path hooks)"
case "$hooks_dir" in /*) ;; *) hooks_dir="$PWD/$hooks_dir" ;; esac
export FT_SAFE_COMMIT=1
if [ -x "$hooks_dir/pre-commit" ]; then
  if ! "$hooks_dir/pre-commit"; then
    echo "⛔ pre-commit hook 拦截，已停手（未提交）" >&2; exit 1
  fi
fi
if [ -x "$hooks_dir/commit-msg" ]; then
  if ! "$hooks_dir/commit-msg" "$msg_file"; then
    echo "⛔ commit-msg hook 拦截，已停手（未提交）" >&2; exit 1
  fi
fi

# ---- 原子落头：CAS 更新 HEAD，并发提交抢先则失败，绝不覆盖 ----
tree="$(git write-tree)"
if [ "$old_head" != "0000000000000000000000000000000000000000" ]; then
  new_commit="$(git commit-tree "$tree" -p "$old_head" -F "$msg_file")"
else
  new_commit="$(git commit-tree "$tree" -F "$msg_file")"
fi
if ! git update-ref -m "$msg" HEAD "$new_commit" "$old_head"; then
  echo "⛔ HEAD 已被并发提交移动（提交前 $old_head），本次未落头，请核对后重试" >&2
  exit 1
fi
echo "== 已提交：$(git log -1 --oneline) =="
unset GIT_INDEX_FILE

# post-commit hook（失败不回滚，与 git commit 语义一致）
if [ -x "$hooks_dir/post-commit" ]; then
  "$hooks_dir/post-commit" || true
fi

# ---- 刷新共享 index 点名条目：仅当条目仍为提交前版本或已是提交后版本 ----
# 别人暂存的同名异版（blob 两者皆非）原样保留并提示，绝不动。
for f in "${named[@]}"; do
  cur_blob="$(git --literal-pathspecs ls-files -s -- "$f" | awk '{print $2}' | head -n1)"
  old_blob=""
  if [ "$old_head" != "0000000000000000000000000000000000000000" ]; then
    old_blob="$(git rev-parse -q --verify "$old_head:$f" 2>/dev/null || true)"
  fi
  new_blob="$(git rev-parse -q --verify "$new_commit:$f" 2>/dev/null || true)"
  if [ "$cur_blob" = "${shared_blob[$f]:-}" ] && \
     { [ "$cur_blob" = "$old_blob" ] || [ "$cur_blob" = "$new_blob" ] || [ -z "$cur_blob" ]; }; then
    git --literal-pathspecs restore --staged -- "$f" 2>/dev/null || \
      git --literal-pathspecs reset -q HEAD -- "$f" 2>/dev/null || true
  else
    echo "⚠️ 共享暂存区中 $f 为并行会话的异版暂存，已原样保留（未夹带、未清除）" >&2
  fi
done

if [ "$push" -eq 1 ]; then
  git push gitea master
  echo "== 已推送 gitea master =="
fi
