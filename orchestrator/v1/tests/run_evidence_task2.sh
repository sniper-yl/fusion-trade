#!/usr/bin/env bash
# DS-DEV-052 取证 E1~E5 + C1~C3（+x1 权威零写 / x2 任务1回归）
# 只读权威三件；写仅 orchestrator/v1/ 与 data/dsdev052/。不 git。
set -u
REPO=/home/super/workbuddy/fusion-trade
V1=$REPO/orchestrator/v1
EV=$REPO/data/dsdev052
FLOWD=$REPO/虚拟团队/流转
mkdir -p "$EV"; cd "$V1"
IDX="$FLOWD/00-任务闭环索引.md"; LED="$REPO/虚拟团队/05-台账.md"; LGC="$FLOWD/01-任务变更流水.md"

rm -rf tasks state sessions
{ echo "==== before 基线 $(date -Is) ===="
  md5sum "$IDX" "$LED" "$LGC"
  stat -c "%y %n" "$V1/../proto"/*.py "$V1/../proto"/*.md
} > "$EV/x0_baseline.log" 2>&1

# ---- 单测面（safeio 禁写 + 校验矩阵 + 收取流；含任务1套回归） ----
python3 -m unittest -v test_state_map test_done_guard > "$EV/u1_unit.log" 2>&1
echo "UNIT EXIT=$?" >> "$EV/u1_unit.log"

# ---- E1 骨架无 DONE 写入代码路径 ----
{ echo "==== E1 $(date -Is) ===="
  echo "--- v1 生产模块内 (v1_write|write_text|.open w|a) 且同行含 DONE_ 的写调用（期望 0）---"
  N=$(grep -nE "(v1_write|write_text|\.open\([^)]*['\"][wa])[^#]*DONE_" state_map.py safeio.py three_read.py v1bridge.py orchestrator.py | wc -l)
  echo "命中=$N"; [ "$N" = "0" ] && echo "E1-OK 生产代码 DONE 写路径=0"
  echo "--- 生产模块内全部 DONE 字样行（审计清单：逐行均为 读/校验/移动/文档）---"
  grep -n "DONE" state_map.py safeio.py three_read.py v1bridge.py orchestrator.py
} > "$EV/e1_no_done_write_path.log" 2>&1
echo "E1 EXIT=$?" >> "$EV/e1_no_done_write_path.log"

# ---- C1 活体：试图代写 DONE → 拒 + 留痕 ----
{ echo "==== C1 $(date -Is) ===="
  python3 - <<'PY'
import sys; sys.path.insert(0, ".")
from safeio import v1_write, SafeWriteError
for t in ["sessions/dev/DONE_C1TRY.md", "state/DONE_anything.md"]:
    try:
        v1_write(t, "x"); print(f"C1-FAIL 未拦截 {t}")
    except SafeWriteError as e:
        print(f"C1-OK 拒绝代写 {t} -> {e}")
PY
  echo "--- violations.jsonl 尾部 ---"
  tail -2 state/violations.jsonl
} > "$EV/c1_skeleton_done_write_refused.log" 2>&1
echo "C1 EXIT=$?" >> "$EV/c1_skeleton_done_write_refused.log"

# ---- x2 任务1回归：真单三源一致（末回合口径）+ 对齐结案 ----
{ echo "==== x2 $(date -Is) ===="
  python3 orchestrator.py create --index-row 535 --task-id DS-DE-256 --role DE --title "任务1回归·真单结案"
  python3 orchestrator.py create --index-row 538 --task-id DS-DEV-051 --role DEV --title "任务1回归·本线单结案"
  python3 orchestrator.py create --index-row 539 --task-id DS-DEV-052 --role DEV --title "任务2活体链" \
    --index-override tests/fixtures/索引样例-052执行中.md \
    --ledger-override tests/fixtures/台账样例-052交付.md
  python3 orchestrator.py advance
  ls tasks/done/DS-DE-256.json tasks/done/DS-DEV-051.json tasks/dev/DS-DEV-052.json \
    && echo "X2-OK 任务1两真单对齐结案 + 052 进入 dev"
} > "$EV/x2_task1_regression.log" 2>&1
echo "X2 EXIT=$?" >> "$EV/x2_task1_regression.log"

# ---- E3 + C2：无 DONE → await hold、不推进、不生成占位 ----
{ echo "==== E3/C2 $(date -Is) ===="
  python3 orchestrator.py advance 2>&1 | grep DS-DEV-052
  echo "--- C2 断言：状态未动 + 骨架未造 DONE ---"
  ls tasks/dev/DS-DEV-052.json && echo "C2-OK 仍在 dev"
  find sessions -name "DONE_*" | wc -l | xargs -I{} sh -c '[ {} = 0 ] && echo "C2-OK sessions 无任何 DONE 文件（骨架零生成）" || echo "C2-FAIL"'
  grep -m1 "类型：" state/hold/DS-DEV-052.md
} > "$EV/e3_missing_done_hold.log" 2>&1
echo "E3 EXIT=$?" >> "$EV/e3_missing_done_hold.log"

# ---- E2 活体：执行方落盘 → 收取通过 → dev→pm-review ----
{ echo "==== E2 $(date -Is) ===="
  printf -- '---\ntask_id: DS-DEV-052\nrole: dev\nsession: sess_dev_livesim\n---\n\n# 执行回执（活体：dev 角色会话自落盘，非骨架）\n' > sessions/dev/DONE_DS-DEV-052.md
  stat -c "执行方落盘时刻 %y" sessions/dev/DONE_DS-DEV-052.md
  python3 orchestrator.py advance 2>&1 | grep DS-DEV-052
  ls tasks/pm-review/DS-DEV-052.json && echo "E2-OK dev→pm-review（收取=移动，见 state/receipts/）"
  ls state/receipts/ ; ls state/done_inbox/
} > "$EV/e2_executor_done_accept.log" 2>&1
echo "E2 EXIT=$?" >> "$EV/e2_executor_done_accept.log"

# ---- E4 + C3：test 阶段三种坏回执拒收；正确回执收取 ----
{ echo "==== E4/C3 $(date -Is) ===="
  python3 orchestrator.py repoint --id DS-DEV-052 \
    --index-override tests/fixtures/索引样例-052待复核.md \
    --ledger-override tests/fixtures/台账样例-052粗评.md \
    --flow-override tests/fixtures/flow-sample >/dev/null
  python3 orchestrator.py advance 2>&1 | grep DS-DEV-052
  echo "--- E4a 错署名 role:pm ---"
  printf -- '---\ntask_id: DS-DEV-052\nrole: pm\n---\n\n# 坏回执a\n' > sessions/qa/DONE_DS-DEV-052.md
  python3 orchestrator.py advance 2>&1 | grep DS-DEV-052
  echo "--- E4b 错投目录 sessions/dev ---"
  printf -- '---\ntask_id: DS-DEV-052\nrole: test\n---\n\n# 坏回执b\n' > sessions/dev/DONE_DS-DEV-052.md
  python3 orchestrator.py advance 2>&1 | grep DS-DEV-052
  echo "--- E4c mtime 早于 PENDING ---"
  printf -- '---\ntask_id: DS-DEV-052\nrole: qa\n---\n\n# 坏回执c\n' > sessions/qa/DONE_DS-DEV-052.md
  touch -d "2020-01-01 00:00:00" sessions/qa/DONE_DS-DEV-052.md
  python3 orchestrator.py advance 2>&1 | grep DS-DEV-052
  echo "--- C3 断言：三拒后仍停 test、无 done_inbox ---"
  ls tasks/test/DS-DEV-052.json && echo "C3-OK 校验不过未推进"
  [ ! -f state/done_inbox/DS-DEV-052.json ] && echo "C3-OK 拒收未生成收取记录" || echo "C3-FAIL"
  echo "--- 正确 qa 回执 → 收取 ---"
  printf -- '---\ntask_id: DS-DEV-052\nrole: qa\nsession: sess_qa_livesim\n---\n\n# 复核回执（活体样例）\n' > sessions/qa/DONE_DS-DEV-052.md
  python3 orchestrator.py advance 2>&1 | grep DS-DEV-052
  ls tasks/test-review/DS-DEV-052.json && echo "E4-OK 拒收三连+正确收取全链路成立"
  echo "--- 拒收归档（时间戳不覆盖）---"; ls tasks/rejected/
} > "$EV/e4_reject_matrix.log" 2>&1
echo "E4 EXIT=$?" >> "$EV/e4_reject_matrix.log"

# ---- E5 原型对照：proto 有代写、v1 零 ----
{ echo "==== E5 $(date -Is) ===="
  echo "--- proto/zcode_bridge.py 的 DONE 代写行（原型行为，v1 不继承）---"
  grep -nE "done_path\.write_text|DONE" ../proto/zcode_bridge.py | grep -n "write_text" || true
  P=$(grep -cE "done_path\.write_text" ../proto/zcode_bridge.py)
  echo "proto DONE 写调用=$P（应>0，属原型既有事实）"
  echo "--- v1 生产模块同型调用 ---"
  V=$(grep -cE "(write_text|v1_write)\([^)]*DONE" state_map.py safeio.py three_read.py v1bridge.py orchestrator.py | awk -F: '{s+=$2} END{print s+0}')
  echo "v1 DONE 写调用=$V（应=0）"; [ "$V" = "0" ] && echo "E5-OK 代写行为清零，未继承"
  echo "--- proto mtime 对照 ---"
  stat -c "%y %n" "$V1/../proto"/*.py "$V1/../proto"/*.md
  diff <(grep "^20" x0 2>/dev/null; grep "^20" "$EV/x0_baseline.log" | grep proto) \
       <(stat -c "%y %n" "$V1/../proto"/*.py "$V1/../proto"/*.md) \
    && echo "E5-OK 本单全程 proto 零变化"
} > "$EV/e5_proto_vs_v1.log" 2>&1
echo "E5 EXIT=$?" >> "$EV/e5_proto_vs_v1.log"

# ---- x1 权威三件零写 ----
{ echo "==== x1 after $(date -Is) ===="
  md5sum "$IDX" "$LED" "$LGC"
  diff <(grep -E "^[0-9a-f]{32}" "$EV/x0_baseline.log") <(md5sum "$IDX" "$LED" "$LGC") \
    && echo "X1-OK 权威三件 md5 全程零变化"
  ( cd "$REPO" && git status --porcelain -- "$FLOWD/00-任务闭环索引.md" "虚拟团队/05-台账.md" "$FLOWD/01-任务变更流水.md" )
} > "$EV/x1_authority_zero_touch.log" 2>&1
echo "X1 EXIT=$?" >> "$EV/x1_authority_zero_touch.log"

# ---- 终态快照 ----
{ python3 orchestrator.py board; echo; python3 orchestrator.py show --id DS-DEV-052; } > "$EV/z_final_board_state.log" 2>&1

echo "== 取证完成 =="; wc -c "$EV"/*
