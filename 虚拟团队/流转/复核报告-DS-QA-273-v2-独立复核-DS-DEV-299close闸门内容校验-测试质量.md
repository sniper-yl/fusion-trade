# 复核报告 v2：DS-QA-273 · 独立复核 DS-DEV-299（close 闸门交付件内容校验·业主-R1）

**产出会话：测试/质量**（R11 复核报告唯一合法产出者）
**复核对象**：`orchestrator/v1/orchestrator.py` 的 `validate_deliverable_head()` + `sign close` 闸门接入（本单 +27 行未提交工作区改动）+ 测试件
**对应复核单**：`虚拟团队/流转/复核单-DS-QA-273-DS-DEV-299close闸门内容校验-测试质量.md`（mtime 2026-12-12 10:43:59，§三 已知预期段已更正；晚于 v1 报告 09:57:24）
**本报告 mtime**：2026-12-12 10:47 (+0800)，晚于复核单 10:43:59（R11.1 满足）
**结论：PASS（放行）**

> v2 说明：因复核单 §三「已知预期」口径更正（mtime 10:43:59 > v1 报告 09:57:24），按 01 文档 R11.1 重做独立复核并覆盖判据结论；v1 报告保留不动。本轮全部结论由 QA 在同一次 /tmp 沙箱内独立重跑得到，不采信 PM 侧脚本与自述。

---

## 一、判据表（§三 PASS 口径逐条）

| 判据 | 结论 | 证据 |
|---|---|---|
| §三-A 合规放行 | 通过 | QA 自写直调探针 A1=True |
| §三-A 父派单拷贝件阻断 | 通过 | A2=False |
| §三-A 架构裁定/架构判定件豁免 | 通过 | A3/A4=True |
| 回归不劣于基线（FAIL 全集无基线外项） | 通过 | 改后 FAIL 全集仅 k5，基线亦含 k5 |
| find_deliverable 返回语义未变 | 通过 | 签名 `-> Path \| None`，函数体零改动 |
| 存量单不因新校验新增失败 | 通过 | k2b/r3/r2 由红转绿，无新增 FAIL |
| 首行全角冒号 / 更长单号 / ASCII 冒号 / CRLF / 裁定分流 | 通过 | QA 探针 B1~B4/C1/D1 全 PASS |

**一层结论**：同一次沙箱内两跑实测——基线（HEAD `b1406a1` orchestrator.py，核心 5 文件）**5 failed / 58 passed / 6 subtests**；改后（同沙箱换入本单 orchestrator.py，再叠加 `test_validate_deliverable_head.py`）**1 failed / 69 passed / 8 subtests**。FAIL 全集：基线 = {dsdev295_r2×2 子测, r3, k2b, k5}，改后 = {k5} ⊆ 基线；k2b/r3/r2 共 4 项由红转绿，无基线外新项。

**二层结论（deselect 拆组，同 deselect 口径）**：基线 `--deselect k5` → **4 failed / 58 passed**（r2×2+r3+k2b）；改后同 deselect → **69 passed / 8 subtests 全绿**。k5 经 QA 单独 `-k k5` 连跑 3 次均 `1 passed`、`done_guard+min_loop` 组合 `21 passed`——确认 k5 为既有夹具顺序耦合抖动，非本单引入，亦不记「本单已修」。

**三层结论**：QA 自写直调探针（`/tmp/qa273v2_direct_evidence_qa.py`，非 PM 的 qa273v2_direct_evidence.py）覆盖 A1~A4/B1~B4/C1/D1 共 10 例全 PASS；find_deliverable 语义未变；三处 hunk 仅 import re / 新函数 / close 接入（done 前），未改 accept 路径。结论 **PASS**。

---

## 二、独立实证（QA 自跑命令与原样输出）

### 1) 沙箱构建（带纲领/台账/流转三件，防 TestExceptionsTwoWay FileNotFoundError）
```
S=$(mktemp -d /tmp/opencode/qa273v2.XXXXXX)   → /tmp/opencode/qa273v2.zT4V7k
mkdir -p "$S/orchestrator/v1" "$S/虚拟团队"
cp orchestrator/v1/*.py "$S/orchestrator/v1/"; cp -a orchestrator/v1/tests "$S/orchestrator/v1/"
cp -a 虚拟团队/纲领 虚拟团队/流转 "$S/虚拟团队/"; cp 虚拟团队/05-台账.md "$S/虚拟团队/"
→ 纲领 14 文件 / 流转 2285 文件 / 台账 ok
```

