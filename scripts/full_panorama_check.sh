#!/bin/bash
# full_panorama_check.sh - 全景检查强制执行脚本
# 使用方法：./scripts/full_panorama_check.sh
# 强制执行：白名单检查 -> 状态同步读取 -> 三读一核 -> 输出结论

set -e

PROJECT_ROOT="D:/文档/WorkBuddy/FusionTrader"
INDEX_FILE="$PROJECT_ROOT/虚拟团队/流转/00-任务闭环索引.md"
TAIACCOUNT_FILE="$PROJECT_ROOT/虚拟团队/05-台账.md"
WHITELIST_FILE="$PROJECT_ROOT/虚拟团队/白名单.md"
MEMORY_DIR="$PROJECT_ROOT/.workbuddy/memory"

echo "========================================"
echo "全景检查强制执行开始 $(date)"
echo "========================================"

# 1. 强制读白名单
echo ""
echo "【步骤1】读取白名单..."
if [ ! -f "$WHITELIST_FILE" ]; then
    echo "❌ 错误：白名单文件不存在：$WHITELIST_FILE"
    exit 1
fi
echo "✅ 白名单文件存在"
# 提取白名单任务编号
WHITELIST_TASKS=$(grep -E '^- (DS-[A-Z]+-\d+|DA-SYS-05|hm_map|DA-SYS-05)' "$WHITELIST_FILE" | sed -E 's/.*- (DS-[A-Z]+-\d+|DA-SYS-05|hm_map|DA-SYS-05).*/\1/' | sort -u)
echo "白名单任务："
echo "$WHITELIST_TASKS" | sed 's/^/  /'

# 2. 读取今日状态同步记录
echo ""
echo "【步骤2】读取今日状态同步记录..."
TODAY=$(date +%Y-%m-%d)
MEMORY_FILE="$MEMORY_DIR/$TODAY.md"
if [ -f "$MEMORY_FILE" ]; then
    echo "✅ 今日记忆文件存在：$MEMORY_FILE"
    echo "--- 状态同步记录 ---"
    grep "\[状态同步\]" "$MEMORY_FILE" || echo "  (暂无同步记录)"
else
    echo "⚠️ 今日记忆文件不存在：$MEMORY_FILE"
fi

# 3. 白名单任务逐个三读一核
echo ""
echo "【步骤3】白名单任务三读一核..."

for TASK in $WHITELIST_TASKS; do
    echo ""
    echo ">>> 处理白名单任务：$TASK"
    
    # 读1：读索引实行
    echo "  [读1] 读索引实行："
    INDEX_LINE=$(grep -n "| \*\*[0-9]*\*\* | \*\*$TASK\*\*" "$INDEX_FILE" || true)
    if [ -n "$INDEX_LINE" ]; then
        echo "  $INDEX_LINE" | sed 's/^/    /'
    else
        echo "    ⚠️ 索引中未找到该任务"
    fi
    
    # 读2：读台账最新回合
    echo "  [读2] 读台账最新回合："
    TAIACCOUNT_LINES=$(grep -A 10 "回合.*$TASK\|$TASK.*回合\|PM.*$TASK" "$TAIACCOUNT_FILE" | head -20 || true)
    if [ -n "$TAIACCOUNT_LINES" ]; then
        echo "$TAIACCOUNT_LINES" | sed 's/^/    /'
    else
        echo "    ⚠️ 台账中未找到相关回合"
    fi
    
    # 读3：查找交付件/复核报告 mtime
    echo "  [读3] 查找交付件/复核报告："
    DELIVERABLES=$(find "D:/文档/WorkBuddy/FusionTrader/虚拟团队/流转" -name "*$TASK*" -name "交付-*" -o -name "*$TASK*" -name "复核报告-*" 2>/dev/null | head -5)
    if [ -n "$DELIVERABLES" ]; then
        echo "$DELIVERABLES" | while read f; do
            if [ -n "$f" ]; then
                MTIME=$(stat -c '%y' "$f" 2>/dev/null | cut -d'.' -f1)
                echo "    $f (mtime: $MTIME)"
            fi
        done
    else
        echo "    ⚠️ 未找到交付件/复核报告"
    fi
    
    # 核：核对三源一致
    echo "  [核] 三源一致性检查：由人工判断"
done

# 4. 输出全景结论（带标注）
echo ""
echo "========================================"
echo "【全景检查结论】(带标注输出)"
echo "========================================"

# 扫描索引非结案项
NON_CLOSED=$(grep -E '^\| \*\*[0-9]{3}\*\*' "$INDEX_FILE" | grep -v '✅' | grep -v '⛔' | wc -l)
echo "非结案项：$NON_CLOSED 条"

# 列出所有非结案项
grep -E '^\| \*\*[0-9]{3}\*\*' "$INDEX_FILE" | grep -v '✅' | grep -v '⛔' | while read line; do
    # 检查是否为白名单任务
    IS_WHITELIST=false
    for WT in $WHITELIST_TASKS; do
        if echo "$line" | grep -q "$WT"; then
            IS_WHITELIST=true
            break
        fi
    done
    
    if [ "$IS_WHITELIST" = true ]; then
        echo "$line [白名单-已三读一核]"
    else
        echo "$line [脚本扫描，需人工核实]"
    fi
done

echo ""
echo "========================================"
echo "全景检查完成 $(date)"
echo "========================================"

echo ""
echo "⚠️  自查清单："
echo "  [ ] 是否读了白名单？"
echo "  [ ] 白名单任务是否逐个做了三读一核？"
echo "  [ ] 状态同步记录是否读了？"
echo "  [ ] 脚本输出是否带'需人工核实'标注？"
echo "  [ ] 结论中白名单任务是否注明了核对来源？"
echo "  [ ] 是否有盲信脚本输出直接下结论？"
