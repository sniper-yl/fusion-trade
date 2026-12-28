#!/bin/bash
# SL-QA-148 必核项2：patch 重放（clean HEAD 归档空树）
set -u
REPO=/home/super/workbuddy/fusion-trade
WORK=/tmp/slqa148_patch_replay
PATCH="$REPO/虚拟团队/流转/_queue/outbox/SL-DE-145.10/patch-SL-DE-145-slde145-code.patch"

rm -rf "$WORK"
mkdir -p "$WORK/tree"

git -C "$REPO" archive HEAD | tar -x -C "$WORK/tree"
echo "archive_rc=$?"

echo "=== apply --check ==="
git -C "$WORK/tree" apply --check "$PATCH"
echo "apply_check_rc=$?"

echo "=== apply ==="
git -C "$WORK/tree" apply "$PATCH"
echo "apply_rc=$?"

echo "=== rebuilt scripts/slde145/ ==="
ls -la "$WORK/tree/scripts/slde145/"
