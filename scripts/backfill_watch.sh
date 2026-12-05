#!/bin/bash
# backfill_watch.sh · DS-DE-264 fundflow 韧性收口
# 低频探测东财解封 + 动态缺口清单回补 + 解封后同源复核
# 用法: bash scripts/backfill_watch.sh [--interval 300] [--max-rounds 48]

set -euo pipefail

INTERVAL=300
MAX_ROUNDS=48
ROUND=0

while [[ $# -gt 0 ]]; do
    case $1 in
        --interval) INTERVAL="$2"; shift 2 ;;
        --max-rounds) MAX_ROUNDS="$2"; shift 2 ;;
        *) echo "Unknown option: $1"; exit 1 ;;
    esac
done

EVID_DIR="/home/super/workbuddy/fusion-trade/data/dsde264"
PROD_DB="/home/super/workbuddy/fusion-trade/data/fusiontrader.db"
PYTHON="/home/super/workbuddy/fusion-trade/.venv/bin/python"
SCRIPT="/home/super/workbuddy/fusion-trade/scripts/slde094_daily_ingest.py"

mkdir -p "$EVID_DIR"
LOG_FILE="$EVID_DIR/backfill_watch.log"

log() {
    echo "[$(date -Iseconds)] $*" | tee -a "$LOG_FILE"
}

# 动态生成缺口清单：交易日历 MINUS 库内已有日期
get_gap_dates() {
    $PYTHON -c "
import sqlite3
conn = sqlite3.connect('file:$PROD_DB?mode=ro&immutable=1', uri=True)
c = conn.cursor()
# 获取所有交易日（DS-DE-274 C-3：加 today 上限过滤，防 trade_calendar 未来日白跑）
c.execute(\"SELECT trade_date FROM trade_calendar WHERE is_open=1 AND trade_date >= '2026-11-23' AND trade_date <= date('now') ORDER BY trade_date\")
all_days = [r[0] for r in c.fetchall()]
# 获取库内已有 fund_flow 日期
c.execute('SELECT DISTINCT trade_date FROM stock_l4_fund_flow_eastmoney WHERE trade_date >= \"2026-11-23\" ORDER BY trade_date')
existing = [r[0] for r in c.fetchall()]
conn.close()
gap = [d for d in all_days if d not in existing]
print(','.join(gap))
"
}

# 探测东财端点
probe_eastmoney() {
    local test_code="sh.600000"
    local secid="1.600000"
    local url="https://push2his.eastmoney.com/api/qt/stock/fflow/daykline/get?lmt=0&klt=101&secid=$secid&fields1=f1,f2,f3,f7&fields2=f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61,f62,f63,f64,f65&ut=b2884a393a59ad64002292a3e90d46a5"
    
    response=$(curl -s --noproxy "*" -m 10 "$url" 2>/dev/null || echo "")
    if [[ -n "$response" ]]; then
        data=$(echo "$response" | python3 -c "import sys, json; d=json.load(sys.stdin); kl=(d.get('data') or {}).get('klines') or []; print(len(kl))" 2>/dev/null || echo "0")
        if [[ "$data" -gt 0 ]]; then
            echo "OK"
            return 0
        fi
    fi
    echo "FAIL"
    return 1
}

log "=== backfill_watch 启动 (interval=${INTERVAL}s, max_rounds=$MAX_ROUNDS) ==="

while [[ $ROUND -lt $MAX_ROUNDS ]]; do
    ROUND=$((ROUND + 1))
    log "第 $ROUND/$MAX_ROUNDS 轮探测"
    
    # 1. 探测东财
    if probe_eastmoney | grep -q "OK"; then
        log "东财端点恢复可用！开始回补缺口..."
        
        # 2. 获取动态缺口清单
        GAP_DATES=$(get_gap_dates)
        if [[ -z "$GAP_DATES" ]]; then
            log "无缺口，所有交易日已有数据"
        else
            log "缺口日期: $GAP_DATES"
            
            # 3. 执行回补（走东财主源，--resume 续跑）
            $PYTHON "$SCRIPT" --target-dates "$GAP_DATES" --resume 2>&1 | tee -a "$LOG_FILE"
            RET=$?
            if [[ $RET -eq 0 ]]; then
                log "回补成功完成"
            else
                log "回补返回码: $RET"
            fi
        fi
        
        # 4. 解封后同源复核：对上述缺口日再跑一次 --dry-run 对拍
        if [[ -n "$GAP_DATES" ]]; then
            log "同源复核: 对缺口日 $GAP_DATES 再跑 --dry-run 对拍..."
            $PYTHON "$SCRIPT" --target-dates "$GAP_DATES" --dry-run 2>&1 | tee -a "$LOG_FILE"
        fi
        
        log "解封回补+复核全流程结束，退出监视"
        exit 0
    else
        log "东财仍不可用，等待 ${INTERVAL}s 后重试..."
    fi
    
    sleep $INTERVAL
done

log "达到最大轮次 $MAX_ROUNDS，东财仍未解封，人工介入"
exit 4