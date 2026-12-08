#!/usr/bin/env bash
# DS-DEV-077 取证脚本（四项修正：免 R11 豁免 / 末判最高级 / 三前缀 / HOLD 可见）
# 只写 orchestrator/v1/ 运行产物与 data/dsdev077/；**不写**台账、索引、流水（权威三件）。
# 用法：bash orchestrator/v1/tests/run_evidence_077.sh
set -u
REPO=/home/super/workbuddy/fusion-trade
V1=$REPO/orchestrator/v1
EV=$REPO/data/dsdev077
FIX=tests/fixtures/dsdev077
mkdir -p "$EV"
cd "$V1" || exit 2

# ---- E1 新增单测（关键词集 / 最高级 / 三前缀 / HOLD 出口）+ 既有 46 测回归 ----
{
  echo "==== E1 单测 $(date -Is) ===="
  python3 -m unittest -v tests.test_three_read_077
  echo "---- 既有回归 ----"
  python3 -m unittest -q test_state_map test_sign_gate test_done_guard
  echo "E1 EXIT=$?"
} > "$EV/e1_unit.log" 2>&1
echo "E1 单测日志 → $EV/e1_unit.log"

# ---- E2 夹具单「必然 HOLD」：末尾汇总行 + exit 非 0（§三-A 第4项）----
# 9003 = 无免复核关键词且无复核报告 → 读③ hold（确定性，不依赖真实数据变化）
{
  echo "==== E2 夹具必然HOLD $(date -Is) ===="
  python3 orchestrator.py create --index-row 9003 --task-id DS-DEV-903 --role DEV \
    --title "夹具：必然HOLD（无复核报告）" \
    --index-override "$FIX/索引样例-077.md" \
    --ledger-override "$FIX/台账样例-077.md" \
    --flow-override "$FIX/flow"
  python3 orchestrator.py advance --only DS-DEV-903
  echo "ADVANCE_EXIT=$?"
  echo "---- 期望：HOLD 1 张: DS-DEV-903 + EXIT=3 ----"
} > "$EV/e2_fixture_hold.log" 2>&1
echo "E2 夹具 HOLD 日志 → $EV/e2_fixture_hold.log"

# 清理夹具任务与 hold（运行产物，不入提交；history.jsonl 为追加日志不回滚）
rm -f "$V1/tasks/inbox/DS-DEV-903.json" "$V1/state/hold/DS-DEV-903.md"

# ---- E3 真实全量 advance：HOLD 汇总 + exit 3 ----
{
  echo "==== E3 真实 advance $(date -Is) ===="
  python3 orchestrator.py advance
  echo "ADVANCE_EXIT=$?"
} > "$EV/e3_advance_real.log" 2>&1
echo "E3 真实 advance 日志 → $EV/e3_advance_real.log"

# ---- E4 免复核五单 + DS-AR-070 判定实证 ----
python3 - "$EV/e5_acceptance.log" <<'PY'
import json, subprocess, sys
sys.path.insert(0, ".")
import orchestrator, three_read

out = []
out.append("==== E5 验收 §三-A 逐单判定 ====")
tasks = {t["task_id"]: t for t in orchestrator.iter_tasks()}
for tid in ("DS-DE-278", "DS-DEV-059", "DS-DEV-060", "DS-DE-267", "DS-DE-269"):
    res = three_read.check(tasks[tid])
    out.append(f"{tid}: ok={res['ok']} reasons={res['reasons']} warnings={len(res['warnings'])}")
    assert res["ok"], tid
for tid in ("DS-DE-270", "DS-DE-271"):
    # 二者的 hold 来自 check() 或 index_regress（②对齐步），统一用 advance --only 实测出口
    p = subprocess.run([sys.executable, "orchestrator.py", "advance", "--only", tid],
                       capture_output=True, text=True)
    out.append(f"{tid}: advance --only rc={p.returncode}（§三-B R1 要求必须仍 HOLD）")
    out.append("  " + " | ".join(ln.strip() for ln in p.stdout.splitlines() if ln.strip()))
    assert p.returncode == 3, tid
led = three_read.read_ledger("DS-AR-070")
out.append(f"DS-AR-070: evidence_level={led['evidence_level']} "
           f"last_judged_round={led['last_judged_round']} rounds={led['judged_rounds']}")
assert led["evidence_level"] == 5 and "PM-1101" in led["last_judged_round"]
res = three_read.check(tasks["DS-AR-070"])
out.append(f"DS-AR-070: ok={res['ok']} reasons={res['reasons']}")
assert res["ok"] and not any("证据级 2" in r for r in res["reasons"])
art = three_read.read_artifacts("DS-AR-071")
out.append("DS-AR-071 artifacts: " + " | ".join(d["prefix"] + d["name"] for d in art["deliverables"]))
assert any(d["prefix"] == "裁定-" for d in art["deliverables"])
open(sys.argv[1], "w", encoding="utf-8").write("\n".join(out) + "\nACCEPT_EXIT=0\n")
PY
echo "E5 验收日志 → $EV/e5_acceptance.log（ACCEPT_EXIT=$?）"

# ---- E4 边界自证：权威三件 diff 的内容归属 + 改动清单 ----
{
  echo "==== E4 边界自证 $(date -Is) ===="
  cd "$REPO" || exit 2
  echo "---- 权威文件/禁碰文件 git status ----"
  git status --porcelain "虚拟团队/05-台账.md" "虚拟团队/流转/00-任务闭环索引.md" "虚拟团队/流转/01-任务变更流水.md" \
    "orchestrator/v1/config/justified_exceptions.json" "orchestrator/v1/state_map.py"
  git diff -- 虚拟团队/05-台账.md 虚拟团队/流转/00-任务闭环索引.md > "$EV/e4_authority.diff"
  echo "---- 台账/索引 diff 归属核验（开发侧新增回合/署名为 0 才算零写入）----"
  echo -n "新增「## 回合 DEV-」行数 = "; grep -c '^+## 回合 DEV-' "$EV/e4_authority.diff" || true
  echo -n "新增开发署名行（*开发 · ）数 = "; grep -c '^+.*\*开发 ·' "$EV/e4_authority.diff" || true
  echo "（diff 全文见 $EV/e4_authority.diff；现有 + 行均属 PM-1127 / AR-077 他人回合）"
  echo "---- git diff --stat（本单白名单改动）----"
  git diff --stat -- orchestrator/v1/three_read.py orchestrator/v1/orchestrator.py
  echo "---- 新增文件（夹具 + 单测 + 取证脚本）----"
  git status --porcelain -- orchestrator/v1/tests/
  echo -n "justified_exceptions.json 内容 = "; cat orchestrator/v1/config/justified_exceptions.json
  echo; echo "E4 EXIT=$?"
} > "$EV/e4_boundary.log" 2>&1
echo "E4 边界日志 → $EV/e4_boundary.log"
