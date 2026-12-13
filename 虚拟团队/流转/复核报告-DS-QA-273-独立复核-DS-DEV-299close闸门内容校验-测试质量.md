# 复核报告：DS-QA-273 · 独立复核 DS-DEV-299（close 闸门交付件内容校验·业主-R1）

**产出会话：测试/质量**（R11 复核报告唯一合法产出者）
**复核对象**：`orchestrator/v1/orchestrator.py` 的 `validate_deliverable_head()` + `sign close` 闸门接入（+27 行未提交工作区改动）+ 测试件
**对应复核单**：`虚拟团队/流转/复核单-DS-QA-273-DS-DEV-299close闸门内容校验-测试质量.md`（mtime 2026-12-12 09:47:52）
**本报告 mtime**：2026-12-12 09:58 (+0800)；晚于复核单 09:47:52（R11.1 满足）
**基线**：PM 主仓 `master@b1406a1`（HEAD 实测 = b1406a1）
**独立性声明**：按复核单 §二 独立在 `/tmp` 沙箱重跑（保持 orchestrator/v1 两级目录，用仓库自带 .venv/bin/python），未在仓库内跑 v1 单测（PM-1136 红线）；全部命令+输出落 `/tmp/qa273_*.log`；QA 未改 orchestrator 代码、未 commit/push。

## 结论：**PASS（放行）**

| 判据（§三） | 结论 |
|---|---|
| §三-A 合规放行 / 派单拷贝件阻断 / 架构裁定件豁免 | 三条全过 |
| 回归 FAIL 数不劣于基线 | 通过（改后 1 ≤ 基线 13） |
| find_deliverable 返回语义未变 | 通过 |
| 存量单不因新校验新增失败 | 通过 |
| 首行全角冒号/更长单号防误判/裁定分流 | 通过 |
| close 不合规拒签（rc≠0）、卡不变 done | 通过 |

**一层结论**：`validate_deliverable_head()`（orchestrator.py L436）实现到位——首行正则 `^#\s*交付：<tid>(?![A-Za-z0-9_-])` 全角冒号为准、更长单号不误判；`裁定-*`/`架构判定-*` 按 `sign_gate.RULING_FIRST_LINES` 分流豁免；不改 `find_deliverable` 语义；`sign close` 分支在 `move_task(done)` 前接入（L587），不合规 append 明确原因并打回 test（rc≠0）。

**二层结论**：沙箱独立重跑——改后 6 文件用例 **1 failed / 69 passed / 8 subtests**；HEAD 基线同套 **13 failed / 59 passed / 6 subtests**（含新增 head 9 例在 HEAD 必红）。FAIL 数 1 ≤ 13，k5 在基线亦失败（既有预期，与 handoff 一致），存量单未因本单新增失败。三条核心验收 9 例（test_validate_deliverable_head.py）全过。

**三层结论**：函数级三验收 QA 自构造复跑——合规放行=True、派单拷贝阻断=False、串号 DS-DEV-2991 阻断=False、裁定豁免=True、ASCII 冒号阻断=False，与实现一致。

---

## 一、独立实证（QA 自跑命令与原样输出）

### 沙箱构建（§二 步骤1）
```
S=$(mktemp -d /tmp/opencode/qa273.XXXXXX)   → /tmp/opencode/qa273.nnFo6D
mkdir -p "$S/orchestrator/v1" "$S/虚拟团队"
cp orchestrator/v1/*.py "$S/orchestrator/v1/"; cp -a orchestrator/v1/tests "$S/orchestrator/v1/"
cp -a 虚拟团队/纲领 虚拟团队/流转 "$S/虚拟团队/"; cp 虚拟团队/05-台账.md "$S/虚拟团队/"
```
保持两级目录（safeio.REPO_ROOT = V1_ROOT.parent.parent），用仓库 `.venv/bin/python`，未在仓库内跑单测。

