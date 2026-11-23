#!/usr/bin/env bash
# st_history 并行分片执行器。
# 单进程逐个查 Baostock 约 1.8s/只，3000+ 只要一个多小时；Baostock 支持并发会话，
# 故按代码索引取模分片，多片并行（默认 3 片，实测可近似线性提速）。
#
# 用法：
#   bash scripts/run_st_history_sharded.sh        # 3 片并行
#   bash scripts/run_st_history_sharded.sh 4      # 4 片并行
#
# 分片模式下 stage_st_history 不用共享断点（避免分片间互相裁剪），
# 依赖 --only-missing + 幂等 upsert，重复落库无副作用。
set -u
cd "D:/文档/WorkBuddy/FusionTrader" || exit 1
export TDX_DIR="D:\\new_tdx"
PY="/c/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe"
N="${1:-3}"

for i in $(seq 0 $((N - 1))); do
  (
    STALL=0
    while :; do
      MS=$("$PY" scripts/_st_missing.py)
      echo "[shard $i] $(date +%H:%M:%S) missing_total=$MS"
      if [ "$MS" = "0" ]; then
        echo "[shard $i] nothing to do, exit"
        break
      fi
      BEFORE=$MS
      timeout 240 "$PY" -m src.data.load_universe st_history \
        --only-missing --shard-i "$i" --shard-n "$N" >/dev/null 2>&1
      AFTER=$("$PY" scripts/_st_missing.py)
      if [ "$AFTER" = "$BEFORE" ]; then
        STALL=$((STALL + 1))
        if [ "$STALL" -ge 3 ]; then
          echo "[shard $i] 连续 3 批无进展，退出（剩余 $AFTER 只）"
          break
        fi
        sleep 60
      else
        STALL=0
      fi
    done
    echo "[shard $i] DONE $(date +%H:%M:%S)"
  ) &
done
wait
echo "=== ALL SHARDS DONE $(date +%H:%M:%S) ==="
