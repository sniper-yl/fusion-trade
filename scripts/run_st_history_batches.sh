#!/usr/bin/env bash
# st_history 分批硬超时执行器：每批最多 240s，超时即杀，下一批从 etl_state 断点续传。
# 只补 stock_st_history 缺失的代码（--only-missing），避免整表重跑。
# Baostock 限流时无进展 → 退避 180s 再重试。
set -u
cd "D:/文档/WorkBuddy/FusionTrader" || exit 1
export TDX_DIR="D:\\new_tdx"
PY="/c/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe"
MODE="${1:-only-missing}"

EXTRA=""
if [ "$MODE" = "only-missing" ]; then
  EXTRA="--only-missing"
fi

MISSING() {
  "$PY" -c "
import sqlite3
try:
    con=sqlite3.connect('data/fusiontrader.db',timeout=30)
    have={r[0] for r in con.execute('select distinct code from stock_st_history')}
    daily={r[0] for r in con.execute('select distinct code from stock_daily')}
    lines=open('data/.a_list_cache.txt',encoding='utf-8').read().splitlines()
    allc={l.split('\t')[0] for l in lines if l.strip()}
    # 只统计「有行情」的代码：窗口前已退市者无 ST 记录，补不到也不该无限重试
    print(len((allc & daily) - have))
except Exception:
    print(-1)
"
}

STALL=0
for i in $(seq 1 200); do
  MS_BEFORE=$(MISSING)
  echo "=== ST_HISTORY BATCH $i [mode=$MODE] $(date +%H:%M:%S) missing_before=$MS_BEFORE ==="
  timeout 240 "$PY" -m src.data.load_universe st_history $EXTRA 2>&1 | tail -2
  MS=$(MISSING)
  echo "st_history missing_after=$MS"
  if [ "$MS" = "0" ]; then
    echo "=== ST_HISTORY ALL DONE $(date +%H:%M:%S) ==="
    break
  fi
  if [ "$MS" = "$MS_BEFORE" ]; then
    STALL=$((STALL + 1))
    if [ "$STALL" -ge 3 ]; then
      echo "=== ST_HISTORY STOPPED: 连续 3 批无进展，剩余 $MS 只（多为窗口内无 isST 记录的票）$(date +%H:%M:%S) ==="
      break
    fi
    echo "no progress (Baostock 可能限流)，退避 180s"
    sleep 180
  else
    STALL=0
  fi
done
