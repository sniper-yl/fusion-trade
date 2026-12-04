#!/usr/bin/env bash
# DS-DEV-051 取证脚本 E1~E5 + C1~C3（只读权威三件，写只落 orchestrator/v1/ 与 data/dsdev051/）
# 用法：bash orchestrator/v1/tests/run_evidence.sh
set -u
REPO=/home/super/workbuddy/fusion-trade
V1=$REPO/orchestrator/v1
EV=$REPO/data/dsdev051
FLOW=$REPO/虚拟团队/流转
mkdir -p "$EV"
cd "$V1"

IDX="$FLOW/00-任务闭环索引.md"; LED="$REPO/虚拟团队/05-台账.md"; LOG="$FLOW/01-任务变更流水.md"

echo "==== before 基线 $(date -Is) ====" > "$EV/e4_e5_baseline.log"
md5sum "$IDX" "$LED" "$LOG" >> "$EV/e4_e5_baseline.log"
stat -c "%Y %n" "$IDX" "$LED" "$LOG" >> "$EV/e4_e5_baseline.log"
stat -c "%y %n" "$V1/../proto"/*.py "$V1/../proto"/*.md >> "$EV/e4_e5_baseline.log"

# ---- E3 映射层单测（含 C1 守卫 + C3 漂移检测用例）----
python3 -m unittest -v test_state_map > "$EV/e3_state_map_unit.log" 2>&1
echo "E3 EXIT=$?" >> "$EV/e3_state_map_unit.log"

# ---- E1 真单号入骨架：#535 DS-DE-256（已结案真单）----
{
echo "==== E1 $(date -Is) ===="
python3 orchestrator.py create --index-row 535 --task-id DS-DE-256 --role DE --title "停更数据回补·三批闭环（E1 样本）"
python3 orchestrator.py advance
echo "--- 二跑 advance（幂等自证）---"
python3 orchestrator.py advance
python3 orchestrator.py board
python3 orchestrator.py show --id DS-DE-256
} > "$EV/e1_real_closed.log" 2>&1
echo "E1 EXIT=$?" >> "$EV/e1_real_closed.log"
cp "$V1/tasks/done/DS-DE-256.json" "$EV/e1_state_DS-DE-256.json" 2>/dev/null || echo "state 快照拷贝失败" >> "$EV/e1_real_closed.log"

# ---- E2 三源不一致停单（构造：索引结案、台账无结案回合）+ C2 不推进实证 ----
{
echo "==== E2/C2 $(date -Is) ===="
python3 orchestrator.py create --index-row 538 --task-id DS-DEV-051 --role DEV --title "E2 构造样例" --index-override tests/fixtures/索引样例-结案无依据.md
python3 orchestrator.py advance
echo "--- C2 断言：任务仍在 inbox（未推进）---"
ls "$V1/tasks/inbox/DS-DEV-051.json" && echo "C2-OK 未推进"
ls "$V1/tasks/done/DS-DEV-051.json" 2>/dev/null && echo "C2-FAIL 被推进" || true
echo "--- hold 文件 ---"
cat "$V1/state/hold/DS-DEV-051.md"
python3 orchestrator.py board
} > "$EV/e2_hold_inconsistent.log" 2>&1
echo "E2 EXIT=$?" >> "$EV/e2_hold_inconsistent.log"

# ---- C1 活体演示：试图写索引 → 拒 + 留痕 ----
{
echo "==== C1 $(date -Is) ===="
python3 - <<'PY'
import sys; sys.path.insert(0, ".")
from pathlib import Path
import safeio
from safeio import REPO_ROOT, SafeWriteError
for t in [REPO_ROOT/"虚拟团队/流转/00-任务闭环索引.md",
          REPO_ROOT/"虚拟团队/05-台账.md",
          REPO_ROOT/"虚拟团队/流转/01-任务变更流水.md"]:
    try:
        safeio.guard_write(t, op="c1_live_demo")
        print(f"C1-FAIL 未拦截: {t}")
    except SafeWriteError as e:
        print(f"C1-OK 拒绝写入 -> {e}")
print("--- violations.jsonl 尾部 ---")
print("\n".join(Path("state/violations.jsonl").read_text(encoding="utf-8").splitlines()[-3:]))
PY
} > "$EV/c1_guard_refuses_write.log" 2>&1
echo "C1 EXIT=$?" >> "$EV/c1_guard_refuses_write.log"

# ---- C3 活体演示：真实 01 一致 PASS + 漂移样例检出 ----
{
echo "==== C3 $(date -Is) ===="
python3 orchestrator.py selfcheck; echo "selfcheck EXIT=$?"
python3 - <<'PY'
import sys; sys.path.insert(0, ".")
import state_map as sm
diff = sm.selfcheck(sm.Path("tests/fixtures/01-漂移样例-缺复核通过.md"))
print("漂移样例检出:", diff)
assert diff, "C3-FAIL 未检出漂移"
print("C3-OK 映射表与权威不符 → 报差（advance 同口径即拒跑）")
PY
} > "$EV/c3_mapping_drift.log" 2>&1
echo "C3 EXIT=$?" >> "$EV/c3_mapping_drift.log"

# ---- E4 收尾对照：权威三件零改动 ----
{
echo "==== after $(date -Is) ===="
md5sum "$IDX" "$LED" "$LOG"
stat -c "%Y %n" "$IDX" "$LED" "$LOG"
( cd "$REPO" && git status --porcelain -- "$FLOW/00-任务闭环索引.md" "虚拟团队/05-台账.md" "$FLOW/01-任务变更流水.md" )
echo "--- before/after 对比 ---"
diff <(grep -E "^[0-9a-f]{32}" "$EV/e4_e5_baseline.log") <(md5sum "$IDX" "$LED" "$LOG") && echo "E4-OK 权威三件 md5 零变化（骨架全程未写）"
} > "$EV/e4_authority_zero_touch.log" 2>&1
echo "E4 EXIT=$?" >> "$EV/e4_authority_zero_touch.log"

# ---- E5 原型零污染对照 ----
{
echo "==== proto after $(date -Is) ===="
stat -c "%y %n" "$V1/../proto"/*.py "$V1/../proto"/*.md
diff <(grep -E "^20" "$EV/e4_e5_baseline.log" | grep proto) <(stat -c "%y %n" "$V1/../proto"/*.py "$V1/../proto"/*.md) \
  && echo "E5-OK proto mtime 前后完全一致，零污染"
echo "--- 全部 proto 文件 mtime 须早于派单(2026-12-03 11:06:25) ---"
python3 - "$V1/../proto" <<'PY'
from pathlib import Path
import datetime, sys
disp = datetime.datetime(2026, 12, 3, 11, 6, 25).timestamp()
bad = [p for p in Path(sys.argv[1]).iterdir() if p.suffix in (".py", ".md") and p.stat().st_mtime > disp]
print("晚于派单的 proto 文件:", bad or "无")
assert not bad
print("E5-OK 全部早于派单时刻")
PY
} > "$EV/e5_proto_untouched.log" 2>&1
echo "E5 EXIT=$?" >> "$EV/e5_proto_untouched.log"

echo "== 取证完成 =="; ls -la "$EV"
