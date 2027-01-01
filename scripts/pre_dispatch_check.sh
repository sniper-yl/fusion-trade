#!/bin/bash
# pre_dispatch_check.sh - 派单前置状态强制核查脚本
# 用法：./scripts/pre_dispatch_check.sh <任务编号>
# 若检查不通过，退出码非0，禁止生成派单

set -e

PROJECT_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
INDEX_FILE="$PROJECT_ROOT/虚拟团队/流转/00-任务闭环索引.md"
TAIACCOUNT_FILE="$PROJECT_ROOT/虚拟团队/05-台账.md"
WHITELIST_FILE="$PROJECT_ROOT/虚拟团队/白名单.md"
TASK_ID="${1:-}"
if [ -z "$TASK_ID" ]; then
    echo "用法: $0 <任务编号>"
    exit 1
fi

echo "========================================"
echo "派单前置状态核查：$TASK_ID"
echo "========================================"

# 0. 白名单检查
echo ""
echo "【0】白名单检查..."
WHITELIST_TASKS=$(grep -E '^- (DS-[A-Z]+-\d+|DA-SYS-05|hm_map|DS-DE-101|DS-SYS-05)' "虚拟团队/白名单.md" 2>/dev/null | sed -E 's/.*- (DS-[A-Z]+-\d+|DA-SYS-05|hm_map|DS-DE-101|DS-SYS-05).*/\1/' | sort -u)
IS_WHITELIST=false
for WT in $WHITELIST_TASKS; do
    if [ "$WT" = "$TASK_ID" ] || echo "$TASK_ID" | grep -q "$WT"; then
        IS_WHITELIST=true
        echo "  ⚠️ 白名单命中：$TASK_ID 属于白名单任务，必须执行三读一核"
        break
    fi
done
if [ "$IS_WHITELIST" = false ]; then
    echo "  ✅ 非白名单任务，常规检查"
fi

# 1. 读索引实行
echo ""
echo "【1/3】读索引实行..."
INDEX_LINE=$(grep -nE "^\| \*\*[0-9]+(-[0-9]+)?\*\* \| \*\*${TASK_ID}\*\*" "虚拟团队/流转/00-任务闭环索引.md" 2>/dev/null || true)
if [ -n "$INDEX_LINE" ]; then
    echo "  索引行：$INDEX_LINE" | sed 's/^/  /'
    # 提取状态
    STATUS=$(echo "$INDEX_LINE" | grep -oE "(复核通过|已派发|执行中|待复核|结案|暂缓|作废)" | tail -1)
    if [ -z "$STATUS" ]; then STATUS="未识别（需人工判读）"; fi
    echo "  当前状态：$STATUS"
else
    echo "  ⚠️ 索引中未找到该任务"
fi

# 1b. 检查相关 hm_map 状态（针对 DS-DE-108 这种涉及 hm_map 的任务）
if echo "$TASK_ID" | grep -qE 'hm_map|DE-108|DE-008'; then
    echo ""
    echo "  [hm_map 专项核查]"
    PY="C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe"
    "$PY" -c "