### 2) 基线 full-run（同沙箱，HEAD orchestrator.py，核心 5 文件）
```
$ git show HEAD:orchestrator/v1/orchestrator.py > $S/orchestrator/v1/orchestrator.py  （validate_head=0）
$ cd "$S/orchestrator/v1" && PYTHONPATH="$S/orchestrator/v1" \
  /home/super/workbuddy/fusion-trade/.venv/bin/python -m pytest -q \
  test_done_guard.py test_sign_gate.py tests/test_accept_routing_079.py \
  tests/test_r11_exempt_channel_083.py tests/test_min_loop_contract.py
→ 5 failed, 58 passed, 6 subtests passed in 0.81s
  FAILED: dsdev295_r2[verdict=FAIL] / dsdev295_r2[verdict=BLOCK] / r3 / k2b / k5
```
### 3) 基线 deselect k5（deselect 口径写清）
```
$ 同上 + --deselect tests/test_min_loop_contract.py::TestMinLoop::test_k5_dispatched_must_move
→ 4 failed, 58 passed, 1 deselected, 6 subtests passed
```

### 4) 改后 full-run（同沙箱换入本单 orchestrator.py + head 测试件）
```
$ cp <本单工作区 orchestrator.py> $S/orchestrator/v1/orchestrator.py  （validate_head=1）
$ 核心5文件 + tests/test_validate_deliverable_head.py
→ 1 failed, 69 passed, 8 subtests passed in 0.93s
  FAILED: test_k5_dispatched_must_move（仅 k5）
```
### 5) 改后 deselect k5
```
$ 同 deselect 口径
→ 69 passed, 1 deselected, 8 subtests passed in 0.73s
```
### 6) k5 抖动复核
```
$ pytest -q tests/test_min_loop_contract.py -k k5_dispatched_must_move  ×3 → 1 passed ×3
$ pytest -q test_done_guard.py tests/test_min_loop_contract.py → 21 passed, 6 subtests
```

### 7) QA 自写 §三-A 直调探针（非 PM 脚本）
```
$ .venv/bin/python /tmp/qa273v2_direct_evidence_qa.py
PASS A1 合规放行(全角冒号)          expect=True  got=True
PASS A2 父派单拷贝件阻断            expect=False got=False
PASS A3 架构裁定件豁免              expect=True  got=True
PASS A4 架构判定件豁免              expect=True  got=True
PASS B1 更长单号 DS-DEV-2991 不误判 expect=False got=False
PASS B2 ASCII 冒号阻断              expect=False got=False
PASS B3 裁定文件名+交付首行按分流   expect=False got=False
PASS B4 错单号阻断                  expect=False got=False
PASS C1 CRLF 行尾兼容               expect=True  got=True
PASS D1 文件不存在                  expect=False got=False
（D2 find_deliverable：无 DS-DEV-299 卡→n/a，改以代码级核对，见下）
```

### 8) find_deliverable 语义与改动面
```
$ sed -n 'def find_deliverable...' → def find_deliverable(task, tid, role) -> Path | None
  函数体：sorted(glob 前缀白名单) → next(匹配 _tid_pat, None)，语义未变
$ git diff HEAD -- orchestrator/v1/orchestrator.py | grep find_deliverable
  → 仅 docstring「不改 find_deliverable 返回语义」声明 + cmd_sign 处调用；函数体零改动
$ git diff -- orchestrator/v1/orchestrator.py | grep '^@@'
  → @@ -27 (import re) / @@ -432 (新函数) / @@ -562 (close 接入) 三处
```

---

## 三、明确回答

- **find_deliverable 返回语义是否改变？** 未变——签名 `-> Path | None`、函数体相对 HEAD 零改动，新增校验在 `cmd_sign close` 调用侧（`deliverable is not None` 时校验首行），不改变 accept 等其它调用路径。
- **§三-A 三条**：合规放行 / 父派单拷贝件阻断 / 架构裁定-架构判定件豁免，QA 自写探针 A1~A4 逐条 PASS。
- **回归**：FAIL 全集改后 {k5} ⊆ 基线 {r2×2,r3,k2b,k5}，无基线外新项；k5 为既有抖动（3 连跑+组合验证全绿），不记本单已修。

## 四、登记项 / 观察（如实记录，供 PM 结案评审）

1. 交付件此前声称 `TestR1CloseHead` 5 例未落盘——PM 已认账并更正：复核单 §三「已知预期」段改口径、§一 改动面同步为 2 件（删除该 5 例那一行），交付件 §一同改（实测复核单/交付件 `grep TestR1CloseHead` 均 0 命中）；本轮不再作为缺陷，现有覆盖 = head 9 例 + r3/k2b。
2. 基线计数口径按更正后的核心 5 文件（不含新增 head 测试件），v1 报告「基线 13 failed」口径已废止，以本 v2 同沙箱两跑为准。
3. QA 未在仓库内跑 v1 单测（PM-1136 红线），全程 /tmp 沙箱；探针为 QA 自写，未用 PM 侧 `qa273v2_direct_evidence.py`。
4. 既有 npm/Vite 警告、基线 k5 抖动与其余 check 阶段未提交改动属他人工作，非本单。

## 五、边界声明

QA 未改 orchestrator 代码、未 commit/push、未改派单/索引/台账/流水；本报告仅结论 PASS 供 PM 结案评审与提交。v1 报告保留不动，本 v2 覆盖判据结论。

*测试/质量 · 2026-12-12 · DS-QA-273 v2 · DS-DEV-299 R11 独立复核 PASS*
