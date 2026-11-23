#!/usr/bin/env bash
# N-5 方案 A：全量测试 + 跑完即清。
#  pytest.ini 的 addopts 已把 --basetemp 固定到项目根 .pytest_tmp（D 盘），
#  本脚本只负责清理，避免每次 12G 左右的库副本残留在磁盘上。
#  严禁删除用户 Temp 下的 pytest-of-Administrator（个人目录，须用户确认）。
#
# 用法：
#   bash scripts/run_tests.sh                 # 全量
#   bash scripts/run_tests.sh -k caveatA -q  # 透传 pytest 参数（不删减覆盖）
set -u
cd "D:/文档/WorkBuddy/FusionTrader" || exit 1
PY="${FT_PYTHON:-/c/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe}"
TMPDIR_LOCAL=".pytest_tmp"

if [ ! -f pytest.ini ]; then
    echo "[n5] ERROR: pytest.ini missing - basetemp would fall back to C: (abort)"
    exit 1
fi

cleanup() {
    if [ -d "$TMPDIR_LOCAL" ]; then
        echo "[n5] temp dir size before cleanup: $(du -sh "$TMPDIR_LOCAL" | cut -f1)"
        rm -rf "$TMPDIR_LOCAL"
        echo "[n5] cleaned $TMPDIR_LOCAL"
    fi
}
trap cleanup EXIT

"$PY" -m pytest tests/ "$@"