import sqlite3
con = sqlite3.connect('file:data/fusiontrader.db?mode=ro', uri=True)
c = con.cursor()
c.execute(\"SELECT quality_status, notes FROM data_source_registry WHERE name='stock_lhb_hm_map'\")
r = c.fetchone()
if r:
    print(f'  registry hm_map quality_status: {r[0]}')
    if 'SL-180' in (r[1] or ''):
        print('  notes 包含 SL-180 复签记录 ✅')
    else:
        print('  notes 未含 SL-180 ⚠️')
con.close()
"
fi

# 2. 读台账最新回合
echo ""
echo "【2/3】读台账最新回合..."
TAIACCOUNT_HITS=$(grep -c "DE-116\|SL-180\|hm_map.*复签\|hm_map.*registry" "虚拟团队/05-台账.md" 2>/dev/null || echo 0)
if [ "$TAIACCOUNT_HITS" -gt 0 ]; then
    echo "  台账相关记录数：$TAIACCOUNT_HITS"
    grep -B2 -A5 "DE-116\|SL-180.*hm_map\|hm_map.*复签" "虚拟团队/05-台账.md" | head -20 | sed 's/^/  /'
else
    echo "  ⚠️ 台账未找到相关复签记录"
fi

# 3. 读交付件/复核报告 mtime
echo ""
echo "【3/3】读交付件/复核报告 mtime..."
DELIVERABLES=$(find "$PROJECT_ROOT/虚拟团队/流转" -name "*$TASK_ID*" -name "交付-*" -o -name "*$TASK_ID*" -name "复核报告-*" 2>/dev/null | head -5)
if [ -n "$DELIVERABLES" ]; then
    echo "$DELIVERABLES" | while read f; do
        if [ -n "$f" ]; then
            MTIME=$(stat -c '%y' "$f" 2>/dev/null | cut -d'.' -f1)
            echo "  $f (mtime: $MTIME)"
        fi
    done
else
    echo "  ⚠️ 未找到交付件/复核报告"
fi

# 核：三源一致性判定
echo ""
echo "【核】三源一致性判定：需人工判断"
echo "  索引状态 vs 台账记录 vs 交付件/生产库状态 → 需人工核对三源一致"

# G-4：派单定稿后的取件指纹机核（存在派单文件才校验；表行不一致即禁派）
echo ""
echo "【G-4】取件指纹机核（派单文件已存在时）..."
set +e
FP_OUT=$(python3 "$PROJECT_ROOT/scripts/fingerprint_check.py" verify-dispatch --tid "$TASK_ID" 2>&1)
FP_RC=$?
set -e
echo "$FP_OUT" | sed 's/^/  /'
if [ "$FP_RC" -ne 0 ]; then
    echo "❌ G-4 取件指纹与实物不符，禁止派单（以 dump 输出重写后重试）" >&2
    exit 1
fi

# SYS-10：派单机读 conflict 块校验（派单文件已存在时 fail-closed；仅 git 已提交历史派单可豁免）
echo ""
echo "【SYS-10】派单冲突标注校验（派单文件已存在时）..."
set +e
CONFLICT_RC=0
	# R7 §二·2 / PM-1712：精确锁定本单派单（派单-<单号>-*.md），禁止 head -1 误取
	# 文件名仅「引用」本单号的其它角色派单（如 QA-364 引用 DS-DEV-726）
	DISPATCH_FILE=$(find "$PROJECT_ROOT/虚拟团队/流转" -maxdepth 1 -name "派单-${TASK_ID}-*.md" -type f 2>/dev/null | sort | head -1)
	if [ -z "$DISPATCH_FILE" ]; then
	    # 兜底：兼容历史命名（单号非第二字段，如 派单-数据工程-DS-DE-044-…）；
	    # 排除「文件名首段单号≠本单号」的引用型派单，避免被同目录他角色派单遮蔽
	    while IFS= read -r _f; do
	        [ -n "$_f" ] || continue
	        _base=$(basename "$_f")
	        _first_tid=$(printf '%s\n' "$_base" | grep -oE '(DS|SL)-[A-Z]+-[0-9]+' | head -1 || true)
	        if [ -z "$_first_tid" ] || [ "$_first_tid" = "$TASK_ID" ]; then
	            DISPATCH_FILE="$_f"
	            break
	        fi
	    done < <(find "$PROJECT_ROOT/虚拟团队/流转" -maxdepth 1 -name "派单-*${TASK_ID}*.md" -type f 2>/dev/null | sort)
	fi
if [ -z "$DISPATCH_FILE" ]; then
    echo "  SKIP：派单文件尚未生成（生成后须复跑本段）"
elif python3 "$PROJECT_ROOT/scripts/conflict_check.py" exempt "$DISPATCH_FILE" 2>&1 | grep -q "EXEMPT"; then
    echo "  SKIP：存量单无 conflict 块（SYS-10 豁免）"
else
    python3 "$PROJECT_ROOT/scripts/conflict_check.py" check "$DISPATCH_FILE" 2>&1 | sed 's/^/  /'
    CONFLICT_RC=${PIPESTATUS[0]}
fi
set -e
if [ "$CONFLICT_RC" -ne 0 ]; then
    echo "❌ SYS-10 派单缺 conflict 块或格式非法，禁止派单（按 dispatch_template §十三 补写后重试）" >&2
    exit 1
fi

# 拆小单判据上限（2027-01-01 用户拍板 · 05 §十五）：阻塞判据 ≤6 条硬拦
# （§三-B 反例计入、返工新增计入、声明少报硬拦；机检 scripts/dispatch_criteria_check.py）
echo ""
echo "【判据上限】阻塞判据 ≤6 机检（派单文件已存在时）..."
if [ -z "$DISPATCH_FILE" ]; then
    echo "  SKIP：派单文件尚未生成（生成后须复跑本段）"
else
    set +e
    python3 "$PROJECT_ROOT/scripts/dispatch_criteria_check.py" "$DISPATCH_FILE" 2>&1 | sed 's/^/  /'
    CRITERIA_RC=${PIPESTATUS[0]}
    set -e
    if [ "$CRITERIA_RC" -ne 0 ]; then
        echo "❌ 阻塞判据超 6 条/少报/未分级，禁止派单（拆单或按 §十六拆段后重试）" >&2
        exit 1
    fi
fi

# 白名单任务强制提醒
if [ "$IS_WHITELIST" = true ]; then
    echo ""
    echo "⚠️⚠️⚠️ 白名单任务强制提醒 ⚠️⚠️⚠️"
    echo "  该任务在白名单中，必须完成三读一核并人工确认三源一致后方可派单！"
    echo "  当前脚本仅提供数据，最终判定需人工完成。"
fi

echo ""
echo "========================================"
echo "派单前置核查完成 $(date)"
echo "========================================"
echo ""
echo "人工判定：三源是否一致？(y/n)"
read -t 30 -p "请输入 y(一致)/n(不一致)：" CONFIRM || true
if [ "$CONFIRM" != "y" ]; then
    echo "❌ 用户确认三源不一致或未确认，禁止生成派单"
    exit 1
fi
echo "✅ 用户确认三源一致，允许生成派单"
exit 0
