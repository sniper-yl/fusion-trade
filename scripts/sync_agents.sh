#!/usr/bin/env bash
# 角色定义单向同步：虚拟团队/agents/  ->  ~/.zcode/agents/
# 用法：./scripts/sync_agents.sh          同步并校验
#       ./scripts/sync_agents.sh --check  只校验，不改动（可作结案卡点）
set -u
ROLES="pm gatekeeper tester developer data-engineer architect supervisor"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SRC="$ROOT/虚拟团队/agents"
DST="${ZCODE_AGENTS_DIR:-$HOME/.zcode/agents}"
MODE="${1:-sync}"

[ -d "$SRC" ] || { echo "错误：源目录不存在 $SRC"; exit 1; }
[ -d "$DST" ] || { echo "错误：加载点不存在 $DST"; exit 1; }

drift=0
for n in $ROLES; do
  s="$SRC/$n.md"; d="$DST/$n.md"
  if [ ! -f "$s" ]; then echo "缺源  $s"; drift=1; continue; fi
  if [ "$MODE" = "sync" ]; then
    cp -p "$s" "$d" || { echo "复制失败 $n"; drift=1; continue; }
    echo "同步  $n"
  fi
  cmp -s "$s" "$d" || { echo "不一致 $n"; drift=1; }
done

if [ "$drift" -eq 0 ]; then
  echo "OK：7 份完全一致（模式 $MODE）"
else
  echo "失败：存在缺失或漂移（模式 $MODE）"; exit 1
fi