### 改后回归（§二 步骤2）
```
$ cd "$S/orchestrator/v1" && PYTHONPATH="$S/orchestrator/v1" \
  /home/super/workbuddy/fusion-trade/.venv/bin/python -m pytest -q \
  test_done_guard.py test_sign_gate.py tests/test_accept_routing_079.py \
  tests/test_r11_exempt_channel_083.py tests/test_min_loop_contract.py \
  tests/test_validate_deliverable_head.py
  → 1 failed, 69 passed, 8 subtests passed in 1.04s
  FAILED: test_min_loop_contract.py::TestMinLoop::test_k5_dispatched_must_move
```
### HEAD 基线对照
```
$ git show HEAD:orchestrator/v1/orchestrator.py > $S/orchestrator/v1/orchestrator.py  （validate_head=0）
$ 同套 pytest
  → 13 failed, 59 passed, 6 subtests passed in 0.99s
  FAILED: r3 / k2b / k5 / test_validate_deliverable_head.py 9 例（HEAD 无该函数必红）
```
FAIL 数：改后 1 ≤ 基线 13；k5 在两版均失败（既有预期）；k2b、r3 由红转绿，未新增失败。

### 三条核心验收（§二 步骤3）
```
$ pytest -q tests/test_validate_deliverable_head.py
  → 9 passed in 0.13s
  用例：accepts_matching / rejects_dispatch_copy / rejects_other_tid /
        ascii_colon_variant / tid_prefix_longer / architecture_ruling_exempt /
        architecture_judgment_exempt / ruling_with_dispatch_rejected /
        find_deliverable_return_shape_unchanged
```
### QA 自构造函数级验收
```
合规放行(# 交付：DS-DEV-299)      → True
派单拷贝阻断(# 派单：DS-DEV-299)  → False
串号阻断(# 交付：DS-DEV-2991)     → False
裁定豁免(# 裁定 · DS-DEV-299)     → True
ASCII冒号阻断(# 交付: DS-DEV-299) → False
```

### 改动面核对
```
$ git diff --numstat -- orchestrator/v1/orchestrator.py  → 27  2  （本单工作区改动，与复核单「27 行」一致）
$ git diff HEAD --numstat -- orchestrator/v1/orchestrator.py → 83 3  （含 pre-existing 改动，非本单）
$ grep -n 'def validate_deliverable_head' → L436；接入点 L587（在 move_task(done) 前）
```

---

## 二、登记项 / 观察（如实记录，供 PM 结案评审）

1. **交付件声称的 `TestR1CloseHead` 5 例实际缺失**：交付件 §一/§改动面称 `test_min_loop_contract.py` 追加 `TestR1CloseHead` 5 例（走真实 cmd_sign 沙箱路径）；QA 实测 `git diff HEAD --numstat -- test_min_loop_contract.py` = 空（相对 HEAD 零改动）、`grep -rn TestR1CloseHead orchestrator/v1/` 全仓零命中、`pytest -k R1CloseHead` exit=5（无匹配）。该声明与实际不符——但复核单 §三 PASS 口径不强制该 5 例（核心由 head 9 例 + 现有 r3/k2b 用例覆盖），QA 不采信该声明、全部结论由实际存在的用例独立重跑得出。此缺口是否影响结案由 PM 裁定。
2. **k5 失败属基线既有**：k5 在 HEAD 基线（13 failed）与改后（1 failed）均失败，系 `DONE 校验不过 receipt_rejected` 既有预期，与 handoff 说明一致，非本单引入。
3. **基线 FAIL 数口径**：QA 沙箱基线 13 failed（含新增 head 9 例在 HEAD 必红），改后 1 failed；handoff 提及 PM 实测基线 5 failed/58 passed、改后 4 failed/73 passed——数字口径差异源于沙箱用例集/计数方式，QA 以「FAIL 数不劣于基线」同口径自测为准（1 ≤ 13，且 ≤ PM 口径 5）。
4. **交付件首行内容校验不改变 accept 路径**：`find_deliverable` 语义未变（head 测试件末例 `test_find_deliverable_return_shape_unchanged` 通过），`cmd_sign accept` 不受影响。

---

## 三、边界声明

QA 全程在 /tmp 沙箱跑单测，未在仓库内跑 v1 单测（PM-1136 红线）；未改 orchestrator 代码/交付/纲领/台账、未 commit/push；本报告仅结论 PASS 供 PM 结案评审对照。

*测试/质量 · 2026-12-12 · DS-QA-273 · DS-DEV-299 R11 独立复核 PASS*
