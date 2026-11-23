#!/usr/bin/env bash
# meta 分批硬超时执行器（修复版）。
#  bug1: 之前 rc=$? 取到的是管道尾部 tail 的退出码 → 改为直接执行、不用管道。
#  bug2: 之前用 note=='done' 判完成，但每个检查点都写 note='done' → 改为比对剩余缺失数。
#  bug3: baostock_ok() 只等 6s，Baostock 限流时 login 要 20-40s → 误判不可达，
#        降级分支把 ipo/out/status 写成 NULL。已把守卫改为 60s×2 次重试；
#        并新增 --only-missing 模式，只补 status IS NULL 的行（避免整表重跑）。
#  bug4: Baostock 限流时会「先好用、后挂起」，本脚本在无进展时退避 180s 再重试。
#
# 用法：
#   bash scripts/run_meta_batches.sh            # 全量（断点续传）
#   bash scripts/run_meta_batches.sh only-missing  # 只补 NULL 行
set -u
cd "D:/文档/WorkBuddy/FusionTrader" || exit 1
export TDX_DIR="D:\\new_tdx"
PY="/c/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe"
LOG="data/.meta_batch.log"
MODE="${1:-full}"

EXTRA=""
if [ "$MODE" = "only-missing" ]; then
  EXTRA="--only-missing"
fi

NULL_COUNT() {
  "$PY" -c "
import sqlite3
try:
    con=sqlite3.connect('data/fusiontrader.db',timeout=30)
    print(con.execute('select count(*) from stock_meta where status is null').fetchone()[0])
except Exception:
    print(-1)
"
}

STALL=0
for i in $(seq 1 80); do
  NL_BEFORE=$(NULL_COUNT)
  echo "=== META BATCH $i [mode=$MODE] $(date +%H:%M:%S) nulls_before=$NL_BEFORE ==="
  timeout 600 "$PY" -m src.data.load_universe meta $EXTRA > "$LOG" 2>&1
  rc=$?
  tail -2 "$LOG"
  NL=$(NULL_COUNT)
  echo "batch rc=$rc (124=超时被杀，属预期) nulls_after=$NL"
  if [ "$NL" = "0" ]; then
    echo "=== META ALL DONE $(date +%H:%M:%S) ==="
    break
  fi
  if [ "$NL" = "$NL_BEFORE" ]; then
    STALL=$((STALL + 1))
    # 连续 3 批无进展：可能不是限流，而是这些代码在 Baostock 确实无记录（如 sh.688827）。
    # 此时再等下去无意义，退出并如实报告剩余数（留 NULL + 台账，不倒推，R1）。
    if [ "$STALL" -ge 3 ]; then
      echo "=== META STOPPED: 连续 3 批无进展，剩余 $NL 只 Baostock 无记录（留 NULL，不判完成）$(date +%H:%M:%S) ==="
      break
    fi
    echo "no progress (Baostock 可能限流)，退避 180s"
    sleep 180
  else
    STALL=0
  fi
done
